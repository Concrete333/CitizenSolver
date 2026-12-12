"""Verify the pinned 4.10.3 public migration against a read-only 4.10.2 seed.

Run from the repository root with Python and Node available. The optional
source cache holds original responses at commit.json, ships.json, ship-items.json
and items/<class>.json. With no cache the script fetches the pinned source.
Only the temporary work area receives application data.
"""
import argparse
import json
import shutil
import subprocess
import sys
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from citizensolver import catalogue, updates
from citizensolver.comparison import replay
from citizensolver.engine import MODEL_VERSION, ShipModel
from citizensolver.market import sync_market
from citizensolver.server import handler
from citizensolver.ship_facts import gun_ports
from citizensolver.validation import validate_snapshot

OLD_REVISION = '1fc283c48f620d2e43974cb99b0dfb6ac68ddb28'
TARGET = '1ee423cdec5c9667d1ce9b4f2481cdeb3e9c5dd0'
VERSION = '4.10.3-LIVE.13165946'
PTU_VERSION = '5.0.0-PTU.13340069'
COMMITS = f'https://api.github.com/repos/{catalogue.SOURCE}/commits/'
EXPORT = f'https://raw.githubusercontent.com/{catalogue.SOURCE}/{TARGET}/'
REFERENCE_DPS = [f'reference_{band}_duration_dps' for band in ('small', 'medium', 'large')]
GUIDED = """
const fs = require('node:fs');
const R = require('./citizensolver/static/ranking');
const S = require('./citizensolver/static/session');
const {stock, market} = JSON.parse(fs.readFileSync(0, 'utf8'));
const index = {...R.decode(stock), market};
const held = R.rank(index, {scope: 'ship', ship: 'AEGS_Idris_P', goal: 'damage',
    search: {equipment_mode: 'stock'}});
if (held.results.length || !held.skipped.some(row => row.reason.startsWith('Pilot gun ownership unresolved')))
    throw Error('Expected the exact Idris-P combat hold');
const budget = {max_auec: 5000000, require_ingame: true, search: {}};
const session = {who: 'alone', length: 'hour'};
const combat = S.rank(index, budget, {...session, activities: ['combat'], fight: 'small'});
if (!combat.results.length || !combat.results.every(row => row.combat_fit && row.combat_fit.score > 0))
    throw Error('A cold stock search should rank verified combat fits before upgrade preparation');
const report = S.rank(index, budget, {...session, activities: ['hauling']});
const cards = report.results.map(row => ({
    id: row.ship.id, name: row.ship.name, fit: row.id, price: row.market.auec,
    label: S.label(row, report), reasons: S.reason(row, report), metrics: row.metrics,
}));
process.stdout.write(JSON.stringify({qualified: report.ships_qualified, cards,
    combat_leader: combat.results[0].ship.id, combat_hold: held.skipped[0]}));
"""


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def checkpoint(label):
    print(label, file=sys.stderr, flush=True)


def spec(built, manifest):
    return dict(ship=built['ship']['id'], revision=manifest['revision'], model_version=MODEL_VERSION,
                equipment=built['equipment'], pips=built['power']['allocation'], mounts=built['mounts'],
                profile=built['scenario']['power_profile'], duration=built['scenario']['duration_seconds'])


def assert_exact(build, repeated):
    for key in ('equipment', 'mounts', 'power', 'metrics', 'reference_damage'):
        assert build[key] == repeated[key], key


def active_summary(manifest, report=None):
    report = report if report is not None else manifest['validation']
    return dict(version=manifest['game_version'], revision=manifest['revision'],
                source_revision=manifest.get('source_revision'), observed_at=manifest.get('observed_at'),
                downloaded_at=manifest.get('downloaded_at'), ships=report['ships'],
                supported=report['supported_stock'], feasible=report['feasible_stock'], components=report['components'],
                unknown_reference_damage=len(report['unknown_reference_damage']),
                unknown_reference_ship_ids=[row['ship'] for row in report['unknown_reference_damage']],
                reference_targets={band: {'id': row['id'], 'name': row['name']} if row else None
                                   for band, row in report['reference_targets'].items()},
                sequences=len(manifest.get('sequence_record_sha256', {})),
                export_mismatches=report['export_checks']['counts'], applicable_references=report['calibration'],
                reviewed_disagreements=[row['ship'] for row in report['export_checks'].get('reviewed_disagreements', [])],
                **{field: report[field] for field in ('reviewed_removed_ids', 'lost_supported_ids', 'added_ship_ids')
                   if field in report})


