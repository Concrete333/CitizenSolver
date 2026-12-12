import copy
from unittest.mock import patch

from citizensolver.comparison import compare_loadouts, replay
from citizensolver.engine import STEALTH_MODE, ShipModel
from citizensolver.equipment import annotate_equipment
from citizensolver.precompute import options_payload
from citizensolver.workbench import search_workbench
from tests.helpers import CatalogueTestCase, gun, item, market_fixture


class SavedComparison(CatalogueTestCase):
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
        spec = self.spec(build)
        spec['revision'] = 'old'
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

    def named_target(self):
        self.ship.update(Length=20, Width=14, Height=8, Health=1000)
        self.ship['Armor']['Health'] = 400
        self.catalogue.items['flight']['Ifcs']['ScmSpeed'] = 200
        self.catalogue.items['shield']['Shield']['MaxShieldRegen'] = 0
        target = copy.deepcopy(self.ship)
        target.update(ClassName='TEST_Target')
        self.catalogue.ships[target['ClassName']] = target
        market_fixture(self.catalogue)
        return target

    def test_named_stock_target_compares_saved_parts_at_the_same_two_ranges(self):
        target = self.named_target()
        self.catalogue.items['cannon'].update(gun('cannon', alpha=240))
        model = ShipModel(self.catalogue, self.ship)
        stock, changed = self.spec(model.evaluate()), self.spec(model.evaluate({'p0': 'cannon'}))
        body = {'builds': [stock, changed], 'stock_target': target['ClassName'], 'ranges_m': [500, 1000]}
        report = compare_loadouts(self.catalogue, body)
        named = report['named_matchup']
        self.assertEqual(named['target']['id'], 'TEST_Target')
        self.assertEqual(named['target']['name'], self.ship['Name'])
        self.assertEqual([r['range_m'] for r in named['results'][0]['ranges']], [500, 1000])
        stock, changed = named['results']
        self.assertEqual([r['saved'] for r in stock['ranges']], [r['stock'] for r in stock['ranges']])
        self.assertLess(changed['ranges'][0]['saved']['target_seconds'], changed['ranges'][0]['stock']['target_seconds'])
        self.assertEqual([g['id'] for g in changed['saved_guns']], ['cannon'])
        self.assertEqual([g['id'] for g in changed['stock_guns']], ['laser'])
        self.assertIn('damage per second before defenses', changed['ranges'][0]['difference'])
        self.assertEqual(len(report['results'][1]['timeline']), 31)
        self.assertIsNone(report['target_defense'])
        with self.assertRaisesRegex(ValueError, 'two different distances'):
            compare_loadouts(self.catalogue, {**body, 'ranges_m': [500, 500]})
        with self.assertRaisesRegex(ValueError, 'exact stock ship'):
            compare_loadouts(self.catalogue, {**body, 'stock_target': self.ship['Name']})

    def test_named_stock_matches_saved_verified_station_and_keeps_old_unverified_ports_only_on_replay(self):
        target = self.named_target()
        for port in ('aft', 'nose', 'unverified'):
            self.ship['Loadout'].append(dict(self.ship['Loadout'][0], PortId=port, HardpointName=port,
                                             IsPilotSlaveable=False))
        self.ship.update(Crew=2, MannedTurrets=[{'HardpointName': 'aft'}, {'HardpointName': 'nose'}])
        model = ShipModel(self.catalogue, self.ship, fight_ports=['p0', 'nose'])
        build = model.evaluate()
        saved = {**self.spec(build), 'fight_ports': build['fight_ports'], 'people': 2}
        body = {'builds': [saved], 'stock_target': target['ClassName'], 'ranges_m': [500, 1000]}
        row = compare_loadouts(self.catalogue, body)['named_matchup']['results'][0]
        self.assertEqual(row['saved_crew'], row['stock_crew'])
        self.assertEqual(row['stock_crew']['ports'], ['nose', 'p0'])
        self.assertEqual(row['stock_crew']['gunners'], 1)
        self.assertEqual(row['stock_crew']['unresolved_ports'], ['unverified'])
        self.assertEqual(row['saved_guns'], row['stock_guns'])
        self.assertEqual([r['saved'] for r in row['ranges']], [r['stock'] for r in row['ranges']])

        # The same exact saved ports still replay. Stock is limited to the pilot by the one-place record.
        self.ship['Crew'] = 1
        row = compare_loadouts(self.catalogue, body)['named_matchup']['results'][0]
        self.assertEqual(row['saved_crew']['ports'], ['nose', 'p0'])
        self.assertEqual(row['saved_crew']['unverified_active_ports'], ['nose'])
        self.assertEqual(row['stock_crew']['ports'], ['p0'])
        self.assertEqual(row['stock_crew']['gunners'], 0)
        self.assertEqual(row['stock_crew']['rated_capacity'], 1)
        self.assertIn('lack a verified station', row['crew_note'])

    def test_named_stock_attributes_changes_with_identical_parts_to_power(self):
        target = self.named_target()
        model = ShipModel(self.catalogue, self.ship)
        ordinary = model.evaluate()
        online = model.evaluate(profile=STEALTH_MODE, pips=ordinary['power']['allocation'])
        saved = {**self.spec(online), 'profile': STEALTH_MODE}
        report = compare_loadouts(self.catalogue, {'builds': [saved], 'stock_target': target['ClassName'],
                                                    'scenario': {'hit_fraction': .5}})['named_matchup']
        row = report['results'][0]
        self.assertEqual(report['hit_fraction'], .5)
        self.assertIn('50% of in-range shots', report['firing'])
        self.assertIn('calculated independently', report['firing'])
        self.assertEqual(row['saved_weapon_pips'], ordinary['power']['allocation']['weapons'])
        self.assertEqual(row['stock_weapon_pips'], 0)
        self.assertIn('automatic power', row['power_note'])
        close = row['ranges'][0]
        self.assertIsNotNone(close['saved']['target_seconds'])
        self.assertIsNone(close['stock']['target_seconds'])
        self.assertIn('identical parts and stations', close['difference'])
        self.assertIn('timing difference comes from power allocation', close['difference'])

    def test_named_stock_target_distinguishes_missing_inputs_from_a_no_finish(self):
        target = self.named_target()
        spec = self.spec(ShipModel(self.catalogue, self.ship).evaluate())
        body = {'builds': [spec], 'stock_target': target['ClassName'], 'ranges_m': [500, 3000]}
        report = compare_loadouts(self.catalogue, body)['named_matchup']
        result = report['results'][0]
        self.assertEqual(result['status'], 'modeled')
        self.assertIsNotNone(result['ranges'][0]['saved']['target_seconds'])
        self.assertIsNone(result['ranges'][1]['saved']['target_seconds'])
        self.assertIn('out of range', result['ranges'][1]['saved']['reason'])
        damaged_save = {**spec, 'combat': 'unreadable'}
        mixed = compare_loadouts(self.catalogue, {**body, 'builds': [damaged_save, spec]})
        self.assertEqual(len(mixed['results']), 2)
        broken, valid = mixed['named_matchup']['results']
        self.assertEqual(broken['status'], 'missing_inputs')
        self.assertIn('crew settings', broken['reason'])
        self.assertEqual(valid, result)
        target['Armor'].pop('Health')
        report = compare_loadouts(self.catalogue, body)['named_matchup']
        self.assertIsNone(report['target_guns'])
        self.assertEqual(report['results'][0]['status'], 'missing_inputs')
        self.assertIn('armor inputs', report['results'][0]['reason'])

    def test_named_range_details_use_the_fitted_gun_and_radar(self):
        aim_assist = {'DistanceMinAssignment': 600, 'DistanceMaxAssignment': 1105}
        self.catalogue.items['stock-radar'] = item('stock-radar', 'Radar')
        self.catalogue.items['fitted-radar'] = item('fitted-radar', 'Radar', Radar={'AimAssist': aim_assist})
        self.catalogue.by_type['Radar'].append(self.catalogue.items['fitted-radar'])
        self.ship['Loadout'].append({'PortId': 'radar', 'HardpointName': 'radar', 'ClassName': 'stock-radar',
                                    'Type': 'Radar.UNDEFINED', 'Editable': True, 'MinSize': 1, 'MaxSize': 1,
                                    'CompatibleTypes': [{'Type': 'Radar'}]})
        target = self.named_target()
        cannon = self.catalogue.items['cannon']
        cannon['Weapon']['EffectiveRange'] = 500
        spread = {'Minimum': .525, 'Maximum': .525}
        cannon['Weapon']['Modes'][0]['Spread'] = spread
        cannon['Ammunition']['Speed'] = 1250
        model = ShipModel(self.catalogue, self.ship)
        saved = self.spec(model.evaluate({'p0': 'cannon', 'radar': 'fitted-radar'}))
        body = {'builds': [saved], 'stock_target': target['ClassName'], 'ranges_m': [500, 1400],
                'scenario': {'hit_fraction': .5}}
        matchup = compare_loadouts(self.catalogue, body)['named_matchup']
        row = matchup['results'][0]
        self.assertIn('50% of in-range shots are assumed to land', matchup['firing'])
        self.assertEqual(row['saved_radars'], [{'name': 'fitted-radar', 'aim_assist': aim_assist}])
        self.assertEqual(row['saved_guns'][0]['reach_m'], 500)
        self.assertEqual(row['saved_guns'][0]['flight_seconds'], {500: .4, 1400: None})
        self.assertEqual(row['saved_guns'][0]['spread'], spread)
        self.assertEqual(row['stock_guns'][0]['flight_seconds'], {500: .5, 1400: 1.4})
        self.assertEqual(matchup['target_guns'][0]['flight_seconds'], {500: .5, 1400: 1.4})
        self.assertIn('out of range', row['ranges'][1]['saved']['reason'])
        body['scenario']['hit_fraction'] = 0
        zero = compare_loadouts(self.catalogue, body)['named_matchup']['results'][0]
        self.assertEqual(zero['saved_guns'], row['saved_guns'])
        self.assertIn('selected hit share is zero', zero['ranges'][0]['saved']['reason'])

    def test_named_stock_target_explains_when_the_fitted_gun_runs_dry(self):
        target = self.named_target()
        self.catalogue.items['cannon']['Ammunition']['Capacity'] = 1
        saved = self.spec(ShipModel(self.catalogue, self.ship).evaluate({'p0': 'cannon'}))
        body = {'builds': [saved], 'stock_target': target['ClassName']}
        report = compare_loadouts(self.catalogue, body)
        close = report['named_matchup']['results'][0]['ranges'][0]
        self.assertIsNotNone(close['stock']['target_seconds'])
        self.assertIsNone(close['saved']['target_seconds'])
        self.assertIn('Ammunition runs out for cannon', close['saved']['reason'])
        self.assertEqual(report['results'][0]['timeline'][-1]['ammunition_remaining']['p0'], 0)

    def test_named_armor_ties_only_withhold_affected_times(self):
        target = self.named_target()
        self.catalogue.items['shield']['Shield']['MaxShieldHealth'] = 0
        laser = self.catalogue.items['laser']
        laser['Weapon']['Modes'][0]['PelletsPerShot'] = 2
        laser['Ammunition']['ImpactDamage']['Energy'] = 50
        spec = self.spec(ShipModel(self.catalogue, self.ship).evaluate())
        body = {'builds': [spec], 'stock_target': target['ClassName']}

        def close(threshold, duration=120):
            target['Armor']['Deflection'] = {'Energy': threshold}
            report = compare_loadouts(self.catalogue, {**body, 'scenario': {'duration': duration}})
            return report['named_matchup']['results'][0]['ranges'][0]

        below = close(50.01)['saved']
        self.assertIsNone(below['target_seconds'])
        self.assertNotIn('target_timing_reason', below)
        exact = close(50)
        self.assertIsNone(exact['saved']['target_seconds'])
        self.assertIn('deflection threshold (50 energy)', exact['saved']['target_timing_reason'])
        self.assertIsNotNone(exact['saved']['attacker_seconds'])
        self.assertEqual(exact['saved'], exact['stock'])
        self.assertIn('estimates are unavailable', exact['difference'])
        self.assertIsNotNone(close(49.99)['saved']['target_seconds'])
        limited = close(50, duration=1)['saved']
        self.assertIsNone(limited['target_seconds'])
        self.assertNotIn('target_timing_reason', limited)
        target['Armor']['Health'] = 0
        self.assertIsNotNone(close(50)['saved']['target_seconds'])

    def test_named_physical_threshold_uses_damage_after_shield_absorption(self):
        target = self.named_target()
        shield = self.catalogue.items['shield']['Shield']
        shield.update(MaxShieldHealth=1_000_000, Absorption={'Physical': {'Maximum': .45}})
        self.catalogue.items['cannon'].update(gun('cannon', alpha=32, energy=False, ammo=200))
        spec = self.spec(ShipModel(self.catalogue, self.ship).evaluate({'p0': 'cannon'}))
        body = {'builds': [spec], 'stock_target': target['ClassName']}

        def outgoing(threshold):
            target['Armor']['Deflection'] = {'Physical': threshold}
            report = compare_loadouts(self.catalogue, body)['named_matchup']
            return report['results'][0]['ranges'][0]['saved']

        # A full shield stays in its first modeled slice for this test.
        below = outgoing(32)
        self.assertIsNone(below['target_seconds'])
        self.assertNotIn('target_timing_reason', below)
        self.assertIn('deflection threshold (17.9 physical)', outgoing(17.9)['target_timing_reason'])
        shield['MaxShieldHealth'] = 0
        self.assertIn('deflection threshold (32 physical)', outgoing(32)['target_timing_reason'])
        self.assertIsNotNone(outgoing(17.9)['target_seconds'])

    def test_named_target_return_fire_can_be_unavailable_with_known_defenses(self):
        target = self.named_target()
        target['Loadout'][0]['ClassName'] = 'cannon'
        target['Weaponry']['FixedWeapons']['Weapons'][0]['ClassName'] = 'cannon'
        self.catalogue.items['cannon']['Ammunition']['ExplosionRadius'] = {'Minimum': 1, 'Maximum': 2}
        spec = self.spec(ShipModel(self.catalogue, self.ship).evaluate())
        body = {'builds': [spec], 'stock_target': target['ClassName']}
        result = compare_loadouts(self.catalogue, body)['named_matchup']['results'][0]
        close = result['ranges'][0]['saved']
        self.assertIsNotNone(close['target_seconds'])
        self.assertIsNone(close['attacker_seconds'])
        self.assertIn('Area damage is unsupported for cannon', close['attacker_timing_reason'])

    def test_named_unsupported_fit_guns_only_block_their_own_fire_within_reach(self):
        target = self.named_target()
        target['Loadout'][0]['ClassName'] = 'cannon'
        target['Weaponry']['FixedWeapons']['Weapons'][0]['ClassName'] = 'cannon'
        self.catalogue.items['cannon']['Ammunition']['Capacity'] = 100
        laser = self.catalogue.items['laser']
        laser['Ammunition']['ExplosionRadius'] = {'Minimum': 1, 'Maximum': 2}
        laser['Weapon']['EffectiveRange'] = 600
        model = ShipModel(self.catalogue, self.ship)
        builds = [self.spec(model.evaluate({'p0': 'cannon'})), self.spec(model.evaluate())]
        report = compare_loadouts(self.catalogue, {'builds': builds, 'stock_target': target['ClassName'],
                                                   'ranges_m': [500, 1000]})['named_matchup']
        replaced, original = report['results']
        self.assertEqual(replaced['saved_guns'][0]['id'], 'cannon')
        self.assertEqual(replaced['saved_guns'][0]['flight_seconds'], {500: .5, 1000: 1.0})
        self.assertEqual(replaced['stock_guns'][0]['id'], 'laser')
        for row, original_row in zip(replaced['ranges'], original['ranges']):
            self.assertIsNotNone(row['saved']['target_seconds'])
            self.assertIsNotNone(row['saved']['attacker_seconds'])
            self.assertIsNotNone(row['stock']['attacker_seconds'])
            self.assertNotIn('target_timing_reason', row['saved'])
            self.assertNotIn('attacker_timing_reason', row['stock'])
            self.assertIsNone(row['stock']['target_seconds'])
            self.assertEqual(original_row['saved'], row['stock'])
        self.assertIn('unsupported for laser', replaced['ranges'][0]['stock']['target_timing_reason'])
        self.assertNotIn('target_timing_reason', replaced['ranges'][1]['stock'])
        self.assertIn('out of range', replaced['ranges'][1]['stock']['reason'])

    def test_named_weapon_clock_includes_bursts_recovery_and_flight(self):
        target = self.named_target()
        target['Armor']['Health'] = 0
        self.catalogue.items['shield']['Shield']['MaxShieldHealth'] = 0
        laser = self.catalogue.items['laser']
        laser['Weapon']['Capacitor'].update(MaxAmmoLoad=2, MaxRegenPerSec=1, Cooldown=3)
        cannon = self.catalogue.items['cannon']
        cannon['Weapon']['Heat'] = {'HeatPerShot':50, 'OverheatTemperature':100, 'OverheatFixTime':5}
        cannon['Weapon']['Modes'][0]['AlphaPhysical'] = 100
        cannon['Ammunition']['ImpactDamage']['Physical'] = 100
        model = ShipModel(self.catalogue, self.ship)
        specs = [self.spec(model.evaluate()), self.spec(model.evaluate({'p0':'cannon'}))]
        body = {'builds':specs, 'stock_target':target['ClassName'], 'ranges_m':[500, 1000]}
        # Both guns fire two shots, pause five seconds, then resume at one shot/second.
        for hp, elapsed in ((100, 1), (200, 2), (300, 8)):
            target['Health'] = hp
            results = compare_loadouts(self.catalogue, body)['named_matchup']['results']
            for row in results:
                self.assertEqual([r['saved']['target_seconds'] for r in row['ranges']], [elapsed+.5, elapsed+1])
        target['Health'] = 150
        partial = compare_loadouts(self.catalogue, {**body, 'scenario':{'hit_fraction':.5}})
        self.assertEqual(partial['named_matchup']['results'][0]['ranges'][0]['saved']['target_seconds'], 8.5)
        zero = compare_loadouts(self.catalogue, {**body, 'scenario':{'hit_fraction':0}})
        self.assertIsNone(zero['named_matchup']['results'][0]['ranges'][0]['saved']['target_seconds'])

        # The ballistic pauses after one round, while the laser can still fire its second.
        extra = {**self.ship['Loadout'][0], 'PortId':'other', 'HardpointName':'other', 'ClassName':'cannon'}
        self.ship['Loadout'].append(extra)
        self.ship['Weaponry']['FixedWeapons']['Weapons'].append({'ClassName':'cannon'})
        cannon['Weapon']['Heat']['HeatPerShot'] = 100
        target['Health'] = 250
        mixed = self.spec(ShipModel(self.catalogue, self.ship).evaluate())
        result = compare_loadouts(self.catalogue, {**body, 'builds':[mixed]})['named_matchup']['results'][0]
        self.assertEqual(result['ranges'][0]['saved']['target_seconds'], 2)

    def test_reviewed_ownership_requires_a_copy_and_reassigns_old_explicit_stations(self):
        target = self.named_target()
        extra = copy.deepcopy(self.ship['Loadout'][0])
        extra.update(PortId='turret', HardpointName='fixture-turret', IsPilotSlaveable=False)
        self.ship['Loadout'].append(extra)
        legacy = self.spec(ShipModel(self.catalogue, self.ship, fight_ports=['p0']).evaluate({'turret':'cannon'}))
        legacy.update(fight_ports=['p0'], combat={'opponent':'players','people':1})
        original = copy.deepcopy(legacy)
        unaffected = self.spec(ShipModel(self.catalogue, target).evaluate())
        resolved = {'TEST_Ship': {'fixture-turret': {'operator': 'pilot', 'label': 'Turret'}}}

        with patch.object(self.catalogue, 'gun_ownership', resolved):
            with self.assertRaisesRegex(ValueError, 'Gun controls changed'):
                replay(self.catalogue, legacy)
            body = {'builds':[legacy], 'stock_target':target['ClassName']}
            with self.assertRaisesRegex(ValueError, 'Gun controls changed'):
                compare_loadouts(self.catalogue, body)
            current = replay(self.catalogue, legacy, recalculate=True)
            self.assertEqual(legacy, original)
            self.assertEqual(current['equipment'], original['equipment'])
            self.assertEqual(current['power']['allocation'], original['pips'])
            self.assertEqual({g['port']:g['id'] for g in current['weapons']}, {'p0':'laser','turret':'cannon'})
            self.assertNotIn('fight_ports', current)
            options = options_payload(self.catalogue, market_fixture(self.catalogue), {}, None)
            ownership = {s['id']:s.get('gun_ownership') for s in options['ships']}
            self.assertEqual(current['gun_ownership'], ownership['TEST_Ship'])
            self.assertIsNotNone(ownership['TEST_Ship'])
            self.assertIsNone(ownership[target['ClassName']])
            self.assertNotIn('gun_ownership', replay(self.catalogue, unaffected))
            updated = {**self.spec(current), 'gun_ownership':current['gun_ownership']}
            report = compare_loadouts(self.catalogue, {**body, 'builds':[updated]})
            self.assertEqual(report['named_matchup']['results'][0]['status'], 'modeled')
            self.assertEqual(len(report['named_matchup']['results'][0]['saved_guns']), 2)

    def test_changed_component_quantities_and_unknown_total(self):
        model=ShipModel(self.catalogue,self.ship)
        result=model.evaluate({'p0':'cannon','p1':'quiet'})
        result['loadout'].append(copy.deepcopy(result['loadout'][0]))
        self.catalogue.items['cannon']['UUID']='gun-id'
        self.catalogue.items['quiet']['UUID']='cooler-id'
        report={'downloaded_at':'2026-11-11','items':{
            'gun-id':{'offers':[{'price':100,'shop':'A','reported_at':123,'game_version':'old'}]},
            'cooler-id':{'offers':[{'price':12,'shop':None},{'price':None,'shop':'B'}]}}}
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

    def test_multiple_generators_power_and_regeneration_at_low_high_power(self):
        for port_id, source in [('plant2',self.ship['Loadout'][1]),('shield2',self.ship['Loadout'][3])]:
            port = copy.deepcopy(source)
            port['PortId'] = port_id
            self.ship['Loadout'].append(port)
        model=ShipModel(self.catalogue,self.ship)
        low=model.evaluate(profile='stealth')
        high=model.evaluate(pips={**low['power']['allocation'],'p3':3,'shield2':3})
        self.assertEqual(low['power']['available'],14)  # Two 12-generation S1 plants: 6+6+2.
        self.assertEqual(low['metrics']['shield_hp'],2000)
        self.assertEqual(high['metrics']['shield_hp'],2000)
        self.assertAlmostEqual(low['metrics']['shield_regen'],200/3)
        self.assertEqual(high['metrics']['shield_regen'],200)
        self.assertTrue(high['feasible'])
