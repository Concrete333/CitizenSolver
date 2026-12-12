import copy
import hashlib
import tempfile
import unittest
from pathlib import Path

from citizensolver.catalogue import Catalogue, write_json
from citizensolver.engine import weapon_stats
from citizensolver.fight import read
from citizensolver.local_import import import_local, sequence_entries
from tests.helpers import fixture, market_fixture


class LocalImport(unittest.TestCase):
    def test_single_xml_entry_wrapper_matches_multiple_entry_shape(self):
        entry = {"delay": 200, "unit": "RPM", "repetitions": 1,
                 "weaponAction": {"SWeaponActionFireSingleParams": {}}}
        self.assertEqual(sequence_entries({"sequenceEntries": {"SWeaponSequenceEntryParams": entry}}),
                         sequence_entries({"sequenceEntries": [entry]}))

    def test_local_build_provenance_sequence_and_failed_activation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "active").mkdir()
            previous = fixture(root / "active")
            export, game, unpacked = root / "export", root / "LIVE", root / "unpacked"
            write_json(game / "build_manifest.id", {"Data": {"Branch": "sc-alpha-4.10.2", "RequestedP4ChangeNum": "123"}})
            (unpacked / "Data").mkdir(parents=True)
            (unpacked / "Data/Game2.dcb").write_bytes(b"synthetic extraction evidence")
            write_json(export / "ships.json", list(previous.ships.values()))
            items = copy.deepcopy(list(previous.items.values()))
            laser = next(i for i in items if i["ClassName"] == "laser")
            laser["UUID"] = "synthetic-weapon-id"
            laser["Weapon"]["Modes"][0].update(FireType="sequence", SequenceMode="Looping", RoundsPerMinute=900)
            raw = {"Raw": {"Entity": {"ClassName": "laser", "__ref": "synthetic-weapon-id", "Components": {
                "SCItemWeaponComponentParams": {"fireActions": {"SWeaponActionSequenceParams": {
                    "mode": "Looping", "sequenceEntries": [
                        {"delay": delay, "unit": "RPM", "repetitions": 1, "weaponAction": {
                            "SWeaponActionFireSingleParams": {"heatPerShot": 0, "launchParams": {
                                "SProjectileLauncher": {"ammoCost": 1, "pelletCount": 1, "projectileType": "Primary", "damageMultiplier": 1}}}}}
                        for delay in [600, 300]]}}}}}}}
            write_json(export / "items/laser.json", raw)
            write_json(export / "ship-items.json", [{"stdItem": i} for i in items])
            result = import_local(export, game, unpacked, "b" * 40, root / "active")
            loaded = Catalogue(root / "active")
            self.assertEqual(loaded.manifest["game_version"], "4.10.2-LIVE.123")
            self.assertEqual(result["game2_sha256"], hashlib.sha256(b"synthetic extraction evidence").hexdigest())
            self.assertIn("laser", result["sequence_record_sha256"])
            self.assertAlmostEqual(weapon_stats(loaded.items["laser"])["rounds_per_minute"], 400)
            original_manifest = (root / "active/manifest.json").read_bytes()
            raw["Raw"]["Entity"]["__ref"] = "wrong-weapon"
            write_json(export / "items/laser.json", raw)
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                import_local(export, game, unpacked, "b" * 40, root / "active")
            self.assertEqual((root / "active/manifest.json").read_bytes(), original_manifest)

    def test_exact_live_release_label_and_snapshot_bound_turret_record(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active, game, unpacked = root / 'active', root / 'LIVE', root / 'unpacked'
            active.mkdir()
            previous = fixture(active)
            ship = previous.ships['TEST_Ship']
            mount = {'ClassName': 'Test_Turret', 'UUID': 'turret-id', 'Type': 'TurretBase.MannedTurret',
                     'HardpointName': 'mount', 'PortId': 'mount', 'Editable': False, 'Loadout': [ship['Loadout'][0]]}
            ship['Loadout'][0] = mount
            export = active / 'export-mutable'
            write_json(export / 'ships.json', [ship])
            write_json(export / 'ship-items.json', [{'stdItem': item} for item in previous.items.values()])
            (unpacked / 'Data').mkdir(parents=True)
            (unpacked / 'Data/Game2.dcb').write_bytes(b'synthetic extraction evidence')
            build = {'Branch': 'sc-alpha-4.10.0', 'RequestedP4ChangeNum': '13220821',
                     'BuildId': '80cee23f-e14a-4ecd-8ed8-3b32b208fcd0'}
            write_json(game / 'build_manifest.id', {'Data': build})
            axes = {'YawAxis': {'Speed': 71}, 'PitchAxis': {'Speed': 71}}
            raw = {'Raw': {'Entity': {'ClassName': mount['ClassName'], '__ref': mount['UUID']}},
                   'Item': {'stdItem': {'ClassName': mount['ClassName'], 'UUID': mount['UUID'],
                                        'Turret': {'MovementList': [axes]}}}}
            raw_path = export / 'items/test_turret.json'
            write_json(raw_path, raw)
            first = import_local(export, game, unpacked, 'b' * 40, active)
            old = Catalogue(active)
            market_fixture(old)
            self.assertEqual(first['game_version'], '4.10.3-LIVE.13220821')
            self.assertEqual(first['build_manifest']['Branch'], 'sc-alpha-4.10.0')
            self.assertEqual(first['game_version_evidence']['displayed_version'], '4.10.3-live.13220821')
            self.assertEqual(old.turret_mounts[mount['ClassName']]['raw_sha256'], hashlib.sha256(raw_path.read_bytes()).hexdigest())

            axes['YawAxis']['Speed'] = axes['PitchAxis']['Speed'] = 113
            write_json(raw_path, raw)
            second = import_local(export, game, unpacked, 'b' * 40, active)
            new = Catalogue(active)
            market_fixture(new)
            self.assertNotEqual(first['revision'], second['revision'])

            for snapshot, speed in ((old, 71), (new, 113)):
                ships, _ = read(snapshot, {'items': {}}, {'ships': {}}, active)
                self.assertEqual(ships['TEST_Ship']['guns'][0]['swing'], speed)

            previous_manifest = (active / 'previous-manifest.json').read_bytes()
            self.assertEqual(import_local(export, game, unpacked, 'b' * 40, active)['revision'], second['revision'])
            self.assertEqual((active / 'previous-manifest.json').read_bytes(), previous_manifest)

            active_manifest = (active / 'manifest.json').read_bytes()
            raw['Item']['stdItem']['UUID'] = 'wrong-turret'
            write_json(raw_path, raw)
            with self.assertRaisesRegex(ValueError, 'Raw turret record identity mismatch'):
                import_local(export, game, unpacked, 'b' * 40, active)
            self.assertEqual((active / 'manifest.json').read_bytes(), active_manifest)

            write_json(active / second['revision'] / 'turret-mounts.json', {})
            with self.assertRaisesRegex(ValueError, 'Snapshot checksum mismatch: turret-mounts.json'):
                Catalogue(active)
