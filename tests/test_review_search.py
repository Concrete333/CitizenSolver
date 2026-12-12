"""Offline reproductions of B1/B3 using explicit identities and acquisition evidence."""
import copy
import tempfile
import unittest

from citizensolver.engine import ShipModel
from citizensolver.ship_roster import (
    exclusion,
    review_changes,
    reviewed_removals,
    reviewed_ships,
    seller_exceptions,
)
from citizensolver.validation import export_checks, validate_snapshot
from citizensolver.workbench import search_workbench
from tests.helpers import fixture, market_fixture


class ReviewSearch(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.c = fixture(self.temp.name)
        self.ship = self.c.ship('TEST_Ship')
        self.ship.update(Cargo=20)

    def clone(self, name, **values):
        self.c.ships[name] = {**copy.deepcopy(self.ship), 'ClassName':name, 'Name':name, **values}
        return self.c.ships[name]

    def test_find_requires_exact_review_and_route_without_inheriting_base_prices(self):
        for name in ('mission','unknown_TEMP','unpriced','historical','cosmetic','different','pledge'):
            self.clone(name)
        market = market_fixture(self.c)
        self.c.reviewed_ships['mission'] = {'status':'hidden','reason':'Mission copy'}
        del self.c.reviewed_ships['unknown_TEMP']
        self.assertIn('unknown_TEMP', {s['id'] for s in self.c.list_ships()})
        del market['ships']['unpriced']
        market['ships']['historical'] = {'usd':100, 'pledge_on_sale':False}
        market['ships']['pledge'] = {'usd':100, 'pledge_on_sale':True}
        for name in ('cosmetic','different'):
            self.c.reviewed_ships[name] = {'status':'variant','variant_of':'TEST_Ship','stats_differ':name=='different'}
        body = {'scope':'class','goal':'cargo'}
        r = search_workbench(self.c,body,market=market)
        self.assertEqual({x['ship']['id'] for x in r['results']}, {'TEST_Ship','different','pledge'})
        r = search_workbench(self.c,{**body,'include_variants':True},market=market)
        self.assertIn('cosmetic', {x['ship']['id'] for x in r['results']})
        del market['ships']['cosmetic']
        r = search_workbench(self.c,{**body,'include_variants':True},market=market)
        self.assertNotIn('cosmetic', {x['ship']['id'] for x in r['results']})
        # Exact owned/archived variants remain usable in Improve my ship.
        self.assertTrue(search_workbench(self.c,{'scope':'ship','ship':'unknown_TEMP','goal':'cargo'})['results'])

    def test_hauling_and_pilot_combat_exclude_zero_capacity_or_damage(self):
        self.clone('empty',Cargo=0)
        unarmed = self.clone('unarmed')
        unarmed['Loadout'] = [p for p in unarmed['Loadout'] if p['PortId'] != 'p0']
        market = market_fixture(self.c)
        for guided in (False,True):
            haul = search_workbench(self.c,{'scope':'class','goal':'cargo','guided':guided},market=market)
            self.assertTrue(haul['results'])
            self.assertTrue(all(x['metrics']['cargo_scu'] > 0 for x in haul['results']))
            combat = search_workbench(self.c,{'scope':'class','goal':'custom','activity':'combat','guided':guided,
                'search':{'weights':{'shields':100},'equipment_mode':'stock'}},market=market)
            self.assertTrue(combat['results'])
            self.assertTrue(all(x['metrics']['duration_dps'] > 0 for x in combat['results']))

    def test_direct_guided_list_is_a_prefix_of_the_same_ranking_after_price_filtering(self):
        ships = [('A', 2000, 1000), ('B', 1500, 750), ('C', 1000, 600), ('D', 300, 400)]
        for name, cargo, _ in ships:
            self.clone(name, Role='Cargo', Cargo=cargo)
        market = market_fixture(self.c)
        for name, _, price in ships:
            market['ships'][name.lower()]['auec'] = price
        body = {'scope': 'class', 'guided': True, 'role_first': True, 'activity': 'hauling', 'goal': 'cargo',
                'search': {'limit': 3, 'equipment_mode': 'stock'}}

        def ids(report):
            return [row['ship']['id'] for row in report['results']]

        uncapped = search_workbench(self.c, body, market=market)
        self.assertEqual(uncapped['ships_qualified'], 4)
        self.assertEqual(ids(uncapped), ['A', 'B', 'C'])
        full = search_workbench(self.c, {**body, 'search': {**body['search'], 'limit': 5}}, market=market)
        self.assertEqual(ids(full), ['A', 'B', 'C', 'D'])
        capped = search_workbench(self.c, {**body, 'max_auec': 750}, market=market)
        self.assertEqual(ids(capped), ['B', 'C', 'D'])
        for row, original in zip(capped['results'], full['results'][1:]):
            self.assertEqual(row['metrics'], original['metrics'])
            self.assertEqual(row['score'], original['score'])
            self.assertEqual(row['explanation'], original['explanation'])
        empty = search_workbench(self.c, {**body, 'max_auec': 399}, market=market)
        self.assertEqual(ids(empty), [])
        self.assertEqual(empty['ships_qualified'], 0)
        self.assertNotIn('suggestion', empty)

    def test_carrier_dependency_is_excluded_from_discovery_but_exact_ship_is_kept(self):
        snub = self.clone('snub')
        snub['Loadout'] = [p for p in snub['Loadout'] if p.get('Type', '').split('.')[0] != 'QuantumDrive']
        market = market_fixture(self.c)
        report = search_workbench(self.c, {'scope':'class','goal':'cargo'}, market=market)
        self.assertEqual([r['ship']['id'] for r in report['results']], ['TEST_Ship'])
        self.assertIn('Needs a carrier ship', report['skipped'][0]['reason'])
        exact = search_workbench(self.c, {'scope':'ship','ship':'snub','goal':'cargo'}, market=market)
        self.assertTrue(exact['results'])

    def test_guided_catalogue_ties_use_ship_identity_and_advanced_can_use_price_order(self):
        self.clone('tanker', Role='Heavy Refueling')
        miner = self.clone('miner', Role='Light Mining', Cargo=None)
        miner['Loadout'] = [p for p in miner['Loadout'] if p['PortId'] != 'p0']
        self.clone('miner_expensive', Role='Medium Mining')
        market = market_fixture(self.c)
        market['ships']['miner']['auec'] = 3000
        base = {'scope':'class','role_first':True,'guided':True,'search':{'equipment_mode':'stock'}}
        fight = search_workbench(self.c,{**base,'activity':'combat','goal':'damage'},market=market)
        self.assertEqual([r['ship']['id'] for r in fight['results']], ['TEST_Ship', 'miner_expensive', 'tanker'])
        mine = search_workbench(self.c,{**base,'activity':'mining','goal':'catalogue'},market=market)
        self.assertEqual([r['ship']['id'] for r in mine['results']], ['miner','miner_expensive'])
        self.assertIsNone(mine['results'][0]['metrics']['cargo_scu'])
        self.assertTrue(all(r['score']==0 for r in mine['results']))
        self.assertTrue(all('alternative' not in r for r in mine['results']))
        self.assertIn('Activity performance is unmodeled', mine['results'][0]['explanation']['reason'])
        advanced = search_workbench(self.c, {**base, 'activity':'mining', 'goal':'catalogue', 'guided':False}, market=market)
        self.assertEqual([r['ship']['id'] for r in advanced['results']], ['miner_expensive', 'miner'])
        with self.assertRaises(ValueError):
            search_workbench(self.c,{**base,'activity':'mining','goal':'catalogue','search':{'min_shield':2000}},market=market)

    def test_shield_disagreement_is_recorded_but_incorrect_fitted_sum_fails(self):
        shield=self.ship['Loadout'][3]
        self.ship['Loadout'] += [{**shield,'PortId':'second'},{**shield,'PortId':'third'}]
        self.ship['ShieldHp']=2000
        report=validate_snapshot(self.c)
        self.assertEqual(report['export_checks']['counts'],{})
        self.assertEqual(report['shield_hp_source_disagreements'][0]['modeled_fitted_hp'],3000)
        model = ShipModel(self.c, self.ship)
        r = model.evaluate()
        r['metrics']['shield_hp'] = 2000
        self.assertEqual(export_checks(model,r)[0]['field'],'fitted_shield_hp')
        # An active replacement changes HP while the spare's HP stays in the pool.
        replacement=copy.deepcopy(self.c.items['shield'])
        replacement.update(ClassName='replacement')
        replacement['Shield']['MaxShieldHealth'] = 2500
        self.c.items['replacement'] = replacement
        self.c.by_type['Shield'].append(replacement)
        self.c._options.clear()
        self.assertEqual(ShipModel(self.c,self.ship).evaluate({'p3':'replacement'})['metrics']['shield_hp'],4500)

    def test_pinned_target_roster_requires_exact_class_and_uuid(self):
        version = '4.10.3-LIVE.13165946'
        revision = '1ee423cdec5c9667d1ce9b4f2481cdeb3e9c5dd0'
        galaxy = 'RSI_Galaxy'
        cargo = 'RSI_Galaxy_TEMP_Cargo'
        stable = 'AEGS_Avenger_Titan'
        removed = 'AEGS_Hammerhead_Showdown'
        old = reviewed_ships('4.10.2-LIVE.12913470')
        records = {
            galaxy: {'UUID': '01051d26-084e-4b4f-9566-ebd2251db0aa'},
            cargo: {'UUID': 'e50eb3fc-bbc1-4baf-8878-8e8ca7e832ce'},
            stable: {'UUID': old[stable]['uuid']},
            removed: {'UUID': old[removed]['uuid']},
        }
        provisional = reviewed_ships(version, records, source_revision='f' * 40)
        self.assertEqual(set(provisional), {galaxy, cargo, stable})
        self.assertNotIn('uex_vehicle_id', provisional[galaxy])
        self.assertNotIn('stats_differ', provisional[cargo])
        self.c.reviewed_ships = provisional
        self.assertIsNone(exclusion(self.c, {'ClassName': cargo}, {'usd': 400, 'pledge_on_sale': True}))
        roster = reviewed_ships(version, records, source_revision=revision)
        self.assertEqual(set(roster), {galaxy, cargo, stable})
        self.assertEqual(roster[stable], old[stable])
        self.assertEqual(roster[galaxy]['uex_vehicle_id'], 90)
        self.assertEqual(roster[cargo]['variant_of'], galaxy)
        self.assertNotIn('uex_vehicle_id', roster[cargo])
        self.c.reviewed_ships = roster
        self.assertIsNone(exclusion(self.c, {'ClassName': galaxy}, {'usd': 400, 'pledge_on_sale': True}))
        self.assertIn('No recorded acquisition route', exclusion(self.c, {'ClassName': cargo}, {}))

        records[stable]['UUID'] = records[galaxy]['UUID']
        self.assertNotIn(stable, reviewed_ships(version, records, source_revision=revision))
        removals = reviewed_removals(version)
        self.assertEqual(len(removals), 6)
        self.assertEqual(removals[removed]['uuid'], old[removed]['uuid'])

    def test_live_identity_history_excludes_future_retired_changed_and_unreviewed_records(self):
        titan, redeemer, galaxy = 'AEGS_Avenger_Titan', 'AEGS_Redeemer', 'RSI_Galaxy'
        retired, alias = 'AEGS_Hammerhead_Showdown', 'AEGS_Redeemer_New'
        pinned = '4.10.3-LIVE.13165946'
        later = '5.0.0-LIVE.14000000'
        old = reviewed_ships('4.10.2-LIVE.12913470')
        records = {name: {'UUID': old[name]['uuid']} for name in (titan, redeemer, retired)}
        records.update({galaxy: {'UUID': '01051d26-084e-4b4f-9566-ebd2251db0aa'}, alias: records[redeemer]})
        self.assertEqual(set(reviewed_ships('4.10.3-LIVE.13165945', records)), {titan, redeemer, retired})
        self.assertEqual(reviewed_ships('4.10.3-PTU.13165946', records), {})
        self.assertEqual(reviewed_ships('4.10.1-LIVE.12800000', records), {})
        self.assertEqual(reviewed_removals('4.10.3-PTU.13165946'), {})
        self.assertEqual(reviewed_removals(later), reviewed_removals(pinned))
        carried = reviewed_ships(later, records, source_revision='1ee423cdec5c9667d1ce9b4f2481cdeb3e9c5dd0')
        self.assertEqual(set(carried), {titan, redeemer, galaxy})
        self.assertNotIn('pilot_remote_mounts', carried[redeemer])
        self.assertNotIn('uex_vehicle_id', carried[galaxy])
        identities, vehicle_ids = seller_exceptions()
        self.assertIn((galaxy, records[galaxy]['UUID']), identities)
        self.assertIn(90, vehicle_ids)

        candidate = dict(records, **{titan: {'UUID': 'new-uuid'}})
        del candidate[retired]
        del records[alias]
        self.assertNotIn(titan, reviewed_ships(later, candidate))
        self.assertEqual(review_changes(later, records, candidate), {
            'changed_ship_identities': {titan: {'previous_uuid': records[titan]['UUID'], 'current_uuid': 'new-uuid'}},
            'added_ship_ids': [alias],
            'retired_ship_ids': [retired],
        })
        self.assertEqual(review_changes(later, None, candidate)['changed_ship_identities'],
                         review_changes(later, records, candidate)['changed_ship_identities'])

    def test_reviewed_pilot_mount_annotation_is_build_specific(self):
        self.assertEqual(reviewed_ships('4.10.2-LIVE.12913470')['AEGS_Redeemer']['pilot_remote_mounts'],
                         ['hardpoint_turret_remote_front'])
        self.assertEqual(reviewed_ships('4.10.2-LIVE.99999999'),{})
        gun={**self.ship['Loadout'][0],'PortId':'remote.loadout.0'}
        self.ship['Loadout'].append({'PortId':'remote','HardpointName':'reviewed_remote',
                                    'IsPilotSlaveable':False,'Loadout':[gun]})
        self.ship['RemoteTurrets']=[{'HardpointName':'reviewed_remote'}]
        self.assertNotIn(gun['PortId'],ShipModel(self.c,self.ship).pilot_ports)
        self.c.reviewed_ships['TEST_Ship']['pilot_remote_mounts']=['reviewed_remote']
        model = ShipModel(self.c, self.ship)
        self.assertIn(gun['PortId'], model.pilot_ports)
        self.assertNotIn(gun['PortId'], model.exported_control_ports)
