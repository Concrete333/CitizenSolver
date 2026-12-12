"""Replay every rated Stealth fit and optionally export the full ranking."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from citizensolver.catalogue import Catalogue, DEFAULT_DATA
from citizensolver.engine import MODEL_VERSION, STEALTH_MODE, ShipModel
from citizensolver.equipment import offers_for, read_equipment, reported_unit_price
from citizensolver.insights import military_a_radars
from citizensolver.precompute import stealth_catalogue


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', nargs='?', type=Path, default=DEFAULT_DATA)
    parser.add_argument('--csv', type=Path)
    args = parser.parse_args()
    catalogue = Catalogue(args.data)
    equipment = read_equipment(args.data)
    document = stealth_catalogue(catalogue, equipment, args.data)
    radars = military_a_radars(catalogue.by_type['Radar'])
    rows = []
    for name, rating in document['ships'].items():
        row = {'Ship': rating['name'], 'Class ID': name, 'Review': catalogue.reviewed_ships[name]['status'],
               'Game build': catalogue.manifest['game_version'], 'Snapshot': document['revision'],
               'Model': MODEL_VERSION, 'Shop cache': document['equipment_date']}
        if 'reason' in rating:
            rows.append({**row, 'Unrated reason': rating['reason']})
            continue
        for part in rating['swaps'].values():
            assert reported_unit_price(offers_for(catalogue.items[part], equipment)) is not None, (name, part)
        model = ShipModel(catalogue, catalogue.ships[name])
        build = model.evaluate(rating['swaps'], profile=STEALTH_MODE, pips=rating['pips'])
        assert build['feasible'] and not build['weapons'] and build['cooling'] == rating['cooling'], name
        demand, available = build['cooling']['demand'], build['cooling']['available']
        assert 0 <= demand < available, name
        em, ir = build['metrics']['em'], build['metrics']['ir']
        ranges = [max(em * radars[s]['em'], ir * radars[s]['ir']) for s in (1, 2, 3)]
        assert ranges == rating['ranges_m'], name
        stock = rating['stock_ranges_m']
        rows.append({**row, 'mean': sum(ranges)/3, **{f'S{i+1} m': round(r) for i,r in enumerate(ranges)},
                     **{f'Stock S{i+1} m': round(r) for i,r in enumerate(stock or ())},
                     'Cooling %': round(100*demand/available, 3), 'EM': round(em, 2), 'IR': round(ir, 2),
                     'Parts': ', '.join(f'{n} × {part}' for part, n in Counter(rating['parts']).items()) or 'Stock',
                     'Port changes': json.dumps(rating['swaps']), 'Pips': json.dumps(rating['pips'])})
    rows.sort(key=lambda r: (r.get('mean', float('inf')), r['Ship'], r['Class ID']))
    last = None
    for i, row in enumerate(rows, start=1):
        if 'mean' in row:
            mean = row.pop('mean')
            if mean != last:
                rank, last = i, mean
            row['Rank'] = rank
    if args.csv:
        fields = ['Rank', 'Ship', 'Class ID', 'Review', 'S1 m', 'S2 m', 'S3 m', 'Stock S1 m', 'Stock S2 m', 'Stock S3 m', 'Cooling %',
                  'EM', 'IR', 'Parts', 'Port changes', 'Pips', 'Unrated reason', 'Game build', 'Snapshot', 'Model', 'Shop cache']
        with args.csv.open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    print(f"{sum('Rank' in r for r in rows)} rated fits replayed across {len(rows)} reviewed ships and variants")


if __name__ == '__main__':
    main()
