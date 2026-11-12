"""Portable reproductions of the 12913470 review failures; no local game files."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from citizensolver.catalogue import sync
from citizensolver.engine import ShipModel
from citizensolver.validation import SnapshotValidationError, coverage, validate_snapshot
from tests.helpers import fixture


class ReviewRegressions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.catalogue = fixture(self.root)
        self.ship = self.catalogue.ship('TEST_Ship')

    def test_same_class_manned_gun_excluded_remote_separate_and_new_fixed_class_counted(self):
        base = self.ship['Loadout'][0]
        manned = {**base, 'PortId':'manned.loadout.0', 'IsPilotSlaveable':True}
        remote = {**base, 'PortId':'remote.loadout.0'}
        self.ship['Loadout'] += [
            {'PortId':'manned', 'HardpointName':'manned', 'Type':'TurretBase.MannedTurret',
             'IsPilotSlaveable':False, 'Loadout':[manned]},
            {'PortId':'remote', 'ClassName':'remote_mount', 'HardpointName':'remote', 'Type':'Turret.GunTurret',
             'IsPilotSlaveable':True, 'Loadout':[remote]},
            {**base, 'PortId':'other_fixed', 'ClassName':'cannon'},
        ]
        self.ship['RemoteTurrets'] = [{'HardpointName':'remote', 'IsPilotSlaveable':True,
                                      'Weapons':[{'ClassName':'laser'}]}]
        model = ShipModel(self.catalogue, self.ship)
        result = model.evaluate()
        self.assertEqual({w['port'] for w in result['weapons']}, {'p0', 'other_fixed'})
        self.assertEqual(model.controllable_turret_ports, {'remote.loadout.0'})
        self.assertEqual(result['pilot_controllable_turrets'][0]['guns'], ['remote.loadout.0'])
        self.assertEqual(result['metrics']['burst_dps'], 280)
        self.assertNotIn('manned.loadout.0', model.active)
        self.assertNotIn('remote.loadout.0', model.active)

    def test_spare_shield_changes_no_operational_metric_but_stays_in_equipment(self):
        shield = self.ship['Loadout'][3]
        self.ship['Loadout'].append({**shield, 'PortId':'second'})
        baseline = ShipModel(self.catalogue, self.ship).evaluate()
        spare = copy.deepcopy(self.catalogue.items['shield'])
        spare.update(ClassName='spare', Name='Different spare')
        spare['Shield'].update(MaxShieldHealth=999999, MaxShieldRegen=999999)
        spare['ResourceNetwork']['Usage']['Power'] = {'Minimum':100, 'Maximum':100}
        spare['ResourceNetwork']['Usage']['Coolant'] = {'Maximum':100}
        spare['Emission'] = {'Em':{'Maximum':999999}, 'Ir':999999}
        self.catalogue.items['spare'] = spare
        self.ship['Loadout'].append({**shield, 'PortId':'third', 'ClassName':'spare'})
        result = ShipModel(self.catalogue, self.ship).evaluate()
        self.assertEqual(result['metrics']['shield_hp'], baseline['metrics']['shield_hp'] + 999999)
        self.assertEqual({k:v for k,v in result['metrics'].items() if k != 'shield_hp'},
                         {k:v for k,v in baseline['metrics'].items() if k != 'shield_hp'})
        self.assertEqual(result['power'], baseline['power'])
        self.assertEqual(result['cooling'], baseline['cooling'])
        self.assertTrue(result['feasible'])
        self.assertEqual(result['equipment']['third'], 'spare')
        self.assertEqual([s['port'] for s in result['shield_configuration']['active']], ['p3', 'second'])
        self.assertEqual(result['shield_configuration']['spares'][0]['port'], 'third')

    def test_shield_limit_is_data_not_hardcoded_two(self):
        shield = self.ship['Loadout'][3]
        self.ship['Loadout'] += [{**shield, 'PortId':'second'}, {**shield, 'PortId':'third'}]
        for limit, expected in [(0, 0), (1, 1000), (2, 2000), (3, 3000), (-1, 3000), (-2, 3000)]:
            self.ship['PowerPools']['Shield']['Size'] = limit
            result = ShipModel(self.catalogue, self.ship).evaluate()
            self.assertEqual(result['metrics']['shield_hp'], 3000)
            self.assertEqual(len(result['shield_configuration']['active']), expected // 1000)
            if limit == 0:
                self.assertEqual(result['metrics']['shield_regen'], 0)

    def test_export_totals_and_gun_inventory_fail_even_when_evaluation_replays(self):
        self.ship['ShieldHp'] = 999
        self.ship['Power']['GenerationSegments'] = 13
        self.ship['Weaponry']['FixedWeapons']['Weapons'].append({'ClassName':'laser'})
        report = coverage(self.catalogue)
        self.assertEqual(report['export_checks']['counts'], {
            'active_shield_hp':1, 'power_supply':1, 'pilot_and_controllable_guns':1})
        with self.assertRaises(SnapshotValidationError) as caught:
            validate_snapshot(self.catalogue)
        self.assertEqual(caught.exception.report['export_checks']['mismatches'], report['export_checks']['mismatches'])
        # The contract allows an existing, recorded discrepancy, but no increase.
        self.assertEqual(validate_snapshot(self.catalogue, self.catalogue)['export_checks']['counts'],
                         report['export_checks']['counts'])

    def test_saved_zero_mismatch_baseline_cannot_be_replaced_by_recomputing_a_regression(self):
        self.catalogue.manifest['validation'] = validate_snapshot(self.catalogue)
        self.ship['ShieldHp'] = 999
        with self.assertRaisesRegex(SnapshotValidationError, 'mismatches increased'):
            validate_snapshot(self.catalogue, self.catalogue)

    def test_bad_candidate_leaves_pointer_and_persists_rejected_manifest(self):
        original = (self.root / 'manifest.json').read_bytes()
        ships = copy.deepcopy(list(self.catalogue.ships.values()))
        ships[0]['ShieldHp'] = 3000
        items = [{'stdItem':i} for i in self.catalogue.items.values()]
        def source(url):
            return ships if url.endswith('/ships.json') else items
        with patch('citizensolver.catalogue.get_json', side_effect=source), self.assertRaisesRegex(ValueError, 'mismatches increased'):
            sync(self.root, 'b'*40, 'synthetic')
        self.assertEqual((self.root/'manifest.json').read_bytes(), original)
        rejected = json.loads((self.root/'staging'/('b'*40)/'manifest.json').read_text())
        self.assertEqual(rejected['validation']['export_checks']['counts'], {'active_shield_hp':1})
        self.assertIn('activation_error', rejected)
