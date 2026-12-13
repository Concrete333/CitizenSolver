"""The hand-kept ship facts and the plain profile built from one exact ship record."""
import copy
import json
import tempfile
import unittest
from operator import itemgetter
from unittest.mock import patch

from citizensolver.precompute import compile_catalogue, export_stock, stock_index, stock_market_overlay
from citizensolver.ship_facts import (
    crate_capacity,
    crew,
    load_art,
    load_facts,
    profile,
    recorded,
    ship_art,
    validate,
)
from tests.helpers import fixture, item, market_fixture


class ShipFacts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.catalogue = fixture(self.tmp.name)
        self.ship = self.catalogue.ships['TEST_Ship']
        self.facts = load_facts()

    def tearDown(self):
        self.tmp.cleanup()

    def recorded(self, **ship):
        facts = copy.deepcopy(self.facts)
        facts['ships'] = {'TEST_Ship': ship}
        return validate(facts)

    def test_uniform_crates_respect_individual_grid_bounds(self):
        unit = dict(X=1.25, Y=1.25, Z=1.25)
        large = dict(X=2.5, Y=10, Z=2.5)
        grid = dict(large, SCU=32, MinSize=unit, MaxSize=large)
        ship = dict(Cargo=64, CargoGrids=[grid, dict(grid, MinSize=large)])
        self.assertEqual(crate_capacity(ship), {1: 32, 2: 32, 4: 32, 8: 32, 16: 32, 24: 24, 32: 64})
        ship['CargoGrids'] = [dict(grid, Y=5, SCU=16)] * 4
        self.assertEqual(crate_capacity(ship)[32], 0)
        self.assertEqual(crate_capacity(ship)[16], 64)
        ship['CargoGrids'][0].pop('MaxSize')
        self.assertIsNone(crate_capacity(ship))
        ship['CargoGrids'] = [grid]
        self.assertIsNone(crate_capacity(ship))

    def test_carry_bay_uses_the_reviewed_opening_and_exact_craft_dimensions(self):
        version = '4.10.3-LIVE.13165946'
        self.catalogue.manifest['game_version'] = version
        self.catalogue.reviewed_source_revision = 'reviewed'
        self.catalogue.ships.update({
            'ANVL_Arrow': dict(Name='Anvil Arrow', Length=17.25, Width=12.25, Height=4.5),
            'MRAI_Pulse': dict(Name='Mirai Pulse', Length=3.5, Width=2.5, Height=1.5),
        })
        bay = dict(name='rear hangar', kind='both', size_m=[22, 16, 5.8], door_m=[15, 5.5],
                   game_versions=[version], sources=['S2'], date='2026-12-12')
        facts = self.recorded(carry_bays=[bay])

        def examples():
            result = profile(self.catalogue, self.ship, facts)
            self.assertNotIn('fits_inside', result)
            return [e['what'] for b in result.get('carry_bays', []) for e in b['examples']]

        self.assertEqual(examples(), ['Mirai Pulse', 'Anvil Arrow'])
        for door in ([12, 5.5], [15, 4.5]):
            bay['door_m'] = door
            self.assertEqual(examples(), ['Mirai Pulse'])
        bay['door_m'] = [15, 5.5]
        bay['kind'] = 'ship'
        self.assertEqual(examples(), ['Anvil Arrow'])
        self.catalogue.ships['ANVL_Arrow']['Height'] = None
        self.assertEqual(examples(), [])
        bay['kind'] = 'both'
        self.catalogue.manifest['game_version'] = '4.11.0-LIVE.simulated'
        self.assertEqual(examples(), [])
        bay['size_m'] = [22, 16, 0]
        with self.assertRaisesRegex(ValueError, 'size_m'):
            validate(facts)

    def test_build_specific_control_facts_require_the_reviewed_ship_identity(self):
        ship = 'RSI_Galaxy_TEMP_Medical'
        self.catalogue.manifest['game_version'] = '4.10.3-LIVE.13165946'
        self.assertNotIn('crew_guns', recorded(self.catalogue, ship, self.facts))
        self.catalogue.reviewed_ships[ship] = {'status': 'variant', 'variant_of': 'RSI_Galaxy'}
        self.assertNotIn('crew_guns', recorded(self.catalogue, ship, self.facts))
        self.catalogue.reviewed_source_revision = '1ee423cdec5c9667d1ce9b4f2481cdeb3e9c5dd0'
        kept = recorded(self.catalogue, ship, self.facts)
        self.assertEqual(len(kept['crew_guns']['shared_turrets']), 3)
        self.assertTrue(any(f.get('medivac') for f in kept['fits_inside']))
        self.catalogue.manifest['game_version'] = '4.10.3-LIVE.13220821'
        self.assertNotIn('crew_guns', recorded(self.catalogue, ship, self.facts))
        self.assertIn('fits_inside', recorded(self.catalogue, ship, self.facts))

    def test_build_specific_list_entries_follow_their_evidence(self):
        version = '4.10.3-LIVE.13165946'
        dated = {'sources': ['S2'], 'date': '2026-11-17'}
        facts = self.recorded(fits_inside=[
            {'what': 'a Pulse', 'kind': 'vehicle', **dated},
            {'what': 'a Fury', 'kind': 'ship', 'game_versions': [version], **dated},
        ])
        self.catalogue.manifest['game_version'] = version
        self.assertEqual([row['what'] for row in recorded(self.catalogue, 'TEST_Ship', facts)['fits_inside']],
                         ['a Pulse'])
        self.catalogue.reviewed_source_revision = '1ee423cdec5c9667d1ce9b4f2481cdeb3e9c5dd0'
        self.assertEqual(recorded(self.catalogue, 'TEST_Ship', facts), facts['ships']['TEST_Ship'])
        del self.catalogue.reviewed_ships['TEST_Ship']
        self.assertEqual(recorded(self.catalogue, 'TEST_Ship', facts), {})

    def test_every_recorded_fact_names_a_known_source_and_a_date(self):
        ships, sources = self.facts['ships'], self.facts['sources']
        self.assertTrue(ships)
        rows = [('medical_beds', self.facts['medical_beds'])] + [(f'{name}.{key}', row) for name, ship in ships.items()
            for key, value in ship.items() for row in (value if isinstance(value, list) else [value] if isinstance(value, dict) else [])]
        for where, row in rows:
            self.assertEqual(row['date'], max(sources[s].get('date') or '' for s in row['sources']), f'{where}: the date of its newest source')
        for name, ship in ships.items():
            for row in ship.get('compare', []):
                self.assertIn(row['ship'], ships, f'{name} compares with a ship the file does not hold')
        dated = {'sources': ['S1'], 'date': '2026-11-19'}
        broken = [
            {'fits_inside': [{'what': 'a rover', 'kind': 'vehicle', 'date': '2026-11-19'}]},
            {'fits_inside': [{'what': 'a rover', 'kind': 'vehicle', 'sources': ['S999'], 'date': '2026-11-19'}]},
            {'fits_inside': [{'what': 'a rover', 'kind': 'vehicle', 'sources': ['S1'], 'date': '19 Nov'}]},
            {'fits_inside': [{'what': 'a rover', 'kind': 'boat', **dated}]},
            {'gives_up': [{**dated}]},
            {'hangar': {'size': 'Huge', **dated}},
        ]
        for ship in broken:
            with self.subTest(ship=ship), self.assertRaises(ValueError):
                self.recorded(**ship)
        art = load_art()
        self.assertTrue(art['base'].startswith('https://theconcretefoundry.com/'))
        self.assertIsNone(ship_art('TEST_Ship'))

    def test_liberator_records_the_nova_and_m80_in_one_load(self):
        facts = self.facts['ships']['ANVL_Liberator']
        requested = {'a Tumbril Nova tank': 'large_vehicle', 'an Origin M80': 'larger_ship'}
        examples = {fit['what']: fit for fit in facts['fits_inside'] if fit.get('fits', True)}
        for craft, category in requested.items():
            self.assertIn(category, examples[craft]['categories'])
        self.assertTrue(any(requested.keys() <= set(load['items']) for load in facts['fits_together']))

    def test_profile_keeps_what_one_seat_does_apart_from_jobs_for_friends(self):
        plain = profile(self.catalogue, self.ship, self.facts)
        self.assertEqual((plain['pilot_guns'], plain['crew_guns'], plain['gun_size']), (1, 0, 1))
        self.assertEqual(plain['jobs'], {'gun': 0, 'mining': 0, 'salvage': 0})
        self.assertFalse(plain['pilot_mines'] or plain['ground'] or plain['vehicle'] or plain['small_ship'])
        for missing in ('claim', 'medical', 'fits_inside', 'hangar', 'gives_up', 'compare'):
            self.assertNotIn(missing, plain, 'A fact that is not recorded stays out')

        self.ship['Loadout'].append({'PortId': 'turret', 'HardpointName': 'hardpoint_turret_top', 'ClassName': 'manned_turret',
            'Type': 'TurretBase.MannedTurret', 'IsPilotSlaveable': False, 'Editable': False,
            'Loadout': [{'PortId': 'turret.gun', 'HardpointName': 'turret_gun', 'ClassName': 'laser', 'Type': 'WeaponGun.Gun', 'Editable': False}]})
        self.ship['Loadout'].append({'PortId': 'mining', 'HardpointName': 'hardpoint_mining_laser', 'ClassName': 'pilot_laser',
            'Type': 'WeaponMining.Gun', 'Editable': False})
        self.ship['Insurance'] = {'StandardClaimTime': 13.333, 'ExpeditedClaimTime': 3.333, 'ExpeditedCost': 7190.4}
        self.ship['Seating'] = {'MedicalBeds': [{'Tier': 'T3', 'Count': 2}],
                                'Seats': [{'HardpointName': 'hardpoint_seat_pilot'}, {'HardpointName': 'hardpoint_seat_gunner'}]}
        jobs, pilot = crew(self.ship)
        self.assertEqual((jobs, pilot), ({'gun': 1, 'mining': 0, 'salvage': 0}, {'mining': 1, 'salvage': 0}),
                         'A gunner seat with no remote guns or torpedoes adds no second job')
        facts = self.recorded(
            fits_inside=[{'what': 'an Ursa Medivac medical rover', 'kind': 'vehicle', 'medivac': True, 'sources': ['S2'], 'date': '2026-11-17'}],
            hangar={'size': 'Medium', 'sources': ['S2'], 'date': '2026-11-17'})
        full = profile(self.catalogue, self.ship, facts)
        self.assertEqual((full['pilot_guns'], full['crew_guns']), (1, 1), 'The manned turret gun needs a crew')
        self.assertTrue(full['pilot_mines'])
        self.assertEqual(full['claim'], {'minutes': 13.33, 'fast_minutes': 3.33, 'fee': 7190})
        small = self.facts['medical_beds']['sizes']['small']
        self.assertEqual(full['medical'], {'beds': 2, 'size': 'small', 'reach_km': small['reach_km'], 'returns': small['returns_per_refill']})
        self.assertTrue(full['ground'] and full['vehicle'])
        self.assertFalse(full['small_ship'])
        self.assertEqual(full['hangar']['size'], 'Medium')

        del self.ship['Seating']['MedicalBeds']
        self.assertTrue(profile(self.catalogue, self.ship, facts)['ground'], 'A recorded medical rover fit qualifies on its own')
        self.assertFalse(profile(self.catalogue, self.ship, self.facts)['ground'])

    def test_hand_kept_gun_corrections_edition_copies_and_fight_verdicts(self):
        dated = {'sources': ['S81'], 'date': '2026-11-02'}
        moved = self.recorded(crew_guns={'needs_gunner': ['slot0'], 'text': 'The gun needs a gunner.', **dated})
        self.assertEqual(itemgetter('pilot_guns', 'crew_guns')(profile(self.catalogue, self.ship, moved)), (0, 1))
        self.ship['Loadout'].append({'PortId': 'turret', 'HardpointName': 'hardpoint_turret_top', 'ClassName': 'manned_turret',
            'Type': 'TurretBase.MannedTurret', 'IsPilotSlaveable': False, 'Editable': False,
            'Loadout': [{'PortId': 'turret.gun', 'HardpointName': 'turret_gun', 'ClassName': 'laser', 'Type': 'WeaponGun.Gun', 'Editable': False}]})
        self.assertEqual(itemgetter('pilot_guns', 'crew_guns')(profile(self.catalogue, self.ship, self.facts)), (1, 1))
        fires = self.recorded(crew_guns={'pilot_fires': ['hardpoint_turret_top'], 'text': 'The pilot fires the turret.', **dated})
        self.assertEqual(itemgetter('pilot_guns', 'crew_guns')(profile(self.catalogue, self.ship, fires)), (2, 0))
        self.catalogue.reviewed_ships['TEST_Copy'] = {'status': 'variant', 'variant_of': 'TEST_Ship'}
        self.assertIs(recorded(self.catalogue, 'TEST_Copy', fires), fires['ships']['TEST_Ship'], 'An edition copy takes its base ship\'s facts')
        verdict = lambda v: self.recorded(fight=[{'fight': 'small', 'verdict': v, 'text': 'Players say so.', **dated}])
        self.assertTrue(profile(self.catalogue, self.ship, verdict('fair'))['fights'], 'Players rate it for a fight: listed for fighting')
        self.assertFalse(profile(self.catalogue, self.ship, verdict('poor'))['fights'])
        for broken in ({'fight': [{'fight': 'pvp', 'verdict': 'good', 'text': 'x', **dated}]},
                       {'fight': [{'fight': 'players', 'verdict': 'great', 'text': 'x', **dated}]},
                       {'crew_guns': {'text': 'No hardpoints named.', **dated}},
                       {'size_m': {'length': 32, 'width': 17.3, **dated}},
                       {'armor_threshold': {'ballistic': -1, 'laser': 330, **dated}}):
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                self.recorded(**broken)

    def test_automated_defense_guns_are_not_crew_guns(self):
        gun = {**self.ship['Loadout'][0], 'PortId': 'pdc.gun'}
        self.ship['Loadout'].append({'PortId': 'pdc', 'HardpointName': 'pdc',
                                     'Loadout': [gun], 'Type': 'Turret.PDCTurret'})
        self.ship['PdcTurrets'] = [{'HardpointName': 'pdc'}]
        self.assertEqual(itemgetter('pilot_guns', 'crew_guns', 'auto_guns')(
            profile(self.catalogue, self.ship, self.facts)), (1, 0, 1))

    def test_editing_power_and_combat_agree_when_a_gunner_takes_over(self):
        from citizensolver.engine import ShipModel
        from citizensolver.fight import Measure, read
        from citizensolver.fight_loadouts import fighting_stations

        pilot_gun = self.ship['Loadout'][0]
        for station, count in [('side', 2), ('middle', 1)]:
            self.ship['Loadout'].append({
                'PortId': station, 'HardpointName': station, 'Type': 'Turret.GunTurret', 'ClassName': 'moving_mount',
                'IsPilotSlaveable': False, 'Loadout': [
                    {**pilot_gun, 'PortId': f'{station}.{i}'} for i in range(count)]})
        self.catalogue.items['moving_mount'] = {'Turret': {'MovementList': [{'YawAxis': {'Speed': 50}}]}}
        facts = self.recorded(crew_guns={'shared_turrets': ['side'], 'text': 'The side turret is shared.',
                                       'sources': ['S81'], 'date': '2026-11-02'})
        with patch('citizensolver.ship_facts.load_facts', return_value=facts):
            model = ShipModel(self.catalogue, self.ship)
            measure = Measure(*read(self.catalogue, {}, facts, self.tmp.name))
            raw = measure.S['TEST_Ship']
            solo = {'p0', 'side.0', 'side.1'}
            self.assertEqual(model.pilot_ports, solo)
            for friends, pilot, gunner in [(0, solo, set()), (1, solo, {'middle.0'}),
                                          (2, {'p0'}, {'middle.0', 'side.0', 'side.1'})]:
                with self.subTest(friends=friends):
                    guns = measure.fit(raw, friends=friends)
                    self.assertEqual(len(guns), len(pilot | gunner))
                    self.assertEqual({g['port'] for g in guns if g['turret']}, gunner)
                    self.assertEqual({g['port'] for g in guns if not g['turret']}, pilot)
                    build = fighting_stations(model, measure, friends, {}).evaluate()
                    self.assertEqual({g['port'] for g in build['weapons']}, pilot | gunner)

    def test_one_console_can_choose_two_mounts_and_takes_the_pilots_chin_gun(self):
        from citizensolver.engine import ModelError, ShipModel
        from citizensolver.fight import Measure, read
        from citizensolver.fight_loadouts import fighting_stations

        gun = self.ship['Loadout'][0]
        for name in ('lower', 'rear', 'side'):
            self.ship['Loadout'].append({**gun, 'PortId': name, 'HardpointName': name, 'IsPilotSlaveable': False})
        controls = {'seats': {'lower': 'copilot', 'rear': 'copilot', 'side': 'gunner'},
                    'pilot_handoff': {'slot0': 'copilot'}, 'sources': ['S81'], 'date': '2026-11-02',
                    'text': 'The copilot controls the forward gun or one remote turret.'}
        facts = self.recorded(crew_guns=controls)
        with patch('citizensolver.ship_facts.load_facts', return_value=facts):
            model = ShipModel(self.catalogue, self.ship)
            measure = Measure(*read(self.catalogue, {}, facts, self.tmp.name))
            self.assertEqual(profile(self.catalogue, self.ship)['jobs']['gun'], 2)
            raw = measure.S['TEST_Ship']
            self.assertEqual(measure.turrets(raw), 2)
            for friends, swaps, expected in [(0, {}, {'p0'}), (1, {}, {'lower'}),
                                             (1, {'rear': 'cannon'}, {'rear'}),
                                             (3, {'rear': 'cannon'}, {'rear', 'side'})]:
                build = fighting_stations(model, measure, friends, swaps).evaluate(swaps)
                self.assertEqual({w['port'] for w in build['weapons']}, expected)
            for ports in [['rear', 'p0'], ['rear', 'lower']]:
                with self.assertRaisesRegex(ModelError, 'same gunner seat'):
                    ShipModel(self.catalogue, self.ship, fight_ports=ports)

    def test_travel_seats_and_bunks_count_people_separately(self):
        self.ship['Seating'] = {
            'Seats': [{'ClassName': n} for n in ('Pilot', 'Copilot', 'Ship_Seat_Bed_Lower', 'Ship_Bedding')],
            'Beds': [{'IsMedical': True}],
        }
        self.ship['QuantumTravel'] = {'Range': 2500000}
        data = profile(self.catalogue, self.ship, self.facts)
        self.assertEqual((data['travel_seats'], data['bunks'], data['quantum_range_km']), (2, 1, 2500))

    def test_sleeping_places_exclude_loose_bedding_but_count_repeated_bunks(self):
        def bed(name):
            return {'ClassName': name, 'HardpointName': 'animated_interior', 'IsMedical': False}

        self.ship['Seating'] = {'Beds': [bed(f'Bed_{n}') for n in ('Single_Terrapin_ANVL', 'Mattress_Template', 'Pillow_Template')]}
        self.assertEqual(profile(self.catalogue, self.ship)['bunks'], 1)
        self.ship['Seating']['Beds'].append(bed('Bed_Single_Terrapin_ANVL'))
        self.assertEqual(profile(self.catalogue, self.ship)['bunks'], 2)

    def test_manned_tools_count_as_places_and_solo_seat_changes_require_evidence(self):
        self.ship.update(Seats=2, Crew=4, Role='Expedition')
        self.ship['Seating'] = {'Seats': [{'ClassName': name} for name in ('pilot', 'copilot', 'escape_pod')]}
        for n in range(3):
            self.ship['Loadout'].append({'PortId': f'mount{n}', 'Type': 'UtilityTurret.MannedTurret',
                'Loadout': [{'PortId': f'tool{n}', 'ClassName': 'ore_laser', 'Type': 'WeaponMining.Gun'}]})
        facts = self.recorded(solo_work={'mining': 'seat_change', 'sources': ['S8'], 'date': '2026-04-12'})
        details = profile(self.catalogue, self.ship, facts)
        self.assertEqual((details['travel_seats'], details['crew_places'], details['jobs']['mining']), (2, 4, 3))
        self.assertEqual(details['solo_mining'], 'seat_change')
        self.assertNotIn('solo_mining', profile(self.catalogue, self.ship))

    def test_stock_index_carries_the_profile_and_qualifies_ground_missions(self):
        market = market_fixture(self.catalogue)
        entry = stock_index(self.catalogue, market)['ships'][0]
        self.assertEqual(entry['ship']['profile']['pilot_guns'], 1)
        self.assertIs(entry['ship']['profile']['ground'], False)

    def test_quiet_stock_and_armed_candidates_ignore_sellers_and_replay_statically(self):
        from pathlib import Path

        from citizensolver import fitted_combat

        for size in (1, 2, 3):
            radar = item(f'radar{size}', 'Radar', size=size, Grade=1, DescriptionData={'Class': 'Military'},
                         Radar={'Sensitivity': {'EM': 1, 'IR': 1}, 'SignatureDetection': [{'PermitPassiveDetection': 1}] * 2})
            self.catalogue.items[radar['ClassName']] = radar
            self.catalogue.by_type['Radar'].append(radar)
        self.ship['Loadout'].append({'PortId': 'radar', 'HardpointName': 'radar', 'ClassName': 'radar1',
                                     'Type': 'Radar.UNDEFINED', 'Editable': False})
        self.ship.update(Cargo=6, Seats=1, Role='Expedition')
        market, equipment = {'ships': {}}, {}
        directory = Path(self.tmp.name)
        with patch.object(fitted_combat, 'search', wraps=fitted_combat.search) as search:
            cold = stock_index(self.catalogue, market)
        self.assertEqual(search.call_count, 1)
        entry = cold['ships'][0]
        self.assertIsNone(entry['discovery_exclusion'])
        self.assertIn('No recorded acquisition', entry['roster_exclusions'][0])
        self.assertTrue(any('stock:1' in row['fitted'] for row in entry['candidates']))
        quiet = entry['stock_quiet']
        self.assertEqual((quiet['parts'], quiet['swaps'], quiet['pips']['weapons']), ([], {}, 0))
        self.assertEqual(len(quiet['ranges_m']), 3)

        bank = compile_catalogue(self.catalogue, market, equipment, directory, recipes=())
        export_stock(self.catalogue, market, equipment, bank, directory)
        static = json.loads((directory / 'stock.json').read_bytes())['ships'][0]
        self.assertEqual(static['candidates'], entry['candidates'])
        build = json.loads((directory / static['stock_quiet'].pop('file')).read_bytes())
        self.assertEqual(static['stock_quiet'], quiet)
        self.assertEqual((build['swaps'], build['power']['allocation']), ({}, quiet['pips']))
        self.assertTrue(build['feasible'])
        rebased = stock_market_overlay(cold, self.catalogue, market_fixture(self.catalogue))['ships'][0]
        self.assertIsNone(rebased['roster_exclusions'][0])
        self.assertEqual((rebased['stock_quiet'], rebased['candidates']), (quiet, static['candidates']))


if __name__ == '__main__':
    unittest.main()
