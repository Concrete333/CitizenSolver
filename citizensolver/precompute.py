"""Versioned local build catalogue. Ranking consumes files, never a live solve."""
import gzip
import hashlib
import json
import re
import shutil
import time
import zlib
from copy import deepcopy
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import fight, fitted_combat
from .catalogue import DEFAULT_DATA, display_name, kind, walk_ports, write_bytes
from .combat import FINDER_METRIC, FINDER_VERSION
from .engine import MODEL_VERSION, STEALTH_MODE, ModelError, ShipModel
from .equipment import annotate_equipment, offers_for, reported_unit_price
from .gun_ownership import mark_build, review_key, ship_key
from .insights import military_a_radars
from .market import BANDS, HANGARS, landing_market
from .optimizer import PRIORITIES, Search, optimize
from .ship_facts import load_art, load_facts, ship_art
from .ship_facts import profile as ship_profile
from .ship_roster import discovery_exclusion
from .ship_roster import exclusion as roster_exclusion
from .stealth_finder import fit_rating, quiet_fit
from .validation import combat_hold
from .workbench import ACTIVITIES, OBJECTIVES, has_quantum_drive, search_workbench

SCHEMA = 1
SHIELD_CHOICES_VERSION = 1
TRANSPORT = "metric-palettes-v1"
RECIPES = [
    {'goal': 'custom', 'weights': {'firepower': 65, 'shields': 25, 'handling': 10}},
    {'goal': 'custom', 'weights': {'firepower': 50, 'stealth': 50}},
    {'goal': 'custom', 'weights': {'firepower': 20, 'stealth': 80}},
    *({'goal': 'custom', 'weights': {'firepower': 65, 'shields': 25, 'handling': 10}, **constraint}
      for constraint in ({'max_em': 8000}, {'min_range': 2500})),
    {'goal': 'custom', 'weights': {'handling': 75, 'firepower': 20, 'shields': 5}},
    {'goal': 'custom', 'weights': {'cargo': 40, 'shields': 20, 'speed': 20, 'handling': 20}},
    {'goal': 'custom', 'weights': {'cargo': 65, 'shields': 15, 'speed': 15, 'handling': 5}},
    {'goal': 'damage', 'min_range': 2500},
    {'goal': 'stealth'}, {'goal': 'balanced'},
    *({'goal': goal} for goal in ('damage', 'burst', 'alpha', 'shields', 'shield_regen', 'handling', 'speed', 'scm_speed')),
]
CONDITIONS = {'duration': 120, 'full_flight_power': True, 'allow_scatterguns': False,
              'beam': 3, 'passes': 1, 'max_evaluations': 3000, 'limit': 3}


class PreparationPaused(TimeoutError):
    """The requested time limit was reached between ships."""


class PreparationStopped(Exception):
    """The server shut down before preparation finished."""


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def identity(catalogue, market, equipment, recipes=RECIPES):
    return build_identity(catalogue, recipes, shop_inputs(catalogue, equipment))


def shop_inputs(catalogue, equipment):
    return {'listed_components': sorted(k for k, item in catalogue.items.items() if offers_for(item, equipment)),
            'shops_available': bool(equipment.get('downloaded_at'))}


def build_identity(catalogue, recipes, shops):
    crew_controls = {name: row['crew_guns'] for name, row in load_facts()['ships'].items() if 'crew_guns' in row}
    return digest({'fitted_combat': FINDER_VERSION, 'shield_choices': SHIELD_CHOICES_VERSION,
                   'ownership': review_key(catalogue), 'crew_controls': crew_controls,
                   'schema': SCHEMA, 'revision': catalogue.manifest['revision'], 'model': MODEL_VERSION,
                   'roster': catalogue.reviewed_ships, **shops,
                   'recipes': recipes, 'conditions': CONDITIONS, 'priorities': PRIORITIES})


def fight_path(folder):
    return Path(folder) / 'precomputed' / 'fight.json'


@lru_cache(maxsize=1)
def _fight_document(path, inode, modified, size):
    return json.loads(path.read_text(encoding='utf-8'))


def read_fight(folder, catalogue, equipment):
    """Return the kept measure when its inputs match the current catalogue and gun listings."""
    path = fight_path(folder)
    try:
        stamp = path.stat()
    except FileNotFoundError:
        return None
    value = _fight_document(path, stamp.st_ino, stamp.st_mtime_ns, stamp.st_size)
    if (value.get('fight_schema') == fight.SCHEMA and value.get('revision') == catalogue.manifest['revision']
            and value.get('model_version') == MODEL_VERSION and value.get('key') == digest(fight.inputs(catalogue, equipment))):
        return value


