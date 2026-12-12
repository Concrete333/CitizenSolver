"""Stealth mode keeps exact gear while switching modeled subsystems offline."""
import json
from http.server import ThreadingHTTPServer
from threading import Thread
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from citizensolver.comparison import compare_loadouts, replay
from citizensolver.engine import STEALTH_MODE, ShipModel
from citizensolver.fight_loadouts import fitted_defenses
from citizensolver.server import handler
from citizensolver.stealth_finder import quiet_fit
from citizensolver.workbench import search_workbench
from tests.helpers import fixture, item


def spec(build):
    return {'ship': build['ship']['id'], 'revision': build['data']['revision'],
            'model_version': build['model_version'], 'equipment': build['equipment'],
            'profile': build['scenario']['power_profile'], 'duration': build['scenario']['duration_seconds'],
            'pips': build['power']['allocation'], 'mounts': build['mounts'],
            'fight_ports': build.get('fight_ports'), 'gun_ownership': build.get('gun_ownership')}


class StealthMode(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.catalogue = fixture(self.temp.name)
        self.ship = self.catalogue.ship('TEST_Ship')
        self.cooler = self.catalogue.items['cooler']
        self.cooler['ResourceNetwork']['Generation']['Coolant'] = 6
        self.catalogue.items['plant']['Emission']['Ir'] = 100
        shield = self.catalogue.items['shield']
        shield['Emission']['Ir'] = 120
        shield['ResourceNetwork']['Usage']['Coolant'] = {'Maximum': 3}
        radar = item('scanner', 'Radar', power=5, minimum=2,
                     Radar={'AimAssist': {'DistanceMinAssignment': 780, 'DistanceMaxAssignment': 1122}})
        radar['Emission']['Ir'] = 100
        radar['ResourceNetwork']['Usage']['Coolant'] = {'Maximum': 5}
        life = item('life', 'LifeSupportGenerator')
        life['Emission']['Ir'] = 9000
        for port, part in [('other_cooler', self.cooler), ('other_shield', shield), ('radar', radar), ('life', life)]:
            name = part['ClassName']
            self.catalogue.items[name] = part
            self.ship['Loadout'].append({'PortId': port, 'HardpointName': port, 'Path': [port],
                'ClassName': name, 'Type': part['Type'], 'Editable': False})
        self.model = ShipModel(self.catalogue, self.ship, fight_ports=['p0'])

    def test_offline_guns_do_not_require_supported_firing_modes(self):
        self.catalogue.items['laser']['Weapon']['Modes'][0]['FireType'] = 'beam'
        off = self.model.evaluate(profile=STEALTH_MODE)
        self.assertEqual(off['weapons'], [])
        with self.assertRaisesRegex(ValueError, 'Unsupported primary fire mode'):
            self.model.evaluate(profile=STEALTH_MODE, pips={**off['power']['allocation'], 'weapons': 1})

    def test_finder_only_installs_listed_upgrades_and_ranks_passive_channels(self):
        from copy import deepcopy
        better = deepcopy(self.cooler)
        better.update(ClassName='quiet_cooler', Name='Quiet cooler')
        better['Emission']['Ir'] = 0
        better['ResourceNetwork']['Generation']['Coolant'] = 40
        self.catalogue.items['quiet_cooler'] = better
        self.catalogue.by_type['Cooler'].append(better)
        self.catalogue._options.clear()
        radars = {i:{'em':v, 'ir':v} for i,v in enumerate((.8,.9,.95), start=1)}
        stock = quiet_fit(self.catalogue, self.ship, set(), radars)
        fitted = quiet_fit(self.catalogue, self.ship, {'quiet_cooler'}, radars)
        self.assertEqual(stock['swaps'], {})
        self.assertEqual(set(fitted['swaps'].values()), {'quiet_cooler'})
        self.assertLess(fitted['ranges_m'][0], stock['ranges_m'][0])
        self.assertLess(fitted['cooling']['demand'], fitted['cooling']['available'])
        self.assertEqual(fitted['ranges_m'], [max(fitted['em'],fitted['ir'])*v for v in (.8,.9,.95)])

    def test_automatic_mode_uses_both_coolers_and_excludes_offline_emissions(self):
        build = self.model.evaluate({'p0': 'cannon'}, profile=STEALTH_MODE, full_flight_power=True)
        self.assertTrue(build['feasible'], build['violations'])
        self.assertEqual(build['power']['allocation'],
                         {'p2': 1, 'p3': 1, 'p4': 1, 'other_cooler': 1, 'other_shield': 0,
                          'radar': 2, 'life': 0, 'weapons': 0})
        self.assertEqual(build['power']['bounds']['radar'], (2, 5))
        self.assertEqual(build['power']['used'], 6)
        self.assertEqual(build['cooling'], {'demand': 9, 'available': 12})
        self.assertAlmostEqual(build['metrics']['ir'], (2 * 1000 + 100 + 100 + 120) * 9 / 12)
        self.assertEqual(build['metrics']['shield_hp'], 2000)
        self.assertEqual([s['port'] for s in build['shield_configuration']['active']], ['p3'])
        self.assertEqual(build['equipment']['p0'], 'cannon')
        self.assertEqual(build['fight_ports'], ['p0'])
        self.assertEqual(build['weapons'], [])
        self.assertEqual(build['metrics']['duration_dps'], 0)
        self.assertAlmostEqual(fitted_defenses(self.catalogue, {'assist': 1122}, build)['assist'], 916.8)
        self.assertEqual(replay(self.catalogue, spec(build))['metrics'], build['metrics'])

    def test_exact_zero_is_distinct_from_a_below_minimum_scanner(self):
        pips = self.model.evaluate(profile=STEALTH_MODE)['power']['allocation']
        offline = self.model.evaluate(profile=STEALTH_MODE, pips={**pips, 'radar': 0})
        self.assertTrue(offline['feasible'])
        self.assertEqual(offline['stealth']['own_radars'], [])
        self.assertEqual(fitted_defenses(self.catalogue, {'assist': 1122}, offline)['assist'], 0)
        self.assertEqual(offline['equipment']['radar'], 'scanner')
        with self.assertRaisesRegex(ValueError, 'scanner allows 0 or 2'):
            self.model.evaluate(profile=STEALTH_MODE, pips={**pips, 'radar': 1})
        with self.assertRaisesRegex(ValueError, 'within the current bounds'):
            self.model.evaluate(profile='stealth', pips=pips)
        with self.assertRaisesRegex(ValueError, 'Restore ordinary power'):
            search_workbench(self.catalogue, {'scope': 'ship', 'ship': 'TEST_Ship', 'goal': 'fitted_combat',
                'upgrade': True, 'base_pips': pips})

    def test_cooling_at_exact_capacity_is_infeasible(self):
        self.cooler['ResourceNetwork']['Generation']['Coolant'] = 4.5
        build = self.model.evaluate(profile=STEALTH_MODE)
        self.assertEqual(build['cooling'], {'demand': 9, 'available': 9})
        self.assertFalse(build['feasible'])
        self.assertIn('Stealth mode needs cooling below 100% utilization', build['violations'])

    def test_online_cooler_heat_depends_on_pips_and_not_profile(self):
        power = self.cooler['ResourceNetwork']['Usage']['Power']
        power['Maximum'] = 2
        self.cooler['ResourceNetwork']['Generation']['Coolant'] = 32
        self.cooler['ResourceNetwork']['States'] = [{'Name': 'Online', 'PowerRanges': [
            {'Start': 1, 'Modifier': .85, 'RegisterRange': 1}]}]
        pips = {'p2': 1, 'p3': 1, 'p4': 1, 'other_cooler': 1, 'other_shield': 1,
                'radar': 2, 'life': 1, 'weapons': 1}
        ordinary = self.model.evaluate(profile='damage', pips=pips)
        stealth = self.model.evaluate(profile=STEALTH_MODE, pips=pips)
        self.assertTrue(ordinary['feasible'])
        self.assertEqual(stealth['metrics'], ordinary['metrics'])
        self.assertEqual(stealth['cooling'], ordinary['cooling'])
        nominal_online_ir = 2 * 1000 * .5 * .85 + 100 + 2 * 120 + 100 + 9000
        self.assertAlmostEqual(ordinary['metrics']['ir'], nominal_online_ir *
                               ordinary['cooling']['demand'] / ordinary['cooling']['available'])

    def test_zero_draw_rocket_pod_also_stays_off(self):
        rocket = self.catalogue.items['cannon']
        rocket['Weapon']['WeaponClass'] = 'Rocket'
        del rocket['ResourceNetwork']
        build = self.model.evaluate({'p0': 'cannon'}, profile=STEALTH_MODE)
        self.assertEqual(build['power']['allocation']['weapons'], 0)
        self.assertEqual(build['weapons'], [])
        self.assertEqual(build['equipment']['p0'], 'cannon')
        end = compare_loadouts(self.catalogue, {'builds': [spec(build)]})['results'][0]['timeline'][-1]
        self.assertEqual(end['ammunition_remaining'], {'p0': 15})
        self.assertEqual(end['potential_damage']['Physical'], 0)

    def test_http_exact_replay_and_comparison_keep_the_magazine_untouched(self):
        self.cooler['ResourceNetwork']['Generation']['Coolant'] = 12
        with ThreadingHTTPServer(('127.0.0.1', 0), handler(self.catalogue, data_folder=self.temp.name)) as server:
            server_thread = Thread(target=server.serve_forever, daemon=True)
            server_thread.start()

            def post(route, payload):
                request = Request(f'http://127.0.0.1:{server.server_port}/api/{route}',
                                  data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
                with urlopen(request, timeout=10) as response:
                    return json.load(response)

            try:
                source = {'ship': 'TEST_Ship', 'swaps': {'p0': 'cannon'}, 'fight_ports': ['p0']}
                build = post('evaluate', {**source, 'profile': STEALTH_MODE})
                saved = json.loads(json.dumps(spec(build)))
                self.assertEqual(post('replay', saved), build)
                outgoing = post('compare', {'builds': [saved], 'scenario': {'duration': 60, 'hit_fraction': .3}})
                self.assertEqual(outgoing['results'][0]['weapons'], [])
                for row in outgoing['results'][0]['timeline']:
                    self.assertEqual(sum(row['potential_damage'].values()), 0)
                    self.assertEqual(row['ammunition_remaining'], {'p0': 15})
                awake = post('evaluate', {**source, 'profile': 'damage'})
                self.assertTrue(awake['feasible'])
                self.assertEqual(awake['equipment'], build['equipment'])
                self.assertEqual(awake['fight_ports'], build['fight_ports'])
                self.assertGreater(awake['metrics']['duration_dps'], 0)
                mixed = post('compare', {'builds': [spec(awake), saved], 'target': saved,
                                         'scenario': {'duration': 60, 'hit_fraction': .3}})
                firing, parked = [row['timeline'][-1] for row in mixed['results']]
                self.assertGreater(firing['potential_damage']['Physical'], 0)
                self.assertLess(firing['ammunition_remaining']['p0'], 15)
                self.assertEqual(sum(parked['potential_damage'].values()), 0)
                self.assertEqual(parked['ammunition_remaining'], {'p0': 15})
                self.assertEqual(mixed['target_defense']['shield_hp'], build['metrics']['shield_hp'])
                self.assertEqual(mixed['target_defense']['nominal_regen_per_second'], build['metrics']['shield_regen'])
                with self.assertRaises(HTTPError) as error:
                    post('optimize', {**source, 'profile': STEALTH_MODE})
                self.assertIn('Restore ordinary power', error.exception.read().decode())
            finally:
                server.shutdown()
                server_thread.join()
