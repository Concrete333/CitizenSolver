"""Activate a complete ScDataDumper export from a locally installed game build."""
from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from .catalogue import (
    DEFAULT_DATA,
    Catalogue,
    kind,
    walk_ports,
    write_bytes,
    write_json,
)


def sequence_entries(sequence):
    entries = []
    raw = sequence.get("sequenceEntries") or []
    if isinstance(raw, dict):
        raw = raw.get("SWeaponSequenceEntryParams", raw)
        if isinstance(raw, dict):
            raw = [raw]
    for entry in raw:
        entry = entry.get("SWeaponSequenceEntryParams", entry)
        actions = entry.get("weaponAction") or {}
        action = actions.get("SWeaponActionFireSingleParams")
        if not isinstance(action, dict):
            entries.append({"FireType": "unsupported"})
            continue
        launcher = (action.get("launchParams") or {}).get("SProjectileLauncher") or {}
        entries.append({"Delay": entry.get("delay"), "Unit": entry.get("unit"),
                        "Repetitions": entry.get("repetitions"), "FireType": "single",
                        "AmmoPerShot": launcher.get("ammoCost", 1),
                        "PelletsPerShot": launcher.get("pelletCount", 1),
                        "ProjectileType": launcher.get("projectileType"),
                        "DamageMultiplier": launcher.get("damageMultiplier", 1),
                        "HeatPerShot": action.get("heatPerShot", 0)})
    return entries


def apply_sequences(item, raw_bytes):
    """Join standard and raw records only by both exact class and UUID."""
    name = item['ClassName']
    entity = json.loads(raw_bytes)['Raw']['Entity']
    if entity['ClassName'] != name or entity['__ref'] != item['UUID']:
        raise ValueError(f'Raw record identity mismatch: {name}')
    modes = [m for m in (item.get('Weapon') or {}).get('Modes', []) if m.get('FireType') == 'sequence']
    actions = entity.get('Components', {}).get('SCItemWeaponComponentParams', {}).get('fireActions', {})
    sequences = actions.get('SWeaponActionSequenceParams', [])
    if isinstance(sequences, dict):
        sequences = [sequences]
    if len(sequences) != len(modes):
        raise ValueError(f'Cannot map sequence modes to raw actions: {name}')
    for mode, sequence in zip(modes, sequences):
        mode['SequenceMode'] = sequence.get('mode')
        mode['SequenceEntries'] = sequence_entries(sequence)
    return hashlib.sha256(raw_bytes).hexdigest()


def turret_mounts(ships, items, read_raw, *, workers=1):
    """Read same-build raw records for gun mounts omitted by the component list."""
    standard = {row['stdItem']['ClassName'] for row in items if row.get('stdItem')}
    wanted = {}
    for ship in ships:
        loadout = ship.get('Loadout')
        if not isinstance(loadout, list):
            raise ValueError(f'Missing or invalid Loadout for {ship.get("ClassName", "unnamed ship")}')
        for port, _ in walk_ports(loadout):
            name, uuid = port.get('ClassName'), port.get('UUID')
            if not name or name in standard or not uuid or kind(port) not in {'Turret', 'TurretBase', 'UtilityTurret'}:
                continue
            if not any(kind(child) == 'WeaponGun' and child.get('ClassName')
                       for child, _ in walk_ports(port.get('Loadout', []))):
                continue
            if wanted.setdefault(name, uuid) != uuid:
                raise ValueError(f'Conflicting turret port identities: {name}')

    def read_mount(identity):
        name, uuid = identity
        if not re.fullmatch(r'[\w-]+', name):
            raise ValueError('Invalid turret component class name')
        raw_bytes = read_raw(name)
        if raw_bytes is None:
            return None
        raw = json.loads(raw_bytes)
        entity = (raw.get('Raw') or {}).get('Entity') or {}
        item = (raw.get('Item') or {}).get('stdItem') or {}
        if (entity.get('ClassName'), entity.get('__ref')) != (name, uuid) or (item.get('ClassName'), item.get('UUID')) != (name, uuid):
            raise ValueError(f'Raw turret record identity mismatch: {name}')
        turret = item.get('Turret') or {}
        if turret.get('MovementList'):
            return name, {'ClassName': name, 'UUID': uuid, 'Turret': turret,
                          'raw_sha256': hashlib.sha256(raw_bytes).hexdigest()}
        return None

    if workers == 1:
        return dict(row for row in map(read_mount, sorted(wanted.items())) if row is not None)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(row for row in pool.map(read_mount, sorted(wanted.items())) if row is not None)


