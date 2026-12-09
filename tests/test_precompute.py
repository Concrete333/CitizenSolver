import copy
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from threading import Event, Thread
from types import SimpleNamespace
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from citizensolver import fight, fight_loadouts
from citizensolver.engine import MODEL_VERSION, ShipModel
from citizensolver.optimizer import Search, optimize, meets, score
from citizensolver.precompute import (PreparationStopped, build_ship, compact_write, compile_catalogue, descriptor,
                                      digest, export_site, identity, encode_index, options_payload, read_fight,
                                      stock_index, RECIPES)
from citizensolver.server import handler, serve
from citizensolver.workbench import OBJECTIVES
from tests.helpers import fixture, market_fixture
from tests.precomputed_oracle import reference_rank, projection


class Precompute(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.catalogue = fixture(self.root)
        self.ship = self.catalogue.ship('TEST_Ship')
        self.ship.update(Cargo=6, Health=1000, Size=2)
        self.market = market_fixture(self.catalogue)
        self.equipment = {'items': {}, 'downloaded_at': '2026-11-13'}

    def compile(self):
        index = compile_catalogue(self.catalogue, self.market, self.equipment, self.root)
        directory = self.root / 'precomputed' / index['generation']
        return index, {e['ship']['id']: json.loads((directory / e['file']).read_text(encoding='utf-8')) for e in index['ships']}

    def test_owned_picker_reports_stock_mining_equipment_before_a_search(self):
        self.ship['Role'] = 'Starter / Light Mining'
        self.ship['Loadout'].extend([
            {'ClassName':'stock_laser', 'Type':'WeaponMining.Gun', 'Name':'Fixture mining laser'},
            {'ClassName':'stock_pod', 'Type':'Container.Cargo', 'Name':'Fixture ore pod'},
            {'ClassName':'stock_pod_Collapsed', 'Type':'Container.Cargo', 'Name':'Fixture ore pod collapsed'},
        ])
        for local_api in (True, False):
            options = options_payload(self.catalogue, self.market, self.equipment, {},
                                      local_api=local_api)
            self.assertEqual(options['ships'][0]['role_facts'], ['Fixture mining laser', 'Fixture ore pod'])

    def test_exact_equipment_and_power_replay_unchanged_and_completed_cache_reused(self):
        index, details = self.compile()
        self.assertTrue(descriptor(self.catalogue, self.market, self.equipment, self.root)['ready'])
        for build in details['TEST_Ship']['builds'].values():
            replay = ShipModel(self.catalogue, self.ship).evaluate(build['swaps'], pips=build['power']['allocation'],
                duration=120, full_flight_power=True)
            self.assertEqual(replay['metrics'], build['metrics'])
            self.assertEqual(json.loads(json.dumps(replay['power'])), build['power'])
            self.assertTrue(replay['feasible'])
        with patch('citizensolver.precompute.optimize', side_effect=AssertionError('Cache must not solve again')):
            self.assertEqual(self.compile()[0], json.loads(json.dumps(index)))

    def test_failed_generation_is_not_activated_and_resumes_completed_ships(self):
        other = copy.deepcopy(self.ship)
        other.update(ClassName='OTHER', Name='Another ship')
        self.catalogue.ships['OTHER'] = other
        self.market = market_fixture(self.catalogue)
        from citizensolver.precompute import build_ship
        with patch('citizensolver.precompute.build_ship', side_effect=[build_ship(self.catalogue, other, self.market, self.equipment), OSError('interrupted')]), self.assertRaises(OSError):
            self.compile()
        self.assertFalse(descriptor(self.catalogue, self.market, self.equipment, self.root)['ready'])
        with patch('citizensolver.precompute.build_ship', wraps=build_ship) as build:
            index, _ = self.compile()
            self.assertEqual(build.call_count, 1)
            self.assertEqual(len(index['ships']), 2)

    def test_inputs_invalidate_cache_and_static_export_has_no_backend_requirement(self):
        index, _ = self.compile()
        original = identity(self.catalogue, self.market, self.equipment)
        with patch('citizensolver.precompute.MODEL_VERSION', 'new-model'):
            self.assertNotEqual(identity(self.catalogue, self.market, self.equipment), original)
        for value, key in [(self.catalogue.manifest,'revision')]:
            previous = value.get(key)
            value[key] = 'changed'
            self.assertFalse(descriptor(self.catalogue, self.market, self.equipment, self.root)['ready'])
            value[key] = previous
            if previous is None:
                del value[key]
        site = self.root / 'site'
        export_site(self.catalogue, self.market, self.equipment, index, self.root, site)
        options = json.loads((site / 'options.json').read_text(encoding='utf-8'))
        self.assertFalse(options['local_api'])
        self.assertEqual(options['model_version'], MODEL_VERSION)
        self.assertTrue((site / options['precomputed']['url'].lstrip('/')).exists())
        self.assertTrue((site / 'ranking.js').exists())
        stock = json.loads((site / 'stock.json').read_text(encoding='utf-8'))
        self.assertEqual(stock['generation'], index['generation'])
        self.assertFalse(stock['dynamic'])

    def test_combat_rule_changes_expire_the_fight_measure_and_build_bank(self):
        with patch.object(fight, 'SCHEMA', fight.SCHEMA - 1), patch.object(fight_loadouts, 'VERSION', fight_loadouts.VERSION - 1):
            previous, _ = self.compile()
        directory = self.root / 'precomputed' / previous['generation']
        self.assertEqual(previous['model_version'], MODEL_VERSION)
        self.assertIsNone(read_fight(self.root, self.catalogue, self.equipment))
        self.assertFalse(descriptor(self.catalogue, self.market, self.equipment, self.root)['ready'])
        fresh, _ = self.compile()
        self.assertNotEqual(fresh['generation'], previous['generation'])
        self.assertEqual(read_fight(self.root, self.catalogue, self.equipment)['fight_schema'], fight.SCHEMA)
        self.assertEqual(descriptor(self.catalogue, self.market, self.equipment, self.root)['generation'], fresh['generation'])
        self.assertTrue((directory / 'index.json').exists())

    def test_cold_stock_document_and_detail_work_without_a_precomputed_bank(self):
        self.ship['Role'] = 'Light Fighter'
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.catalogue, self.market, self.root))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f'http://127.0.0.1:{server.server_port}'
            with patch('citizensolver.server.compile_catalogue', side_effect=AssertionError('Stock cannot require a bank')):
                with urlopen(base + '/stock.json', timeout=5) as response:
                    stock = json.load(response)
                self.assertTrue(stock['dynamic'])
                entry = stock['ships'][0]
                self.assertEqual(entry['ship']['id'], 'TEST_Ship')
                self.assertTrue(entry['candidates'])
                url = base + '/api/stock-detail?ship=TEST_Ship&generation=' + stock['generation']
                with urlopen(url, timeout=5) as response:
                    detail = json.load(response)
                self.assertIn(entry['candidates'][0]['id'], detail['builds'])
            self.assertFalse((self.root / 'precomputed').exists())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(5)

    def test_fight_measure_is_kept_beside_the_builds_and_reaches_find_a_ship(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.catalogue, self.market, self.root))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        stock = lambda: json.load(urlopen(f'http://127.0.0.1:{server.server_port}/stock.json', timeout=5))['ships'][0]['ship']
        try:
            self.assertNotIn('fight', stock(), 'Until it is worked out, stock ships have no fight rating')
            self.compile()
            path = self.root / 'precomputed' / 'fight.json'
            kept = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual((kept['revision'], kept['model_version']), (self.catalogue.manifest['revision'], MODEL_VERSION))
            stamp = path.stat().st_mtime_ns
            with patch('citizensolver.fight.measure', side_effect=AssertionError('Unchanged inputs reuse the kept measure')):
                self.compile()
            self.assertEqual(path.stat().st_mtime_ns, stamp)
            row = {'band': 2, 'place': 1, 'why': 'Few fighters can turn inside it.'}
            kept['ships'] = {'TEST_Ship': {'players': {'good': True, 'rows': [row, None, None]}}}
            compact_write(path, kept)
            stamp = path.stat()
            self.assertEqual(stock()['fight']['players']['rows'][0], row, 'A newly kept measure reaches the next page load')
            kept['model_version'] = 'an older model'
            compact_write(path, kept)
            os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
            self.assertIsNone(read_fight(self.root, self.catalogue, self.equipment))
            self.assertNotIn('fight', stock())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(5)

    def test_gun_listing_refresh_expires_fight_ratings_in_server_and_export(self):
        self.catalogue.items['cannon']['UUID'] = 'cannon-uuid'
        self.equipment['items']['cannon-uuid'] = {'offers': [{'price': 20, 'shop': 'Test shop'}]}
        compact_write(self.root / 'equipment-market.json', self.equipment)
        index, _ = self.compile()
        fight_path = self.root / 'precomputed' / 'fight.json'
        kept = json.loads(fight_path.read_bytes())
        kept['ships'] = {'TEST_Ship': {'players': {'rows': [{'band': 1, 'place': 1}]}}}
        compact_write(fight_path, kept)
        repriced = copy.deepcopy(self.equipment)
        repriced['downloaded_at'] = '2026-11-14'
        repriced['items']['cannon-uuid']['offers'][0]['price'] = 40
        withdrawn = {'items': {}, 'downloaded_at': '2026-11-15'}
        self.assertEqual(read_fight(self.root, self.catalogue, repriced)['key'], kept['key'])
        self.assertIsNone(read_fight(self.root, self.catalogue, withdrawn))
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.catalogue, self.market, self.root))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f'http://127.0.0.1:{server.server_port}'
        refresh = Request(base + '/api/equipment/refresh', data=b'{}', headers={'Content-Type': 'application/json'})

        def get(path):
            with urlopen(base + path, timeout=5) as response:
                return json.load(response)

        prepared = Event()
        try:
            with patch('citizensolver.server.sync_equipment', side_effect=[repriced, withdrawn]), \
                 patch('citizensolver.server.compile_catalogue', side_effect=lambda *a, **kw: prepared.set()), \
                 patch('citizensolver.server.stock_index', wraps=stock_index) as stock:
                ready = get('/stock.json')
                self.assertEqual((ready['fight_ready'], ready['fight_key']), (True, kept['key']))
                for equipment, expected in [(repriced, kept['key']), (withdrawn, None)]:
                    prepared.clear()
                    with urlopen(refresh, timeout=5) as response:
                        self.assertEqual(response.status, 202)
                    self.assertTrue(prepared.wait(5))
                    options = get('/options.json')
                    self.assertEqual(options['equipment']['downloaded_at'], equipment['downloaded_at'])
                    self.assertEqual(options['fight_key'], expected)
                    served = get('/stock.json')
                    self.assertEqual((served['fight_ready'], served['fight_key']), (expected is not None, expected))
                    self.assertEqual('fight' in served['ships'][0]['ship'], expected is not None)
                    self.assertEqual(get('/stock.json'), served)
                    self.assertEqual(stock.call_count, 1 if expected else 2)
                    site = self.root / 'site'
                    export_site(self.catalogue, self.market, equipment, index, self.root, site)
                    exported = json.loads((site / 'stock.json').read_bytes())
                    static_options = json.loads((site / 'options.json').read_bytes())
                    self.assertEqual(static_options['fight_key'], expected)
                    self.assertEqual((exported['fight_ready'], exported['fight_key']), (expected is not None, expected))
                    self.assertEqual('fight' in exported['ships'][0]['ship'], expected is not None)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(5)

    def test_price_refresh_reuses_fits_and_updates_prices_and_routes(self):
        self.catalogue.items['quiet']['UUID'] = 'quiet-uuid'
        self.equipment['items']['quiet-uuid'] = {'offers': [{'price': 20, 'shop': 'Test shop'}]}
        index, _ = self.compile()
        files = {p.name: p.read_bytes() for p in (self.root/'precomputed'/index['generation']).glob('*.json') if p.name not in {'index.json', 'ranking.json'}}
        self.market['downloaded_at'] = self.equipment['downloaded_at'] = '2026-11-14'
        self.market['ships']['test_ship']['auec'] = 2500
        self.equipment['items']['quiet-uuid']['offers'][0]['price'] = 40
        self.assertEqual(identity(self.catalogue, self.market, self.equipment), index['generation'])
        with patch('citizensolver.precompute.optimize', side_effect=AssertionError('Prices must not solve')):
            refreshed, _ = self.compile()
        self.assertEqual(refreshed['market']['ships']['test_ship']['auec'], 2500)
        self.assertEqual(refreshed['component_prices']['quiet'][0]['price'], 40)
        self.assertNotEqual(refreshed['market_version'], index['market_version'])
        for name, content in files.items():
            self.assertEqual((self.root/'precomputed'/index['generation']/name).read_bytes(), content)

    def test_constrained_recipe_repairs_empty_bank_without_losing_existing_fits(self):
        # A large hull's signature masks EM differences. Several powerful plants
        # fill unconstrained winners; the weaker quiet plant is needed by the cap.
        self.ship['CrossSection'] = dict.fromkeys(('X', 'Y', 'Z'), 100000)
        self.catalogue.items['plant']['Emission']['Em']['Maximum'] = 20000
        self.catalogue.items['quiet']['Emission']['Em']['Maximum'] = 1000
        self.catalogue.items['quiet']['ResourceNetwork']['Generation']['Power'] = 7
        for n in range(4):
            plant = copy.deepcopy(self.catalogue.items['plant'])
            plant['ClassName'] = plant['Name'] = f'loud{n}'
            plant['Emission']['Em']['Maximum'] += n * 100
            self.catalogue.items[plant['ClassName']] = plant
            self.catalogue.by_type['PowerPlant'].append(plant)
        self.catalogue.items['cannon']['Ammunition']['Range'] = 3000
        self.catalogue.items['cannon']['Weapon']['EffectiveRange'] = 3000
        for name, item in self.catalogue.items.items():
            item['UUID'] = name
            self.equipment['items'][name] = {'offers': [{'price': 10, 'shop': 'Fixture'}]}
        previous_recipes = [r for r in RECIPES if 'max_em' not in r and not (r['goal'] == 'custom'
                            and (r.get('min_range') or r.get('weights', {}).get('stealth') == 80))]
        old = compile_catalogue(self.catalogue, self.market, self.equipment, self.root, recipes=previous_recipes)
        request = Search(goal='custom', weights={'firepower':65, 'shields':25, 'handling':10},
                         max_em=8000, equipment_mode='shop', full_flight_power=True, beam=3, passes=1,
                         max_evaluations=3000, limit=1)
        self.assertFalse([r for r in old['ships'][0]['candidates'] if meets(r['metrics'], request)])
        with patch('citizensolver.precompute.optimize', wraps=optimize) as solve:
            current, _ = self.compile()
        self.assertEqual(len(solve.call_args_list), 7)  # Stock plus three new recipes in two modes.
        self.assertTrue({r['id'] for r in old['ships'][0]['candidates']} <=
                        {r['id'] for r in current['ships'][0]['candidates']})
        from dataclasses import replace
        for case in (request, replace(request, max_em=None, min_range=2500),
                     replace(request, max_em=None, weights={'firepower':20, 'stealth':80})):
            fresh = optimize(self.catalogue, self.ship, case, self.equipment)['results']
            saved = [r for r in current['ships'][0]['candidates'] if 'shop' in r['modes'] and meets(r['metrics'], case)]
            self.assertTrue(fresh and saved)
            self.assertGreaterEqual(max(score(r['metrics'], case.goal, case.weights) for r in saved), fresh[0]['score'])

    @unittest.skipUnless(shutil.which('node'), 'Node is needed for transport checks')
    def test_metric_transport_is_lossless_and_does_not_confuse_zero_with_unknown(self):
        index, _ = self.compile()
        original = copy.deepcopy(index)
        rows = index['ships'][0]['candidates']
        rows[:] = [copy.deepcopy(rows[0]) for _ in range(30)]
        for i, row in enumerate(rows):
            row['id'] = str(i)
            row['metrics']['em'] = [None, 0, 1.2345678901234567][i % 3]
        # Old or heterogeneous entries must retain absent fields rather than add null.
        other = copy.deepcopy(index['ships'][0])
        other['candidates'][0]['metrics'].pop('em')
        index['ships'].append(other)
        encoded = encode_index(index)
        self.assertLess(len(json.dumps(encoded)), len(json.dumps(index)))
        self.assertIsNone(index['ships'][0]['candidates'][0]['metrics']['em'])
        script = """const assert=require('assert/strict'),R=require('./citizensolver/static/ranking.js');
const p=JSON.parse(require('fs').readFileSync(0,'utf8'));
assert.deepEqual(R.decode(p.encoded),p.index);
assert.deepEqual(R.decode(p.legacy),p.legacy);
assert.throws(()=>R.decode({encoding:'unknown'}),/Unsupported catalogue/);
const broken=JSON.parse(JSON.stringify(p.broken));
broken.ships[0].candidates[0].metrics[0]=999999;
assert.throws(()=>R.decode(broken),/ready-made builds could not be read/);
"""
        result = subprocess.run(['node', '-e', script], input=json.dumps(
            {'index':index, 'encoded':encoded, 'legacy':original, 'broken':encoded}),
            text=True, encoding='utf-8', capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_seller_change_keeps_previous_ready_and_prunes_only_after_completion(self):
        self.catalogue.items['quiet']['UUID'] = 'quiet-uuid'
        index, _ = self.compile()
        self.equipment['items']['quiet-uuid'] = {'offers': [{'price': 20, 'shop': 'Test shop'}]}
        wanted = identity(self.catalogue, self.market, self.equipment)
        self.assertNotEqual(wanted, index['generation'])
        ready = descriptor(self.catalogue, self.market, self.equipment, self.root)
        self.assertTrue(ready['ready'])
        self.assertTrue(ready['updating'])
        self.assertEqual(ready['generation'], index['generation'])
        with patch('citizensolver.precompute.build_ship', side_effect=OSError('interrupted')), self.assertRaises(OSError):
            self.compile()
        self.assertTrue(descriptor(self.catalogue,self.market,self.equipment,self.root)['ready'])
        second, _ = self.compile()
        abandoned = self.root/'precomputed'/('f'*64)
        abandoned.mkdir(); (abandoned/'partial.json').write_text('{}')
        self.equipment['items'].clear()
        self.catalogue.reviewed_ships['TEST_Ship']['evidence'] = 'Updated review'
        third, _ = self.compile()
        remaining = {p.name for p in (self.root/'precomputed').iterdir() if p.is_dir()}
        self.assertEqual(remaining, {second['generation'], third['generation']})

    def test_startup_maintenance_refreshes_stale_reports_without_solving(self):
        index, _ = self.compile()
        market, equipment = copy.deepcopy(self.market), copy.deepcopy(self.equipment)
        market['downloaded_at'] = equipment['downloaded_at'] = '2026-11-15'
        market['ships']['test_ship']['auec'] = 1900
        finished, published = Event(), []
        def prepare(*args, **kwargs):
            try:
                published.append(compile_catalogue(*args, **kwargs))
            finally:
                finished.set()
        with patch('citizensolver.server.check_updates', return_value={'message':'Offline check'}), \
             patch('citizensolver.server.Catalogue', return_value=self.catalogue), \
             patch('citizensolver.server.stale', return_value=True), \
             patch('citizensolver.server.sync_market', return_value=market), \
             patch('citizensolver.server.sync_equipment', return_value=equipment), \
             patch('citizensolver.server.compile_catalogue', side_effect=prepare), \
             patch('citizensolver.precompute.optimize', side_effect=AssertionError('Startup must reuse fits')):
            preview = handler(self.catalogue, self.market, self.root, automatic_updates=True)
            try:
                self.assertTrue(finished.wait(5))
            finally:
                preview.stop_maintenance.set()
        self.assertEqual(published[0]['generation'], index['generation'])
        self.assertEqual(published[0]['market']['ships']['test_ship']['auec'], 1900)

    def test_startup_maintenance_resumes_a_real_ship_checkpoint(self):
        other = copy.deepcopy(self.ship)
        other.update(ClassName='OTHER', Name='Z Second ship')
        self.catalogue.ships['OTHER'] = other
        market = market_fixture(self.catalogue)
        compact_write(self.root / 'equipment-market.json', self.equipment)
        generation = identity(self.catalogue, market, self.equipment)
        first_file = self.root / 'precomputed' / generation / (digest('TEST_Ship') + '.json')
        resumed, release, finished = Event(), Event(), Event()
        built = []
        tick = [0]
        clock = SimpleNamespace(monotonic=lambda: tick[0])

        def build(*args, **kwargs):
            ship_id = args[1]['ClassName']
            built.append(ship_id)
            if ship_id == 'OTHER':
                resumed.set()
                if not release.wait(5):
                    raise RuntimeError('Test failed to release second ship')
            result = build_ship(*args, **kwargs)
            tick[0] = 2
            return result

        with patch('citizensolver.server.time', clock), patch('citizensolver.precompute.time', clock), \
             patch('citizensolver.server.PREPARE_SECONDS', 1), \
             patch('citizensolver.server.check_updates', return_value={'state':'current'}), \
             patch('citizensolver.server.Catalogue', return_value=self.catalogue), \
             patch('citizensolver.server.stale', return_value=False), \
             patch('citizensolver.server.compile_catalogue', wraps=compile_catalogue) as prepare, \
             patch('citizensolver.precompute.build_ship', side_effect=build):
            request_handler = handler(self.catalogue, market, self.root, automatic_updates=True)
            with ThreadingHTTPServer(('127.0.0.1', 0), request_handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                base = f'http://127.0.0.1:{server.server_port}'
                wait = request_handler.stop_maintenance.wait

                def completed(seconds):
                    finished.set()
                    return wait(seconds)

                def get(path):
                    with urlopen(base + path, timeout=5) as response:
                        return json.load(response)

                try:
                    with patch.object(request_handler.stop_maintenance, 'wait', side_effect=completed):
                        self.assertTrue(resumed.wait(5))
                        saved_bytes = first_file.read_bytes()
                        preparing = get('/options.json')
                        self.assertEqual(preparing['updates']['state'], 'current')
                        self.assertFalse(preparing['precomputed']['ready'])
                        self.assertEqual(preparing['preparation'], {
                            'state':'running', 'resuming':True, 'done':1, 'total':2, 'ship':'Z Second ship'})
                        self.assertTrue(get('/stock.json')['ships'])
                        request = Request(base + '/api/precompute', data=b'{}', headers={'Content-Type':'application/json'})
                        with self.assertRaises(HTTPError) as already_running:
                            urlopen(request, timeout=5)
                        self.assertEqual(already_running.exception.code, 409)
                        release.set()
                        self.assertTrue(finished.wait(5))
                        ready = get('/options.json')
                        self.assertEqual(ready['preparation']['state'], 'ready')
                        self.assertEqual(ready['precomputed']['generation'], generation)
                        self.assertEqual(len(get(ready['precomputed']['url'])['ships']), 2)
                        self.assertEqual(first_file.read_bytes(), saved_bytes)
                        self.assertEqual(built, ['TEST_Ship', 'OTHER'])
                        self.assertEqual([call.kwargs.get('deadline') for call in prepare.call_args_list], [1, None])
                finally:
                    release.set()
                    request_handler.stop_maintenance.set()
                    server.shutdown()
                    thread.join(timeout=5)

    def test_shutdown_keeps_completed_ship_and_restart_reuses_it(self):
        other = copy.deepcopy(self.ship)
        other.update(ClassName='OTHER', Name='Z Second ship')
        self.catalogue.ships['OTHER'] = other
        market = market_fixture(self.catalogue)
        stop = Event()

        def build_then_stop(*args, **kwargs):
            result = build_ship(*args, **kwargs)
            stop.set()
            return result

        with patch('citizensolver.precompute.build_ship', side_effect=build_then_stop) as first:
            with self.assertRaises(PreparationStopped):
                compile_catalogue(self.catalogue, market, self.equipment, self.root, stop=stop)
        self.assertEqual(first.call_count, 1)
        self.assertFalse(descriptor(self.catalogue, market, self.equipment, self.root)['ready'])
        with patch('citizensolver.precompute.build_ship', wraps=build_ship) as resumed:
            index = compile_catalogue(self.catalogue, market, self.equipment, self.root, stop=Event())
        self.assertEqual(resumed.call_count, 1)
        self.assertEqual(resumed.call_args.args[1]['ClassName'], 'OTHER')
        self.assertEqual(len(index['ships']), 2)

    def test_actual_timeout_is_reported_as_preparation_failure(self):
        def fail(*args, stop, **kwargs):
            stop.set()
            raise TimeoutError('test storage timeout')

        with patch('citizensolver.server.Thread') as worker, \
             patch('citizensolver.server.check_updates', return_value={'state':'current'}), \
             patch('citizensolver.server.Catalogue', return_value=self.catalogue), \
             patch('citizensolver.server.stale', return_value=False), \
             patch('citizensolver.server.compile_catalogue', side_effect=fail) as prepare:
            request_handler = handler(self.catalogue, self.market, self.root, automatic_updates=True)
            with self.assertLogs('citizensolver.server', 'ERROR') as log:
                worker.call_args.kwargs['target']()
            prepare.assert_called_once()
            self.assertIn('test storage timeout', log.output[0])
        with ThreadingHTTPServer(('127.0.0.1', 0), request_handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urlopen(f'http://127.0.0.1:{server.server_port}/options.json', timeout=5) as response:
                    options = json.load(response)
                self.assertEqual(options['updates']['state'], 'current')
                self.assertEqual(options['preparation'], {'state':'failed', 'error':'test storage timeout'})
                self.assertFalse(options['precomputed']['ready'])
            finally:
                server.shutdown()
                thread.join(timeout=5)

    def test_launcher_port_conflict_does_not_start_preparation(self):
        with patch('citizensolver.server.ThreadingHTTPServer', side_effect=OSError('port already in use')), \
             patch('citizensolver.server.handler') as create_handler:
            with self.assertRaisesRegex(OSError, 'port already in use'):
                serve(self.catalogue, data_folder=self.root)
        create_handler.assert_not_called()

    def test_static_routes_need_no_solver_and_reject_paths_outside_catalogue(self):
        index, _ = self.compile()
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.catalogue, self.market, self.root))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f'http://127.0.0.1:{server.server_port}'
            with patch('citizensolver.server.search_workbench', side_effect=AssertionError('Static reads must not solve')):
                for path in ('/options.json', '/ranking.js', f"/precomputed/{index['generation']}/index.json", f"/precomputed/{index['generation']}/ranking.json"):
                    with urlopen(base + path, timeout=5) as response:
                        self.assertEqual(response.status, 200)
                with self.assertRaises(HTTPError) as failed:
                    urlopen(base + '/precomputed/../manifest.json', timeout=5)
                self.assertEqual(failed.exception.code, 404)
                url = base + f"/precomputed/{index['generation']}/ranking.json"
                with urlopen(Request(url, headers={'Accept-Encoding':'gzip'}), timeout=5) as response:
                    self.assertEqual(response.headers['Content-Encoding'], 'gzip')
                    self.assertEqual(json.loads(gzip.decompress(response.read()))['generation'], index['generation'])
                    etag = response.headers['ETag']
                    self.assertEqual(response.headers['Cache-Control'], 'no-cache')
                with self.assertRaises(HTTPError) as cached:
                    urlopen(Request(url, headers={'Accept-Encoding':'gzip','If-None-Match':etag}), timeout=5)
                self.assertEqual(cached.exception.code, 304)
            release = Event()
            with patch('citizensolver.server.search_workbench', side_effect=lambda *a, **kw: release.wait(5)):
                try:
                    request = Request(base + '/api/search', data=b'{}', headers={'Content-Type':'application/json'})
                    with urlopen(request, timeout=5) as response:
                        self.assertEqual(response.status, 202)
                    with self.assertRaises(HTTPError) as busy:
                        urlopen(request, timeout=5)
                    self.assertEqual(busy.exception.code, 409)
                    with urlopen(base + f"/precomputed/{index['generation']}/index.json", timeout=5) as response:
                        self.assertEqual(json.load(response)['generation'], index['generation'])
                finally:
                    release.set()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(5)

    @unittest.skipUnless(shutil.which('node'), 'Node is needed for browser/Python parity')
    def test_browser_scores_and_filters_match_python_workbench(self):
        # Include missing prices, an unavailable variant and an unarmed hauler.
        for name, changes in [('cheap', {'Cargo':12}), ('unknown', {'Size':4}), ('hidden', {}), ('unarmed', {'Cargo':20, 'Loadout':self.ship['Loadout'][1:], 'Weaponry':{}})]:
            ship = copy.deepcopy(self.ship)
            ship.update(ClassName=name, Name=name, **changes)
            self.catalogue.ships[name] = ship
        self.market = market_fixture(self.catalogue)
        self.market['ships']['unknown'] = {'pledge_on_sale':True, 'updated_at':'2026-11-13'}
        self.catalogue.reviewed_ships['hidden']['status'] = 'hidden'
        self.catalogue.reviewed_ships['hidden']['reason'] = 'Synthetic mission copy'
        index, details = self.compile()
        base = {'scope':'class','goal':'custom','guided':True,'search':{'full_flight_power':True,'equipment_mode':'stock','weights':{'firepower':65,'shields':25,'handling':10},'limit':3}}
        requests = [{**base, 'goal':g['id']} for g in OBJECTIVES]
        requests += [{**base, **f} for f in ({'max_auec':500}, {'max_auec':1500}, {'max_auec':1500,'include_unknown_prices':True}, {'ship_size':'medium'}, {'max_crew':1}, {'activity':'hauling','min_cargo':10}, {'hangar':'Small'}, {'require_ingame':True}, {'role':'medium fighter'}, {'role':'fighter'}, {'role_first':True,'activity':'combat'}, {'role_first':True,'activity':'mining','goal':'catalogue'})]
        requests += [{**base,'scope':'ship','ship':'TEST_Ship','search':{**base['search'],**s}} for s in ({'min_range':3000},{'min_shield':999999},{'max_em':0},{'weights':{'cargo':100}},{'weights':{'hull':50,'armor':50}},{'equipment_mode':'best'})]
        cases = [{'body':body, 'expected':projection(reference_rank(self.catalogue,index,details,body,self.equipment))} for body in requests]
        result = subprocess.run(['node', str(Path(__file__).with_name('ranking_parity.js'))], input=json.dumps({'index':index,'encoded':encode_index(index),'details':details,'cases':cases}), text=True, encoding='utf-8', capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['cases'], len(requests))
