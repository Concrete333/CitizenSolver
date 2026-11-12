import copy
import tempfile
import unittest
from unittest.mock import patch

from citizensolver.engine import ModelError, ShipModel
from citizensolver.optimizer import Search, optimize
from citizensolver.workbench import search_workbench
from tests.helpers import market_fixture, fixture, item


class SearchRecovery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.catalogue = fixture(self.temp.name)
        self.ship = self.catalogue.ship('TEST_Ship')

    def nameless_radar(self):
        radar = item('exact_radar_id', 'Radar')
        radar.pop('Name')
        self.catalogue.items[radar['ClassName']] = radar
        port = copy.deepcopy(self.ship['Loadout'][0])
        port.update(PortId='radar', ClassName=radar['ClassName'], Type=radar['Type'],
                    CompatibleTypes=[{'Type': 'Radar'}])
        self.ship['Loadout'].append(port)
        return radar

    def test_missing_labels_preserve_exact_identity_in_individual_and_fleet_search(self):
        self.nameless_radar()
        self.catalogue.items['laser'].pop('Name')
        other = copy.deepcopy(self.ship)
        other.update(ClassName='other', Name='Other')
        self.catalogue.ships['other'] = other
        for scope in ('ship', 'class'):
            report = search_workbench(self.catalogue, {'scope': scope, 'ship': 'TEST_Ship', 'goal': 'damage'},market=market_fixture(self.catalogue))
            self.assertTrue(report['results'])
            self.assertEqual(report['skipped'], [])
            for result in report['results']:
                self.assertEqual(result['stealth']['own_radars'][0]['name'], 'exact_radar_id')
                self.assertEqual(next(r for r in result['loadout'] if r['port'] == 'radar')['id'], 'exact_radar_id')

    def test_missing_physics_excludes_only_unsupported_ship(self):
        good = copy.deepcopy(self.ship)
        good.update(ClassName='good', Name='Good')
        self.catalogue.ships['good'] = good
        radar = self.nameless_radar()
        del radar['ResourceNetwork']['Usage']['Power']['Maximum']
        with self.assertRaisesRegex(ModelError, 'Power.Maximum'):
            ShipModel(self.catalogue, self.ship).evaluate()
        report = search_workbench(self.catalogue, {'scope': 'class', 'goal': 'damage'},market=market_fixture(self.catalogue))
        self.assertEqual([r['ship']['id'] for r in report['results']], ['good'])
        self.assertIn('Power.Maximum', report['skipped'][0]['reason'])

    def test_programming_errors_are_not_converted_to_exclusions(self):
        with patch('citizensolver.workbench.optimize', side_effect=KeyError('programming error')):
            with self.assertRaises(KeyError):
                search_workbench(self.catalogue, {'scope': 'class'},market=market_fixture(self.catalogue))

    def test_unsupported_stock_can_use_only_supported_replacement_and_locked_seed(self):
        for fire_type in ('charged', 'sequence'):
            self.catalogue.items['laser']['Weapon']['Modes'][0]['FireType'] = fire_type
            with self.assertRaises(ModelError):
                ShipModel(self.catalogue, self.ship).evaluate()
            for settings in ({}, {'seed_swaps': {'p0': 'cannon'}},
                             {'seed_swaps': {'p0': 'cannon'}, 'locks': {'p0': 'cannon'}}):
                with self.subTest(fire_type=fire_type, settings=settings):
                    report = optimize(self.catalogue, self.ship, Search(goal='damage', **settings))
                    self.assertIsNone(report['baseline'])
                    self.assertTrue(report['baseline_unavailable'])
                    self.assertTrue(report['results'])
                    self.assertTrue(all(r['weapons'][0]['id'] == 'cannon' for r in report['results']))
            with self.assertRaises(ModelError):
                optimize(self.catalogue, self.ship, Search(locks={'p0': 'laser'}))

    def test_unavailable_stock_reason_reaches_workbench(self):
        self.catalogue.items['laser']['Weapon']['Modes'][0]['FireType'] = 'charged'
        report = search_workbench(self.catalogue, {'scope': 'ship', 'ship': 'TEST_Ship', 'goal': 'damage',
                                                  'search': {'locks': {'p0': 'cannon'}}})
        comparison = report['results'][0]['stock_comparison']
        self.assertIsNone(comparison['result'])
        self.assertIn('Unsupported primary', comparison['unavailable_reason'])

    def test_missing_signature_evidence_is_not_zero_or_a_stealth_win(self):
        self.catalogue.items['shield']['Emission'].pop('Ir')
        result=ShipModel(self.catalogue,self.ship).evaluate()
        self.assertIsNone(result['metrics']['ir'])
        self.assertIsNone(result['metrics']['signature'])
        self.assertFalse(optimize(self.catalogue,self.ship,Search(goal='stealth'))['results'])
        self.assertTrue(optimize(self.catalogue,self.ship,Search(goal='damage'))['results'])

    def test_full_flight_assumption_reserves_power_before_other_priorities(self):
        self.catalogue.items['plant']['ResourceNetwork']['Generation']['Power']=7
        result=ShipModel(self.catalogue,self.ship).evaluate(full_flight_power=True)
        self.assertTrue(result['feasible'])
        self.assertEqual(result['power']['allocation']['p4'],4)
        self.assertEqual(result['power']['allocation']['weapons'],1)
