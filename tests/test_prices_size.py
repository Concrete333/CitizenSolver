"""Portable regressions for the real snapshot's B4/B5 price and size failures."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from citizensolver.catalogue import write_json
from citizensolver.market import (
    REVIEWED_UEX,
    exclusion,
    limits,
    read_market,
    sync_market,
    uex_prices,
)
from citizensolver.workbench import search_workbench, shortlist
from tests.helpers import REVISION, fixture, market_fixture


class PricesAndSize(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.c = fixture(self.temp.name)
        self.ship = self.c.ship('TEST_Ship')
        self.ship.update(UUID='exact-uuid', Cargo=20, Size=2)
        self.vehicles = [{'id':1, 'uuid':'exact-uuid', 'name_full':'Exact Ship'}]
        self.buy = [{'id':10, 'id_vehicle':1, 'id_terminal':20, 'terminal_name':'NPC shop',
                     'terminal_is_player_owned':0, 'price_buy':500, 'game_version':'4.10.2',
                     'date_modified':1791663553}]
        self.rent = [{**self.buy[0], 'id':11, 'price_rent':25}]

    def test_exact_identity_quotes_keep_rentals_separate_and_discard_bad_offers(self):
        bad = [{**self.buy[0], 'price_buy':v} for v in (0, -1, float('nan'), True)]
        bad += [{**self.buy[0], 'price_buy':1, 'terminal_is_player_owned':1},
                {**self.buy[0], 'price_buy':1, 'terminal_name':None}]
        records, missing = uex_prices(self.c, self.vehicles, self.buy + bad, self.rent)
        r = records['test_ship']
        self.assertEqual(missing, [])
        self.assertEqual(r['auec'],500)
        self.assertEqual(len(r['locations']),1)
        self.assertEqual(r['locations'][0]['game_version'],'4.10.2')
        self.assertEqual(r['locations'][0]['updated_at'],1791663553)
        self.assertEqual(r['rental_auec_per_day'],25)
        self.assertEqual(r['rental_locations'][0]['period_days'],1)
        self.assertIn('Over',exclusion(r,{'max_auec':30}))
        rental_only = uex_prices(self.c,self.vehicles,[],self.rent)[0]['test_ship']
        self.assertIn('No recorded',exclusion(rental_only,{'max_auec':30}))

    def test_duplicate_uuid_requires_reviewed_id_and_expected_name(self):
        # Real UEX Prowler/Utility and Guardian QI/MX pairs share UUIDs.
        vehicles = self.vehicles + [{'id':2,'uuid':'exact-uuid','name_full':'Different variant'}]
        self.assertEqual(uex_prices(self.c,vehicles,self.buy,self.rent)[0],{})
        self.c.reviewed_ships['TEST_Ship'].update(uex_vehicle_id=1,uex_vehicle_name='Exact Ship')
        self.assertEqual(uex_prices(self.c,vehicles,self.buy,self.rent)[0]['test_ship']['auec'],500)
        vehicles[0]['name_full']='Renamed unrelated ship'
        self.assertEqual(uex_prices(self.c,vehicles,self.buy,self.rent)[0],{})

    def test_reviewed_identity_replaces_legacy_uuid_without_name_or_variant_inheritance(self):
        self.c.ships['legacy'] = {**copy.deepcopy(self.ship), 'ClassName':'legacy'}
        self.c.ships['edition'] = {**copy.deepcopy(self.ship), 'ClassName':'edition', 'UUID':'edition-uuid'}
        self.ship['UUID']='current-uuid'
        self.c.reviewed_ships['TEST_Ship'].update(uex_vehicle_id=1,uex_vehicle_name='Exact Ship')
        records,missing = uex_prices(self.c,self.vehicles,self.buy,self.rent)
        self.assertEqual(set(records),{'test_ship'})
        self.assertEqual(set(missing),{'legacy','edition'})

    def test_reviewed_unpriced_base_overrides_a_priced_bomber_with_its_uuid(self):
        # The real base Retaliator UUID appears on UEX's Bomber configuration.
        # Its exported stock modules contain no torpedoes: use the reviewed base.
        vehicles=[*self.vehicles,{'id':2,'uuid':None,'name_full':'Base Ship'}]
        self.c.reviewed_ships['TEST_Ship'].update(uex_vehicle_id=2,uex_vehicle_name='Base Ship')
        r=uex_prices(self.c,vehicles,self.buy,self.rent)[0]['test_ship']
        self.assertEqual(r['uex_identity']['id'],2)
        self.assertIsNone(r['auec'])
        self.assertEqual(r['locations'],[])

    def test_later_build_does_not_fall_back_to_a_known_wrong_seller_identity(self):
        retaliator = 'AEGS_Retaliator'
        uuid = '93e1a434-f4fa-43ee-a40c-71bcae5073bc'
        self.c.ships[retaliator] = {**self.ship, 'ClassName': retaliator, 'UUID': uuid}
        vehicles = [{'id': 166, 'uuid': 'exact-uuid', 'name_full': 'Aegis Retaliator'},
                    {'id': 999, 'uuid': uuid, 'name_full': 'Aegis Retaliator Bomber'}]
        records, missing = uex_prices(self.c, vehicles, [], [])
        self.assertEqual(records, {})
        self.assertEqual(set(missing), {'TEST_Ship', retaliator})

    def test_cached_prices_follow_exact_snapshot_identities_and_seller_evidence(self):
        root = Path(self.temp.name)
        other = {**self.ship, 'ClassName': 'Other', 'UUID': 'other-uuid'}
        write_json(root / REVISION / 'ships.json', [self.ship, other])
        self.c.ships['Other'] = {**other, 'UUID': 'changed-uuid'}
        current_quote = {'auec': 500, 'price_source': 'UEX', 'in_game_listing': True,
                         'locations': [{'price': 500}], 'fleetyards_auec': 900,
                         'fleetyards_locations': [{'price': 900}], 'rental_auec_per_day': 25,
                         'uex_identity': {'id': 1, 'name': 'Exact Ship', 'basis': REVIEWED_UEX}}
        cached = {'identity_revision': REVISION, 'ships': {'test_ship': current_quote, 'other': {'auec': 100}}}
        path = root / 'market.json'
        write_json(path, cached)
        original = path.read_bytes()
        self.c.manifest['revision'] = 'b' * 40
        compatible = read_market(root, catalogue=self.c)
        self.assertEqual(compatible['identity_revision'], REVISION)
        self.assertEqual(compatible['ships'], {'test_ship': {'auec': 900, 'price_source': 'FleetYards',
                                                            'in_game_listing': True, 'locations': [{'price': 900}]}})
        self.c.reviewed_ships['TEST_Ship'].update(uex_vehicle_id=1, uex_vehicle_name='Exact Ship')
        self.assertEqual(read_market(root, catalogue=self.c)['ships'], {'test_ship': current_quote})
        self.c.manifest['revision'] = REVISION
        self.assertEqual(read_market(root, catalogue=self.c), cached)
        self.assertEqual(path.read_bytes(), original)

    def test_refresh_prefers_uex_retains_fleetyards_fallback_and_is_atomic(self):
        self.c.ships['fallback'] = {**self.ship,'ClassName':'fallback','UUID':'unmatched'}
        fy = {'items':[{'scIdentifier':key,'pledgePrice':100,'metrics':{'dockSize':'small'},
                        'availability':{'soldAt':[{'location':'Old shop','price':900}]}}
                       for key in ('TEST_Ship','fallback')], 'meta':{'pagination':{'totalPages':1}}}
        cache=Path(self.temp.name)/'market.json'
        with patch('citizensolver.market.Catalogue',return_value=self.c), patch(
                'citizensolver.market.get_json',side_effect=[fy,*[{'status':'ok','data':r}
                                                          for r in (self.vehicles,self.buy,self.rent)]]):
            result=sync_market(self.temp.name)
        current=result['ships']['test_ship']
        self.assertEqual((current['auec'],current['price_source'],current['fleetyards_auec']),(500,'UEX',900))
        self.assertEqual((current['usd'],current['hangar']),(100,'Small'))
        self.assertEqual(result['ships']['fallback']['auec'],900)
        self.assertEqual(result['ships']['fallback']['price_source'],'FleetYards')
        self.assertEqual(json.loads(cache.read_text(encoding='utf-8')),result)
        before=cache.read_bytes()
        with (
            patch('citizensolver.market.Catalogue', return_value=self.c),
            patch('citizensolver.market.get_json', side_effect=[fy, {'status': 'error', 'data': []}]),
            self.assertRaisesRegex(ValueError, 'previous cache retained'),
        ):
            sync_market(self.temp.name)
        self.assertEqual(cache.read_bytes(),before)

    def test_unknown_price_opt_in_counts_budget_uncertainty_without_bypassing_routes(self):
        market={'ships':{'test_ship':{'usd':100,'pledge_on_sale':True,'rental_auec_per_day':25}}}
        body={'scope':'class','goal':'cargo','max_auec':1000}
        excluded=search_workbench(self.c,body,market=market)
        self.assertEqual(excluded['price_coverage']['excluded_for_missing_budget_price'],1)
        included=search_workbench(self.c,{**body,'include_unknown_prices':True},market=market)
        self.assertEqual(included['price_coverage']['returned_with_unknown_budget_price'],1)
        self.assertEqual(included['results'][0]['budget_unknown'],['AUEC'])
        self.assertIn('Budget cannot be checked',included['results'][0]['explanation']['unknowns'][-1])
        self.assertEqual(search_workbench(self.c,{**body,'include_unknown_prices':True,'max_usd':99},market=market)['results'],[])
        self.assertEqual(search_workbench(self.c,{**body,'include_unknown_prices':True,'require_ingame':True},market=market)['results'],[])
        market['ships']['test_ship']['pledge_on_sale']=False
        self.assertEqual(search_workbench(self.c,{**body,'include_unknown_prices':True},market=market)['results'],[])

    def test_size_filter_boundaries_preserve_global_scores_and_one_sorted_list(self):
        for size in (1,3,4,5,6,None):
            key='size'+str(size)
            self.c.ships[key]={**copy.deepcopy(self.ship),'ClassName':key,'Name':key,'Size':size,
                               'Cargo':(size or 7)*10}
        market=market_fixture(self.c)
        body={'scope':'class','goal':'cargo','search':{'limit':10}}
        all_rows=search_workbench(self.c,body,market=market)['results']
        scores={r['ship']['id']:r['score'] for r in all_rows}
        self.assertEqual(len(all_rows),7)
        for band,sizes in [('small',{1,2}),('medium',{3,4}),('large',{5,6})]:
            report=search_workbench(self.c,{**body,'ship_size':band},market=market)
            rows=report['results']
            self.assertEqual({r['ship']['size'] for r in rows},sizes)
            self.assertEqual([r['score'] for r in rows],sorted([scores[r['ship']['id']] for r in rows],reverse=True))
            self.assertTrue(any(r['reason']=='Ship size unknown' for r in report['skipped']))
            self.assertEqual(report['request']['ship_size'],band)
        for bad in ('capital', 4, True):
            with self.assertRaises(ValueError):
                limits({'ship_size': bad})
        with self.assertRaises(ValueError):
            limits({'include_unknown_prices': 'true'})

    def test_guided_alternatives_are_ranked_even_when_cheapest_is_selected_first(self):
        def row(score,damage,price):
            return {'score':score,'metrics':{'reference_duration_dps':damage},'market':{'auec':price}}
        rows=shortlist([row(100,100,1000),row(99,150,1000),row(91,100,100)],3,'custom',{'firepower':100})
        self.assertEqual([r['score'] for r in rows],[100,99,91])
