"""Portable regressions for the real Gladius-style S3 mount topology."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from citizensolver.cli import main
from citizensolver.comparison import change_mounts, compare_loadouts, replay
from citizensolver.engine import ShipModel
from citizensolver.mounts import mount_choices
from citizensolver.optimizer import Search, optimize
from citizensolver.server import handler
from tests.helpers import fixture, gun, running_server


def spec(build):
    return {'ship':build['ship']['id'], 'equipment':build['equipment'], 'mounts':build.get('mounts', {}),
            'pips':build['power']['allocation'], 'duration':build['scenario']['duration_seconds'],
            'profile':build['scenario']['power_profile'], 'revision':build['data']['revision'],
            'model_version':build['model_version']}


class ShareMounts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.c = fixture(self.temp.name)
        self.ship = self.c.ship('TEST_Ship')
        for name in ('laser', 'cannon'):
            self.c.items[name]['Size'] = 3
        child = self.ship['Loadout'][0]
        child.update(MinSize=3, MaxSize=3, ParentPortId='m', Path=['wing','slot0'])
        self.mount = {'ClassName':'gimbal', 'Name':'VariPuck S3', 'Size':3, 'Type':'Turret.GunTurret',
                      'Tags':['gimbalMount','flightReady'], 'Ports':[{
                          'PortName':'slot0', 'MinSize':3, 'MaxSize':3, 'Uneditable':False,
                          'Flags':['$editable'], 'CompatibleTypes':[{'Type':'WeaponGun','SubTypes':['Gun']}]}]}
        self.c.items['gimbal'] = self.mount
        self.root = {'PortId':'m', 'HardpointName':'wing', 'Path':['wing'], 'ClassName':'gimbal',
                     'Type':'Turret.GunTurret', 'Editable':True, 'MinSize':3, 'MaxSize':3,
                     'CompatibleTypes':[{'Type':'Turret','SubTypes':['GunTurret']},
                                        {'Type':'WeaponGun','SubTypes':['Gun']}], 'Loadout':[child]}
        self.ship['Loadout'][0] = self.root
        self.c.items['large'] = gun('large', size=4)
        self.c.by_type['WeaponGun'].append(self.c.items['large'])

    def test_exact_round_trip_custom_gun_power_and_lock_port_mapping(self):
        original_ship = deepcopy(self.ship)
        before = ShipModel(self.c,self.ship).evaluate({'p0':'cannon'},profile='stealth')
        fixed = change_mounts(self.c,spec(before),{'m':'fixed'})
        self.assertEqual(fixed['port_map'],{'p0':'m'})
        self.assertEqual(fixed['result']['equipment']['m'],'cannon')
        self.assertNotIn('p0',fixed['result']['equipment'])
        self.assertEqual(fixed['result']['power'],before['power'])
        self.assertEqual(fixed['result']['metrics'],before['metrics'])
        restored = change_mounts(self.c,spec(fixed['result']),{})
        self.assertEqual(restored['port_map'],{'m':'p0'})
        self.assertEqual(restored['result']['equipment'],before['equipment'])
        self.assertEqual(restored['result']['metrics'],before['metrics'])
        self.assertEqual(self.ship,original_ship)

    def test_fixed_size_not_guessed_and_options_do_not_leak_across_topologies(self):
        stock = ShipModel(self.c,self.ship)
        stock.evaluate()
        fixed = ShipModel(self.c,self.ship,{'m':'fixed'})
        self.assertEqual(fixed.evaluate({'m':'cannon'})['weapons'][0]['id'],'cannon')
        with self.assertRaisesRegex(ValueError,'Incompatible'):
            fixed.evaluate({'m':'large'})
        with self.assertRaisesRegex(ValueError,'not modeled'):
            stock.evaluate({'m':'cannon'})
        with self.assertRaisesRegex(ValueError,'Unknown port'):
            fixed.evaluate({'p0':'cannon'})

    def test_fixed_mount_round_trip_keeps_stealth_mode_and_weapon_pips(self):
        before = ShipModel(self.c, self.ship).evaluate({'p0': 'cannon'}, profile='stealth_mode')
        fixed = change_mounts(self.c, spec(before), {'m': 'fixed'})['result']
        self.assertEqual(fixed['scenario']['power_profile'], 'stealth_mode')
        self.assertEqual(fixed['power']['allocation']['weapons'], 0)
        self.assertEqual(fixed['equipment']['m'], 'cannon')
        self.assertEqual(fixed['weapons'], [])
        self.assertEqual(replay(self.c, spec(fixed))['power'], before['power'])

    def test_locked_crew_remote_multi_gun_missing_socket_and_attachment_refused(self):
        original = deepcopy(self.ship)
        for mutation in ('locked','crew','gun_control','remote','multi','socket','attachment','tag','uneditable'):
            with self.subTest(mutation=mutation):
                self.ship = deepcopy(original)
                root = self.ship['Loadout'][0]
                self.c.ships['TEST_Ship'] = self.ship
                mount = deepcopy(self.mount)
                self.c.items['gimbal'] = mount
                if mutation == 'locked':
                    root['Editable'] = False
                elif mutation == 'crew':
                    root['IsPilotSlaveable'] = False
                elif mutation == 'gun_control':
                    root['Loadout'][0]['IsPilotSlaveable'] = False
                elif mutation == 'remote':
                    self.ship['RemoteTurrets'] = [{'HardpointName': 'wing'}]
                elif mutation == 'multi':
                    root['Loadout'].append(deepcopy(root['Loadout'][0]))
                elif mutation == 'socket':
                    mount['Ports'] = []
                elif mutation == 'attachment':
                    root['Loadout'][0]['Loadout'] = [{'ClassName': 'fitted_attachment'}]
                elif mutation == 'tag':
                    root['RequiredTags'] = ['bespoke']
                elif mutation == 'uneditable':
                    mount['Ports'][0]['Uneditable'] = True
                self.assertFalse(mount_choices(self.c,self.ship))
                with self.assertRaisesRegex(ValueError,'Unverified or locked'):
                    ShipModel(self.c,self.ship,{'m':'fixed'})

    def test_larger_fixed_only_when_export_allows_and_cannot_silently_shrink(self):
        self.root['MaxSize']=4
        build=ShipModel(self.c,self.ship,{'m':'fixed'}).evaluate({'m':'large'})
        with self.assertRaisesRegex(ValueError,'does not fit'):
            change_mounts(self.c,spec(build),{})
        self.assertEqual(build['equipment']['m'],'large')

    def test_replay_compare_recalculate_preserve_topology_and_reject_stale_or_missing_ports(self):
        self.ship.update(Health=1000, Length=20, Width=14, Height=8)
        self.ship['Armor']['Health'] = 0
        build=ShipModel(self.c,self.ship,{'m':'fixed'}).evaluate({'m':'cannon'})
        saved=spec(build)
        self.assertEqual(replay(self.c,saved)['metrics'],build['metrics'])
        report=compare_loadouts(self.c,{'builds':[saved],'stock_target':self.ship['ClassName']})
        self.assertEqual(report['results'][0]['metrics'],build['metrics'])
        matchup=report['named_matchup']['results'][0]
        self.assertEqual([(g['port'], g['id']) for g in matchup['saved_guns']], [('m', 'cannon')])
        self.assertEqual([(g['port'], g['id']) for g in matchup['stock_guns']], [('p0', 'laser')])
        self.assertIn('original sockets', matchup['crew_note'])
        with self.assertRaisesRegex(ValueError,'Exact power'):
            replay(self.c,{**saved,'pips':None})
        with self.assertRaisesRegex(ValueError,'exact ship'):
            replay(self.c,{**saved,'ship':'Test Ship'})
        for field in ('revision','model_version'):
            with self.assertRaisesRegex(ValueError,'Saved version differs'):
                replay(self.c,{**saved,field:'stale'})
        self.assertEqual(replay(self.c,{**saved,'revision':'stale'},recalculate=True)['equipment'],saved['equipment'])
        with self.assertRaisesRegex(ValueError,'topology'):
            replay(self.c,{**saved,'mounts':{}})
        with self.assertRaisesRegex(ValueError,'topology'):
            replay(self.c,{**saved,'equipment':{**saved['equipment'],'invented':'laser'}})

    def test_optimizer_keeps_mount_and_locks_with_unchanged_score(self):
        stock=optimize(self.c,self.ship,Search(locks={'p0':'cannon'},equipment_mode='best',passes=1))['results'][0]
        fixed=optimize(self.c,self.ship,Search(mounts={'m':'fixed'},locks={'m':'cannon'},equipment_mode='best',passes=1))['results'][0]
        self.assertEqual(stock['score'],fixed['score'])
        self.assertEqual(stock['metrics'],fixed['metrics'])
        self.assertEqual(fixed['mounts'],{'m':'fixed'})
        self.assertEqual(fixed['equipment']['m'],'cannon')

    def test_cli_replays_exported_fixed_build(self):
        build=ShipModel(self.c,self.ship,{'m':'fixed'}).evaluate({'m':'cannon'})
        path=Path(self.temp.name)/'fixed.json'
        path.write_text(json.dumps(build),encoding='utf-8')
        out=io.StringIO()
        with patch('citizensolver.cli.Catalogue',return_value=self.c), redirect_stdout(out):
            code=main(['evaluate','TEST_Ship','--build',str(path),'--json'])
        self.assertEqual(code,0)
        result=json.loads(out.getvalue())
        self.assertEqual(result['equipment'],build['equipment'])
        self.assertEqual(result['metrics'],build['metrics'])

    def test_http_share_replay_and_mounts_validate_exact_build(self):
        with running_server(handler(self.c, data_folder=self.temp.name)) as base:
            def post(endpoint, body):
                req = Request(f'{base}/api/{endpoint}', data=json.dumps(body).encode(),
                              headers={'Content-Type': 'application/json'})
                with urlopen(req, timeout=5) as response:
                    return json.load(response)

            before=ShipModel(self.c,self.ship).evaluate()
            changed=post('mounts',{'build':spec(before),'mounts':{'m':'fixed'}})
            self.assertEqual(changed['port_map'],{'p0':'m'})
            self.assertIn('m',[p['port'] for p in changed['components']['ports']])
            opened=post('replay',spec(changed['result']))
            self.assertEqual(opened['equipment'],changed['result']['equipment'])
            for saved in ({**spec(before),'revision':'old'}, {**spec(before),'equipment':{}}):
                with self.assertRaises(HTTPError) as ctx:
                    post('replay', saved)
                self.assertEqual(ctx.exception.code, 400)
                ctx.exception.close()