def changed_pilot_controls(old, current):
    def fitted(catalogue, ship):
        keys = {}
        for path, operator in gun_ports(catalogue, ship):
            if all(port.get('ClassName') for port in path):
                key = tuple((port['HardpointName'], port['ClassName'], port.get('UUID')) for port in path)
                keys[key] = operator
        return keys

    changed = {}
    for name, review in sorted(current.reviewed_ships.items()):
        if review.get('status') not in {'player', 'variant'} or name not in old.reviewed_ships:
            continue
        before = fitted(old, old.ships[name])
        after = fitted(current, current.ships[name])
        ports = [path[0][0] for path in before.keys() & after.keys()
                 if before[path] == 'pilot' and after[path] in {'crew', 'remote'}]
        if ports:
            changed[name] = sorted(ports)
    return changed


def run_guided(current, market, folder):
    app = ThreadingHTTPServer(('127.0.0.1', 0), handler(current, market, folder, preview=True))

    def request(path, body=None):
        payload = json.dumps(body).encode() if body is not None else None
        req = Request(f'http://127.0.0.1:{app.server_port}{path}', data=payload,
                      headers={'Content-Type': 'application/json'})
        with urlopen(req, timeout=30) as response:
            return json.load(response)

    with app:
        thread = Thread(target=app.serve_forever, daemon=True)
        thread.start()
        try:
            options = request('/api/options')
            stock = request('/stock.json')
            assert options['data']['revision'] == stock['data']['revision'] == current.manifest['revision']
            result = subprocess.run(['node', '-e', GUIDED], text=True, encoding='utf-8', check=True,
                                    timeout=30, input=json.dumps({'stock': stock, 'market': options['market']}),
                                    stdout=subprocess.PIPE)
            report = json.loads(result.stdout)
            cards = report['cards']
            assert report['qualified'] >= len(cards) >= 2
            assert all(card['reasons'] and 0 < card['price'] <= 5000000 for card in cards)
            chosen = cards[0]
            query = urlencode({'generation': stock['generation'], 'ship': chosen['id']})
            detail = request('/api/stock-detail?' + query)
            built = detail['baseline'] if chosen['fit'] == 'facts' else detail['builds'][chosen['fit']]
            saved = spec(built, current.manifest)
            assert_exact(built, request('/api/replay', saved))
            for card in cards:
                assert card['metrics']['cargo_scu'] > 0
                if card['fit'] == 'facts':
                    params = urlencode({'generation': stock['generation'], 'ship': card['id']})
                    factory = detail if card is chosen else request('/api/stock-detail?' + params)
                    measures = factory['baseline']['metrics']
                else:
                    measures = card['metrics']
                card['reference_dps'] = [measures[field] for field in REFERENCE_DPS]
                assert all(value is not None for value in card['reference_dps']), card['id']
                del card['metrics']
            return report, {'ship': chosen['id'], 'fit': chosen['fit'], 'revision': saved['revision'],
                            'equipment_ports': len(saved['equipment']), 'pips': saved['pips']}
        finally:
            app.shutdown()
            thread.join()


