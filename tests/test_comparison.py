import copy
import tempfile
import unittest

from citizensolver.comparison import compare_loadouts, replay
from citizensolver.engine import MODEL_VERSION, ShipModel
from citizensolver.equipment import annotate_equipment
from citizensolver.workbench import search_workbench, shortlist
from tests.helpers import market_fixture, fixture


class SavedComparison(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.catalogue = fixture(self.temp.name)
        self.ship = self.catalogue.ship('TEST_Ship')

    def spec(self, build):
        return {'ship':build['ship']['id'], 'equipment':build['equipment'], 'pips':build['power']['allocation'],
                'duration':build['scenario']['duration_seconds'], 'revision':build['data']['revision'],
                'model_version':build['model_version']}

    def test_same_conditions_types_distortion_and_ammo_timeline(self):
        self.catalogue.items['laser']['Weapon']['Modes'][0]['AlphaDistortion']=150
        model=ShipModel(self.catalogue,self.ship)
        energy, ballistic = self.spec(model.evaluate()), self.spec(model.evaluate({'p0':'cannon'}))
        report=compare_loadouts(self.catalogue,{'builds':[energy,ballistic], 'scenario':{'duration':120,'hit_fraction':.5}, 'target':energy})
        a,b=report['results']
        self.assertEqual(a['timeline'][0]['potential_damage']['Energy'],0)
        end=a['timeline'][-1]
        self.assertAlmostEqual(end['potential_damage']['Distortion'],end['potential_damage']['Energy']*1.5)
        self.assertEqual(end['potential_damage']['Physical'],0)
        self.assertEqual(b['timeline'][-1]['ammunition_remaining']['p0'],0)
        self.assertEqual(b['timeline'][-1]['potential_damage']['Physical'],15*180*.5)
        self.assertEqual(report['target_defense']['shield_hp'],1000)
        self.assertIsNone(report['destruction_seconds'])
        self.assertIsNone(report['disabled_seconds'])
        full=compare_loadouts(self.catalogue,{'builds':[ballistic], 'scenario':{'duration':120,'hit_fraction':1}})
        self.assertEqual(full['results'][0]['timeline'][-1]['ammunition_remaining'],b['timeline'][-1]['ammunition_remaining'])

    def test_version_requires_explicit_copy_and_exact_equipment_survives_changed_stock(self):
        build=ShipModel(self.catalogue,self.ship).evaluate()
        spec=self.spec(build); spec['revision']='old'
        with self.assertRaisesRegex(ValueError,'explicitly recalculate'):
            replay(self.catalogue,spec)
        result=replay(self.catalogue,spec,recalculate=True)
        self.assertEqual(result['metrics'],build['metrics'])
        self.assertEqual(spec['revision'],'old')
        self.ship['Loadout'][0]['ClassName']='cannon'
        self.ship['Weaponry']['FixedWeapons']['Weapons']=[{'ClassName':'cannon'}]
        self.catalogue._options.clear()
        result=replay(self.catalogue,spec,recalculate=True)
        self.assertEqual(result['equipment']['p0'],'laser')
        self.assertEqual(result['weapons'][0]['id'],'laser')
        spec['equipment'].pop('p0')
        with self.assertRaisesRegex(ValueError,'topology'):
            replay(self.catalogue,spec,recalculate=True)

    def test_changed_component_quantities_and_unknown_total(self):
        model=ShipModel(self.catalogue,self.ship)
        result=model.evaluate({'p0':'cannon','p1':'quiet'})
        result['loadout'].append(copy.deepcopy(result['loadout'][0]))
        self.catalogue.items['cannon']['UUID']='gun-id'
        report={'downloaded_at':'2026-11-11','items':{'gun-id':{'offers':[{'price':100,'shop':'A','reported_at':123,'game_version':'old'}]}}}
        annotate_equipment(result,self.catalogue,report)
        self.assertEqual(result['shopping']['known_subtotal'],200)
        self.assertIsNone(result['shopping']['total'])
        self.assertEqual(result['shopping']['items'][0]['quantity'],2)
        self.assertEqual(result['shopping']['items'][0]['offers'][0]['reported_at'],123)
        stock=annotate_equipment(model.evaluate(),self.catalogue,report)
        self.assertEqual(stock['shopping']['total'],0)
        self.assertTrue(stock['shopping']['complete'])

    def test_capacity_is_optional_and_not_a_required_crew_claim(self):
        self.ship.update(Crew=6,Cargo=20)
        body={'scope':'class','goal':'damage','min_cargo':10,'guided':True}
        result=search_workbench(self.catalogue,body,market=market_fixture(self.catalogue))
        self.assertTrue(result['results'])
        crew=result['results'][0]['explanation']['crew']
        self.assertEqual(crew['rated_capacity'],6)
        self.assertIsNone(crew['required'])
        self.assertEqual(search_workbench(self.catalogue,{**body,'max_crew':2},market=market_fixture(self.catalogue))['results'], [])
        result=search_workbench(self.catalogue,{**body,'min_cargo':30},market=market_fixture(self.catalogue))
        self.assertIn('below your minimum',result['skipped'][0]['reason'])

    def test_shortlist_collapses_identical_outcomes_but_preserves_ids_for_distinct_choices(self):
        a={'score':100,'ship':{'id':'a'},'metrics':{'reference_duration_dps':100,'signature':1000,'shield_regen':50},'market':{'auec':1000}}
        duplicate={**copy.deepcopy(a),'ship':{'id':'cosmetic'}}
        cheap={**copy.deepcopy(a),'ship':{'id':'cheap'},'score':95,'metrics':{**a['metrics'],'reference_duration_dps':95},'market':{'auec':400}}
        quiet={**copy.deepcopy(a),'ship':{'id':'quiet'},'score':94,'metrics':{**a['metrics'],'signature':500}}
        result=shortlist([a,duplicate,cheap,quiet],3)
        self.assertEqual([r['ship']['id'] for r in result],['a','cheap','quiet'])

    def test_multiple_generators_power_and_regeneration_at_low_high_power(self):
        for port_id, source in [('plant2',self.ship['Loadout'][1]),('shield2',self.ship['Loadout'][3])]:
            port=copy.deepcopy(source); port['PortId']=port_id; self.ship['Loadout'].append(port)
        model=ShipModel(self.catalogue,self.ship)
        low=model.evaluate(profile='stealth')
        high=model.evaluate(pips={**low['power']['allocation'],'p3':3,'shield2':3})
        self.assertEqual(low['power']['available'],14)  # Two 12-generation S1 plants: 6+6+2.
        self.assertEqual(low['metrics']['shield_hp'],2000)
        self.assertEqual(high['metrics']['shield_hp'],2000)
        self.assertAlmostEqual(low['metrics']['shield_regen'],200/3)
        self.assertEqual(high['metrics']['shield_regen'],200)
        self.assertTrue(high['feasible'])
