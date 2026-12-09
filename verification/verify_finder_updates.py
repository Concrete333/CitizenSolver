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
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from verify_patch_migration import assert_exact, checkpoint, read, run_guided, spec
from citizensolver import catalogue, updates
from citizensolver.comparison import replay
from citizensolver.engine import ShipModel
from citizensolver.equipment import read_equipment
from citizensolver.market import read_market
from citizensolver.precompute import identity, stock_generation, stock_index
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
SHIP = 'AEGS_Avenger_Titan'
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


def correct_later_fixture(ships):
    # This is a modeled, self-consistent future export. These summaries do not
    # resolve the real pinned Idris-P disagreement or establish in-game control.
    for name in IDRIS_P_CONFLICTS:
        ships[name]['Weaponry']['FixedWeapons'] = {
            'Weapons': [{'ClassName': 'APAR_BallisticGatling_S4'} for _ in range(8)]
        }
    ships[RETIRED].update(ClassName=ADDED, UUID='00000000-0000-4000-8000-000000000002')


def check_references(current):
    targets = current.reference_targets
    assert {band: target['id'] if target else None for band, target in targets.items()} == REFERENCES, targets


def check_guided(export, folder):
    market = read_market(folder, catalogue=export)
    guided, _ = run_guided(export, market, folder)
    cards = guided['cards']
    assert [card['id'] for card in cards] == ['ARGO_RAFT', 'CRUS_Spirit_C1', 'MISC_Freelancer'], cards
    assert [card['price'] for card in cards] == [3366560, 3118500, 2962580], cards
    assert len(cards[1]['reference_dps']) == len(REFERENCES) and all(value > 0 for value in cards[1]['reference_dps'])
    return guided


