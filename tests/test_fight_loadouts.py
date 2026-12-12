import copy
import tempfile
import unittest
from unittest.mock import patch

from citizensolver.engine import ModelError, ShipModel
from citizensolver.equipment import annotate_equipment
from citizensolver.fight_loadouts import context, score_build, search
from citizensolver.optimizer import Search
from tests.helpers import fixture


class FightUpgrades(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.c = fixture(temp.name)
        source = self.c.ships['TEST_Ship']
        source.update(ShieldsTotal={'Hp':1000,'Regen':100},Health=1000, Length=20, Width=10, Height=5, Size=2)
        source['FlightCharacteristics'].update(Speeds={'Scm':200,'BoostForward':500},AngularRates={'Pitch':60,'Yaw':60})
        for key, family in [('laser','Laser repeater'),('cannon','Ballistic cannon')]:
            self.c.items[key].update(UUID=key,DescriptionData={'Item Type':family})
        self.c.items['cannon']['Ammunition']['ImpactDamage']['Physical']=2000
        other=copy.deepcopy(source)
        other.update(ClassName='OTHER',Name='Opponent')
        # Its permanent gun stays stock while the tested ship can buy a replacement.
        other['Loadout'][0]['Editable']=False
        self.c.ships['OTHER']=other
        self.c.reviewed_ships['OTHER'] = {'status': 'player', 'evidence': 'synthetic fixture'}
        self.prices={'downloaded_at':'fixture','items':{'cannon':{'offers':[{'shop':'Factory','price':100}]}}}
        self.body={'ship':'TEST_Ship','scope':'ship','upgrade':True,'goal':'pvp','combat':{'opponent':'players','people':1},
                   'search':{'equipment_mode':'shop','full_flight_power':True}}

    def search(self):
        ship = self.c.ships[self.body['ship']]
        report = search(self.c, ship, Search(**self.body['search']), self.prices, self.body['combat'],
                        base_swaps=self.body.get('base_swaps'))
        return [annotate_equipment(build, self.c, self.prices) for build in report['results']]

    def test_paid_fit_must_beat_the_same_opponent_with_the_fitted_parts(self):
        build=self.search()[0]
        self.assertEqual((build['combat_outcome']['wins'], build['shopping']['total']), (1,100))
        self.assertGreater(build['score'],build['upgrade_baseline_score'])
        self.body['search']['seed_swaps']=build['swaps']
        kept=self.search()[0]
        self.assertEqual(kept['equipment'],build['equipment'])
        self.assertEqual(kept['shopping']['total'],0)
        self.assertFalse(kept['upgrade_improves_stock'])

    def test_solo_gains_must_not_cost_a_crewed_win(self):
        from unittest.mock import patch
        self.body['combat'].update(people=2,solo=True)
        crew_wins=41
        def results(catalogue, build, conditions, ctx):
            crew, solo=(crew_wins,36) if build['swaps'] else (42,30)
            return {**conditions,'wins':crew,'trials':54,'alone':{'wins':solo,'trials':54},
                    'score':(crew+solo)/108}
        with patch('citizensolver.fight_loadouts.evaluate_fit',side_effect=results):
            self.assertEqual(self.search()[0]['shopping']['total'],0)
            crew_wins=42
            upgrade=self.search()[0]
            self.assertEqual(upgrade['shopping']['total'],100)
            self.assertEqual(upgrade['combat_outcome']['alone']['baseline_wins'],30)

    def test_newly_finished_bounty_names_the_target_and_time(self):
        from citizensolver.fight import bounty_result
        before={'big_seconds':3600,'big_contracts':[{'target':'Redeemer','seconds':None}]}
        current=[{'target':'Redeemer','seconds':34.6}]
        self.assertEqual(bounty_result('big',current,34.6,before,True),
                         "Its standard guns can't finish the bounty against a Redeemer. With these parts it finishes in about 35 seconds.")
        self.assertIn("Can't finish any",bounty_result('big',before['big_contracts'],3600,before,True))

    def test_contracts_that_outlast_the_attacker_do_not_count_as_completed(self):
        from citizensolver.fight import P, bounty_result

        build = ShipModel(self.c, self.c.ships['TEST_Ship']).evaluate()
        measure, *_ = context(self.c, self.prices)
        contracts = [('OTHER', 'OTHER', 2), ('OTHER', 'OTHER', 4)]
        timings = [(20, {'stretched': True, 'dry': False}), (40, {'stretched': False, 'dry': False})]
        with patch.object(measure, 'contracts', return_value=contracts), patch.object(measure, 'contract_time', side_effect=timings):
            result = score_build(self.c, self.prices, build, {'opponent': 'big'})

        self.assertEqual(result['big_completed'], 1)
        self.assertEqual([c['seconds'] for c in result['big_contracts']], [None, 40])
        self.assertEqual([c['stretched'] for c in result['big_contracts']], [True, False])
        self.assertAlmostEqual(result['big_seconds'], (P['no_finish'] * 40) ** .5)
        summary = bounty_result('big', result['big_contracts'], result['big_seconds'], result, True)
        self.assertIn('Finishes 1 of 2', summary)
        self.assertIn('Survival shortfall in 1 of 2', summary)

    def test_unapplied_draft_is_priced_against_the_applied_fit(self):
        self.body['search']['seed_swaps'] = {'p0': 'cannon'}
        self.body['search']['locks'] = {'p0': 'cannon'}
        self.body['base_swaps'] = {}
        self.assertEqual(self.search()[0]['shopping']['total'], 100)
        self.prices = {'downloaded_at': 'withdrawn', 'items': {}}
        with self.assertRaisesRegex(ModelError, 'unavailable'):
            self.search()
        self.body['base_swaps'] = {'p0': 'cannon'}
        self.assertEqual(self.search()[0]['shopping']['total'], 0)

    def test_locked_stock_and_withdrawn_seller(self):
        self.body['search']['locks']={'p0':'laser'}
        self.assertEqual(self.search()[0]['shopping']['total'],0)
        self.body['search']['locks']={}
        self.prices={'downloaded_at':'new','items':{}}
        self.assertEqual(self.search()[0]['swaps'],{})

    def test_unoccupied_purchased_gun_stays_fitted_without_using_weapon_power(self):
        from citizensolver.comparison import replay
        from citizensolver.engine import ShipModel
        from citizensolver.fight_loadouts import context, fighting_stations
        ship = self.c.ships['TEST_Ship']
        turret = dict(ship['Loadout'][0], PortId='turret', HardpointName='turret', IsPilotSlaveable=False)
        ship['Loadout'].append(turret)
        swaps = {'turret': 'cannon'}
        original = ShipModel(self.c, ship)
        measure = context(self.c, self.prices)[0]
        solo = fighting_stations(original, measure, 0, swaps).evaluate(swaps)
        self.assertEqual(solo['swaps'], swaps)
        self.assertEqual([w['port'] for w in solo['weapons']], ['p0'])
        self.assertEqual(solo['power'], original.evaluate()['power'])
        crew = fighting_stations(original, measure, 1, swaps).evaluate(swaps)
        self.assertEqual({w['port'] for w in crew['weapons']}, {'p0', 'turret'})
        spec = {
            'ship': ship['ClassName'], 'equipment': solo['equipment'], 'pips': solo['power']['allocation'],
            'fight_ports': solo['fight_ports'], 'model_version': solo['model_version'],
            'revision': self.c.manifest['revision'],
        }
        self.assertEqual(replay(self.c, spec)['swaps'], swaps)

    def test_upgrade_search_with_two_turrets_at_one_console(self):
        from unittest.mock import patch

        from citizensolver.ship_facts import load_facts
        ship = self.c.ships['TEST_Ship']
        for port in ('bottom', 'rear'):
            ship['Loadout'].append(dict(ship['Loadout'][0], PortId=port, HardpointName=port, IsPilotSlaveable=False))
        controls = {'seats': {'bottom': 'copilot', 'rear': 'copilot'}, 'text': 'One copilot controls either turret.'}
        facts = {**load_facts(), 'ships': {'TEST_Ship': {'crew_guns': controls}}}
        self.body['combat']['people'] = 2
        self.body['search'].update(seed_swaps={'rear': 'cannon'}, locks={'rear': 'cannon'})
        with patch('citizensolver.ship_facts.load_facts', return_value=facts), patch('citizensolver.fight.load_facts', return_value=facts):
            build = self.search()[0]
        self.assertEqual({w['port'] for w in build['weapons']}, {'p0', 'rear'})
        self.assertEqual(build['combat_outcome']['modeled_gunners'], 1)

    def test_missing_opponents_or_price(self):
        self.prices['items']['cannon']['offers'][0]['price']=None
        self.assertIsNone(self.search()[0]['shopping']['total'])
        self.body['combat']={'opponent':'big','people':4}
        with self.assertRaisesRegex(ModelError, 'cannot be scored'):
            self.search()

