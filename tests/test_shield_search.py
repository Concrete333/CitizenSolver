import json
from copy import deepcopy
from itertools import product
from unittest.mock import patch

from citizensolver.engine import ShipModel
from citizensolver.equipment import annotate_equipment
from citizensolver.optimizer import POWER_POLICIES, Search, optimize
from citizensolver.precompute import build_ship, compile_catalogue
from tests.helpers import CatalogueTestCase, market_fixture


class ShieldSearch(CatalogueTestCase):
    def setUp(self):
        super().setUp()
        self.market = {'downloaded_at': 'fixture', 'items': {}}
        self.catalogue.manifest['game_version'] = '4.10.3-LIVE.123'

    def add_shield(self, name, hp, regen, cost, *, power=None):
        item = deepcopy(self.catalogue.items['shield'])
        item.update(ClassName=name, UUID=name)
        item['Shield'].update(MaxShieldHealth=hp, MaxShieldRegen=regen)
        if power is not None:
            item['ResourceNetwork']['Usage']['Power'] = {'Minimum': power, 'Maximum': power}
        self.catalogue.items[name] = item
        self.catalogue.by_type['Shield'].append(item)
        self.market['items'][name] = {'offers': [{'shop': 'Fixture seller', 'price': cost, 'game_version': '4.10.2'}]}
        return item

    def install_shield_socket(self):
        socket = next(port for port in self.ship['Loadout'] if port['PortId'] == 'p3')
        self.ship['Loadout'].append({**socket, 'PortId': 'p5', 'HardpointName': 'slot5'})

    def test_retained_build_respects_full_flight_and_exact_locks(self):
        self.add_shield('strong', 3000, 150, 1000)
        model = ShipModel(self.catalogue, self.ship)
        pips = model.evaluate()['power']['allocation']
        pips['p4'] = 1
        request = Search(goal='stealth', equipment_mode='stock', full_flight_power=True)
        report = optimize(self.catalogue, self.ship, request, model=model, base_swaps={}, base_pips=pips,
                          purchase=True, max_parts_auec=0)
        self.assertEqual(report['baseline']['power']['allocation']['p4'], 1)
        self.assertTrue(report['results'])
        self.assertTrue(all(result['power']['allocation']['p4'] == 4 for result in report['results']))

        request = Search(goal='shields', equipment_mode='shop', locks={'p3': 'strong'}, full_flight_power=True)
        report = optimize(self.catalogue, self.ship, request, self.market, base_swaps={}, purchase=True)
        self.assertEqual(report['baseline']['equipment']['p3'], 'shield')
        self.assertTrue(report['results'])
        self.assertTrue(all(result['equipment']['p3'] == 'strong' for result in report['results']))

    def test_isolated_capacity_and_cost_match_exhaustive_choices(self):
        self.install_shield_socket()
        self.add_shield('strong', 3000, 150, 15000)
        self.add_shield('quick', 3000, 250, 60000)
        self.market['items']['strong']['offers'].append(
            {'shop': 'Local price', 'price': 15553, 'game_version': '4.10.3'})
        request = Search(goal='shields', equipment_mode='shop', full_flight_power=True)
        model = ShipModel(self.catalogue, self.ship)
        measured = []
        for names in product(('shield', 'strong', 'quick'), repeat=2):
            for profile in POWER_POLICIES:
                fit = model.evaluate(dict(zip(('p3', 'p5'), names)), profile=profile, full_flight_power=True)
                if fit['feasible']:
                    annotate_equipment(fit, self.catalogue, self.market)
                    measured.append((fit['metrics']['shield_hp'], -fit['shopping']['total']))
        for cap in (0, 14999, 15000, 29999, 30000, None):
            with self.subTest(cap=cap):
                report = optimize(self.catalogue, self.ship, request, self.market, model=model, purchase=True,
                                  max_parts_auec=cap)
                first = annotate_result(report['results'][0], self.catalogue, self.market)
                expected = max(pair for pair in measured if cap is None or -pair[1] <= cap)
                self.assertEqual((first['metrics']['shield_hp'], -first['shopping']['total']), expected)
                self.assertTrue(report['search']['isolated_shields'])
                self.assertLess(report['search']['engine_calls'], 27)
        choices = [annotate_result(fit, self.catalogue, self.market) for fit in report['results']]
        self.assertEqual([fit['shopping']['total'] for fit in choices], [30000, 120000, 15000])
        self.assertEqual(choices[0]['shopping']['quote_patch'],
                         {'active_patch': '4.10.3', 'matching_patch_total': 31106,
                          'needs_earlier_patch': True, 'needs_other_patch': False})
        self.assertEqual(choices[0]['shopping']['items'][0]['component_class'], 'strong')

    def test_power_constrained_shields_use_broader_search(self):
        self.add_shield('strong', 3000, 300, 1000, power=8)
        plant = self.catalogue.items['quiet']
        plant['UUID'] = 'quiet'
        plant['ResourceNetwork']['Generation']['Power'] = 20
        self.market['items']['quiet'] = {'offers': [{'shop': 'Fixture seller', 'price': 2000}]}
        model = ShipModel(self.catalogue, self.ship)
        request = Search(goal='shields', equipment_mode='shop', full_flight_power=True, min_shield=3000)
        report = optimize(self.catalogue, self.ship, request, self.market, model=model, purchase=True)
        self.assertFalse(report['search']['isolated_shields'])
        best = annotate_result(report['results'][0], self.catalogue, self.market)
        self.assertEqual(best['swaps'], {'p1':'quiet', 'p3':'strong'})
        self.assertEqual(best['shopping']['total'], 3000)
        expected = []
        for shield, plant, profile in product(('shield', 'strong'), ('plant', 'quiet'), POWER_POLICIES):
            candidate = model.evaluate({'p1':plant, 'p3':shield}, profile=profile, full_flight_power=True)
            if candidate['feasible']:
                annotate_equipment(candidate, self.catalogue, self.market)
                expected.append((candidate['metrics']['shield_hp'], -candidate['shopping']['total']))
        self.assertEqual((best['metrics']['shield_hp'], -best['shopping']['total']), max(expected))

    def test_neighboring_power_preserves_stock_parts_and_meets_competing_limits(self):
        self.catalogue.items['laser']['ResourceNetwork']['Usage']['Power']['Maximum'] = 4
        model = ShipModel(self.catalogue, self.ship)
        low = model.evaluate(profile='stealth', full_flight_power=True)
        pips = {**low['power']['allocation'], 'weapons': 2}
        neighbor = model.evaluate(profile='stealth', pips=pips, full_flight_power=True)
        request = Search(goal='stealth', equipment_mode='stock', full_flight_power=True, damage_floor=0,
                         min_dps=neighbor['metrics']['reference_duration_dps'], max_em=neighbor['metrics']['em'])
        normal = [model.evaluate(profile=policy, full_flight_power=True) for policy in POWER_POLICIES]
        self.assertTrue(all(f['metrics']['reference_duration_dps'] < request.min_dps or
                            f['metrics']['em'] > request.max_em for f in normal))
        report = optimize(self.catalogue, self.ship, request, model=model, purchase=True)
        [best] = report['results']
        self.assertEqual(best['power']['allocation'], pips)
        self.assertEqual(best['equipment'], low['equipment'])
        self.assertEqual(report['search']['adjacent_weapon_pip_checks'], 1)

    def test_seller_change_reuses_bank_details_for_unaffected_hulls(self):
        self.add_shield('strong', 3000, 150, 15000)
        unshielded = deepcopy(self.ship)
        unshielded.update(ClassName='TEST_Unshielded', Name='Unshielded')
        unshielded['Loadout'] = [row for row in unshielded['Loadout'] if row['PortId'] != 'p3']
        self.catalogue.ships[unshielded['ClassName']] = unshielded
        market = market_fixture(self.catalogue)
        recipes = [{'goal': 'shields'}]
        old_equipment = {**self.market, 'items': {}}
        old = compile_catalogue(self.catalogue, market, old_equipment, self.root, recipes=recipes)
        with patch('citizensolver.precompute.build_ship', wraps=build_ship) as build:
            new = compile_catalogue(self.catalogue, market, self.market, self.root, recipes=recipes)
        self.assertNotEqual(old['generation'], new['generation'])
        self.assertEqual([args[1]['ClassName'] for args, _ in build.call_args_list], ['TEST_Ship'])
        old_unshielded = next(row for row in old['ships'] if row['ship']['id'] == 'TEST_Unshielded')
        new_unshielded = next(row for row in new['ships'] if row['ship']['id'] == 'TEST_Unshielded')
        self.assertEqual(old_unshielded['candidates'], new_unshielded['candidates'])
        detail = json.loads((self.root / 'precomputed' / new['generation'] / new_unshielded['file']).read_bytes())
        self.assertEqual(detail['generation'], new['generation'])
        new_shielded = next(row for row in new['ships'] if row['ship']['id'] == 'TEST_Ship')
        self.assertTrue(any('shop' in row.get('shield_choices', []) and row['metrics']['shield_hp'] == 3000
                            for row in new_shielded['candidates']))


def annotate_result(result, catalogue, market):
    annotate_equipment(result, catalogue, market)
    return result
