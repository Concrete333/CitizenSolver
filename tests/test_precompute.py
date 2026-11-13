import copy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from threading import Event, Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from citizensolver.engine import MODEL_VERSION, ShipModel
from citizensolver.precompute import compile_catalogue, descriptor, export_site, identity
from citizensolver.server import handler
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
        for value, key in [(self.market,'downloaded_at'), (self.equipment,'downloaded_at'), (self.catalogue.manifest,'revision')]:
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

    def test_static_routes_need_no_solver_and_reject_paths_outside_catalogue(self):
        index, _ = self.compile()
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.catalogue, self.market, self.root))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f'http://127.0.0.1:{server.server_port}'
            with patch('citizensolver.server.search_workbench', side_effect=AssertionError('Static reads must not solve')):
                for path in ('/options.json', '/ranking.js', f"/precomputed/{index['generation']}/index.json"):
                    with urlopen(base + path, timeout=5) as response:
                        self.assertEqual(response.status, 200)
                with self.assertRaises(HTTPError) as failed:
                    urlopen(base + '/precomputed/../manifest.json', timeout=5)
                self.assertEqual(failed.exception.code, 404)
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
        requests += [{**base, **f} for f in ({'max_auec':500}, {'max_auec':1500}, {'max_auec':1500,'include_unknown_prices':True}, {'ship_size':'medium'}, {'max_crew':1}, {'activity':'hauling','min_cargo':10}, {'hangar':'Small'}, {'require_ingame':True}, {'role':'medium fighter'}, {'role':'fighter'})]
        requests += [{**base,'scope':'ship','ship':'TEST_Ship','search':{**base['search'],**s}} for s in ({'min_range':3000},{'min_shield':999999},{'max_em':0},{'weights':{'cargo':100}},{'weights':{'hull':50,'armor':50}},{'equipment_mode':'best'})]
        cases = [{'body':body, 'expected':projection(reference_rank(self.catalogue,index,details,body,self.equipment))} for body in requests]
        result = subprocess.run(['node', str(Path(__file__).with_name('ranking_parity.js'))], input=json.dumps({'index':index,'details':details,'cases':cases}), text=True, encoding='utf-8', capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['cases'], len(requests))
