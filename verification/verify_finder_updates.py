"""Exercise the normal Finder updater offline against the reviewed 4.10.3 export.

Run from the repository root with Python and Node. Pass the read-only data
folder containing the pinned snapshot, its updater staging responses and price
caches. Discovery and download responses are supplied from that seed. Every
candidate beyond the pinned public export is simulated.
"""
import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from verify_patch_migration import assert_exact, checkpoint, read, run_guided, spec
from citizensolver import catalogue, updates
from citizensolver.comparison import replay
from citizensolver.engine import ShipModel
from citizensolver.equipment import read_equipment
from citizensolver.gun_ownership import review_key
from citizensolver.market import read_market
from citizensolver.precompute import identity, stock_generation
from citizensolver.ship_facts import load_facts, recorded
from citizensolver.ship_roster import exclusion
from citizensolver.validation import IDRIS_P_CONFLICTS, combat_hold


SNAPSHOT = '67ba5ef30b0a2fca4293af2b8d236df9be7371a2'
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
SHIP = 'AEGS_Avenger_Titan'
IDRIS = 'AEGS_Idris_P'
IDRIS_STATION = 'hardpoint_front_left_turret'
REPLACEMENT_UUID = '00000000-0000-4000-8000-000000000001'
RETIRED = 'VNCL_Mauler'
ADDED = 'TEST_Finder_Update_Simulated'
REFERENCES = {'small': 'AEGS_Avenger_Stalker', 'medium': 'ARGO_MOLE', 'large': 'DRAK_Ironclad_Assault'}
PRICES = ('market.json', 'equipment-market.json')
COMMITS = f'https://api.github.com/repos/{catalogue.SOURCE}/commits/'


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


def later_fixture(ships):
    ships[RETIRED].update(ClassName=ADDED, UUID='00000000-0000-4000-8000-000000000002')


def change_idris_station(ships):
    # Move one gun station without changing the weapon tally or pilot flags.
    turret = next(port for port in ships[IDRIS]['Loadout'] if port['HardpointName'] == IDRIS_STATION)
    station = IDRIS_STATION + '_simulated'
    turret.update(HardpointName=station, PartName=station)
    for port, _ in catalogue.walk_ports([turret]):
        port['Path'][0] = station


def check_references(current):
    targets = current.reference_targets
    assert {band: target['id'] if target else None for band, target in targets.items()} == REFERENCES, targets


def check_guided(current, market, folder):
    guided, _ = run_guided(current, market, folder)
    cards = guided['cards']
    middle, price = ('MISC_Freelancer_MAX', 4039880) if review_key(current) else ('CRUS_Spirit_C1', 3118500)
    assert [card['id'] for card in cards] == ['ARGO_RAFT', middle, 'MISC_Freelancer'], cards
    assert [card['price'] for card in cards] == [3366560, price, 2962580], cards
    reference = cards[1]['reference_dps']
    assert len(reference) == len(REFERENCES) and all(value is not None for value in reference) and any(value > 0 for value in reference)
    return guided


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
    assert reasons[ADDED] == 'Ship identity/acquisition unreviewed for this build', reasons
    return {**check_guided(current, market, folder), **check_projected_prices(current, market), 'exclusions': reasons}


def update(folder, source, revision=PINNED, build=VERSION, ships=None, *, no_download=False):
    with patch.object(catalogue, 'get_bytes', exporter(source, revision, build, ships, no_download=no_download)):
        return updates.check_updates(folder, force=True)


