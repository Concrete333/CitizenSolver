"""Exercise the normal Finder updater offline against the reviewed 4.10.3 export.

Run from the repository root with Python and Node. Pass the read-only data
folder containing the pinned snapshot, its updater staging responses and price
caches. Discovery and download responses are supplied from that seed. Every
candidate beyond the pinned public export is simulated.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from http.server import ThreadingHTTPServer
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from verify_patch_migration import assert_exact, checkpoint, read, run_guided, spec

from citizensolver import catalogue, fight, updates
from citizensolver.comparison import replay
from citizensolver.engine import ShipModel
from citizensolver.equipment import read_equipment
from citizensolver.fight_loadouts import fighting_stations
from citizensolver.gun_ownership import load_review
from citizensolver.market import read_market
from citizensolver.precompute import identity, stock_generation
from citizensolver.server import handler
from citizensolver.ship_facts import documented_carrier_loads, load_facts, recorded
from citizensolver.ship_roster import discovery_exclusion, exclusion
from citizensolver.validation import IDRIS_P_CONFLICTS, combat_hold, validate_snapshot
from citizensolver.workbench import has_quantum_drive

SNAPSHOT = '67ba5ef30b0a2fca4293af2b8d236df9be7371a2'
COSMETIC_SNAPSHOT = 'a405006add7689986886fe85e70b96b812eee112'
PINNED = catalogue.PATCH_4103_REVISION
VERSION = catalogue.PATCH_4103_VERSION
LATER = '4.11.0-LIVE.14000000'
PTU = '4.11.0-PTU.14000000'
REEXPORTED = '1' * 40
CHANGED_IDENTITY = '2' * 40
INCOMPATIBLE = '3' * 40
COMPATIBLE = '4' * 40
OTHER_CHANNEL = '5' * 40
DESCRIPTION_ONLY = '6' * 40
CHANGED_STATION = '7' * 40
CHANGED_F8C_STATION = '8' * 40
SHIP = 'AEGS_Avenger_Titan'
IDRIS = 'AEGS_Idris_P'
IDRIS_STATION = 'hardpoint_front_left_turret'
F8C = 'ANVL_Lightning_F8C'
F8C_STATION = 'hardpoint_weapon_turret'
F8C_HOLD = 'Gun ownership evidence changed for the weapon turret on this build'
FREELANCER = 'MISC_Freelancer'
FREELANCER_SIDE_PORTS = {'loadout.40.loadout.0', 'loadout.40.loadout.1', 'loadout.41.loadout.0', 'loadout.41.loadout.1'}
FREELANCER_AFT_PORTS = {'loadout.75.loadout.0.loadout.0', 'loadout.75.loadout.1.loadout.0'}
HERMES = 'RSI_Hermes'
HERMES_HOLD = 'Gun ownership unresolved for the remote turret on this build'
STARFARER = 'MISC_Starfarer'
STARFARER_HOLD = 'Gun ownership needs current station evidence for the side cannon left, the side cannon right on this build'
LATER_STATION_LABELS = {
    'ANVL_Asgard': 'the turret pilot',
    'ANVL_Asgard_Collector_Military': 'the turret pilot',
    'ANVL_Terrapin_Medic': 'the weapon nose',
    'ANVL_Terrapin_Medic_Collector_Medic': 'the weapon nose',
    'CRUS_Spirit_A1': 'the weapon nose',
    'CRUS_Spirit_C1': 'the weapon nose',
    'CRUS_Spirit_C1_Civilian': 'the weapon nose',
    'GLSN_Shiv': 'the remote turret',
    STARFARER: 'the side cannon left, the side cannon right',
}
REPLACEMENT_UUID = '00000000-0000-4000-8000-000000000001'
RETIRED = 'VNCL_Mauler'
ADDED = 'TEST_Finder_Update_Simulated'
REFERENCES = {'small': 'AEGS_Avenger_Stalker', 'medium': 'ARGO_MOLE', 'large': 'DRAK_Ironclad_Assault'}
PRICES = ('market.json', 'equipment-market.json')
COMMITS = f'https://api.github.com/repos/{catalogue.SOURCE}/commits/'
REVIEWED_ALTERNATIVE = ('MISC_Freelancer_MAX', 4039880)
OWNERSHIP_FINDER = """
const fs = require('node:fs');
const R = require('./citizensolver/static/ranking');
const {stock, market, f8c, freelancer, hermes, starfarer} = JSON.parse(fs.readFileSync(0, 'utf8'));
const index = {...R.decode(stock), market};
function rank(ship, goal) {
    return R.rank(index, {scope:'ship', ship, goal, search:{equipment_mode:'stock'}});
}
function guns(ship) {
    const entry = index.ships.find(row => row.ship.id === ship);
    const {pilot_guns, crew_guns} = entry.ship.profile;
    const damage = rank(ship, 'damage');
    return {pilot:pilot_guns ?? null, crew:crew_guns ?? null, eligible:damage.results.length > 0,
            hold:entry.combat_hold ?? null, skipped:damage.skipped[0]?.reason ?? null};
}
process.stdout.write(JSON.stringify({f8c:guns(f8c), freelancer:guns(freelancer), hermes:guns(hermes), starfarer:guns(starfarer),
    hermes_cargo:rank(hermes, 'catalogue').results[0]?.metrics.cargo_scu ?? null,
    starfarer_cargo:rank(starfarer, 'catalogue').results[0]?.metrics.cargo_scu ?? null}));