def verify(seed, cache, root):
    fetch = catalogue.get_bytes

    def pinned(url):
        relative = 'commit.json' if url.startswith(COMMITS) else url.removeprefix(EXPORT)
        if cache and (url.startswith(COMMITS) or url.startswith(EXPORT)):
            path = cache / relative
            if path.is_file():
                return path.read_bytes()
            if path.suffix == '.json' and path.with_suffix('.404').exists():
                raise HTTPError(url, 404, 'Not found', None, None)
        return fetch(COMMITS + TARGET if url == COMMITS + 'master' else url)

    commit = json.loads(pinned(COMMITS + TARGET))
    assert commit['sha'] == TARGET and commit['commit']['message'].splitlines()[0] == VERSION
    assert catalogue.DEFAULT_REVISION == TARGET and catalogue.DEFAULT_VERSION == VERSION
    live = root / 'LIVE'
    live.mkdir()
    base = seed / OLD_REVISION
    shutil.copytree(base, live / OLD_REVISION)
    shutil.copyfile(base / 'manifest.json', live / 'manifest.json')
    for filename in ('market.json', 'equipment-market.json'):
        shutil.copyfile(seed / filename, live / filename)
    original = (live / 'manifest.json').read_bytes()
    old = catalogue.Catalogue(live)
    assert old.manifest['game_version'] == '4.10.2-LIVE.12913470'
    old_build = ShipModel(old, old.ship('RSI_Meteor')).evaluate()
    old_spec = spec(old_build, old.manifest)
    catalogue.write_json(root / 'saved-build.json', old_spec)
    old_market = read(live / 'market.json')
    assert old_market['identity_revision'] == OLD_REVISION
    assert_exact(old_build, replay(old, old_spec))
    result = {'baseline': dict(turret_mounts=len(old.turret_mounts),
                               **active_summary(old.manifest, validate_snapshot(old)))}

    checkpoint('Refusing an empty public export and a PTU candidate against LIVE')
    with patch.object(catalogue, 'get_bytes', lambda url: b'[]' if url == EXPORT + 'ships.json' else pinned(url)):
        rejected = updates.check_updates(live, force=True)
    assert rejected['state'] == 'held' and 'empty' in rejected['message'].lower(), rejected['message']
    assert (live / 'manifest.json').read_bytes() == original
    assert_exact(old_build, replay(catalogue.Catalogue(live), old_spec))
    result['rejected_candidate'] = rejected['message']

    # The label was observed in the installed PTU manifest. Inject discovery
    # metadata to check the channel guard without representing LIVE bytes as PTU.
    ptu_discovery = {**commit, 'sha': 'f' * 40, 'commit': {**commit['commit'], 'message': PTU_VERSION}}
    with patch.object(updates, 'get_json', return_value=ptu_discovery):
        with patch.object(catalogue, 'get_bytes', side_effect=AssertionError('Cross-channel download attempted')):
            held = updates.check_updates(live, force=True)
    assert held['state'] == 'held' and (live / 'manifest.json').read_bytes() == original
    ptu = root / 'PTU'
    ptu.mkdir()
    with patch.object(catalogue, 'get_bytes', side_effect=AssertionError('Cross-channel download attempted')):
        try:
            catalogue.sync(ptu, TARGET, VERSION, channel='PTU')
        except ValueError as exc:
            assert 'channel' in str(exc).lower()
        else:
            raise AssertionError('A LIVE export was accepted into the PTU folder')
    assert not (ptu / 'manifest.json').exists()
    result['channel_guard'] = held['message']

    checkpoint('Activating the pinned release on the existing LIVE installation')
    with patch.object(catalogue, 'get_bytes', pinned):
        status = updates.check_updates(live, force=True)
    assert status['state'] == 'activated', status['message']
    current = catalogue.Catalogue(live)
    revision = current.manifest['revision']
    assert current.manifest['source_revision'] == TARGET and current.manifest['game_version'] == VERSION
    result['migration'] = dict(turret_mounts=len(current.turret_mounts), **active_summary(current.manifest))
    assert len(old.reviewed_ships.keys() & current.reviewed_ships.keys()) == 275
    assert len(result['migration']['reviewed_removed_ids']) == 6
    assert len(result['migration']['added_ship_ids']) == 7
    assert not result['migration']['lost_supported_ids']
    assert len(result['migration']['reviewed_disagreements']) == 4
    assert current.manifest['validation']['export_checks']['unexplained_counts'] == {}
    assert len(current.turret_mounts) == 76
    for ship_id, count in {'ANVL_Arrow':4, 'ANVL_Hornet_F7A_Mk2':6, 'ANVL_Hornet_F7CM_Mk2':6,
                           'AEGS_Redeemer':4, 'ANVL_Liberator':2, 'RSI_Galaxy':6,
                           'RSI_Galaxy_TEMP_Cargo':6, 'RSI_Galaxy_TEMP_Medical':6}.items():
        assert len(ShipModel(current, current.ships[ship_id]).pilot_ports) == count, ship_id
    result['changed_pilot_controls'] = changed_pilot_controls(old, current)
    assert all(result['migration']['reference_targets'].values())
    assert result['migration']['unknown_reference_damage'] < result['migration']['supported']
    old_spec = read(root / 'saved-build.json')
    try:
        replay(current, old_spec)
    except ValueError as exc:
        assert 'version differs' in str(exc).lower()
    else:
        raise AssertionError('A previous-version spec was accepted against the new release')

    checkpoint('Refreshing real seller reports and exercising the guided stock flow')
    market = sync_market(live)
    records = market['ships']
    assert market['identity_revision'] == revision
    for key, expected_id, expected_name in (
            ('rsi_meteor', 263, 'RSI Meteor'), ('drak_buccaneer', 34, 'Drake Buccaneer'),
            ('crus_starfighter_inferno', 17, 'Crusader Ares Star Fighter Inferno')):
        record = records[key]
        identity = record['uex_identity']
        assert (identity['id'], identity['name']) == (expected_id, expected_name)
        assert record['price_source'] == 'UEX' and record['auec'] == min(row['price'] for row in record['locations'])
    assert records['drak_buccaneer']['uex_identity']['uuid'] == current.ships['DRAK_Buccaneer']['UUID']
    assert 'uex_identity' not in records.get('rsi_zeus_cl_collector_indust', {})
    target_rows = [records.get(key.casefold(), {}) for key, ship in current.ships.items() if ship.get('IsSpaceship')]
    result['price_refresh'] = {'downloaded_at': market['downloaded_at'], 'identity_revision': revision,
                               'purchases': sum(bool(row.get('auec')) for row in target_rows),
                               'rentals': sum(bool(row.get('rental_auec_per_day')) for row in target_rows),
                               'checked': {key: {field: records[key].get(field) for field in
                                                 ('auec', 'rental_auec_per_day', 'price_source', 'uex_identity')}
                                           for key in ('rsi_meteor', 'drak_buccaneer', 'rsi_zeus_cl',
                                                       'crus_starfighter_inferno')}}
    result['guided_shortlist'], result['target_replay'] = run_guided(current, market, live)

    checkpoint('Opening clean folders through discovery and through the pinned fallback')
    for folder, unavailable in ((root / 'fresh', False), (root / 'fallback', True)):
        def discovery(url):
            if unavailable and url == COMMITS + 'master':
                raise OSError('Simulated discovery outage')
            return pinned(url)
        with patch.object(catalogue, 'get_bytes', discovery):
            clean = updates.ensure_data(folder)
        clean_status = updates.read_status(folder)
        assert clean_status['state'] == ('fallback' if unavailable else 'activated'), clean_status['message']
        assert clean.manifest['revision'] == revision and clean.manifest['source_revision'] == TARGET
        assert clean.manifest['observed_at'] == commit['commit']['committer']['date']
        result[folder.name] = dict(state=clean_status['state'], turret_mounts=len(clean.turret_mounts),
                                   **active_summary(clean.manifest))

    checkpoint('Restoring and replaying the checked archived snapshot')
    previous = read(live / 'previous-manifest.json')
    assert previous['revision'] == OLD_REVISION
    archived = catalogue.Catalogue(live / OLD_REVISION, manifest=previous)
    assert_exact(old_build, replay(archived, old_spec))
    catalogue.write_json(live / 'manifest.json', previous)
    catalogue.write_json(live / 'market.json', old_market)
    rolled_back = catalogue.Catalogue(live)
    assert rolled_back.manifest == old.manifest
    assert_exact(old_build, replay(rolled_back, old_spec))
    assert catalogue.Catalogue(live / revision, manifest=current.manifest).manifest == current.manifest
    result['rollback'] = {'revision': OLD_REVISION, 'replayed_ship': old_spec['ship'],
                          'exact_equipment_pips_and_metrics': True, 'newer_snapshot_preserved': revision,
                          'market_revision': read(live / 'market.json')['identity_revision']}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('seed', type=Path, help='Read-only data folder containing the original snapshot and price caches')
    parser.add_argument('--source-cache', type=Path, help='Optional original HTTP responses from the pinned commit')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='citizensolver-patch-demo-') as temporary:
        receipt = verify(args.seed, args.source_cache, Path(temporary))
    print(json.dumps(receipt, indent=2))
