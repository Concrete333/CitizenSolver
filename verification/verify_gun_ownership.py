"""Verify the 4.10.3 gun review against immutable data and the local player paths."""
import argparse
from collections import Counter
from copy import deepcopy
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from citizensolver.catalogue import Catalogue, walk_ports
from citizensolver.comparison import replay
from citizensolver.engine import ShipModel
from citizensolver.equipment import read_equipment
from citizensolver import fight
from citizensolver.fight_loadouts import fighting_stations
from citizensolver.gun_ownership import load_review, mount_evidence, reviewed_mounts
from citizensolver.market import read_market
from citizensolver.precompute import identity, read_fight, stock_generation
from citizensolver.server import handler
from citizensolver.ship_facts import gun_ports, load_facts
from citizensolver.validation import IDRIS_P_CONFLICTS, combat_hold, validate_snapshot
from verification.verify_patch_migration import assert_exact, spec


PINNED = '67ba5ef30b0a2fca4293af2b8d236df9be7371a2'
OLD_BANK = 'e4f4a2adecc7b504a7c35f627dae2b631b249334b16ce75c842f13a4f6a4339b'
REVIEWED_BANK = '72c5345013ebad211bd8f4d5c3c902795e73fa66dae5f6f0734fe32a80c677e8'
REVIEWED_STOCK = 'ff560e0ad4dbd84630fd480cd16c71df8642e29dc3fae5ae2ed3ebe0179df108'
HISTORICAL_BANK = '6a66cddeb3d4dc44a7e0192b24f082df05281317c7ad8efb0c88223c61cbbd86'
F8C = 'ANVL_Lightning_F8C'
FREELANCER = 'MISC_Freelancer'
HULL_C = 'MISC_Hull_C'
HERMES = 'RSI_Hermes'
LIBERATOR = 'ANVL_Liberator'
TITAN = 'AEGS_Avenger_Titan'
FINDER = """
const fs = require('node:fs');
const R = require('./citizensolver/static/ranking');
const S = require('./citizensolver/static/session');
const {stock, market, f8c, freelancer, hermes} = JSON.parse(fs.readFileSync(0,'utf8'));
const index = {...R.decode(stock), market};
const session = S.rank(index, {max_auec:5000000, require_ingame:true, search:{}},
  {who:'alone', length:'hour', activities:['hauling']});
function rank(ship, goal) {
  return R.rank(index, {scope:'ship', ship, goal, revision:index.data.revision, search:{equipment_mode:'stock'}});
}
process.stdout.write(JSON.stringify({
  generation: index.generation,
  hauling: session.results.map(row=>row.ship.id),
  f8c_pilot_guns: index.ships.find(row=>row.ship.id===f8c).ship.profile.pilot_guns,
  freelancer_damage: rank(freelancer, 'damage').results.length,
  hermes_hold: rank(hermes, 'damage').skipped[0].reason,
  hermes_cargo: rank(hermes, 'catalogue').results[0].metrics.cargo_scu,
}));
"""


def path_key(chain):
    return tuple((port['HardpointName'], port['ClassName'], port.get('UUID')) for port in chain)


def check_evidence(current, historical, delta):
    review = load_review()
    assert current.manifest['revision'] == review['snapshot_revision'] == PINNED
    assert current.manifest['source_revision'] == review['source_revision']
    assert current.manifest['game_version'] == review['game_version']
    assert len(review['ships']) == 59
    if delta:
        expected = json.loads(delta.read_text(encoding='utf-8-sig'))['changed_pilot_controls']
        assert set(expected) == set(review['ships'])
    counts = Counter()
    for name, row in review['ships'].items():
        ship = current.ships[name]
        assert row['uuid'] == ship['UUID'] == historical.ships[name]['UUID']
        assert mount_evidence(current, ship, row['mounts']) == row['evidence_sha256']
        assert reviewed_mounts(current, name) == row['mounts']
        assert not reviewed_mounts(historical, name)
        old_paths = {path_key(chain) for chain, _ in gun_ports(historical, historical.ships[name])
                     if all(p.get('ClassName') for p in chain)}
        active_paths = {chain[-1]['PortId']:(path_key(chain), operator)
                        for chain, operator in gun_ports(current, ship) if all(p.get('ClassName') for p in chain)}
        hardpoints = {p['PortId']:p['HardpointName'] for p,_ in walk_ports(ship['Loadout'])}
        roles = {s['HardpointName']:s.get('Role') for s in (ship.get('Seating') or {}).get('Seats', [])}
        for root, mount in row['mounts'].items():
            fitted = next(p for p in ship['Loadout'] if p['HardpointName'] == root)
            position = next(p for p in ship['MountingPositions'] if p['PortId'] == fitted['PortId'])
            stations = [(r['Kind'], r.get('SeatPortId'), hardpoints.get(r.get('SeatPortId')))
                        for r in position.get('OperatingStations', [])]
            assert [(kind, port, seat, roles.get(seat)) for kind, port, seat in stations] == [
                (r['kind'], r['port'], r['hardpoint'], r['role']) for r in mount['stations']]
            assert fitted.get('IsPilotSlaveable') == mount['slaving']
            for path in mount['paths']:
                key, who = active_paths[path['port']]
                assert key == tuple(map(tuple,path['ancestry'])) and key in old_paths, (name, root, path)
                if mount['operator'] != 'unresolved':
                    assert who == {'pilot':'pilot','gunner':'crew'}[mount['operator']], (name, root, who)
                counts[mount['operator']] += 1
        if delta:
            assert Counter(expected[name]) == {root:len(m['paths']) for root,m in row['mounts'].items()}
    assert counts == {'pilot':81, 'gunner':20, 'unresolved':58}
    return counts


