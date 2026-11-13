"""Versioned local build catalogue. Ranking consumes files, never a live solve."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import time
from tempfile import NamedTemporaryFile

from .catalogue import DEFAULT_DATA
from .engine import MODEL_VERSION, ModelError
from .equipment import annotate_equipment
from .market import HANGARS, BANDS
from .optimizer import PRIORITIES, Search, optimize
from .ship_roster import exclusion as roster_exclusion
from .workbench import OBJECTIVES, ROADMAP, search_workbench

SCHEMA = 1
RECIPES = [
    {'goal': 'custom', 'weights': {'firepower': 65, 'shields': 25, 'handling': 10}},
    {'goal': 'custom', 'weights': {'firepower': 50, 'stealth': 50}},
    {'goal': 'custom', 'weights': {'handling': 75, 'firepower': 20, 'shields': 5}},
    {'goal': 'custom', 'weights': {'cargo': 40, 'shields': 20, 'speed': 20, 'handling': 20}},
    *({'goal': goal} for goal in ('damage', 'burst', 'alpha', 'shields', 'shield_regen', 'handling', 'speed', 'scm_speed')),
]
CONDITIONS = {'duration': 120, 'full_flight_power': True, 'allow_scatterguns': False,
              'beam': 3, 'passes': 1, 'max_evaluations': 3000, 'limit': 3}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def identity(catalogue, market, equipment, recipes=RECIPES):
    return digest({'schema': SCHEMA, 'revision': catalogue.manifest['revision'], 'model': MODEL_VERSION,
                   'roster': catalogue.reviewed_ships, 'market': market, 'equipment': equipment,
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


def descriptor(catalogue, market, equipment, folder=DEFAULT_DATA):
    generation = identity(catalogue, market, equipment)
    ready = (Path(folder) / 'precomputed' / generation / 'index.json').is_file()
    return {'generation': generation, 'ready': ready,
            'url': f'/precomputed/{generation}/index.json' if ready else None,
            'conditions': CONDITIONS, 'scope': 'Finite saved candidates; same scores, no global optimum.'}


def options_payload(catalogue, market, equipment, precomputed, *, local_api=True, updates=None):
    ships = catalogue.list_ships()
    return {'ships': ships, 'roles': sorted({s['role'] for s in ships if s['role']}),
            'objectives': OBJECTIVES, 'roadmap': ROADMAP, 'hangars': HANGARS,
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
        return json.loads(index_path.read_text(encoding='utf-8'))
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
            detail = {'generation': generation, 'ship': row['id'],
                      **build_ship(catalogue, ship, market, equipment, recipes)}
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
    compact_write(index_path, index)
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
    for name in ['index.json', *(s['file'] for s in index['ships'])]:
        shutil.copyfile(source / name, target / name)
    compact_write(destination / 'options.json', options_payload(catalogue, market, equipment,
        {'generation': generation, 'ready': True, 'url': f'/precomputed/{generation}/index.json', 'conditions': CONDITIONS},
        local_api=False, updates={'message': 'Local static preview. Custom editing and live refresh require the local workbench.'}))
