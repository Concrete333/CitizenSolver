import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from citizensolver.catalogue import (
    PATCH_4103_REVISION,
    PATCH_4103_VERSION,
    Catalogue,
    combat_input_digest,
    sync,
    write_json,
)
from citizensolver.updates import check_updates, ensure_data
from citizensolver.validation import (
    IDRIS_P_CONFLICTS,
    IDRIS_P_OWNERSHIP_DIGESTS,
    SnapshotValidationError,
    combat_hold,
    ownership_digest,
    validate_snapshot,
)
from citizensolver.workbench import search_workbench
from tests.helpers import REVISION, fixture, snapshot_source


class Updates(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = fixture(self.root)
        self.ship_rows = copy.deepcopy(list(self.source.ships.values()))
        self.item_rows = [{'stdItem':copy.deepcopy(i)} for i in self.source.items.values()]
        small = self.ship_rows[0]
        small.update(UUID='fixture-small', Size=2)
        small['Armor'].update(Deflection=dict.fromkeys(('Physical', 'Energy', 'Thermal'), 1),
                              DamageMultipliers=dict.fromkeys(('Physical', 'Energy', 'Thermal'), 1))
        write_json(self.root / REVISION / 'ships.json', [small])
        for label, size in (('medium', 3), ('large', 5)):
            self.ship_rows.append({**copy.deepcopy(small), 'ClassName':f'TEST_{label}', 'Size':size,
                                   'UUID':f'fixture-{label}'})
        reviewed = {row['ClassName']:row['UUID'] for row in self.ship_rows}
        roster = patch('citizensolver.ship_roster.reviewed_ships', side_effect=lambda version, ships, **_:
                       {name:{'status':'player', 'uuid':uuid} for name, uuid in reviewed.items()
                        if ships.get(name, {}).get('UUID') == uuid})
        roster.start()
        self.addCleanup(roster.stop)

    def source_json(self, url):
        if '/commits/' in url:
            return {'sha':'b'*40, 'commit':{'message':'4.10.2-LIVE.124', 'committer':{'date':'2026-10-01T00:00:00Z'}}}
        return copy.deepcopy(self.ship_rows if url.endswith('/ships.json') else self.item_rows)

    def active_version(self, version='4.10.2-LIVE.123'):
        self.source.manifest['game_version'] = version
        write_json(self.root / 'manifest.json', self.source.manifest)

    def test_fresh_install_activates_validated_candidate_and_preserves_source_dates(self):
        fresh = self.root / 'fresh'
        with patch('citizensolver.updates.get_json', side_effect=self.source_json), patch('citizensolver.catalogue.get_json', side_effect=self.source_json):
            loaded = ensure_data(fresh)
        self.assertEqual(loaded.manifest['game_version'], '4.10.2-LIVE.124')
        self.assertEqual(loaded.manifest['source_revision'], 'b'*40)
        self.assertNotEqual(loaded.manifest['revision'], 'b'*40)
        self.assertEqual(loaded.manifest['channel'], 'LIVE')
        self.assertEqual(loaded.manifest['observed_at'], '2026-10-01T00:00:00Z')
        self.assertNotEqual(loaded.manifest['observed_at'], loaded.manifest['downloaded_at'])
        self.assertEqual(loaded.manifest['validation']['supported_stock'], 3)
        with patch('citizensolver.updates.get_json', side_effect=AssertionError('Unexpected network')):
            self.assertEqual(check_updates(fresh)['state'], 'activated')

    def test_duplicate_identity_missing_fields_and_regression_do_not_activate(self):
        for problem in ('duplicate', 'physics', 'identity'):
            self.active_version()
            original = (self.root/'manifest.json').read_bytes()
            items, ships = copy.deepcopy(self.item_rows), copy.deepcopy(self.ship_rows)
            if problem == 'duplicate':
                ships.append(copy.deepcopy(ships[0]))
            elif problem == 'physics':
                shield = next(r['stdItem'] for r in items if r['stdItem']['ClassName'] == 'shield')
                shield['Shield'].pop('MaxShieldHealth')
            elif problem == 'identity':
                ships[0]['UUID'] = 'different'

            with (
                patch('citizensolver.catalogue.get_json', side_effect=snapshot_source(ships, items)),
                self.assertRaises(ValueError),
            ):
                sync(self.root, {'duplicate':'c','physics':'d','identity':'e'}[problem]*40, '4.10.2-LIVE.124')
            self.assertEqual((self.root/'manifest.json').read_bytes(), original)

    def test_new_series_passes_same_contract_and_channel_and_downgrade_are_isolated(self):
        self.active_version()
        original=(self.root/'manifest.json').read_bytes()
        for n, version in enumerate(('4.10.2-PTU.124','4.10.2-LIVE.100'), 1):
            with patch('citizensolver.catalogue.get_json', side_effect=self.source_json), self.assertRaises(ValueError):
                sync(self.root, str(n)*40, version)
            self.assertEqual((self.root/'manifest.json').read_bytes(), original)
        with patch('citizensolver.catalogue.get_json', side_effect=self.source_json):
            manifest = sync(self.root, '3'*40, '5.0.0-LIVE.124')
        self.assertEqual(manifest['game_version'], '5.0.0-LIVE.124')
        self.assertEqual(manifest['validation']['reviewed_finder_stock'], 3)

    def test_updater_reports_changed_uuid_and_missing_reference_band(self):
        self.active_version()
        original = (self.root / 'manifest.json').read_bytes()
        self.ship_rows[0]['UUID'] = 'changed'
        with patch('citizensolver.updates.get_json', side_effect=self.source_json), patch('citizensolver.catalogue.get_json', side_effect=self.source_json):
            report = check_updates(self.root, force=True)
        self.assertEqual(report['state'], 'held')
        self.assertIn('Reviewed ship UUID changed: TEST_Ship', report['message'])
        self.assertEqual(report['identity_review']['changed_ship_identities'],
                         {'TEST_Ship':{'previous_uuid':'fixture-small', 'current_uuid':'changed'}})
        self.assertEqual((self.root / 'manifest.json').read_bytes(), original)
        self.ship_rows[0]['UUID'] = 'fixture-small'
        self.ship_rows[1]['Armor'].pop('Deflection')
        with (
            patch('citizensolver.catalogue.get_json', side_effect=self.source_json),
            self.assertRaisesRegex(ValueError, 'Reference armor targets missing: medium'),
        ):
            sync(self.root, 'c'*40, '5.0.0-LIVE.125')
        self.assertEqual((self.root / 'manifest.json').read_bytes(), original)

    def test_automatic_failed_download_and_older_public_candidate_preserve_local(self):
        self.active_version('4.10.2-LIVE.999')
        original=(self.root/'manifest.json').read_bytes()
        with patch('citizensolver.updates.get_json', side_effect=OSError('offline')):
            self.assertEqual(check_updates(self.root,force=True)['state'],'failed')
        with patch('citizensolver.updates.get_json', side_effect=self.source_json):
            self.assertIn('newer than public',check_updates(self.root,force=True)['message'])
        self.assertEqual((self.root/'manifest.json').read_bytes(), original)

    def test_public_raw_sequences_are_joined_exactly_and_original_snapshot_is_immutable(self):
        laser=next(r['stdItem'] for r in self.item_rows if r['stdItem']['ClassName']=='laser')
        laser['UUID']='exact-uuid'
        laser['Weapon']['Modes'][0].update(FireType='sequence',SequenceMode='Looping')
        raw={'Raw':{'Entity':{'ClassName':'laser','__ref':'exact-uuid','Components':{'SCItemWeaponComponentParams':{
            'fireActions':{'SWeaponActionSequenceParams':{'mode':'Looping','sequenceEntries':[{'delay':60,'unit':'RPM',
            'repetitions':1,'weaponAction':{'SWeaponActionFireSingleParams':{}}}]}}}}}}}
        original=(self.root/REVISION/'ship-items.json').read_bytes()
        with patch('citizensolver.catalogue.get_json',side_effect=self.source_json), patch('citizensolver.catalogue.get_bytes',return_value=json.dumps(raw).encode()):
            manifest=sync(self.root,'b'*40,'4.10.2-LIVE.124')
        self.assertIn('laser',manifest['sequence_record_sha256'])
        self.assertEqual((self.root/REVISION/'ship-items.json').read_bytes(),original)
        self.assertEqual(Catalogue(self.root).items['laser']['Weapon']['Modes'][0]['SequenceEntries'][0]['Delay'],60)
        self.assertTrue((self.root/'previous-manifest.json').exists())

    def test_old_unenriched_catalogue_can_discover_a_supported_replacement(self):
        self.active_version()
        broken=copy.deepcopy(self.item_rows)
        broken[0]['stdItem']['Weapon']['Modes'][0]['FireType']='sequence'
        write_json(self.root/REVISION/'ship-items.json',broken)
        with patch('citizensolver.updates.get_json',side_effect=self.source_json), patch('citizensolver.catalogue.get_json',side_effect=self.source_json):
            status=check_updates(self.root,force=True)
        self.assertEqual(status['state'],'activated')
        self.assertIn('active_validation_warning',status)
        self.assertEqual(Catalogue(self.root).manifest['validation']['supported_stock'],3)

    def test_partial_existing_destination_cannot_be_activated(self):
        original=(self.root/'manifest.json').read_bytes()
        with patch('citizensolver.catalogue.get_json',side_effect=self.source_json):
            manifest=sync(self.root,'b'*40,'4.10.2-LIVE.124')
        (self.root/'manifest.json').write_bytes(original)
        (self.root/manifest['revision']/'ships.json').write_text('[]')
        with patch('citizensolver.catalogue.get_json',side_effect=AssertionError('Cached source')), self.assertRaisesRegex(ValueError,'checksum'):
            sync(self.root,'b'*40,'4.10.2-LIVE.124')
        self.assertEqual((self.root/'manifest.json').read_bytes(),original)

    def test_repeat_sync_preserves_rollback_and_fresh_discovery_holds_ptu(self):
        self.active_version()
        original = (self.root / 'manifest.json').read_bytes()
        with patch('citizensolver.catalogue.get_json', side_effect=self.source_json):
            first = sync(self.root, 'b'*40, '4.10.2-LIVE.124')
            repeated = sync(self.root, 'b'*40, '4.10.2-LIVE.124')
        self.assertEqual(first['revision'], repeated['revision'])
        self.assertEqual((self.root / 'previous-manifest.json').read_bytes(), original)

        commit = self.source_json('/commits/')
        commit['commit']['message'] = '4.10.3-PTU.125'
        with patch('citizensolver.updates.get_json', return_value=commit), patch('citizensolver.updates.sync') as activate:
            self.assertEqual(check_updates(self.root / 'fresh', force=True)['state'], 'held')
            activate.assert_not_called()

    def test_export_fingerprint_ignores_top_level_record_order(self):
        ships = [{'ClassName':'a', 'Loadout':[1,2]}, {'ClassName':'b'}]
        items = [{'stdItem':{'ClassName':'itemA'}}, {'stdItem':{'ClassName':'itemB'}}]
        fingerprint = combat_input_digest(ships, items, {})
        self.assertEqual(fingerprint, combat_input_digest(ships[::-1], items[::-1], {}))
        ships[0]['Loadout'].reverse()
        self.assertNotEqual(fingerprint, combat_input_digest(ships, items, {}))

    def test_gun_disagreement_is_held_by_exact_identity_and_ownership_evidence(self):
        name = 'AEGS_Idris_P'
        gun = self.source.items.pop('laser')
        gun['ClassName'] = 'APAR_BallisticGatling_S4'
        self.source.items[gun['ClassName']] = gun
        ship = self.source.ships.pop('TEST_Ship')
        ship.update(ClassName=name, UUID=IDRIS_P_CONFLICTS[name], Weaponry={}, Cargo=20)
        root_gun, *remaining = ship['Loadout']
        ship['Loadout'] = remaining + [{**root_gun, 'ClassName':gun['ClassName'], 'PortId':f'gun{i}'}
                                       for i in range(8)]
        self.source.ships[name] = ship
        self.source.manifest.update(game_version=PATCH_4103_VERSION, source_revision=PATCH_4103_REVISION)
        with patch.dict(IDRIS_P_OWNERSHIP_DIGESTS, {name:ownership_digest(ship)}):
            for version in (PATCH_4103_VERSION, '4.11.0-LIVE.14000000'):
                self.source.manifest['game_version'] = version
                ship['Description'] = 'Unrelated description'
                report = validate_snapshot(self.source)
                checks = report['export_checks']
                self.assertEqual(len(checks['reviewed_disagreements']), 1)
                self.assertEqual(checks['unexplained_counts'], {})
                self.assertEqual(report['changed_combat_evidence'], [])
            combat = search_workbench(self.source, {'scope':'ship', 'ship':name, 'goal':'pvp'})
            self.assertFalse(combat['results'])
            self.assertIn('Pilot gun ownership unresolved', combat['skipped'][0]['reason'])
            cargo = search_workbench(self.source, {'scope':'ship', 'ship':name, 'goal':'cargo'})['results'][0]
            self.assertEqual(cargo['metrics']['cargo_scu'], 20)
            self.assertIsNone(cargo['metrics']['reference_duration_dps'])
            # The aggregate is unchanged, but a different hardpoint needs review.
            ship['Loadout'][-1]['HardpointName'] = 'differentStation'
            with self.assertRaisesRegex(SnapshotValidationError, f'Combat ownership evidence changed for {name}') as error:
                validate_snapshot(self.source)
            checks = error.exception.report['export_checks']
            self.assertEqual(checks['unexplained_counts'], {'pilot_and_controllable_guns':1})
            self.assertEqual(checks['reviewed_disagreements'], [])
            self.assertEqual(checks['mismatches'][0]['actual'], {gun['ClassName']:8})
            # When independent totals agree, validation reports the evidence change.
            ship['Weaponry']['FixedWeapons'] = {'Weapons':[{'ClassName':gun['ClassName']}] * 8}
            self.assertEqual(validate_snapshot(self.source)['changed_combat_evidence'], [name])
            self.assertIsNone(combat_hold(self.source, name))
