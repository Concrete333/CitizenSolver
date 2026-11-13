"""Versioned local build catalogue. Ranking consumes files, never a live solve."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import re
from pathlib import Path
import shutil
import time
from tempfile import NamedTemporaryFile

from .catalogue import DEFAULT_DATA
from .engine import MODEL_VERSION, ModelError
from .equipment import annotate_equipment, offers_for
from .market import HANGARS, BANDS
from .optimizer import PRIORITIES, Search, optimize
from .ship_roster import exclusion as roster_exclusion
from .workbench import OBJECTIVES, ACTIVITIES, has_quantum_drive, search_workbench

SCHEMA = 1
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


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def identity(catalogue, market, equipment, recipes=RECIPES):
    return digest({'schema': SCHEMA, 'revision': catalogue.manifest['revision'], 'model': MODEL_VERSION,
                   'roster': catalogue.reviewed_ships,
                   'listed_components': sorted(k for k, item in catalogue.items.items() if offers_for(item, equipment)),
                   'shops_available': bool(equipment.get('downloaded_at')),
                   'recipes': recipes, 'conditions': CONDITIONS, 'priorities': PRIORITIES})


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
    version = digest([market, equipment, ACTIVITIES, OBJECTIVES, 'market-overlay-2', TRANSPORT])
    if index.get('market_version') == version:
        if not (directory / 'ranking.json').exists():
            compact_write(directory / 'ranking.json', encode_index(index))
        return index
    for entry in index['ships']:
        ship = catalogue.ships[entry['ship']['id']]
        record = market.get('ships', {}).get(ship['ClassName'].casefold(), {})
        entry['roster_exclusions'] = [roster_exclusion(catalogue, ship, record, v) for v in (False, True)]
        entry['quantum_drive'] = has_quantum_drive(ship)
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
    root = Path(folder) / 'precomputed'
    paths = sorted(root.glob('*/index.json'), key=lambda p: (p.parent.name == wanted, p.stat().st_mtime), reverse=True)
    for path in paths:
        index = json.loads(path.read_text(encoding='utf-8'))
        # Never silently rank an old snapshot/model using current metadata.
        if index['data']['revision'] != catalogue.manifest['revision'] or index['model_version'] != MODEL_VERSION:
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


def options_payload(catalogue, market, equipment, precomputed, *, local_api=True, updates=None):
    ships = catalogue.list_ships()
    return {'ships': ships, 'roles': sorted({s['role'] for s in ships if s['role']}),
            'objectives': OBJECTIVES, 'activities': ACTIVITIES, 'hangars': HANGARS,
            'data': catalogue.manifest, 'model_version': MODEL_VERSION, 'market': market,
            'equipment': {'downloaded_at': equipment.get('downloaded_at'), 'count': len(equipment.get('items', {}))},
            'precomputed': precomputed, 'local_api': local_api, 'updates': updates or {}}


def build_ship(catalogue, ship, market, equipment, recipes=RECIPES):
    builds, rows, errors = {}, {}, {}
    baseline, baseline_error = None, None

    def retain(result, mode):
        result = deepcopy(result)
        result.pop('data', None)
        for key in ('score', 'priority_scores', 'nondominated_in_searched_candidates'):
            result.pop(key, None)
        key = digest([result['equipment'], result['power']['allocation']])
        if key not in rows:
            annotate_equipment(result, catalogue, equipment)
            builds[key] = result
            rows[key] = {'id': key, 'metrics': result['metrics'], 'modes': [],
                         'changed_items': sorted({r['id'] for r in result.get('loadout', []) if r['changed']}),
                         'scatterguns': any(w['pellets_per_shot'] > 1 for w in result['weapons']),
                         'metric_key': digest({k: round(v, 6) if v is not None else None for k, v in result['metrics'].items()})}
        if mode not in rows[key]['modes']:
            rows[key]['modes'].append(mode)

    # Include all distinct stock power profiles, even ships with no pilot guns.
    try:
        stock = optimize(catalogue, ship, Search(**{**CONDITIONS, 'limit': 50, 'equipment_mode': 'stock',
                         'allow_scatterguns': True, 'goal': 'custom', 'weights': {'shields': 100}}), equipment)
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
                report = optimize(catalogue, ship, Search(**{**CONDITIONS, **recipe, 'equipment_mode': mode}), equipment)
                for result in report['results']:
                    retain(result, mode)
            except ModelError as exc:
                failures.append(str(exc))
        if not any(mode in row['modes'] for row in rows.values()):
            errors[mode] = '; '.join(dict.fromkeys(failures)) or 'No feasible precomputed build'
    if baseline:
        baseline.pop('data', None)
    cargo_report = search_workbench(catalogue, {'scope': 'ship', 'ship': ship['ClassName'], 'goal': 'cargo',
                                   'search': {'equipment_mode': 'stock'}}, market=market, component_market=equipment)
    cargo = cargo_report['results'][0] if cargo_report['results'] else None
    if cargo:
        cargo.pop('data', None)
    return {'builds': builds, 'baseline': baseline, 'baseline_error': baseline_error, 'cargo': cargo,
            'candidates': list(rows.values()), 'errors': errors}


def compile_catalogue(catalogue, market, equipment, folder=DEFAULT_DATA, *, progress=lambda *args: None,
                      recipes=RECIPES, deadline=None):
    """Reuse completed ship files after interruption; publish the index last."""
    generation = identity(catalogue, market, equipment, recipes)
    destination = Path(folder) / 'precomputed' / generation
    index_path = destination / 'index.json'
    if index_path.exists():
        index = refresh_index(json.loads(index_path.read_text(encoding='utf-8')), catalogue, market, equipment, destination)
        prune_generations(folder, generation)
        return index
    # Make the previous complete bank usable while this generation is prepared.
    descriptor(catalogue, market, equipment, folder)
    reusable = None
    for previous in destination.parent.glob('*/index.json'):
        old = json.loads(previous.read_text(encoding='utf-8'))
        if (old['data']['revision'] != catalogue.manifest['revision'] or old['model_version'] != MODEL_VERSION
                or old['conditions'] != CONDITIONS or not all(r in recipes for r in old['recipes'])):
            continue
        legacy = digest({'schema': SCHEMA, 'revision': catalogue.manifest['revision'], 'model': MODEL_VERSION,
                         'roster': catalogue.reviewed_ships, 'market': market, 'equipment': equipment,
                         'recipes': old['recipes'], 'conditions': CONDITIONS, 'priorities': PRIORITIES})
        if old['generation'] in {legacy, identity(catalogue, market, equipment, old['recipes'])}:
            if reusable is None or len(old['recipes']) > len(reusable[1]['recipes']):
                reusable = (previous.parent, old)
    entries = []
    ships = catalogue.list_ships()
    for i, row in enumerate(ships):
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError('Precomputation time limit reached; complete ship files retained for resumption')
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
            missing = [r for r in recipes if not reusable or r not in reusable[1]['recipes']]
            detail = build_ship(catalogue, ship, market, equipment, missing)
            if reusable:
                old = json.loads((reusable[0] / filename).read_text(encoding='utf-8'))
                detail['builds'] = {**old['builds'], **detail['builds']}
                rows = {r['id']: r for r in old['candidates']}
                for candidate in detail['candidates']:
                    if candidate['id'] in rows:
                        candidate['modes'] = list(dict.fromkeys(rows[candidate['id']]['modes'] + candidate['modes']))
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
                        'cargo': {'metrics': detail['cargo']['metrics']} if detail['cargo'] else None,
                        'roster_exclusions': [roster_exclusion(catalogue, ship, record, variants) for variants in (False, True)]})
    index = {'schema': SCHEMA, 'generation': generation, 'data': catalogue.manifest, 'model_version': MODEL_VERSION,
             'created_at': datetime.now(timezone.utc).isoformat(), 'conditions': CONDITIONS, 'recipes': recipes,
             'priorities': PRIORITIES, 'objectives': OBJECTIVES, 'hangars': HANGARS, 'size_bands': BANDS,
             'market': market, 'equipment_downloaded_at': equipment.get('downloaded_at'), 'ships': entries,
             'scope': 'Ranked among finite precomputed builds; constraints may require a custom local search.'}
    index = refresh_index(index, catalogue, market, equipment, destination)
    prune_generations(folder, generation)
    progress(len(ships), len(ships), 'Build catalogue ready')
    return index


def export_site(catalogue, market, equipment, index, folder, destination):
    """Write a local static preview. This does not publish or authorize distribution."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    static = Path(__file__).with_name('static')
    for path in static.iterdir():
        if path.is_file():
            shutil.copyfile(path, destination / path.name)
    generation = index['generation']
    source = Path(folder) / 'precomputed' / generation
    target = destination / 'precomputed' / generation
    target.mkdir(parents=True, exist_ok=True)
    for name in ['index.json', 'ranking.json', *(s['file'] for s in index['ships'])]:
        shutil.copyfile(source / name, target / name)
    compact_write(destination / 'options.json', options_payload(catalogue, market, equipment,
        {'generation': generation, 'ready': True, 'version': index['market_version'],
         'url': f'/precomputed/{generation}/ranking.json', 'conditions': CONDITIONS},
        local_api=False, updates={'message': 'Local static preview. Custom editing and live refresh require the local workbench.'}))
    prune_generations(destination, generation)