"""


def exporter(source, revision=PINNED, build=VERSION, ships=None, *, no_download=False):
    def get_bytes(url):
        if url == COMMITS + 'master' or url == COMMITS + revision:
            return json.dumps({'sha': revision, 'commit': {'message': build,
                'committer': {'date': '2026-12-08T13:55:39Z'}}}).encode('utf-8')
        prefix = f'https://raw.githubusercontent.com/{catalogue.SOURCE}/{revision}/'
        if no_download or not url.startswith(prefix):
            raise AssertionError(f'Unexpected download: {url}')
        name = url.removeprefix(prefix)
        if name == 'ships.json' and ships is not None:
            return ships()
        if name in ('ships.json', 'ship-items.json'):
            return (source / name).read_bytes()
        if name.startswith('items/'):
            for directory in ('raw-sequences', 'raw-turrets'):
                path = source / directory / name.removeprefix('items/')
                if path.is_file():
                    return path.read_bytes()
            raise HTTPError(url, 404, 'Raw item absent from pinned cache', None, None)
        raise AssertionError(f'Unexpected source response: {url}')
    return get_bytes


def edited_ships(source, edit):
    def export():
        rows = read(source / 'ships.json')
        edit({row['ClassName']: row for row in rows})
        return json.dumps(rows, ensure_ascii=False).encode('utf-8')
    return export


def carrier_matches(current, market=None):
    """Map each supported simultaneous request to hulls with one matching load."""
    categories = ('small_vehicle', 'medium_vehicle', 'large_vehicle', 'snub', 'small_fighter', 'medium_fighter', 'larger_ship')
    requests = [r for size in range(2, len(categories) + 1) for r in combinations(categories, size)]
    facts, matches = load_facts(), {}
    for name, items in documented_carrier_loads(current):
        ship = current.ships[name]
        if discovery_exclusion(current, ship) or not has_quantum_drive(ship):
            continue
        if market is not None and exclusion(current, ship, market['ships'].get(name.casefold(), {})):
            continue
        fits = {row['what']: row['categories'] for row in recorded(current, name, facts)['fits_inside'] if row['what'] in items}
        for request in requests:
            choices = [[item for item in items if category in fits[item]] for category in request]
            if any(len(set(assignment)) == len(request) for assignment in product(*choices)):
                matches.setdefault('+'.join(request), set()).add(name)
    return {request: sorted(names) for request, names in sorted(matches.items())}


def verify_carriers(seed, root):
    """Pair the two real exports and withhold unsupported loads after a geometry edit."""
    baseline_path, cosmetic_path = seed / SNAPSHOT, seed / COSMETIC_SNAPSHOT
    for directory in (baseline_path, cosmetic_path):
        target = root / directory.name
        target.mkdir()
        for name in ('manifest.json', 'ships.json', 'ship-items.json', 'turret-mounts.json'):
            shutil.copyfile(directory / name, target / name)
    baseline_path, cosmetic_path = root / SNAPSHOT, root / COSMETIC_SNAPSHOT
    for name in ('ships.json', 'ship-items.json', 'turret-mounts.json'):
        original, cosmetic = read(baseline_path / name), read(cosmetic_path / name)
        assert json.dumps(original) == json.dumps(cosmetic).replace('600i Ship Armor', '350r Ship Armor').replace(
            '890 Jump Ship Armor', '350r Ship Armor'), name
    baseline = catalogue.Catalogue(baseline_path, manifest=read(baseline_path / 'manifest.json'))
    cosmetic = catalogue.Catalogue(cosmetic_path, manifest=read(cosmetic_path / 'manifest.json'))
    assert baseline.reviewed_source_revision == cosmetic.reviewed_source_revision == PINNED
    assert baseline.reviewed_ships == cosmetic.reviewed_ships
    assert gun_ownership_holds(baseline) == gun_ownership_holds(cosmetic)
    market = read_market(seed, catalogue=cosmetic)
    quoted = carrier_matches(baseline, market)
    assert carrier_matches(cosmetic, market) == quoted and len(quoted) == 31, quoted
    unfiltered = carrier_matches(baseline)
    assert carrier_matches(cosmetic) == unfiltered
    assert len(documented_carrier_loads(cosmetic)) == len(documented_carrier_loads(baseline)) == 15

    changed_ships = read(cosmetic_path / 'ships.json')
    liberator = next(row for row in changed_ships if row['ClassName'] == 'ANVL_Liberator')
    liberator['CargoGrids'][0]['X'] /= 2
    catalogue.write_json(cosmetic_path / 'ships.json', changed_ships)
    edited_manifest = {**cosmetic.manifest, 'source_revision': PINNED, 'sha256': {**cosmetic.manifest['sha256'],
        'ships.json': hashlib.sha256((cosmetic_path / 'ships.json').read_bytes()).hexdigest()}}
    changed = catalogue.Catalogue(cosmetic_path, manifest=edited_manifest)
    assert changed.reviewed_source_revision is None
    assert not carrier_matches(changed)
    report = validate_snapshot(changed, cosmetic)
    assert not report['reviewed_carrier_loads'] and len(report['lost_carrier_loads']) == 15
    assert report['carrier_coverage_warning']
    return {'quoted_combinations': len(quoted), 'unfiltered_combinations': len(unfiltered), 'possible_combinations': 120,
            'reviewed_loads': len(documented_carrier_loads(cosmetic)), 'changed_geometry_combinations': 0,
            'example': quoted['small_vehicle+snub'], 'warning': report['carrier_coverage_warning']}


def later_fixture(ships):
    ships[RETIRED].update(ClassName=ADDED, UUID='00000000-0000-4000-8000-000000000002')


def change_idris_station(ships):
    # Move one gun station without changing the weapon tally or pilot flags.
    turret = next(port for port in ships[IDRIS]['Loadout'] if port['HardpointName'] == IDRIS_STATION)
    station = IDRIS_STATION + '_simulated'
    turret.update(HardpointName=station, PartName=station)
    for port, _ in catalogue.walk_ports([turret]):
        port['Path'][0] = station


def change_f8c_station(ships):
    position = next(row for row in ships[F8C]['MountingPositions'] if row['HardpointName'] == F8C_STATION)
    assert len(position['OperatingStations']) == 1 and position['OperatingStations'][0]['Kind'] == 'Pilot'
    position['OperatingStations'] = []


def check_references(current):
    targets = current.reference_targets
    assert {band: target['id'] if target else None for band, target in targets.items()} == REFERENCES, targets


def check_guided(current, market, folder, alternative):
    guided, _ = run_guided(current, market, folder)
    cards = guided['cards']
    middle, price = alternative
    assert [card['id'] for card in cards] == ['ARGO_RAFT', middle, FREELANCER], cards
    assert [card['price'] for card in cards] == [3366560, price, 2962580], cards
    reference = cards[1]['reference_dps']
    assert len(reference) == len(REFERENCES) and all(value is not None for value in reference) and any(value > 0 for value in reference)
    return guided


def gun_ownership_holds(current):
    return {name: reason for name in sorted(load_review()['ships']) if (reason := combat_hold(current, name))}


def check_player_ownership(current, market, folder, *, f8c_hold=None, starfarer_hold=None):
    app = ThreadingHTTPServer(('127.0.0.1', 0), handler(current, market, folder, preview=True))

    def request(route, body=None):
        req = Request(f'http://127.0.0.1:{app.server_port}{route}',
                      data=json.dumps(body).encode('utf-8') if body is not None else None,
                      headers={'Content-Type': 'application/json'})
        with urlopen(req, timeout=30) as response:
            return json.load(response)

    with app:
        thread = Thread(target=app.serve_forever, daemon=True)
        thread.start()
        try:
            stock, options = request('/stock.json'), request('/api/options')
            assert stock['data']['revision'] == options['data']['revision'] == current.manifest['revision']
            data = dict(stock=stock, market=options['market'], f8c=F8C, freelancer=FREELANCER, hermes=HERMES, starfarer=STARFARER)
            result = subprocess.run(['node', '-e', OWNERSHIP_FINDER], input=json.dumps(data), text=True,
                                    encoding='utf-8', capture_output=True, check=True, timeout=30)
            finder = json.loads(result.stdout)
            f8c = finder['f8c']
            if f8c_hold:
                assert f8c['pilot'] is None and f8c['hold'] == f8c['skipped'] == f8c_hold and not f8c['eligible'], finder
            else:
                assert (f8c['pilot'], f8c['crew'], f8c['hold']) == (8, 0, None), finder
            freelancer = finder['freelancer']
            assert (freelancer['pilot'], freelancer['crew'], freelancer['hold'], freelancer['eligible']) == (4, 2, None, True), finder
            assert finder['hermes']['skipped'] == HERMES_HOLD and not finder['hermes']['eligible'], finder
            assert finder['hermes_cargo'] == 288 and finder['starfarer_cargo'] == 291, finder

            ownership = {ship['id']: ship.get('gun_ownership') for ship in options['ships']}

            def saved_spec(fit):
                return {**spec(fit, current.manifest), 'gun_ownership': ownership[fit['ship']['id']]}

            saved = saved_spec(ShipModel(current, current.ship(SHIP)).evaluate())
            named = {}
            for name, hold in ((F8C, f8c_hold), (HERMES, HERMES_HOLD)):
                matchup = request('/api/compare', {'builds': [saved], 'stock_target': name})['named_matchup']
                outcome = matchup['results'][0]
                if hold:
                    assert outcome == {'status': 'missing_inputs', 'reason': 'Stock target inputs unavailable. ' + hold}, outcome
                    assert matchup['target_guns'] is None, matchup
                    named[name] = outcome
                else:
                    assert outcome['status'] == 'modeled' and len(matchup['target_guns']) == 8, matchup
                    named[name] = {'status': outcome['status'], 'target_gun_ports': [gun['port'] for gun in matchup['target_guns']]}

            if starfarer_hold:
                starfarer = finder['starfarer']
                assert starfarer['hold'] == starfarer['skipped'] == starfarer_hold and not starfarer['eligible'], finder
                matchup = request('/api/compare', {'builds': [saved], 'stock_target': STARFARER})['named_matchup']
                outcome = matchup['results'][0]
                assert outcome == {'status': 'missing_inputs', 'reason': 'Stock target inputs unavailable. ' + starfarer_hold}, outcome
                assert matchup['target_guns'] is None, matchup
                starfarer_named = {'as_target': outcome}
                starfarer_fit = ShipModel(current, current.ship(STARFARER)).evaluate()
                matchup = request('/api/compare', {'builds': [saved_spec(starfarer_fit)], 'stock_target': SHIP})['named_matchup']
                assert matchup['results'][0] == {'status': 'missing_inputs', 'reason': starfarer_hold}, matchup
                starfarer_named['as_attacker'] = matchup['results'][0]
                named[STARFARER] = starfarer_named

            ship = current.ship(FREELANCER)
            measure = fight.Measure(*fight.read(current, read_equipment(folder), load_facts(), folder,
                                                ships_to_read={FREELANCER: ship}))
            solo_fit = ShipModel(current, ship).evaluate()
            crew_fit = fighting_stations(ShipModel(current, ship), measure, 1, {}).evaluate()
            crew_saved = {**saved_spec(crew_fit), 'fight_ports': crew_fit['fight_ports'], 'combat': {'people': 2}}
            matchup = request('/api/compare', {'builds': [saved_spec(solo_fit), crew_saved],
                                              'stock_target': SHIP})['named_matchup']
            cases = ((1, FREELANCER_SIDE_PORTS), (2, FREELANCER_SIDE_PORTS | FREELANCER_AFT_PORTS))
            for (people, expected_ports), outcome in zip(cases, matchup['results'], strict=True):
                assert outcome['status'] == 'modeled' and outcome['people'] == people, outcome
                for key in ('saved_guns', 'stock_guns'):
                    ports = [gun['port'] for gun in outcome[key]]
                    assert len(ports) == len(expected_ports) and set(ports) == expected_ports, outcome
            named[FREELANCER] = [{key: outcome[key] for key in ('status', 'people', 'saved_guns', 'stock_guns')}
                                 for outcome in matchup['results']]
        finally:
            app.shutdown()
            thread.join()
    return {'finder': finder, 'named_matchups': named}


def check_idris_holds(report, held_ships=IDRIS_P_CONFLICTS):
    export_checks = report['export_checks']
    disputes = {row['ship']: row for row in export_checks['mismatches']}
    assert disputes.keys() == IDRIS_P_CONFLICTS.keys(), disputes
    assert len(export_checks['mismatches']) == len(disputes), export_checks['mismatches']
    assert all(row['field'] == 'pilot_and_controllable_guns' and row['expected'] == {}
               and row['actual'] == {'APAR_BallisticGatling_S4': 8} for row in disputes.values()), disputes
    holds = {row['ship'] for row in export_checks['reviewed_disagreements']}
    assert holds == set(held_ships), holds
    missing = len(disputes) - len(holds)
    assert export_checks['unexplained_counts'] == ({'pilot_and_controllable_guns': missing} if missing else {})
    return sorted(holds)


def check_projected_prices(current, market):
    meteor = market['ships']['rsi_meteor']
    buccaneer = market['ships']['drak_buccaneer']
    assert meteor['price_source'] == 'FleetYards' and meteor['auec'] == 4309200, meteor
    assert not meteor.get('uex_identity'), meteor
    assert buccaneer['price_source'] == 'UEX' and buccaneer['auec'] == 1580040, buccaneer
    assert buccaneer['uex_identity']['uuid'] == current.ships['DRAK_Buccaneer']['UUID']
    return {'meteor_seller': meteor['price_source'], 'buccaneer_seller': buccaneer['price_source']}


def check_later_finder(current, market, folder):
    excluded = ('DRAK_Caterpillar_Boarded_ShatteredBlade', 'RSI_Galaxy_TEMP_Cargo', ADDED)
    reasons = {name: exclusion(current, current.ships[name], market['ships'].get(name.casefold(), {}))
               for name in excluded}
    assert reasons[excluded[0]].startswith('Hidden by ship review:'), reasons
    assert reasons[excluded[1]].startswith('No recorded acquisition route'), reasons
    assert reasons[ADDED] == 'Ship identity unreviewed for this build', reasons
    return {**check_guided(current, market, folder, REVIEWED_ALTERNATIVE), **check_projected_prices(current, market), 'exclusions': reasons}


def update(folder, source, revision=PINNED, build=VERSION, ships=None, *, no_download=False):
    with patch.object(catalogue, 'get_bytes', exporter(source, revision, build, ships, no_download=no_download)):
        return updates.check_updates(folder, force=True)


def verify(seed, root):
    original_manifest = read(seed / SNAPSHOT / 'manifest.json')
    assert (original_manifest['revision'], original_manifest['game_version'], original_manifest['source_revision']) == (
        SNAPSHOT, VERSION, PINNED), original_manifest['revision']
    source = seed / 'staging' / PINNED

    checkpoint('Fresh install from cached public LIVE export')
    with patch.object(catalogue, 'get_bytes', exporter(source)):
        # A clean folder starts with neither an active manifest nor prices.
        baseline = updates.ensure_data(root)
    assert updates.read_status(root)['state'] == 'activated'
    assert baseline.manifest['revision'] == SNAPSHOT
    assert len(baseline.reviewed_ships) == 282
    check_references(baseline)
    assert all(combat_hold(baseline, name) for name in IDRIS_P_CONFLICTS)
    check_idris_holds(baseline.manifest['validation'])
    baseline_ownership_holds = gun_ownership_holds(baseline)
    assert len(baseline_ownership_holds) == 22 and baseline_ownership_holds[HERMES] == HERMES_HOLD
    facts = load_facts()
    redeemer_controls = recorded(baseline, 'AEGS_Redeemer', facts)['crew_guns']
    assert VERSION in redeemer_controls['game_versions']
    baseline_manifest = (root / 'manifest.json').read_bytes()
    for name in PRICES:
        shutil.copyfile(seed / name, root / name)
    # A quote cache from the second public export needs its original UUID evidence.
    if read(root / 'market.json').get('identity_revision') == COSMETIC_SNAPSHOT:
        (root / COSMETIC_SNAPSHOT).mkdir(exist_ok=True)
        shutil.copyfile(seed / COSMETIC_SNAPSHOT / 'ships.json', root / COSMETIC_SNAPSHOT / 'ships.json')
    original_prices = {name: (root / name).read_bytes() for name in PRICES}
    equipment = read_equipment(root)
    baseline_market = read_market(root, catalogue=baseline)
    baseline_bank = identity(baseline, baseline_market, equipment)
    baseline_guided = check_guided(baseline, baseline_market, root, REVIEWED_ALTERNATIVE)
    original_fit = ShipModel(baseline, baseline.ship(SHIP)).evaluate()
    saved_path = root / 'saved-build.json'
    catalogue.write_json(saved_path, spec(original_fit, baseline.manifest))
    archived_save = saved_path.read_bytes()

    def assert_saved(catalog):
        assert saved_path.read_bytes() == archived_save
        assert_exact(original_fit, replay(catalog, read(saved_path)))

    assert_saved(baseline)

    def reordered_ships():
        return json.dumps(read(source / 'ships.json')[::-1], ensure_ascii=False).encode('utf-8')

    checkpoint('Simulated LIVE re-export with reversed ship record order and a new SHA')
    result = update(root, source, REEXPORTED, ships=reordered_ships)
    assert result['state'] == 'activated', result['message']
    equivalent = catalogue.Catalogue(root)
    assert equivalent.manifest['source_revision'] == REEXPORTED
    assert equivalent.manifest['revision'] != SNAPSHOT
    equivalent_market = read_market(root, catalogue=equivalent)
    equivalent_bank = identity(equivalent, equivalent_market, equipment)
    assert baseline_bank != equivalent_bank and stock_generation(baseline) != stock_generation(equivalent)
    assert equivalent.reviewed_ships == baseline.reviewed_ships
    assert documented_carrier_loads(equivalent) == documented_carrier_loads(baseline)
    assert len(equivalent.turret_mounts) == len(baseline.turret_mounts) == 76
    equivalent_holds = check_idris_holds(equivalent.manifest['validation'])
    assert all(combat_hold(equivalent, name) == combat_hold(baseline, name) for name in equivalent_holds)
    assert gun_ownership_holds(equivalent) == baseline_ownership_holds
    assert recorded(equivalent, 'AEGS_Redeemer', facts)['crew_guns'] == redeemer_controls
    assert equivalent_market['ships']['rsi_meteor']['price_source'] == baseline_market['ships']['rsi_meteor']['price_source']
    check_references(equivalent)
    assert check_guided(equivalent, equivalent_market, root, REVIEWED_ALTERNATIVE) == baseline_guided
    equivalent_fit = ShipModel(equivalent, equivalent.ship(SHIP)).evaluate()
    equivalent_spec = spec(equivalent_fit, equivalent.manifest)
    assert_exact(original_fit, equivalent_fit)

    checkpoint('Simulated description-only Avenger Titan edit with reviewed gun ownership intact')
    description = edited_ships(source, lambda ships: ships[SHIP].update(
        Description=ships[SHIP]['Description'] + ' Simulated copy edit.'))
    result = update(root, source, DESCRIPTION_ONLY, ships=description)
    assert result['state'] == 'activated', result['message']
    described = catalogue.Catalogue(root)
    assert described.manifest['source_revision'] == DESCRIPTION_ONLY
    assert len(described.reviewed_ships) == 282
    assert 'pilot_remote_mounts' not in described.reviewed_ships['ANVL_Arrow']
    assert 'crew_guns' not in recorded(described, 'AEGS_Redeemer', facts)
    assert not documented_carrier_loads(described)
    assert described.manifest['validation']['carrier_coverage_warning'] in result['message']
    described_holds = check_idris_holds(described.manifest['validation'])
    assert all(combat_hold(described, name) == combat_hold(baseline, name) for name in described_holds)
    assert gun_ownership_holds(described) == baseline_ownership_holds
    check_references(described)
    described_market = read_market(root, catalogue=described)
    described_prices = check_projected_prices(described, described_market)
    described_guided = check_guided(described, described_market, root, REVIEWED_ALTERNATIVE)
    described_ownership = check_player_ownership(described, described_market, root)
    described_bank = identity(described, described_market, equipment)
    assert described_bank not in {baseline_bank, equivalent_bank}
    described_fit = ShipModel(described, described.ship(SHIP)).evaluate()
    described_spec = spec(described_fit, described.manifest)
    assert_exact(original_fit, described_fit)

    active_manifest = (root / 'manifest.json').read_bytes()
    rollback_manifest = (root / 'previous-manifest.json').read_bytes()
    assert read(root / 'previous-manifest.json')['revision'] == equivalent.manifest['revision']

    def assert_retained():
        assert (root / 'manifest.json').read_bytes() == active_manifest
        assert (root / 'previous-manifest.json').read_bytes() == rollback_manifest
        assert all((root / name).read_bytes() == original_prices[name] for name in PRICES)
        current = catalogue.Catalogue(root)
        assert_exact(described_fit, replay(current, described_spec))
        assert_saved(catalogue.Catalogue(root / SNAPSHOT, manifest=baseline.manifest))

    checkpoint('Simulated later LIVE export with a changed Idris-P station and the same eight guns')
    moved = edited_ships(source, change_idris_station)
    result = update(root, source, CHANGED_STATION, LATER, ships=moved)
    assert result['state'] == 'held' and IDRIS in result['message'], result['message']
    station_hold = result['message']
    rejected = read(root / 'staging' / CHANGED_STATION / 'manifest.json')
    remaining_holds = check_idris_holds(rejected['validation'], IDRIS_P_CONFLICTS.keys() - {IDRIS})
    station_dispute = next(row for row in rejected['validation']['export_checks']['mismatches'] if row['ship'] == IDRIS)
    assert_retained()

    checkpoint('Simulated exact class with a different UUID')
    changed = edited_ships(source, lambda ships: ships[SHIP].update(UUID=REPLACEMENT_UUID))
    result = update(root, source, CHANGED_IDENTITY, ships=changed)
    assert result['state'] == 'held', result['message']
    identity_hold = result['message']
    identity_review = result['identity_review']
    assert SHIP in identity_review['changed_ship_identities'], identity_review
    change = identity_review['changed_ship_identities'][SHIP]
    assert baseline.ships[SHIP]['UUID'] in change.values() and REPLACEMENT_UUID in change.values(), change
    assert_retained()

    checkpoint('Simulated later LIVE candidate with unusable loadout schema')
    invalid = edited_ships(source, lambda ships: ships[SHIP].pop('Loadout'))
    result = update(root, source, INCOMPATIBLE, LATER, ships=invalid)
    assert result['state'] == 'held' and f'Missing or invalid Loadout for {SHIP}' in result['message'], result['message']
    schema_hold = result['message']
    assert_retained()

    checkpoint('Simulated later PTU discovered while LIVE remains active')
    result = update(root, source, OTHER_CHANNEL, PTU, no_download=True)
    assert result['state'] == 'held' and 'PTU' in result['message'] and 'LIVE' in result['message'], result['message']
    channel_hold = result['message']
    assert_retained()

    checkpoint('Simulated same-build F8C turret station removal with unchanged fitted guns')
    result = update(root, source, CHANGED_F8C_STATION, ships=edited_ships(source, change_f8c_station))
    assert result['state'] == 'activated', result['message']
    changed_f8c = catalogue.Catalogue(root)
    assert changed_f8c.manifest['source_revision'] == CHANGED_F8C_STATION
    assert changed_f8c.manifest['game_version'] == VERSION
    assert gun_ownership_holds(changed_f8c) == {**baseline_ownership_holds, F8C: F8C_HOLD}
    f8c_idris_holds = check_idris_holds(changed_f8c.manifest['validation'])
    assert all(combat_hold(changed_f8c, name) == combat_hold(baseline, name) for name in f8c_idris_holds)
    check_references(changed_f8c)
    f8c_market = read_market(root, catalogue=changed_f8c)
    f8c_ownership = check_player_ownership(changed_f8c, f8c_market, root, f8c_hold=F8C_HOLD)

    checkpoint('Simulated compatible later LIVE series with verified operating stations and retained disputes')
    result = update(root, source, COMPATIBLE, LATER, ships=edited_ships(source, later_fixture))
    assert result['state'] == 'activated', result['message']
    later = catalogue.Catalogue(root)
    assert later.manifest['game_version'] == LATER
    assert len(later.reviewed_ships) == 281 and ADDED not in later.reviewed_ships
    assert 'pilot_remote_mounts' not in later.reviewed_ships['ANVL_Arrow']
    assert 'crew_guns' not in recorded(later, 'AEGS_Redeemer', facts)
    later_holds = check_idris_holds(later.manifest['validation'])
    assert all(combat_hold(later, name) == combat_hold(baseline, name) for name in later_holds)
    later_ownership_holds = gun_ownership_holds(later)
    new_holds = {name: f'Gun ownership needs current station evidence for {labels} on this build'
                 for name, labels in LATER_STATION_LABELS.items()}
    assert later_ownership_holds == {**baseline_ownership_holds, **new_holds}, later_ownership_holds
    check_references(later)
    later_review = result['identity_review']
    assert later_review['added_ship_ids'] == [ADDED], later_review
    assert later_review['retired_ship_ids'] == [RETIRED], later_review
    assert not later_review['changed_ship_identities']
    assert all((root / name).read_bytes() == original_prices[name] for name in PRICES)
    assert_saved(catalogue.Catalogue(root / SNAPSHOT, manifest=baseline.manifest))
    later_market = read_market(root, catalogue=later)
    later_finder = check_later_finder(later, later_market, root)
    later_ownership = check_player_ownership(later, later_market, root, starfarer_hold=STARFARER_HOLD)
    later_bank = identity(later, later_market, equipment)
    assert later_bank not in {baseline_bank, equivalent_bank, described_bank}

    checkpoint('Roll back the prior manifest, then restore the pinned manifest and replay its original saved build')
    previous = read(root / 'previous-manifest.json')
    assert previous['revision'] == changed_f8c.manifest['revision']
    catalogue.write_bytes(root / 'manifest.json', (root / 'previous-manifest.json').read_bytes())
    assert combat_hold(catalogue.Catalogue(root), F8C) == F8C_HOLD
    archived_description = catalogue.Catalogue(root / described.manifest['revision'], manifest=described.manifest)
    assert_exact(described_fit, replay(archived_description, described_spec))
    archived_equivalent = catalogue.Catalogue(root / equivalent.manifest['revision'], manifest=equivalent.manifest)
    assert_exact(equivalent_fit, replay(archived_equivalent, equivalent_spec))
    catalogue.write_bytes(root / 'manifest.json', baseline_manifest)
    restored = catalogue.Catalogue(root)
    assert_saved(restored)
    check_references(restored)
    restored_market = read_market(root, catalogue=restored)
    assert restored_market['ships']['rsi_meteor']['price_source'] == baseline_market['ships']['rsi_meteor']['price_source']
    assert identity(restored, restored_market, equipment) == baseline_bank
    assert catalogue.Catalogue(root / later.manifest['revision'], manifest=later.manifest).manifest == later.manifest
    assert all((root / name).read_bytes() == original_prices[name] for name in PRICES)
    return {
        'public_fresh_install': {'game_version': VERSION, 'revision': SNAPSHOT, 'reviewed': len(baseline.reviewed_ships)},
        'simulated_reordered': {'revision': equivalent.manifest['revision'], 'reviewed': len(equivalent.reviewed_ships),
                                 'idris_conflict_holds': equivalent_holds,
                                 'gun_ownership_holds': baseline_ownership_holds,
                                 'prepared_bank_key_before': baseline_bank, 'prepared_bank_key_after': equivalent_bank},
        'simulated_description_only': {'revision': described.manifest['revision'], 'reviewed': len(described.reviewed_ships),
                                      'idris_conflict_holds': described_holds, 'finder': described_guided,
                                      'gun_ownership_holds': baseline_ownership_holds, 'player_ownership': described_ownership,
                                      'price_sources': described_prices, 'prepared_bank_key': described_bank},
        'finder': {'qualified': baseline_guided['qualified'], 'shortlist': baseline_guided['cards']},
        'reference_armor': REFERENCES,
        'simulated_idris_station_hold': {'reason': station_hold, 'mismatch': station_dispute,
                                         'other_idris_holds': remaining_holds},
        'simulated_identity_hold': {'reason': identity_hold, 'review': identity_review},
        'simulated_schema_hold': schema_hold,
        'simulated_channel_hold': channel_hold,
        'simulated_f8c_station_change': {'revision': changed_f8c.manifest['revision'], 'ownership_hold': F8C_HOLD,
                                         'unchanged_ownership_holds': len(baseline_ownership_holds),
                                         'idris_conflict_holds': f8c_idris_holds, 'player_ownership': f8c_ownership},
        'simulated_later_live': {'label': LATER, 'revision': later.manifest['revision'],
                                 'reviewed': len(later.reviewed_ships), 'review': later_review,
                                 'idris_conflict_holds': later_holds, 'finder': later_finder,
                                 'gun_ownership_holds': later_ownership_holds, 'player_ownership': later_ownership,
                                 'prepared_bank_key': later_bank},
        'rollback': {'revision': SNAPSHOT, 'saved_ship': SHIP, 'exact_saved_replay': True, 'price_caches_unchanged': True},
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('seed', type=Path, help='Read-only reviewed 4.10.3 data folder with its staging and price caches')
    parser.add_argument('--carrier-only', action='store_true', help='Verify the paired public exports and changed geometry without Node')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='citizensolver-finder-updates-') as temporary:
        receipt = verify_carriers(args.seed, Path(temporary)) if args.carrier_only else verify(args.seed, Path(temporary))
    print(json.dumps(receipt, indent=2))