def check_evidence_scope(current):
    row = load_review()['ships'][F8C]
    ship = deepcopy(current.ships[F8C])
    ship['Description'] += ' Copy edit.'
    new_ports = {p['PortId']: 'reordered.' + p['PortId'] for p, _ in walk_ports(ship['Loadout'])}
    for p, _ in walk_ports(ship['Loadout']):
        p['PortId'] = new_ports[p['PortId']]
    ship['Loadout'].reverse()
    ship['MountingPositions'].reverse()
    for mount in ship['MountingPositions']:
        mount['PortId'] = new_ports.get(mount['PortId'], mount['PortId'])
        for station in mount.get('OperatingStations', []):
            if seat_id := station.get('SeatPortId'):
                station['SeatPortId'] = new_ports.get(seat_id, seat_id)
    assert mount_evidence(current, ship, row['mounts']) == row['evidence_sha256']

    root = next(p for p in ship['Loadout'] if p['HardpointName'] in row['mounts'])
    root['IsPilotSlaveable'] = not root['IsPilotSlaveable']
    assert mount_evidence(current, ship, row['mounts']) != row['evidence_sha256']
    root['IsPilotSlaveable'] = not root['IsPilotSlaveable']
    gun = next(p for p, _ in walk_ports(root['Loadout']) if p.get('ClassName'))
    original = gun['UUID']
    gun['UUID'] = '00000000-0000-0000-0000-000000000001'
    assert mount_evidence(current, ship, row['mounts']) != row['evidence_sha256']
    gun['UUID'] = original
    component = root['ClassName']
    changed_items = {**current.items, component: {**current.items[component], 'Interactions': ['Activate remote camera']}}
    altered = SimpleNamespace(items=changed_items, turret_mounts=current.turret_mounts)
    assert mount_evidence(altered, ship, row['mounts']) != row['evidence_sha256']