def import_local(export_folder, game_folder, unpacked_folder, exporter_revision, folder=DEFAULT_DATA):
    """Import our own extraction, preserving its build stamp, hashes and sequence timing.

    Run the documented extraction/export against game_folder before calling this.
    Supplying a manifest cannot establish that arbitrary JSON came from that build.
    """
    export_folder, game_folder, unpacked_folder, folder = map(Path, (export_folder, game_folder, unpacked_folder, folder))
    build_bytes = (game_folder / "build_manifest.id").read_bytes()
    build = json.loads(build_bytes)["Data"]
    branch, change, channel = build["Branch"], build["RequestedP4ChangeNum"], game_folder.name.upper()
    if not re.fullmatch(r"sc-alpha-\d+\.\d+\.\d+", branch) or not str(change).isdigit() or channel not in {"LIVE", "PTU", "EPTU"}:
        raise ValueError("Cannot establish the installed game's version/channel")
    version = f"{branch.removeprefix('sc-alpha-')}-{channel}.{change}"
    version_evidence = {'source': 'Installed build_manifest.id', 'field': 'Data.Branch'}
    # The launcher label is verified for this exact LIVE build, whose branch predates the patch.
    if (channel == 'LIVE' and branch == 'sc-alpha-4.10.0' and str(change) == '13220821'
            and build.get('BuildId') == '80cee23f-e14a-4ecd-8ed8-3b32b208fcd0'):
        version = '4.10.3-LIVE.13220821'
        version_evidence = {
            'source': 'RSI Launcher log',
            'displayed_version': '4.10.3-live.13220821',
            'log_file': '%APPDATA%/rsilauncher/logs/log.log',
            'log_time_local': '2026-12-01 11:53:34.129',
            'event': 'Delta update completed for SC LIVE in the installed client folder',
            'reference': 'https://robertsspaceindustries.com/spectrum/community/SC/forum/190048/thread/star-citizen-alpha-4-10-live-hotfix-central',
        }
    if not re.fullmatch(r"[0-9a-f]{40}", exporter_revision):
        raise ValueError("Record the exact ScDataDumper commit")
    dcb = unpacked_folder / "Data" / "Game2.dcb"
    with dcb.open("rb") as stream:
        dcb_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    ships = json.loads((export_folder / "ships.json").read_text(encoding="utf-8"))
    items = json.loads((export_folder / "ship-items.json").read_text(encoding="utf-8"))
    if not isinstance(ships, list) or not isinstance(items, list) or not ships or not items:
        raise ValueError("A complete nonempty ship and component export is required")
    sequence_hashes = {}
    for row in items:
        item = row.get("stdItem") or {}
        modes = [m for m in (item.get("Weapon") or {}).get("Modes", []) if m.get("FireType") == "sequence"]
        if not modes:
            continue
        name = item["ClassName"]
        if not re.fullmatch(r"[\w-]+", name):
            raise ValueError("Invalid component class name")
        raw_bytes = (export_folder / "items" / (name.lower() + ".json")).read_bytes()
        sequence_hashes[name] = apply_sequences(item, raw_bytes)
    contents = {"ships.json": ships, "ship-items.json": items}

    def read_raw(name):
        try:
            return (export_folder / 'items' / f'{name.lower()}.json').read_bytes()
        except FileNotFoundError:
            return None

    if mounts := turret_mounts(ships, items, read_raw):
        contents['turret-mounts.json'] = mounts
    encoded = {name: (json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode("utf-8")
               for name, data in contents.items()}
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in encoded.items()}
    revision = hashlib.sha1(json.dumps([version, dcb_hash, hashes], sort_keys=True).encode()).hexdigest()
    manifest = {"source": "Local Star Citizen client / ScDataDumper", "revision": revision,
                "game_version": version, "downloaded_at": datetime.now(UTC).isoformat(),
                "game_version_evidence": version_evidence,
                "channel": channel, "observed_at": None,
                "sha256": hashes, "build_manifest": build,
                "build_manifest_sha256": hashlib.sha256(build_bytes).hexdigest(),
                "game2_sha256": dcb_hash, "exporter_revision": exporter_revision,
                "sequence_record_sha256": sequence_hashes}
    from .validation import SnapshotValidationError, validate_snapshot, version_parts
    previous = Catalogue(folder) if (folder / 'manifest.json').exists() else None
    if previous and previous.manifest['game_version'] != 'synthetic':
        _, old_channel, old_change = version_parts(previous.manifest['game_version'])
        if channel != old_channel or int(change) < old_change:
            raise ValueError('Use a separate data folder for another channel or an older build')
    snapshot = folder / revision
    for name, data in encoded.items():
        write_bytes(snapshot / name, data)
    try:
        manifest['validation'] = validate_snapshot(Catalogue(snapshot, manifest=manifest), previous)
    except SnapshotValidationError as exc:
        write_json(folder / 'staging' / revision / 'manifest.json', {**manifest, 'validation':exc.report, 'activation_error':str(exc)})
        raise
    manifest['model_version'] = manifest['validation']['model_version']
    manifest['serving_permission'] = 'Unresolved; local use only. No public dataset or imagery distribution authorized.'
    write_json(snapshot / "manifest.json", manifest)
    if previous and previous.manifest['revision'] != revision:
        write_json(folder / 'previous-manifest.json', previous.manifest)
    write_json(folder / "manifest.json", manifest)
    return manifest