def verify(seed, root):
    original_manifest = read(seed / 'manifest.json')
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
    facts = load_facts()
    redeemer_controls = recorded(baseline, 'AEGS_Redeemer', facts)['crew_guns']
    assert VERSION in redeemer_controls['game_versions']
    baseline_manifest = (root / 'manifest.json').read_bytes()
    for name in PRICES:
        shutil.copyfile(seed / name, root / name)
    original_prices = {name: (root / name).read_bytes() for name in PRICES}
    equipment = read_equipment(root)
    baseline_market = read_market(root, catalogue=baseline)
    baseline_bank = identity(baseline, baseline_market, equipment)
    baseline_guided = check_guided(baseline, baseline_market, root)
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
    assert len(equivalent.turret_mounts) == len(baseline.turret_mounts) == 76
    equivalent_holds = check_idris_holds(equivalent.manifest['validation'])
    assert all(combat_hold(equivalent, name) == combat_hold(baseline, name) for name in equivalent_holds)
    assert recorded(equivalent, 'AEGS_Redeemer', facts)['crew_guns'] == redeemer_controls
    assert equivalent_market['ships']['rsi_meteor']['price_source'] == 'UEX'
    check_references(equivalent)
    assert check_guided(equivalent, equivalent_market, root) == baseline_guided
    equivalent_fit = ShipModel(equivalent, equivalent.ship(SHIP)).evaluate()
    equivalent_spec = spec(equivalent_fit, equivalent.manifest)
    assert_exact(original_fit, equivalent_fit)

    checkpoint('Simulated description-only Avenger Titan edit with reviewed Idris stations intact')
    description = edited_ships(source, lambda ships: ships[SHIP].update(
        Description=ships[SHIP]['Description'] + ' Simulated copy edit.'))
    result = update(root, source, DESCRIPTION_ONLY, ships=description)
    assert result['state'] == 'activated', result['message']
    described = catalogue.Catalogue(root)
    assert described.manifest['source_revision'] == DESCRIPTION_ONLY
    assert len(described.reviewed_ships) == 282
    assert 'pilot_remote_mounts' not in described.reviewed_ships['ANVL_Arrow']
    assert 'crew_guns' not in recorded(described, 'AEGS_Redeemer', facts)
    described_holds = check_idris_holds(described.manifest['validation'])
    assert all(combat_hold(described, name) == combat_hold(baseline, name) for name in described_holds)
    check_references(described)
    described_market = read_market(root, catalogue=described)
    described_prices = check_projected_prices(described, described_market)
    described_guided = check_guided(described, described_market, root)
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

    checkpoint('Simulated compatible later LIVE series retaining all four Idris disputes')
    result = update(root, source, COMPATIBLE, LATER, ships=edited_ships(source, later_fixture))
    assert result['state'] == 'activated', result['message']
    later = catalogue.Catalogue(root)
    assert later.manifest['game_version'] == LATER
    assert len(later.reviewed_ships) == 281 and ADDED not in later.reviewed_ships
    assert 'pilot_remote_mounts' not in later.reviewed_ships['ANVL_Arrow']
    assert 'crew_guns' not in recorded(later, 'AEGS_Redeemer', facts)
    later_holds = check_idris_holds(later.manifest['validation'])
    assert all(combat_hold(later, name) == combat_hold(baseline, name) for name in later_holds)
    check_references(later)
    later_review = result['identity_review']
    assert later_review['added_ship_ids'] == [ADDED], later_review
    assert later_review['retired_ship_ids'] == [RETIRED], later_review
    assert not later_review['changed_ship_identities']
    assert all((root / name).read_bytes() == original_prices[name] for name in PRICES)
    assert_saved(catalogue.Catalogue(root / SNAPSHOT, manifest=baseline.manifest))
    later_market = read_market(root, catalogue=later)
    later_finder = check_later_finder(later, later_market, root)
    later_bank = identity(later, later_market, equipment)
    assert later_bank not in {baseline_bank, equivalent_bank, described_bank}

    checkpoint('Roll back the prior manifest, then restore the pinned manifest and replay its original saved build')
    previous = read(root / 'previous-manifest.json')
    assert previous['revision'] == described.manifest['revision']
    catalogue.write_bytes(root / 'manifest.json', (root / 'previous-manifest.json').read_bytes())
    restored_description = catalogue.Catalogue(root)
    assert_exact(described_fit, replay(restored_description, described_spec))
    archived_equivalent = catalogue.Catalogue(root / equivalent.manifest['revision'], manifest=equivalent.manifest)
    assert_exact(equivalent_fit, replay(archived_equivalent, equivalent_spec))
    catalogue.write_bytes(root / 'manifest.json', baseline_manifest)
    restored = catalogue.Catalogue(root)
    assert_saved(restored)
    check_references(restored)
    restored_market = read_market(root, catalogue=restored)
    assert restored_market['ships']['rsi_meteor']['price_source'] == 'UEX'
    assert identity(restored, restored_market, equipment) == baseline_bank
    assert catalogue.Catalogue(root / later.manifest['revision'], manifest=later.manifest).manifest == later.manifest
    assert all((root / name).read_bytes() == original_prices[name] for name in PRICES)
    return {
        'public_fresh_install': {'game_version': VERSION, 'revision': SNAPSHOT, 'reviewed': len(baseline.reviewed_ships)},
        'simulated_reordered': {'revision': equivalent.manifest['revision'], 'reviewed': len(equivalent.reviewed_ships),
                                 'idris_conflict_holds': equivalent_holds,
                                 'prepared_bank_key_before': baseline_bank, 'prepared_bank_key_after': equivalent_bank},
        'simulated_description_only': {'revision': described.manifest['revision'], 'reviewed': len(described.reviewed_ships),
                                      'idris_conflict_holds': described_holds, 'finder': described_guided,
                                      'price_sources': described_prices, 'prepared_bank_key': described_bank},
        'finder': {'qualified': baseline_guided['qualified'], 'shortlist': baseline_guided['cards']},
        'reference_armor': REFERENCES,
        'simulated_idris_station_hold': {'reason': station_hold, 'mismatch': station_dispute,
                                         'other_idris_holds': remaining_holds},
        'simulated_identity_hold': {'reason': identity_hold, 'review': identity_review},
        'simulated_schema_hold': schema_hold,
        'simulated_channel_hold': channel_hold,
        'simulated_later_live': {'label': LATER, 'revision': later.manifest['revision'],
                                 'reviewed': len(later.reviewed_ships), 'review': later_review,
                                 'idris_conflict_holds': later_holds, 'finder': later_finder,
                                 'prepared_bank_key': later_bank},
        'rollback': {'revision': SNAPSHOT, 'saved_ship': SHIP, 'exact_saved_replay': True, 'price_caches_unchanged': True},
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('seed', type=Path, help='Read-only reviewed 4.10.3 data folder with its staging and price caches')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='citizensolver-finder-updates-') as temporary:
        receipt = verify(args.seed, Path(temporary))
    print(json.dumps(receipt, indent=2))