def verify(seed, historical_folder, root, delta):
    shutil.copytree(seed / PINNED, root / PINNED)
    for name in ('manifest.json', 'market.json', 'equipment-market.json'):
        shutil.copyfile(seed / name, root / name)
    old_index = Path('precomputed') / OLD_BANK / 'index.json'
    (root / old_index).parent.mkdir(parents=True)
    shutil.copyfile(seed / old_index, root / old_index)
    shutil.copyfile(seed / 'precomputed/fight.json', root / 'precomputed/fight.json')
    original_index = (root / old_index).read_bytes()
    current, historical = Catalogue(root), Catalogue(historical_folder)
    counts = check_evidence(current, historical, delta)
    check_evidence_scope(current)
    report = validate_snapshot(current)
    assert report['supported_stock'] == report['feasible_stock'] == 272
    assert all(report['reference_targets'].values())
    assert report['export_checks']['unexplained_counts'] == {}
    assert {row['ship'] for row in report['export_checks']['reviewed_disagreements']} == IDRIS_P_CONFLICTS.keys()

    historical_build = ShipModel(historical, historical.ships[FREELANCER]).evaluate()
    assert_exact(historical_build, replay(historical, spec(historical_build, historical.manifest)))
    assert identity(historical, read_market(historical_folder, catalogue=historical),
                    read_equipment(historical_folder)) == HISTORICAL_BANK
    market, equipment = read_market(root, catalogue=current), read_equipment(root)
    new_bank = identity(current, market, equipment)
    assert new_bank == REVIEWED_BANK and read_fight(root, current, equipment) is None
    assert stock_generation(current) == REVIEWED_STOCK
    chosen = [F8C, FREELANCER, HULL_C, LIBERATOR, TITAN]
    measure = fight.Measure(*fight.read(current, equipment, load_facts(), root,
                                        ships_to_read={name:current.ships[name] for name in chosen}))
    cases = {
        'f8c_solo': (F8C, 1, 8), 'freelancer_solo': (FREELANCER, 1, 4),
        'freelancer_crew': (FREELANCER, 2, 6), 'hull_c_solo': (HULL_C, 1, 2),
        'hull_c_crew': (HULL_C, 2, 4), 'hull_c_extra_crew': (HULL_C, 3, 4),
        'liberator_solo': (LIBERATOR, 1, 2),
    }

    server = ThreadingHTTPServer(('127.0.0.1', 0), handler(current, market, root, preview=True))
    with server:
        def request(route, body=None):
            kwargs = {} if body is None else {'data':json.dumps(body).encode('utf-8'),
                                               'headers':{'Content-Type':'application/json'}}
            req = Request(f'http://127.0.0.1:{server.server_port}' + route, **kwargs)
            with urlopen(req, timeout=20) as response:
                return json.load(response)

        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            options = request('/api/options')
            assert not options['precomputed']['ready'] and options['fight_key'] is None
            ownership = {ship['id']:ship.get('gun_ownership') for ship in options['ships']}
            stock = request('/stock.json')
            data = dict(stock=stock, market=options['market'], generation=stock_generation(current),
                        f8c=F8C, freelancer=FREELANCER, hermes=HERMES)
            browser = subprocess.run(['node', '-e', FINDER], input=json.dumps(data), check=True,
                                     text=True, encoding='utf-8', capture_output=True, timeout=30)
            finder = json.loads(browser.stdout)
            assert finder['generation'] == data['generation']
            assert finder['hauling'] == ['ARGO_RAFT','MISC_Freelancer_MAX',FREELANCER], finder
            assert finder['f8c_pilot_guns'] == 8 and finder['freelancer_damage'] > 0, finder
            assert finder['hermes_cargo'] == current.ships[HERMES]['Cargo'] > 0, finder
            assert finder['hermes_hold'] == combat_hold(current, HERMES)

            results = {}
            for case, (name, people, guns) in cases.items():
                model = fighting_stations(ShipModel(current, current.ships[name]), measure, people-1, {})
                fit = model.evaluate()
                recorded = spec(fit, current.manifest)
                recorded.update(gun_ownership=ownership[name], combat={'people':people},
                                **({'fight_ports':fit['fight_ports']} if 'fight_ports' in fit else {}))
                outcome = request('/api/compare', {'builds':[recorded], 'stock_target':TITAN,
                                                    'ranges_m':[500,1000]})['named_matchup']['results'][0]
                assert outcome['status'] == 'modeled', (case, outcome)
                assert len(outcome['saved_guns']) == len(outcome['stock_guns']) == guns, case
                results[case] = [weapon['port'] for weapon in outcome['saved_guns']]

            assert set(results['freelancer_solo']) < set(results['freelancer_crew'])
            assert results['hull_c_crew'] == results['hull_c_extra_crew']
            tops = load_review()['ships'][HULL_C]['mounts']
            active = set(results['hull_c_crew'])
            assert sum(any(p['port'] in active for p in tops[root]['paths'])
                       for root in ('hardpoint_turret_front_top','hardpoint_turret_rear_top')) == 1
            assert all(p.startswith('loadout.37.') for p in results['liberator_solo'])
            fit = ShipModel(current, current.ships[TITAN]).evaluate()
            record = spec(fit, current.manifest)
            named_holds = {}
            for name in (HERMES, 'AEGS_Idris_P'):
                response = request('/api/compare', {'builds':[record], 'stock_target':name})
                result = response['named_matchup']['results'][0]
                assert result['status'] == 'missing_inputs' and combat_hold(current, name) in result['reason']
                named_holds[name] = result['reason']
            hermes = spec(ShipModel(current, current.ships[HERMES]).evaluate(), current.manifest)
            hermes['gun_ownership'] = ownership[HERMES]
            response = request('/api/compare', {'builds':[hermes], 'stock_target':TITAN})
            result = response['named_matchup']['results'][0]
            assert result['status'] == 'missing_inputs' and result['reason'] == finder['hermes_hold']
        finally:
            server.shutdown()
            thread.join()

    assert (root / old_index).read_bytes() == (seed / old_index).read_bytes() == original_index
    return {'game_version':current.manifest['game_version'], 'snapshot':PINNED, 'paths':dict(counts),
            'ships_with_combat_held':sum(bool(combat_hold(current,name)) for name in load_review()['ships']),
            'finder':finder, 'named_gun_ports':results, 'named_holds':named_holds,
            'old_bank':OLD_BANK, 'needed_bank':new_bank, 'historical_bank':HISTORICAL_BANK}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('seed', type=Path, help='Reviewed 4.10.3 data folder and completed prior bank')
    parser.add_argument('historical', type=Path, help='Read-only 4.10.2 control data folder')
    parser.add_argument('--delta-receipt', type=Path, help='Original migration receipt, for an independent scope check')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='citizensolver-ownership-') as temporary:
        print(json.dumps(verify(args.seed, args.historical, Path(temporary), args.delta_receipt), indent=2))