def compact_write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, suffix='.tmp', delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(value, stream, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        except Exception:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def encode_index(index):
    """Lossless metric palettes for downloads; calculations and precision stay intact."""
    encoded = deepcopy(index)
    encoded['encoding'] = TRANSPORT
    for entry in encoded['ships']:
        rows = entry['candidates']
        if not rows:
            continue
        first = rows[0]['metrics']
        # Preserve heterogeneous/older records without inventing absent values.
        if any(row['metrics'].keys() != first.keys() for row in rows):
            continue
        defaults = {k: v for k, v in first.items() if all(json.dumps(row['metrics'][k]) == json.dumps(v) for row in rows)}
        keys = [k for k in first if k not in defaults]
        values, lookups = [[] for _ in keys], [{} for _ in keys]
        entry.update(metric_defaults=defaults, metric_columns=keys, metric_values=values)
        for row in rows:
            vector = []
            for i, key in enumerate(keys):
                value = row['metrics'][key]
                identity = json.dumps(value, allow_nan=False)
                if identity not in lookups[i]:
                    lookups[i][identity] = len(values[i])
                    values[i].append(value)
                vector.append(lookups[i][identity])
            row['metrics'] = vector
    return encoded


def refresh_index(index, catalogue, market, equipment, directory):
    """Prices are an overlay. Immutable ship files never need a solve or rewrite."""
    market = landing_market(catalogue, market)
    version = digest([market, equipment, ACTIVITIES, OBJECTIVES, 'market-overlay-3', TRANSPORT])
    if index.get('market_version') == version:
        if not (directory / 'ranking.json').exists():
            compact_write(directory / 'ranking.json', encode_index(index))
        return index
    for entry in index['ships']:
        ship = catalogue.ships[entry['ship']['id']]
        record = market.get('ships', {}).get(ship['ClassName'].casefold(), {})
        entry['roster_exclusions'] = [roster_exclusion(catalogue, ship, record, v) for v in (False, True)]
        entry['quantum_drive'] = has_quantum_drive(ship)
        entry['combat_hold'] = combat_hold(catalogue, ship['ClassName'])
        if 'facts' not in entry:
            report = search_workbench(catalogue, {'scope': 'ship', 'ship': ship['ClassName'], 'goal': 'catalogue'}, market=market)
            entry['facts'] = report['results'][0] if report['results'] else None
            if entry['facts']:
                entry['facts'].pop('data', None)
        # Upgrade an existing bank once, without recalculating any fit.
        if any('changed_items' not in r for r in entry['candidates']):
            detail = json.loads((directory / entry['file']).read_text(encoding='utf-8'))
            for row in entry['candidates']:
                row['changed_items'] = sorted({r['id'] for r in detail['builds'][row['id']].get('loadout', []) if r['changed']})
        entry['combat_unavailable'] = ('No verified pilot guns with positive modeled damage' if entry['candidates'] and
            all((r['metrics'].get('duration_dps') or 0) <= 0 for r in entry['candidates']) else None)
    index.update(market=market, market_version=version, objectives=OBJECTIVES, activities=ACTIVITIES,
                 equipment_downloaded_at=equipment.get('downloaded_at'),
                 component_prices={k: offers_for(item, equipment) for k, item in catalogue.items.items() if offers_for(item, equipment)},
                 equipment_source={k: v for k, v in equipment.items() if k != 'items'})
    compact_write(directory / 'ranking.json', encode_index(index))
    compact_write(directory / 'index.json', index)
    return index


def descriptor(catalogue, market, equipment, folder=DEFAULT_DATA):
    wanted = identity(catalogue, market, equipment)
    ownership = review_key(catalogue)
    root = Path(folder) / 'precomputed'
    paths = sorted(root.glob('*/index.json'), key=lambda p: (p.parent.name == wanted, p.stat().st_mtime), reverse=True)
    for path in paths:
        index = json.loads(path.read_text(encoding='utf-8'))
        if (index['data']['revision'] != catalogue.manifest['revision'] or index['model_version'] != MODEL_VERSION
                or index.get('fitted_reference', {}).get('version') != FINDER_VERSION or index.get('gun_ownership') != ownership):
            continue
        index = refresh_index(index, catalogue, market, equipment, path.parent)
        generation = index['generation']
        return {'generation': generation, 'ready': True, 'updating': generation != wanted,
                'version': index['market_version'], 'url': f'/precomputed/{generation}/ranking.json?v={index["market_version"]}',
                'conditions': index['conditions'], 'scope': index['scope']}
    return {'generation': wanted, 'ready': False, 'url': None,
            'conditions': CONDITIONS, 'scope': 'Finite saved candidates; same scores, no global optimum.'}


def prune_generations(folder, current):
    """Only completed publication permits cleanup; retain one prior complete bank."""
    root = (Path(folder) / 'precomputed').resolve()
    directories = [p for p in root.iterdir() if p.is_dir() and not p.is_symlink()
                   and re.fullmatch('[0-9a-f]{64}', p.name) and p.resolve().parent == root]
    previous = sorted((p for p in directories if p.name != current and (p / 'index.json').is_file()),
                      key=lambda p: (p / 'index.json').stat().st_mtime, reverse=True)
    keep = {current, *(p.name for p in previous[:1])}
    for path in directories:
        if path.name not in keep:
            shutil.rmtree(path)


def options_payload(catalogue, market, equipment, precomputed, *, fights=None, local_api=True, updates=None, preview=False):
    ships = catalogue.list_ships()
    facts = load_facts()
    for ship in ships:
        record = catalogue.ships[ship['id']]
        if ownership := ship_key(catalogue, ship['id']):
            ship['gun_ownership'] = ownership
        if ship['role'] in ACTIVITIES['mining']['roles'] + ACTIVITIES['salvage']['roles']:
            ship['role_facts'] = role_facts(record)
        ship['profile'] = ship_profile(catalogue, record, facts)
        if ship_art(ship['id']):
            ship['art'] = ship_art(ship['id'])
    return {'ships': ships, 'roles': sorted({s['role'] for s in ships if s['role']}),
            'objectives': OBJECTIVES, 'activities': ACTIVITIES, 'hangars': HANGARS,
            'military_a_radars': military_a_radars(catalogue.by_type['Radar']),
            'data': catalogue.manifest, 'model_version': MODEL_VERSION, 'market': landing_market(catalogue,market),
            'equipment': {'downloaded_at': equipment.get('downloaded_at'), 'count': len(equipment.get('items', {}))},
            'precomputed': precomputed, 'fitted_reference': fitted_combat.reference(catalogue), 'fight_ranges_m': fight.P['distances'],
            'local_api': local_api, 'updates': updates or {}, 'calculation_preview': preview}


def stock_search(catalogue, ship, equipment=None):
    return optimize(catalogue, ship, Search(**{**CONDITIONS, 'limit': 50, 'equipment_mode': 'stock',
                    'allow_scatterguns': True, 'goal': 'custom', 'weights': {'shields': 100}}), equipment)


def fitted_reports(catalogue, ship, equipment, modes):
    if combat_hold(catalogue, ship['ClassName']):
        return
    for mode in modes:
        if mode == 'shop' and not equipment.get('downloaded_at'):
            continue
        request = Search(**{**CONDITIONS, 'goal': 'fitted_combat', 'equipment_mode': mode})
        for people in (1, 2, 3):
            key = f'{mode}:{people}'
            try:
                report = fitted_combat.search(catalogue, ship, request, equipment, people, purchase=mode!='stock')
                yield key, report['results'], report['baseline'], report['message']
            except ModelError as exc:
                yield key, [], None, str(exc)


def fitted_row(row, key, crew, baseline):
    row.setdefault('fitted', {})[key] = {**crew,
                                        'baseline_id': fit_key(baseline) if baseline else None}


def candidate_row(result, key):
    return {'id': key, 'metrics': result['metrics'], 'modes': [],
            'changed_items': sorted({r['id'] for r in result.get('loadout', []) if r['changed']}),
            'scatterguns': any(w['pellets_per_shot'] > 1 for w in result['weapons']),
            'metric_key': digest({k: round(v, 6) if v is not None else None for k, v in result['metrics'].items()})}


def role_facts(ship):
    equipment = {}
    for port, _ in walk_ports(ship['Loadout']):
        component, name = port.get('ClassName'), port.get('Name')
        if not component or not isinstance(name, str) or not name.strip() or name.startswith('<='):
            continue
        category = kind(port)
        if (category in {'WeaponMining', 'SalvageHead', 'SalvageModifier', 'TractorBeam'}
                or category == 'Container' and 'ore pod' in name.lower() and not component.lower().endswith('_collapsed')):
            equipment[component] = name
    facts = list(equipment.values())
    description = ship.get('DescriptionText') or ''
    if ship.get('Role') == 'Medical':
        bed = re.search(r'\b(?:Tier [123] )?medical beds?\b', description, re.IGNORECASE)
        if bed:
            facts.append(bed.group().capitalize())
    if ship.get('Role') == 'Recovery' and re.search(r'\btowing\b', description, re.IGNORECASE):
        facts.append('Towing described in the game export')
    if any(grid.get('IsExternalContainer') for grid in ship.get('CargoGrids', [])):
        facts.append('External cargo grid')
    return facts


def stock_generation(catalogue):
    return digest(['guided-stock-1', catalogue.manifest['revision'], MODEL_VERSION, CONDITIONS, FINDER_VERSION,
                   review_key(catalogue), catalogue.reviewed_ships, load_facts()])


def stock_quiet_rating(catalogue, ship, radars):
    if len(radars) != 3:
        return {'reason': 'Military Grade A receiver data is incomplete.'}
    try:
        return fit_rating(ShipModel(catalogue, ship), {}, radars) or {
            'reason': 'Stock quiet mode needs engines, radar and a shield online with adequate cooling.'}
    except ModelError as exc:
        return {'reason': str(exc)}


def stock_market_overlay(index, catalogue, market):
    """Refresh legacy acquisition fields without touching measured stock configurations."""
    ships = market.get('ships', {})
    for entry in index['ships']:
        ship = catalogue.ships[entry['ship']['id']]
        record = ships.get(ship['ClassName'].casefold(), {})
        entry['roster_exclusions'] = [roster_exclusion(catalogue, ship, record, variants) for variants in (False, True)]
    index['market_downloaded_at'] = market.get('downloaded_at')
    return index


def cached_stock_index(catalogue, market, folder):
    """Reuse one checked local snapshot across restarts. Prices are always refreshed."""
    path = Path(folder) / 'precomputed' / 'stock.json.gz'
    key = digest([stock_generation(catalogue), catalogue.manifest, fitted_combat.reference(catalogue),
                  SCHEMA, TRANSPORT, ACTIVITIES, OBJECTIVES, HANGARS, BANDS, load_art()])
    try:
        with gzip.open(path, 'rb') as stream:
            cached = json.load(stream)
        if cached['key'] == key:
            return stock_market_overlay(cached['index'], catalogue, market)
    except (OSError, EOFError, zlib.error, ValueError, KeyError, TypeError):
        pass  # Missing, incomplete or incompatible cache. The live catalogue is authoritative.

    index = stock_index(catalogue, market)
    try:
        body = json.dumps({'key': key, 'index': index}, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        write_bytes(path, gzip.compress(body.encode('utf-8'), compresslevel=1))
    except OSError:
        pass  # Read-only data directories still support a fresh search.
    return index


def measure_stock(catalogue, ship, combat):
    """Retain the candidate summaries used by build_ship without copying full builds."""
    rows, errors, fitted_errors = {}, {}, {}

    def retain(build):
        key = fit_key(build)
        if key not in rows:
            rows[key] = candidate_row(build, key)
        return rows[key]

    try:
        for build in stock_search(catalogue, ship)['results']:
            retain(build)['modes'] = ['stock']
    except ModelError as exc:
        errors['stock'] = str(exc)
    if combat:
        capacity = ship.get('Crew')
        for key, fits, baseline, message in fitted_reports(catalogue, ship, {}, ('stock',)):
            people = int(key.split(':')[1])
            # The station selector caps occupied stations at rated crew minus the pilot.
            # Larger parties use the same active ports and power when the cap has been reached.
            capped = type(capacity) is int and people == capacity
            for party in range(people, 4) if capped else (people,):
                party_key = f'stock:{party}'
                if not fits:
                    fitted_errors[party_key] = message
                    continue
                if baseline and baseline['feasible'] and baseline['metrics'].get(FINDER_METRIC, 0):
                    row = retain(baseline)
                    if not row['scatterguns']:
                        fitted_row(row, party_key, {**fits[0]['fitted_combat'], 'people': party}, baseline)
                for build in fits:
                    fitted_row(retain(build), party_key, {**build['fitted_combat'], 'people': party}, baseline)
            if capped:
                break
    return {'candidates': list(rows.values()), 'errors': errors, 'fitted_errors': fitted_errors}


def stock_index(catalogue, market, bank=None, fights=None):
    """Use the same reviewed roster and stock results with or without a prepared bank."""
    catalogue_roles = {role for activity in ACTIVITIES.values() if activity['goal'] == 'catalogue'
                       for role in activity['roles']}
    ranked_roles = {role for activity in ACTIVITIES.values() if activity['goal'] != 'catalogue'
                    for role in activity['roles']}
    qualifiers = {activity['qualify'] for activity in ACTIVITIES.values() if activity.get('qualify') and activity['goal'] == 'catalogue'}
    ranked_qualifiers = {activity['qualify'] for activity in ACTIVITIES.values() if activity.get('qualify') and activity['goal'] != 'catalogue'}
    reference = fitted_combat.reference(catalogue)
    if bank and (bank.get('data', {}).get('revision') != catalogue.manifest['revision']
                 or bank.get('model_version') != MODEL_VERSION or bank.get('conditions') != CONDITIONS
                 or bank.get('gun_ownership') != review_key(catalogue) or bank.get('fitted_reference') != reference):
        bank = None
    existing = {entry['ship']['id']: entry for entry in bank['ships']} if bank else {}
    ship_facts = load_facts()
    radars = military_a_radars(catalogue.by_type['Radar'])
    entries = []
    for row in catalogue.list_ships():
        ship = catalogue.ships[row['id']]
        details = ship_profile(catalogue, ship, ship_facts)
        # Activities that qualify ships by recorded facts, not role, list facts for any role.
        carrier = any(f.get('categories') and f.get('fits', True) for f in details.get('fits_inside', []))
        listed = carrier or row['role'] in catalogue_roles or any(details[q] for q in qualifiers)
        ranked = row['role'] in ranked_roles or any(details[q] for q in ranked_qualifiers)
        if not listed and not ranked and row['review_status'] not in ('player', 'variant'):
            continue
        quantum = has_quantum_drive(ship)
        identity = discovery_exclusion(catalogue, ship, include_variants=True)
        reason = identity or (None if quantum else 'Needs a carrier ship: no fitted quantum drive')
        old = existing.get(row['id'], {})
        combat = details.get('fitted_guns') or row['role'] in ACTIVITIES['combat']['roles']
        source = (old or measure_stock(catalogue, ship, combat)) if not reason else {}
        candidates = []
        for candidate in source.get('candidates', []):
            stock_mode = 'stock' in candidate['modes']
            fitted = {key: fit for key, fit in candidate.get('fitted', {}).items() if key.startswith('stock:')}
            if stock_mode or fitted:
                candidates.append({**candidate, 'modes': ['stock'] if stock_mode else [], 'fitted': fitted})
        facts = source.get('facts')
        errors = {key: value for key, value in source.get('errors', {}).items() if key == 'stock'}
        fitted_errors = {key: value for key, value in source.get('fitted_errors', {}).items()
                         if combat and key.startswith('stock:')}
        if facts is None and not reason:
            report = search_workbench(catalogue, {'scope': 'ship', 'ship': row['id'], 'goal': 'catalogue'})
            facts = next(iter(report['results']), None)
        if facts:
            facts = {k: v for k, v in facts.items() if k not in {'data', 'market'}}
        extra = {'art': ship_art(row['id'])} if ship_art(row['id']) else {}
        entries.append({'ship': {**row, 'cargo': ship.get('Cargo'), 'role_facts': role_facts(ship), 'profile': details, **extra},
                        'file': old.get('file'), 'candidates': candidates,
                        'quantum_drive': quantum, 'discovery_exclusion': discovery_exclusion(catalogue, ship),
                        'stock_quiet': {'reason': reason} if reason else stock_quiet_rating(catalogue, ship, radars),
                        'facts': facts, 'errors': errors,
                        'fitted_errors': fitted_errors,
                        'combat_hold': combat_hold(catalogue, row['id']),
                        'combat_unavailable': 'No verified pilot guns with positive modeled damage' if candidates and
                        all((r['metrics'].get('duration_dps') or 0) <= 0 for r in candidates) else None})
    index = {'schema': SCHEMA, 'generation': bank['generation'] if bank else stock_generation(catalogue),
             'data': catalogue.manifest, 'model_version': MODEL_VERSION, 'conditions': CONDITIONS,
             'objectives': OBJECTIVES, 'activities': ACTIVITIES, 'hangars': HANGARS, 'size_bands': BANDS,
             'ships': entries, 'dynamic': bank is None, 'fitted_reference': reference,
             'scope': 'Stock equipment and rated facts from the active snapshot.'}
    return encode_index(stock_market_overlay(index, catalogue, market))


def fit_key(result):
    identity = [result['equipment'], result['power']['allocation']]
    if 'fight_ports' in result:
        identity.append(result['fight_ports'])
    return digest(identity)


def build_ship(catalogue, ship, market, equipment, recipes=RECIPES):
    builds, rows, errors = {}, {}, {}
    fitted_errors = {}
    baseline, baseline_error = None, None

    def retain(result, mode=None):
        result = deepcopy(result)
        result.pop('data', None)
        for key in ('score', 'priority_scores', 'nondominated_in_searched_candidates',
                    'fitted_combat', 'upgrade_baseline_score', 'upgrade_improves_stock', 'upgrade_offer'):
            result.pop(key, None)
        key = fit_key(result)
        if key not in rows:
            annotate_equipment(result, catalogue, equipment)
            builds[key] = result
            rows[key] = candidate_row(result, key)
        if mode and mode not in rows[key]['modes']:
            rows[key]['modes'].append(mode)
        return rows[key]

    # Include all distinct stock power profiles, even ships with no pilot guns.
    try:
        stock = stock_search(catalogue, ship, equipment)
        baseline, baseline_error = stock['baseline'], stock['baseline_unavailable']
        for result in stock['results']:
            for mode in ('stock', 'shop', 'best'):
                retain(result, mode)
    except ModelError as exc:
        baseline_error = errors['stock'] = str(exc)
    for mode in ('shop', 'best'):
        if mode == 'shop' and not equipment.get('downloaded_at'):
            errors[mode] = 'Refresh component shops before choosing shop-listed upgrades'
            continue
        failures = []
        for recipe in recipes:
            try:
                request = Search(**{**CONDITIONS, **recipe, 'equipment_mode': mode})
                report = optimize(catalogue, ship, request, equipment)
                for result in report['results']:
                    retain(result, mode)
                if recipe == {'goal': 'shields'}:
                    shield_report = optimize(catalogue, ship, request, equipment, purchase=True)
                    for result in shield_report['results']:
                        row = retain(result, mode)
                        if shield_report['search']['isolated_shields']:
                            row.setdefault('shield_choices', []).append(mode)
            except ModelError as exc:
                failures.append(str(exc))
        if not any(mode in row['modes'] for row in rows.values()):
            errors[mode] = '; '.join(dict.fromkeys(failures)) or 'No feasible precomputed build'
    for key, fits, standard, message in fitted_reports(catalogue, ship, equipment, ('stock','shop','best') if recipes else ('stock',)):
        if not fits:
            fitted_errors[key] = message
        if standard and fits:
            row = retain(standard)
            if standard['feasible'] and not row['scatterguns'] and standard['metrics'].get(FINDER_METRIC, 0):
                fitted_row(row, key, fits[0]['fitted_combat'], standard)
        for build in fits:
            fitted_row(retain(build), key, build['fitted_combat'], standard)
    if baseline:
        baseline.pop('data', None)
    cargo_report = search_workbench(catalogue, {'scope': 'ship', 'ship': ship['ClassName'], 'goal': 'cargo',
                                   'search': {'equipment_mode': 'stock'}}, market=market, component_market=equipment)
    cargo = cargo_report['results'][0] if cargo_report['results'] else None
    if cargo:
        cargo.pop('data', None)
    return {'builds': builds, 'baseline': baseline, 'baseline_error': baseline_error, 'cargo': cargo,
            'candidates': list(rows.values()), 'errors': errors, 'fitted_errors': fitted_errors}


def shop_change_affects(catalogue, ship, changed):
    """A superset of the automatic search ports, including any crew guns."""
    if not changed:
        return False
    try:
        return any(not changed.isdisjoint(catalogue.options(ship, port, editable))
                   for port, editable in walk_ports(ship['Loadout']))
    except (KeyError, TypeError, ValueError):
        return True


def compile_catalogue(catalogue, market, equipment, folder=DEFAULT_DATA, *, progress=lambda *args: None,
                      recipes=RECIPES, deadline=None, stop=None):
    """Reuse completed ship files after interruption; publish the index last."""
    def check_stop():
        if stop is not None and stop.is_set():
            raise PreparationStopped('Build preparation stopped. Completed ship files were kept.')

    check_stop()
    shops = shop_inputs(catalogue, equipment)
    generation = build_identity(catalogue, recipes, shops)
    destination = Path(folder) / 'precomputed' / generation
    index_path = destination / 'index.json'
    if index_path.exists():
        index = refresh_index(json.loads(index_path.read_text(encoding='utf-8')), catalogue, market, equipment, destination)
        prune_generations(folder, generation)
        return index
    # Make the previous complete bank usable while this generation is prepared.
    descriptor(catalogue, market, equipment, folder)
    reusable = None
    mounted_recipes = any(recipe.get('mounts') for recipe in recipes)
    for previous in destination.parent.glob('*/index.json'):
        old = json.loads(previous.read_text(encoding='utf-8'))
        if (old['data']['revision'] != catalogue.manifest['revision'] or old['model_version'] != MODEL_VERSION
                or old['conditions'] != CONDITIONS or not all(r in recipes for r in old['recipes'])):
            continue
        old_shops = old.get('equipment_shop_inputs', shops)
        if (old.get('fitted_reference', {}).get('version') != FINDER_VERSION
                or old_shops.get('shops_available') != shops['shops_available']
                or old['generation'] != build_identity(catalogue, old['recipes'], old_shops)):
            continue
        delta = set(shops['listed_components']) ^ set(old_shops['listed_components'])
        if delta and mounted_recipes:
            continue
        priority = (not delta, len(old['recipes']), -len(delta))
        if reusable is None or priority > reusable[3]:
            reusable = (previous.parent, old, delta, priority)
    entries = []
    ships = catalogue.list_ships()
    for i, row in enumerate(ships):
        check_stop()
        if deadline is not None and time.monotonic() >= deadline:
            raise PreparationPaused('Precomputation time limit reached; complete ship files retained for resumption')
        progress(i, len(ships), row['name'])
        ship = catalogue.ships[row['id']]
        # Use a digest filename: source ids never become filesystem paths.
        filename = digest(row['id']) + '.json'
        path = destination / filename
        if path.exists():
            detail = json.loads(path.read_text(encoding='utf-8'))
            if detail.get('generation') != generation or detail.get('ship') != row['id']:
                raise ValueError('Precomputed ship identity differs; incomplete generation not activated')
        else:
            prior_path = reusable[0] / filename if reusable else None
            can_reuse = prior_path is not None and prior_path.exists() and not shop_change_affects(catalogue, ship, reusable[2])
            previous_recipes = reusable[1]['recipes'] if can_reuse else []
            missing = [r for r in recipes if r not in previous_recipes]
            old = json.loads(prior_path.read_text(encoding='utf-8')) if can_reuse else None
            detail = old if old is not None and not missing else build_ship(catalogue, ship, market, equipment, missing)
            if old is not None and missing:
                detail['builds'] = {**old['builds'], **detail['builds']}
                rows = {r['id']: r for r in old['candidates']}
                for candidate in detail['candidates']:
                    if candidate['id'] in rows:
                        candidate['modes'] = list(dict.fromkeys(rows[candidate['id']]['modes'] + candidate['modes']))
                        candidate['fitted'] = {**rows[candidate['id']].get('fitted', {}), **candidate.get('fitted', {})}
                        old_shields = rows[candidate['id']].get('shield_choices', [])
                        if old_shields:
                            candidate['shield_choices'] = list(dict.fromkeys(old_shields + candidate.get('shield_choices', [])))
                    rows[candidate['id']] = candidate
                detail['candidates'] = list(rows.values())
                for mode in ('stock', 'shop', 'best'):
                    if any(mode in r['modes'] for r in detail['candidates']):
                        detail['errors'].pop(mode, None)
            detail.update(generation=generation, ship=row['id'])
            compact_write(path, detail)
        record = market.get('ships', {}).get(row['id'].casefold(), {})
        entries.append({'ship': {**row, 'cargo': ship.get('Cargo')}, 'file': filename,
                        'candidates': detail['candidates'], 'errors': detail['errors'],
                        'fitted_errors': detail['fitted_errors'],
                        'cargo': {'metrics': detail['cargo']['metrics']} if detail['cargo'] else None,
                        'roster_exclusions': [roster_exclusion(catalogue, ship, record, variants) for variants in (False, True)]})
    check_stop()
    index = {'schema': SCHEMA, 'fitted_reference': fitted_combat.reference(catalogue), 'shield_choices_version': SHIELD_CHOICES_VERSION,
             'generation': generation, 'data': catalogue.manifest, 'model_version': MODEL_VERSION,
             'gun_ownership': review_key(catalogue), 'equipment_shop_inputs': shops,
             'created_at': datetime.now(UTC).isoformat(), 'conditions': CONDITIONS, 'recipes': recipes,
             'priorities': PRIORITIES, 'objectives': OBJECTIVES, 'hangars': HANGARS, 'size_bands': BANDS,
             'market': market, 'equipment_downloaded_at': equipment.get('downloaded_at'), 'ships': entries,
             'scope': 'Ranked among finite precomputed builds; constraints may require a custom local search.'}
    index = refresh_index(index, catalogue, market, equipment, destination)
    prune_generations(folder, generation)
    progress(len(ships), len(ships), 'Build catalogue ready')
    return index


def quiet_upgrade(catalogue, ship, equipment):
    """Run the static quiet-fit policy for one exact player selection."""
    radars = military_a_radars(catalogue.by_type['Radar'])
    if len(radars) != 3:
        return {'reason': 'Military Grade A receiver data is incomplete.'}
    return quiet_fit(catalogue, ship, _listed_parts(catalogue, equipment), radars)


def _listed_parts(catalogue, equipment):
    return {name for name, item in catalogue.items.items() if reported_unit_price(offers_for(item, equipment)) is not None}


def stealth_catalogue(catalogue, equipment, folder):
    listed = _listed_parts(catalogue, equipment)
    revision = catalogue.manifest['revision']
    key = digest([2, revision, MODEL_VERSION, sorted(listed), catalogue.reviewed_ships])
    path = Path(folder) / 'precomputed' / 'stealth.json'
    if path.exists():
        try:
            previous = json.loads(path.read_bytes())
            if previous['key'] == key:
                return {**previous, 'equipment_date': equipment.get('downloaded_at')}
        except (ValueError, KeyError):
            pass
    radars = military_a_radars(catalogue.by_type['Radar'])
    rows = {}
    for row in catalogue.list_ships():
        if row['review_status'] not in ('player', 'variant'):
            continue
        ship = catalogue.ships[row['id']]
        if len(radars) != 3:
            result = {'reason': 'Military Grade A receiver data is incomplete.'}
        else:
            try:
                result = quiet_fit(catalogue, ship, listed, radars)
            except ModelError as exc:
                result = {'reason': str(exc)}
        rows[row['id']] = {'name': display_name(ship), **result}
    document = {'key': key, 'revision': revision, 'model_version': MODEL_VERSION,
                'equipment_date': equipment.get('downloaded_at'), 'ships': rows}
    compact_write(path, document)
    return document


def export_stealth(catalogue, equipment, folder, destination):
    document = stealth_catalogue(catalogue, equipment, folder)
    for name, rating in document['ships'].items():
        if 'ranges_m' not in rating:
            continue
        model = ShipModel(catalogue, catalogue.ships[name])
        build = model.evaluate(rating['swaps'], pips=rating['pips'], profile=STEALTH_MODE)
        annotate_equipment(build, catalogue, equipment)
        mark_build(catalogue, build)
        build['data'] = {'revision': document['revision'], 'game_version': catalogue.manifest['game_version']}
        rating['file'] = f"stealth/{document['key']}/{digest(name)}.json"
        compact_write(Path(destination) / rating['file'], build)
    compact_write(Path(destination) / 'stealth.json', document)


def export_stock(catalogue, market, equipment, index, destination):
    document = stock_index(catalogue, market, index)
    if document['dynamic']:
        raise ValueError('Prepare a matching stock build bank before exporting.')
    generation = stock_generation(catalogue)
    for entry in document['ships']:
        rating = entry['stock_quiet']
        if 'ranges_m' not in rating:
            continue
        name = entry['ship']['id']
        model = ShipModel(catalogue, catalogue.ships[name])
        build = model.evaluate(rating['swaps'], pips=rating['pips'], profile=STEALTH_MODE)
        annotate_equipment(build, catalogue, equipment)
        mark_build(catalogue, build)
        build['data'] = {'revision': catalogue.manifest['revision'], 'game_version': catalogue.manifest['game_version']}
        rating['file'] = f'stock-quiet/{generation}/{digest(name)}.json'
        compact_write(destination / rating['file'], build)
    compact_write(destination / 'stock.json', document)


def export_site(catalogue, market, equipment, index, folder, destination):
    """Write a local static preview. This does not publish or authorize distribution."""
    if index.get('fitted_reference') != fitted_combat.reference(catalogue) or index.get('gun_ownership') != review_key(catalogue):
        raise ValueError('Prepare a new build bank for fitted combat before exporting.')
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    static = Path(__file__).with_name('static')
    for path in static.iterdir():
        if path.is_file():
            shutil.copyfile(path, destination / path.name)
        elif path.is_dir():
            shutil.copytree(path, destination / path.name, dirs_exist_ok=True)
    export_stealth(catalogue, equipment, folder, destination)
    generation = index['generation']
    source = Path(folder) / 'precomputed' / generation
    target = destination / 'precomputed' / generation
    target.mkdir(parents=True, exist_ok=True)
    for name in ['index.json', 'ranking.json', *(s['file'] for s in index['ships'])]:
        shutil.copyfile(source / name, target / name)
    export_stock(catalogue, market, equipment, index, destination)
    compact_write(destination / 'options.json', options_payload(catalogue, market, equipment,
        {'generation': generation, 'ready': True, 'version': index['market_version'],
         'url': f'/precomputed/{generation}/ranking.json', 'conditions': CONDITIONS},
        local_api=False, updates={'message': 'Local static preview. Custom editing and live refresh require the local workbench.'}))
    prune_generations(destination, generation)