def check_later_finder(current, folder):
    market = read_market(folder, catalogue=current)
    meteor = market['ships']['rsi_meteor']
    buccaneer = market['ships']['drak_buccaneer']
    assert meteor['price_source'] == 'FleetYards' and meteor['auec'] == 4309200, meteor
    assert not meteor.get('uex_identity'), meteor
    assert buccaneer['price_source'] == 'UEX' and buccaneer['auec'] == 1580040, buccaneer
    assert buccaneer['uex_identity']['uuid'] == current.ships['DRAK_Buccaneer']['UUID']
    excluded = ('DRAK_Caterpillar_Boarded_ShatteredBlade', 'RSI_Galaxy_TEMP_Cargo', ADDED)
    reasons = {name: exclusion(current, current.ships[name], market['ships'].get(name.casefold(), {}))
               for name in excluded}
    assert reasons[excluded[0]].startswith('Hidden by ship review:'), reasons
    assert reasons[excluded[1]].startswith('No recorded acquisition route'), reasons
    assert reasons[ADDED] == 'Ship identity/acquisition unreviewed for this build', reasons
    request = """
const {stock, market} = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const Ranking = require('./citizensolver/static/ranking');
const Finder = require('./citizensolver/static/session');
const result = Finder.rank({...Ranking.decode(stock), market}, {max_auec: 5000000, require_ingame: true,
    search: {}}, {who: 'alone', length: 'hour', activities: ['hauling']});
process.stdout.write(JSON.stringify({qualified: result.ships_qualified, shortlist: result.results.map(row =>
    [row.ship.id, row.market.auec])}));
"""
    result = subprocess.run(['node', '-e', request], input=json.dumps({'stock': stock_index(current, market), 'market': market}),
                            capture_output=True, text=True, encoding='utf-8', check=True, timeout=30)
    guided = json.loads(result.stdout)
    assert guided['qualified'] > 0 and len(guided['shortlist']) >= 2, guided
    assert all(0 < price <= 5000000 for _, price in guided['shortlist']), guided
    return {**guided, 'meteor_seller': meteor['price_source'], 'buccaneer_seller': buccaneer['price_source'],
            'exclusions': reasons}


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
    assert combat_hold(baseline, 'AEGS_Idris_P')
    facts = load_facts()
    redeemer_controls = recorded(baseline, 'AEGS_Redeemer', facts)['crew_guns']
    assert VERSION in redeemer_controls['game_versions']
    baseline_manifest = (root / 'manifest.json').read_bytes()
    for name in PRICES:
        shutil.copyfile(seed / name, root / name)
    original_prices = {name: (root / name).read_bytes() for name in PRICES}
    baseline_guided = check_guided(baseline, root)
    original_fit = ShipModel(baseline, baseline.ship(SHIP)).evaluate()
    saved_path = root / 'saved-build.json'
    catalogue.write_json(saved_path, spec(original_fit, baseline.manifest))
    archived_save = saved_path.read_bytes()

    def assert_saved(catalog):
        assert saved_path.read_bytes() == archived_save
        assert_exact(original_fit, replay(catalog, read(saved_path)))

    assert_saved(baseline)

    checkpoint('Simulated equivalent LIVE re-export, same game build and new SHA')
    result = update(root, source, REEXPORTED)
    assert result['state'] == 'activated', result['message']
    equivalent = catalogue.Catalogue(root)
    assert equivalent.manifest['source_revision'] == REEXPORTED
    assert equivalent.manifest['revision'] != SNAPSHOT
    baseline_bank = identity(baseline, read_market(root, catalogue=baseline), read_equipment(root))
    equivalent_bank = identity(equivalent, read_market(root, catalogue=equivalent), read_equipment(root))
    assert baseline_bank != equivalent_bank and stock_generation(baseline) != stock_generation(equivalent)
    assert equivalent.reviewed_ships == baseline.reviewed_ships
    assert len(equivalent.turret_mounts) == len(baseline.turret_mounts) == 76
    assert combat_hold(equivalent, 'AEGS_Idris_P') == combat_hold(baseline, 'AEGS_Idris_P')
    assert recorded(equivalent, 'AEGS_Redeemer', facts)['crew_guns'] == redeemer_controls
    check_references(equivalent)
    assert check_guided(equivalent, root) == baseline_guided
    equivalent_fit = ShipModel(equivalent, equivalent.ship(SHIP)).evaluate()
    equivalent_spec = spec(equivalent_fit, equivalent.manifest)
    assert_exact(original_fit, equivalent_fit)

    active_manifest = (root / 'manifest.json').read_bytes()
    rollback_manifest = (root / 'previous-manifest.json').read_bytes()
    assert read(root / 'previous-manifest.json')['revision'] == SNAPSHOT

    def assert_retained():
        assert (root / 'manifest.json').read_bytes() == active_manifest
        assert (root / 'previous-manifest.json').read_bytes() == rollback_manifest
        assert all((root / name).read_bytes() == original_prices[name] for name in PRICES)
        current = catalogue.Catalogue(root)
        assert_exact(equivalent_fit, replay(current, equivalent_spec))
        assert_saved(catalogue.Catalogue(root / SNAPSHOT, manifest=baseline.manifest))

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

    checkpoint('Simulated compatible later LIVE series with one addition and one retirement')
    corrected = edited_ships(source, correct_later_fixture)
    result = update(root, source, COMPATIBLE, LATER, ships=corrected)
    assert result['state'] == 'activated', result['message']
    later = catalogue.Catalogue(root)
    assert later.manifest['game_version'] == LATER
    assert len(later.reviewed_ships) == 281 and ADDED not in later.reviewed_ships
    assert 'pilot_remote_mounts' not in later.reviewed_ships['ANVL_Arrow']
    assert 'crew_guns' not in recorded(later, 'AEGS_Redeemer', facts)
    assert combat_hold(later, 'AEGS_Idris_P') is None
    check_references(later)
    assert not later.manifest['validation']['export_checks']['unexplained_counts']
    later_review = result['identity_review']
    assert later_review['added_ship_ids'] == [ADDED], later_review
    assert later_review['retired_ship_ids'] == [RETIRED], later_review
    assert not later_review['changed_ship_identities']
    assert all((root / name).read_bytes() == original_prices[name] for name in PRICES)
    assert_saved(catalogue.Catalogue(root / SNAPSHOT, manifest=baseline.manifest))
    later_finder = check_later_finder(later, root)

    checkpoint('Roll back the prior manifest, then restore the pinned manifest and replay its original saved build')
    previous = read(root / 'previous-manifest.json')
    assert previous['revision'] == equivalent.manifest['revision']
    catalogue.write_bytes(root / 'manifest.json', (root / 'previous-manifest.json').read_bytes())
    assert_exact(equivalent_fit, replay(catalogue.Catalogue(root), equivalent_spec))
    catalogue.write_bytes(root / 'manifest.json', baseline_manifest)
    restored = catalogue.Catalogue(root)
    assert_saved(restored)
    check_references(restored)
    assert read_market(root, catalogue=restored)['ships']['rsi_meteor']['price_source'] == 'UEX'
    assert catalogue.Catalogue(root / later.manifest['revision'], manifest=later.manifest).manifest == later.manifest
    assert all((root / name).read_bytes() == original_prices[name] for name in PRICES)
    return {
        'public_fresh_install': {'game_version': VERSION, 'revision': SNAPSHOT, 'reviewed': len(baseline.reviewed_ships)},
        'simulated_equivalent': {'revision': equivalent.manifest['revision'], 'reviewed': len(equivalent.reviewed_ships),
                                 'idris_conflict_holds': len(equivalent.manifest['validation']['export_checks']['reviewed_disagreements']),
                                 'prepared_bank_key_before': baseline_bank, 'prepared_bank_key_after': equivalent_bank},
        'finder': {'qualified': baseline_guided['qualified'], 'shortlist': baseline_guided['cards']},
        'reference_armor': REFERENCES,
        'simulated_identity_hold': {'reason': identity_hold, 'review': identity_review},
        'simulated_schema_hold': schema_hold,
        'simulated_channel_hold': channel_hold,
        'simulated_later_live': {'label': LATER, 'revision': later.manifest['revision'],
                                 'reviewed': len(later.reviewed_ships), 'review': later_review, 'finder': later_finder},
        'rollback': {'revision': SNAPSHOT, 'saved_ship': SHIP, 'exact_saved_replay': True, 'price_caches_unchanged': True},
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('seed', type=Path, help='Read-only reviewed 4.10.3 data folder with its staging and price caches')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='citizensolver-finder-updates-') as temporary:
        receipt = verify(args.seed, Path(temporary))
    print(json.dumps(receipt, indent=2))
