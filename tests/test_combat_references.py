import copy
import tempfile
import unittest

from citizensolver.combat import missile_inventory, reference_targets, weapon_references
from citizensolver.engine import ShipModel, weapon_stats
from citizensolver.optimizer import Search, optimize, score
from citizensolver.validation import export_checks
from tests.helpers import fixture, gun, item


class CombatReferences(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.c = fixture(self.temp.name)
        self.ship = self.c.ship('TEST_Ship')

    def scattergun(self):
        # Same impact/pellet values as the real Dominance-3 snapshot.
        scatter = gun('scatter', alpha=1116)
        scatter['Weapon']['Modes'][0]['PelletsPerShot'] = 8
        scatter['Ammunition']['ImpactDamage']['Energy'] = 139.5
        scatter['Weapon']['Capacitor'].update(MaxAmmoLoad=1000, MaxRegenPerSec=1000)
        self.c.items['scatter'] = scatter
        self.c.by_type['WeaponGun'].append(scatter)
        return scatter

    def test_per_pellet_gate_precedes_hull_multiplier_without_threshold_subtraction(self):
        scatter = self.scattergun()
        targets = copy.deepcopy(self.c.reference_targets)
        for band, threshold in [('small', 9), ('medium', 40), ('large', 315)]:
            targets[band]['deflection']['Energy'] = threshold
            targets[band]['damage_multipliers']['Energy'] = .5
        rows = weapon_references(scatter, weapon_stats(scatter), targets)
        self.assertEqual([rows[b]['alpha'] for b in targets], [558, 558, 0])
        self.assertTrue(all(r['unknown'] is None for r in rows.values()))

    def test_unverified_projectiles_and_exact_boundary_remain_unknown(self):
        for issue in ('explosion', 'mixed', 'scaling', 'missing', 'equality'):
            with self.subTest(issue=issue):
                g = gun()
                if issue == 'explosion':
                    g['Ammunition']['ExplosionRadius'] = {'Maximum': 5}
                if issue == 'mixed':
                    g['Weapon']['Modes'][0]['AlphaPhysical'] = 20
                if issue == 'scaling':
                    g['Ammunition']['ImpactDamage']['Energy'] = 50
                if issue == 'missing':
                    g['Ammunition'].pop('ImpactDamage')
                if issue == 'equality':
                    self.c.reference_targets['small']['deflection']['Energy'] = 100
                rows = weapon_references(g, weapon_stats(g), self.c.reference_targets)
                self.assertIsNone(rows['small']['duration_dps'])
                self.assertTrue(rows['small']['unknown'])

    def test_actual_median_reference_is_deterministic_and_ignores_hidden_variants(self):
        ships = {}
        reviewed = {}
        for band, size in [('small', 2), ('medium', 4), ('large', 6)]:
            for name, threshold in [('a', 10), ('b', 30), ('c', 90), ('hidden', 999), ('variant', 999)]:
                sid = band + name
                ships[sid] = {'ClassName': sid, 'IsSpaceship': True, 'Size': size,
                              'Armor': {'Deflection': dict.fromkeys(('Physical', 'Energy', 'Thermal'), threshold),
                                        'DamageMultipliers': dict.fromkeys(('Physical', 'Energy', 'Thermal'), .5)}}
                reviewed[sid] = {'status': name if name in ('hidden', 'variant') else 'player'}
        refs = reference_targets(ships, reviewed)
        self.assertEqual([refs[b]['id'] for b in refs], ['smallb', 'mediumb', 'largeb'])
        self.assertEqual(refs, reference_targets(dict(reversed(list(ships.items()))), reviewed))
        self.assertTrue(all(v is None for v in reference_targets(ships, {}).values()))

    def test_equal_mean_drives_firepower_even_when_raw_dps_is_larger(self):
        self.c.reference_targets['large']['deflection']['Energy'] = 1000
        r = ShipModel(self.c, self.ship).evaluate(duration=120)
        m = r['metrics']
        self.assertAlmostEqual(m['reference_duration_dps'], m['duration_dps'] * 2 / 3)
        mean = sum(m['reference_' + b + '_duration_dps'] for b in ('small', 'medium', 'large')) / 3
        self.assertAlmostEqual(score(m, 'custom', {'firepower': 100}), mean / (mean + 1500))
        self.assertEqual(score({**m, 'duration_dps': 1e9}, 'custom', {'firepower': 100}), score(m, 'custom', {'firepower': 100}))
        self.assertEqual(score(m, 'alpha'), m['reference_alpha'])
        self.assertEqual(score(m, 'burst'), m['reference_burst_dps'])
        self.assertEqual(score(m, 'damage'), m['reference_sustained_dps'])

    def test_missing_reference_is_not_scored_as_zero(self):
        self.c.reference_targets['large'] = None
        m = ShipModel(self.c, self.ship).evaluate()['metrics']
        self.assertIsNone(m['reference_duration_dps'])
        self.assertEqual(optimize(self.c, self.ship, Search(goal='custom', weights={'firepower': 100}))['results'], [])
        self.assertTrue(optimize(self.c, self.ship, Search(goal='shields'))['results'])

    def test_scatterguns_need_opt_in_but_manual_evaluation_and_locks_work(self):
        self.scattergun()
        normal = optimize(self.c, self.ship, Search(goal='damage', limit=1))
        close = optimize(self.c, self.ship, Search(goal='damage', limit=1, allow_scatterguns=True))
        self.assertNotEqual(normal['results'][0]['weapons'][0]['id'], 'scatter')
        self.assertEqual(close['results'][0]['weapons'][0]['id'], 'scatter')
        manual = ShipModel(self.c, self.ship).evaluate({'p0': 'scatter'})
        self.assertEqual(manual['weapons'][0]['pellets_per_shot'], 8)
        locked = optimize(self.c, self.ship, Search(goal='damage', locks={'p0': 'scatter'}, limit=1))
        self.assertEqual(locked['results'][0]['weapons'][0]['id'], 'scatter')

    def test_scattergun_stock_is_replaced_or_excluded_without_opt_in(self):
        self.scattergun()
        self.ship['Loadout'][0]['ClassName'] = 'scatter'
        result = optimize(self.c, self.ship, Search(goal='damage', limit=1))
        self.assertEqual(result['baseline']['weapons'][0]['id'], 'scatter')
        self.assertNotEqual(result['results'][0]['weapons'][0]['id'], 'scatter')
        self.assertEqual(optimize(self.c, self.ship, Search(goal='damage', equipment_mode='stock'))['results'], [])

    def test_missile_single_salvo_and_bomb_payload_do_not_change_gun_score(self):
        before = ShipModel(self.c, self.ship).evaluate()
        missile = item('missile', 'Missile', Missile={'DamageTotal': 3200, 'Damage': {'Physical': 3200}, 'IsCluster': False})
        bomb = item('bomb', 'Bomb', Bomb={'DamageTotal': 46702, 'Damage': {'Physical': 22346, 'Energy': 24356}, 'IsCluster': False})
        self.c.items.update(missile=missile, bomb=bomb)
        for index, component in enumerate((missile, missile, bomb)):
            self.ship['Loadout'].append({'PortId': f'ordnance{index}', 'HardpointName': f'ordnance{index}',
                                         'ClassName': component['ClassName'], 'Type': component['Type']})
        self.ship['Weaponry'].update(Missiles={'Count': 3}, TotalMissiles=53102)
        model = ShipModel(self.c, self.ship)
        after = model.evaluate()
        self.assertEqual(after['metrics'], before['metrics'])
        self.assertEqual(after['missiles']['count'], 3)
        self.assertEqual(after['missiles']['groups'][0]['single_round_damage'], 3200)
        self.assertEqual(after['missiles']['carried_damage'], 53102)
        self.assertEqual(export_checks(model, after), [])
        # Export totals are rounded to one decimal; keep component precision.
        after['missiles']['carried_damage'] = 53101.96
        self.assertEqual(export_checks(model, after), [])
        after['missiles']['carried_damage'] = 53101.94
        self.assertEqual(export_checks(model, after)[0]['field'], 'missile_carried_damage')
        after['missiles']['carried_damage'] = None
        self.assertEqual(export_checks(model, after)[0]['field'], 'missile_carried_damage')
        after['missiles']['carried_damage'] = 53102
        after['missiles']['carried_damage'] += 1
        self.assertEqual(export_checks(model, after)[0]['field'], 'missile_carried_damage')

    def test_unknown_or_cluster_ordnance_is_not_an_invented_single_salvo(self):
        for cluster in (None, True):
            self.c.items['missile'] = item('missile', 'Missile', Missile={'DamageTotal': 500, 'IsCluster': cluster})
            self.ship['Loadout'] = [{'PortId': 'm', 'ClassName': 'missile', 'Type': 'Missile.Missile'}]
            r = missile_inventory(self.c, self.ship)
            self.assertEqual(r['carried_damage'], 500)
            self.assertIsNone(r['groups'][0]['single_round_damage'])
        self.c.items['missile']['Missile'].pop('DamageTotal')
        self.assertIsNone(missile_inventory(self.c, self.ship)['carried_damage'])


if __name__ == '__main__':
    unittest.main()
