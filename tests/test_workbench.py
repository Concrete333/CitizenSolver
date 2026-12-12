import copy
import json
import re
import time
import unittest
from urllib.request import Request, urlopen

from citizensolver.engine import ShipModel
from citizensolver.market import exclusion, limits, normalize
from citizensolver.optimizer import Search, optimize
from citizensolver.server import handler
from citizensolver.workbench import search_workbench
from tests.helpers import CatalogueTestCase, market_fixture, running_server


class Workbench(CatalogueTestCase):
    def setUp(self):
        super().setUp()
        self.ship.update(Cargo=6, Health=1000, Armor={**self.ship["Armor"], "Health": 100})

    def test_weights_reject_invalid_budgets(self):
        for weights in ({"firepower": 101}, {"stealth": -5, "firepower": 105}, {"unknown": 100}, {"firepower": float('nan')}, {}, {"hull": True}):
            with self.subTest(weights=weights), self.assertRaises(ValueError):
                Search(goal="custom", weights=weights)

    def test_custom_priority_changes_the_selected_build(self):
        loud = copy.deepcopy(self.catalogue.items["laser"])
        loud.update(ClassName="loud", Name="Loud gun", Emission={"Em": {"Maximum": 50000}, "Ir": 1000})
        loud["Weapon"]["Modes"][0]["AlphaEnergy"] = 10000
        loud["Ammunition"]["ImpactDamage"]["Energy"] = 10000
        self.catalogue.items["loud"] = loud
        self.catalogue.by_type["WeaponGun"].append(loud)
        damage = optimize(self.catalogue, self.ship, Search(goal="custom", weights={"firepower": 100}, limit=1))
        stealth = optimize(self.catalogue, self.ship, Search(goal="custom", weights={"stealth": 100}, limit=1))
        self.assertGreater(damage["results"][0]["metrics"]["duration_dps"], stealth["results"][0]["metrics"]["duration_dps"])
        self.assertGreater(damage["results"][0]["metrics"]["em"], stealth["results"][0]["metrics"]["em"])

    def test_unknown_prioritized_stat_excludes_build(self):
        self.ship.pop("Cargo")
        r = optimize(self.catalogue, self.ship, Search(goal="custom", weights={"cargo":100}, limit=1))
        self.assertEqual(r["results"], [])

    def test_unarmed_ship_can_be_evaluated_for_noncombat_goal(self):
        self.ship["Loadout"] = [p for p in self.ship["Loadout"] if p["PortId"] != "p0"]
        self.ship["Weaponry"] = {}
        model = ShipModel(self.catalogue, self.ship)
        evaluated = model.evaluate()
        self.assertEqual(evaluated["metrics"]["duration_dps"], 0)
        self.assertNotIn("weapons", evaluated["power"]["allocation"])
        self.assertTrue(optimize(self.catalogue, self.ship, Search(goal="shields"))["results"])

    def test_shield_upgrade_offers_same_capacity_with_faster_recharge(self):
        shield = copy.deepcopy(self.catalogue.items['shield'])
        shield.update(ClassName='strong_shield', Name='Strong shield', UUID='strong_shield')
        shield['Shield']['MaxShieldHealth'] = 3000
        quick = copy.deepcopy(shield)
        quick.update(ClassName='quick_shield', Name='Quick shield', UUID='quick_shield')
        quick['Shield']['MaxShieldRegen'] = 200
        laser = copy.deepcopy(self.catalogue.items['laser'])
        laser.update(ClassName='strong_laser', Name='Strong laser', UUID='strong_laser')
        laser['Weapon']['Modes'][0]['AlphaEnergy'] = 500
        laser['Ammunition']['ImpactDamage']['Energy'] = 500
        for typ, component in [('Shield', shield), ('Shield', quick), ('WeaponGun', laser)]:
            self.catalogue.items[component['ClassName']] = component
            self.catalogue.by_type[typ].append(component)
        sellers = {'downloaded_at':'fixture', 'items':{
            name:{'offers':[{'price': price, 'shop':'Fixture seller'}]}
            for name, price in [('strong_shield', 15000), ('quick_shield', 37500), ('strong_laser', 22500)]}}
        request = {'scope':'ship', 'ship':'TEST_Ship', 'goal':'shields', 'upgrade':True,
                   'search':{'equipment_mode':'shop', 'full_flight_power':True, 'beam':3, 'passes':1}}
        report = search_workbench(self.catalogue, request, component_market=sellers)
        shield_only, faster_recharge = report['results']
        self.assertEqual(shield_only['metrics']['shield_hp'], faster_recharge['metrics']['shield_hp'])
        self.assertEqual(shield_only['metrics']['shield_hp'], 3000)
        self.assertEqual(shield_only['shopping']['total'], 15000)
        self.assertEqual(faster_recharge['shopping']['total'], 37500)
        self.assertGreater(faster_recharge['metrics']['shield_regen'], shield_only['metrics']['shield_regen'])
        self.assertEqual(faster_recharge['equipment']['p0'], shield_only['equipment']['p0'])

        owned = search_workbench(self.catalogue, {**request, 'base_swaps': shield_only['swaps'],
            'base_pips': shield_only['power']['allocation']}, component_market=sellers)
        [keep_shield] = owned['results']
        self.assertEqual(owned['baseline']['metrics']['shield_hp'], 3000)
        self.assertEqual(owned['baseline']['power']['allocation'], shield_only['power']['allocation'])
        self.assertEqual(keep_shield['parts_owned'], shield_only['equipment'])
        self.assertEqual(keep_shield['shopping']['items'], [])
        self.assertEqual(keep_shield['shopping']['total'], 0)
        self.assertFalse(keep_shield['upgrade_improves_stock'])

        self.catalogue.items['flight']['Ifcs']['MaxSpeed'] = 1010
        speed_request = {'scope':'ship', 'ship':'TEST_Ship', 'goal':'speed', 'upgrade':True,
                         'search':{'equipment_mode':'shop', 'full_flight_power':True, 'beam':3, 'passes':1}}
        [same_speed] = search_workbench(self.catalogue, speed_request, component_market=sellers)['results']
        self.assertEqual(same_speed['metrics']['max_speed'], 1010)
        self.assertEqual(same_speed['shopping']['total'], 0)
        self.assertFalse(same_speed['upgrade_improves_stock'])
        speed_request['search']['min_shield'] = 3000
        [meets_limits] = search_workbench(self.catalogue, speed_request, component_market=sellers)['results']
        self.assertEqual(meets_limits['metrics']['max_speed'], 1010)
        self.assertEqual(meets_limits['metrics']['shield_hp'], 3000)
        self.assertEqual(meets_limits['shopping']['total'], 15000)
        self.assertIn('requirements', meets_limits['upgrade_offer'])

    def test_market_identity_and_missing_prices_are_not_free(self):
        records = normalize([{"scIdentifier":"TEST_Ship", "pledgePrice":100, "price":25,
                              "metrics":{"size":"small", "dockSize":"large"},
                              "availability":{"soldAt":[{"location":"Shop", "price":12345}]}}])
        record = records["test_ship"]
        self.assertEqual(record["hangar"], "Large")
        self.assertEqual(record["auec"], 12345)
        self.assertIn("larger", exclusion(record,{"hangar":"Medium"}))
        self.assertIsNone(exclusion(record,{"hangar":"Extra Large", "max_usd":100, "max_auec":12345}))
        self.assertIsNotNone(exclusion(record,{"max_usd":100,"max_auec":10000}))
        self.assertIsNotNone(exclusion({}, {"max_auec":1000000}))
        no_listing = normalize([{"scIdentifier":"x","price":25}])["x"]
        self.assertIsNone(no_listing["auec"])
        self.assertIsNotNone(exclusion(no_listing, {"require_ingame":True}))
        with self.assertRaises(ValueError):
            limits({"max_usd":float('nan')})

    def test_owned_shield_reused_in_another_socket_without_rebuying(self):
        self.catalogue.items['flight']['Ifcs']['MaxSpeed'] = 1010
        strong = copy.deepcopy(self.catalogue.items['shield'])
        strong.update(ClassName='strong', UUID='strong')
        strong['Shield']['MaxShieldHealth'] = 3000
        self.catalogue.items['strong'] = strong
        self.catalogue.by_type['Shield'].append(strong)
        socket = next(row for row in self.ship['Loadout'] if row['PortId'] == 'p3')
        self.ship['Loadout'].append({**socket, 'PortId':'p5', 'HardpointName':'slot5'})
        market = {'downloaded_at':'fixture', 'items':{'strong':{'offers':[
            {'shop':'Fixture seller', 'price':15000}, {'shop':None, 'price':1}]}}}
        locks = {'p5':'strong'}
        request = {'scope':'ship', 'ship':'TEST_Ship', 'goal':'speed', 'upgrade':True, 'max_parts_auec':0,
                   'base_swaps':{'p3':'strong'},
                   'search':{'equipment_mode':'shop', 'locks':locks, 'full_flight_power':True}}
        [moved] = search_workbench(self.catalogue, request, component_market=market)['results']
        self.assertEqual(moved['equipment']['p3'], 'shield')
        self.assertEqual(moved['equipment']['p5'], 'strong')
        self.assertEqual(moved['shopping']['total'], 0)
        self.assertEqual(moved['shopping']['items'], [])

        locks['p3'] = 'strong'
        request['max_parts_auec'] = 15000
        [extra] = search_workbench(self.catalogue, request, component_market=market)['results']
        self.assertEqual(extra['shopping']['total'], 15000)
        self.assertEqual([(row['id'], row['quantity']) for row in extra['shopping']['items']], [('strong', 1)])

    def test_parts_budget_selects_the_best_affordable_fit(self):
        strong = copy.deepcopy(self.catalogue.items['shield'])
        strong.update(ClassName='strong', UUID='strong')
        strong['Shield']['MaxShieldHealth'] = 3000
        self.catalogue.items['strong'] = strong
        self.catalogue.by_type['Shield'].append(strong)
        socket = next(row for row in self.ship['Loadout'] if row['PortId'] == 'p3')
        self.ship['Loadout'].append({**socket, 'PortId':'p5', 'HardpointName':'slot5'})
        market = {'downloaded_at':'fixture', 'items':{'strong':{'offers':[
            {'shop':'Fixture seller', 'price':15000}]}}}
        request = {'scope':'ship', 'ship':'TEST_Ship', 'goal':'shields', 'upgrade':True,
                   'search':{'equipment_mode':'shop', 'full_flight_power':True, 'beam':3, 'passes':1}}
        for ceiling, expected_hp, cost in ((0, 2000, 0), (15000, 4000, 15000), (30000, 6000, 30000), (None, 6000, 30000)):
            with self.subTest(ceiling=ceiling):
                report = search_workbench(self.catalogue, {**request, 'max_parts_auec':ceiling}, component_market=market)
                self.assertEqual(report['results'][0]['metrics']['shield_hp'], expected_hp)
                self.assertEqual(report['results'][0]['shopping']['total'], cost)
                if ceiling is not None:
                    self.assertTrue(all(row['shopping']['total'] <= ceiling for row in report['results']))

        owned = search_workbench(self.catalogue, {**request, 'max_parts_auec':15000, 'base_swaps':{'p3':'strong'}},
                                 component_market=market)
        self.assertEqual(owned['baseline']['metrics']['shield_hp'], 4000)
        [best, *_] = owned['results']
        self.assertEqual(best['metrics']['shield_hp'], 6000)
        self.assertEqual(best['shopping']['total'], 15000)

        market['items']['strong']['offers'][0]['price'] = None
        [with_unknown_cost] = search_workbench(self.catalogue, request, component_market=market)['results']
        self.assertIsNone(with_unknown_cost['shopping']['total'])
        [known_stock] = search_workbench(self.catalogue, {**request, 'max_parts_auec':30000},
                                         component_market=market)['results']
        self.assertEqual(known_stock['metrics']['shield_hp'], 2000)
        request['search']['min_shield'] = 3000
        held = search_workbench(self.catalogue, {**request, 'max_parts_auec':30000}, component_market=market)
        self.assertFalse(held['results'])
        self.assertIn('parts budget using recorded prices', held['skipped'][0]['reason'])
        with self.assertRaisesRegex(ValueError, 'finite nonnegative'):
            search_workbench(self.catalogue, {**request, 'max_parts_auec':-1}, component_market=market)
        with self.assertRaisesRegex(ValueError, 'only when improving one ship'):
            search_workbench(self.catalogue, {**request, 'scope':'class', 'max_parts_auec':30000}, component_market=market)

    def test_filters_apply_to_specific_ship_and_class(self):
        market = {"ships":{"test_ship":{"usd":100,"auec":1000,"hangar":"Small","in_game_listing":True}}}
        for scope in ("ship", "class"):
            result = search_workbench(self.catalogue, {"scope":scope,"ship":"TEST_Ship","goal":"cargo","max_usd":99}, market=market)
            self.assertEqual(result["results"], [])
            self.assertEqual(result["ships_eligible"], 0)
            self.assertIn("budget", result["skipped"][0]["reason"])

    def test_quick_upgrade_buys_part_of_a_compatible_group(self):
        strong = copy.deepcopy(self.catalogue.items['shield'])
        strong.update(ClassName='strong', UUID='strong')
        strong['Shield']['MaxShieldHealth'] = 3000
        self.catalogue.items['strong'] = strong
        self.catalogue.by_type['Shield'].append(strong)
        socket = next(row for row in self.ship['Loadout'] if row['PortId'] == 'p3')
        self.ship['Loadout'].extend({**socket, 'PortId':f'p{i}', 'HardpointName':f'slot{i}', 'Path':[f'slot{i}']}
                                    for i in range(5, 10))
        self.ship['PowerPools']['Shield']['Size'] = 6
        self.catalogue.items['plant']['ResourceNetwork']['Generation']['Power'] = 24
        market = {'downloaded_at':'fixture', 'items':{'strong':{'offers':[
            {'shop':'Fixture seller', 'price':10000}]}}}
        request = {'scope':'ship', 'ship':'TEST_Ship', 'goal':'shields', 'upgrade':True, 'base_swaps':{},
                   'max_parts_auec':45000,
                   'search':{'equipment_mode':'shop', 'full_flight_power':True, 'beam':3, 'passes':1}}
        report = search_workbench(self.catalogue, request, component_market=market)
        best = report['results'][0]
        self.assertEqual(best['metrics']['shield_hp'], 14000)
        self.assertEqual(best['shopping']['total'], 40000)
        self.assertEqual([(item['id'], item['quantity']) for item in best['shopping']['items']], [('strong', 4)])
        self.assertTrue(report['searches'][0]['isolated_shields'])
        self.assertEqual(report['searches'][0]['shield_socket_plans'], 64)

        request['search']['max_evaluations'] = 10
        limited = search_workbench(self.catalogue, request, component_market=market)
        self.assertLessEqual(limited['searches'][0]['evaluations'], 10)
        self.assertTrue(limited['searches'][0]['evaluation_limit_reached'])

    def test_cargo_compares_ship_capacity_not_ore_or_generic_size(self):
        with self.assertRaisesRegex(ValueError, "combat constraints"):
            search_workbench(self.catalogue, {"scope":"class","goal":"cargo","search":{"min_range":1000}})
        other = copy.deepcopy(self.ship)
        other.update(ClassName="TEST_Hauler",Name="Test Hauler",Cargo=100,Size=1)
        self.ship["Size"] = 9
        self.catalogue.ships[other["ClassName"]] = other
        market = market_fixture(self.catalogue)
        market['ships']['test_ship']['hangar'] = 'Small'
        market['ships']['test_hauler']['hangar'] = 'Large'
        result = search_workbench(self.catalogue, {"scope":"class","goal":"cargo"}, market=market)
        self.assertEqual(result["results"][0]["ship"]["id"], "TEST_Hauler")
        limited = search_workbench(self.catalogue, {"scope":"class","goal":"cargo","hangar":"Small"}, market=market)
        self.assertEqual([r["ship"]["id"] for r in limited["results"]], ["TEST_Ship"])

    def test_browser_assets_and_background_search(self):
        with running_server(handler(self.catalogue, data_folder=self.root)) as base:
            with urlopen(base + "/") as response:
                page = response.read()
                self.assertIn(b'Show my ships', page)
                self.assertIn("img-src 'self' https://theconcretefoundry.com https://api.fleetyards.net https://storage.fltyrd.net;",response.headers['Content-Security-Policy'])
            scripts = re.findall(r'<script defer src="(/[^"]+\.js)"', page.decode('utf-8'))
            self.assertIn('/app.js', scripts)
            for path in scripts:
                with self.subTest(script=path), urlopen(base + path, timeout=5) as response:
                    self.assertEqual(response.headers.get_content_type(), 'text/javascript')
                    source = response.read()
                    self.assertTrue(source)
                    if path == '/session.js':
                        self.assertIn(b'SessionPicks', source)
                    if path == '/ship-ui.js':
                        self.assertIn(b'cardHTML', source)
            with urlopen(base + '/brand/tile-ground.webp') as response:
                self.assertEqual(response.headers.get_content_type(),'image/webp')
            with urlopen(base + "/api/options") as response:
                self.assertIn("hangars", json.load(response))
            request = Request(base + "/api/search", data=json.dumps({"scope":"ship","ship":"TEST_Ship","goal":"cargo"}).encode(),headers={"Content-Type":"application/json"})
            with urlopen(request) as response:
                self.assertEqual(response.status,202)
                job = json.load(response)
            deadline = time.monotonic()+5
            while time.monotonic() < deadline:
                with urlopen(base + "/api/jobs/" + job["id"]) as response:
                    state = json.load(response)
                if state["status"] != "running":
                    break
                time.sleep(.01)
            self.assertEqual(state["status"], "complete")
            self.assertEqual(state["result"]["results"][0]["metrics"]["cargo_scu"], 6)


if __name__ == "__main__":
    unittest.main()
