"""Replay Finder's quiet-and-combat cohort with stock and recommended parts held fixed per sortie."""
import argparse
import json
import math
import shutil
import tempfile
from pathlib import Path

from audit_combat import spec

from citizensolver.catalogue import DEFAULT_DATA, Catalogue
from citizensolver.combat import FINDER_METRIC
from citizensolver.comparison import compare_loadouts
from citizensolver.engine import MODEL_VERSION
from citizensolver.equipment import annotate_equipment, read_equipment
from citizensolver.fitted_combat import crew_model
from citizensolver.insights import military_a_radars
from citizensolver.market import read_market
from citizensolver.precompute import stealth_catalogue
from citizensolver.stealth_finder import fit_rating


def replay(folder, receipt):
    finder = json.loads(receipt.read_text(encoding='utf-8-sig'))
    catalogue = Catalogue(folder)
    quotes = read_equipment(folder)
    market = read_market(folder, catalogue=catalogue)
    # Use Finder's cache identity (quoted item set), with all possible writes isolated.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'precomputed/stealth.json'
        path.parent.mkdir()
        if (folder / 'precomputed/stealth.json').is_file():
            shutil.copyfile(folder / 'precomputed/stealth.json', path)
        parts = stealth_catalogue(catalogue, quotes, tmp)
    assert finder['revision'] == catalogue.manifest['revision'] == parts['revision']
    assert finder['model'] == MODEL_VERSION == parts['model_version']
    assert finder['market'] == market['downloaded_at']
    assert finder['equipment'] == quotes['downloaded_at'] == parts['equipment_date']
    radars = military_a_radars(catalogue.by_type['Radar'])
    candidates, skipped = [], {}
    for key, evidence in finder['rearmed'].items():
        hull = market['ships'].get(key.casefold(), {}).get('auec')
        if not hull or hull > 5_000_000:
            skipped[key] = 'Hull over budget or unpriced'
            continue
        model, _ = crew_model(catalogue, catalogue.ships[key], 1)
        selected = parts['ships'][key]
        for variant, swaps in [('selected', selected['swaps']), ('stock', {})]:
            if variant == 'stock' and not selected['swaps']:
                continue
            name = f'{key}/{variant}'
            quiet = fit_rating(model, swaps, radars)
            if not quiet:
                skipped[name] = 'Cannot establish quiet state'
                continue
            build = model.evaluate(swaps, duration=120, full_flight_power=True)
            assert build['swaps'] == quiet['swaps'] == swaps
            annotate_equipment(build, catalogue, quotes)
            cost = build['shopping']['total']
            if variant == 'selected':
                assert build['feasible'] == evidence['feasible'] and cost == evidence['parts']
                assert quiet['ranges_m'] == selected['ranges_m']
                assert math.isclose(build['metrics'][FINDER_METRIC], evidence['armedDps'])
            if not build['feasible'] or not build['weapons']:
                skipped[name] = 'Armed state fails'
                continue
            if cost is None or hull + cost > 5_000_000:
                skipped[name] = 'Fit over budget or unpriced'
                continue
            row = dict(ship=key, version=variant, swaps=swaps, hull=hull, parts=cost, total=hull + cost,
                       s2_m=quiet['ranges_m'][1], medium_dps=build['metrics'][FINDER_METRIC],
                       shield_hp=build['metrics']['shield_hp'])
            if row['s2_m'] <= 2100:
                for hit in (1, .35):
                    request = {'builds': [spec(catalogue, build, 1)], 'stock_target': 'AEGS_Gladius',
                               'ranges_m': [500, 1000], 'scenario': {'duration': 120, 'hit_fraction': hit}}
                    report = compare_loadouts(catalogue, request, equipment=quotes)
                    result, = report['named_matchup']['results']
                    row[f'hit_{hit}'] = ([r['saved'] for r in result['ranges']]
                                        if result['status'] == 'modeled' else result['reason'])
            candidates.append(row)
    return dict(revision=finder['revision'], model=MODEL_VERSION, cohort=len(finder['rearmed']),
                candidates=candidates, skipped=skipped)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('finder_json', type=Path, help='JSON printed by audit_finder.py')
    parser.add_argument('--data', type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    print(json.dumps(replay(args.data, args.finder_json), indent=2, allow_nan=False))
