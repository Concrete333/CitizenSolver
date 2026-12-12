"""Pinned, locally cached public game data. No calls to erkul."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from contextlib import contextmanager
from datetime import UTC, datetime
from functools import cached_property
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

SOURCE = "StarCitizenWiki/scunpacked-data"
PATCH_4103_REVISION = "1ee423cdec5c9667d1ce9b4f2481cdeb3e9c5dd0"
PATCH_4103_VERSION = "4.10.3-LIVE.13165946"
LOCAL_4102_REVISION = "1fc283c48f620d2e43974cb99b0dfb6ac68ddb28"
LOCAL_4102_HASHES = {
    "ships.json": "3d948fa251f1833dbdb592dc78ec430b9b0adcd4712d7e22f74196923d7c2310",
    "ship-items.json": "26f16a8cbc2d7cc422dca070ab0913500970c3aebd89b78551a36eb19fe90684",
}
PATCH_4103_INPUT_DIGEST = "032df6ecdc25d1580334d947023bb5bdfac675c6da1d9455cb2dc0973f032355"
# Re-export 997c6a2e changes only the display names of the 600i and 890 Jump armor.
PATCH_4103_COSMETIC_DIGEST = "519e8b8773f21acbd755052620fb98c36c9fee3cb6c71a15871b70d785feadb5"
DEFAULT_REVISION, DEFAULT_VERSION = PATCH_4103_REVISION, PATCH_4103_VERSION
DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data"
SWAPPABLE = {"WeaponGun", "Shield", "PowerPlant", "Cooler", "Radar", "FlightController"}


def get_json(url):
    return json.loads(get_bytes(url))


def get_bytes(url):
    req = Request(url, headers={"User-Agent": "CitizenSolver/0.1"})
    with urlopen(req, timeout=45) as response:
        return response.read()


@contextmanager
def _atomic_writer(path, mode, *, encoding=None):
    """Replace the destination only after the temporary file closes successfully."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, mode, encoding=encoding) as stream:
            yield stream
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_json(path, value):
    """Atomically write indented UTF-8 JSON with a trailing newline."""
    with _atomic_writer(path, "w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")


def write_bytes(path, value):
    """Atomically write a file while preserving its exact bytes."""
    with _atomic_writer(path, "wb") as stream:
        stream.write(value)


def combat_input_digest(ships, items, mounts):
    """Fingerprint records without depending on top-level order or JSON formatting."""
    digest = hashlib.sha256()
    for records in (ships, items, [{name: {key: value for key, value in row.items() if key != 'raw_sha256'}
                                   for name, row in mounts.items()}]):
        fingerprints = (hashlib.sha256(json.dumps(record, sort_keys=True, separators=(',', ':'),
                                                  ensure_ascii=False).encode('utf-8')).digest()
                        for record in records)
        for record in sorted(fingerprints):
            digest.update(record)
        digest.update(b'\0')
    return digest.hexdigest()


def reviewed_source(manifest, ships, items, mounts):
    version, source = manifest['game_version'], manifest.get('source_revision')
    if version == '4.10.2-LIVE.12913470' and manifest.get('revision') == LOCAL_4102_REVISION:
        if manifest.get('sha256') == LOCAL_4102_HASHES:
            return LOCAL_4102_REVISION
    if version == PATCH_4103_VERSION and source:
        if combat_input_digest(ships, items, mounts) in {PATCH_4103_INPUT_DIGEST, PATCH_4103_COSMETIC_DIGEST}:
            return PATCH_4103_REVISION
    return None


def check_export_rows(rows, filename):
    if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f'Unexpected or empty {filename}; expected a list of objects')
    if filename == 'ship-items.json' and any(
            row.get('stdItem') and not isinstance(row['stdItem'], dict) for row in rows):
        raise ValueError('Unexpected ship-items.json stdItem; expected an object')


def sync(folder=DEFAULT_DATA, revision=DEFAULT_REVISION, version=None, *, observed_at=None, channel=None):
    """Stage an immutable export and its raw inputs, validate, then activate atomically."""
    if revision == "latest":
        commit = get_json(f"https://api.github.com/repos/{SOURCE}/commits/master")
        revision = commit["sha"]
        version = commit["commit"]["message"].partition('\n')[0].strip()
        observed_at = commit['commit']['committer']['date']
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Use a full commit SHA or 'latest'.")
    version = version or (DEFAULT_VERSION if revision == DEFAULT_REVISION else "unidentified build")
    if revision == PATCH_4103_REVISION and version != PATCH_4103_VERSION:
        raise ValueError('The pinned export must use its published build label')
    if revision == PATCH_4103_REVISION:
        observed_at = observed_at or '2026-12-08T13:55:39Z'
    folder = Path(folder)
    previous = Catalogue(folder) if (folder / 'manifest.json').exists() else None
    from .validation import SnapshotValidationError, validate_snapshot, version_parts
    if version != 'synthetic':
        numbers, source_channel, change = version_parts(version)
        if channel and source_channel != channel:
            raise ValueError('Candidate channel differs; last working snapshot retained')
        if previous and previous.manifest['game_version'] != 'synthetic':
            old_version = previous.manifest['game_version']
            old_numbers, old_channel, old_change = version_parts(old_version)
            if old_channel != source_channel or change < old_change:
                raise ValueError('Refusing a channel switch or older build; use a separate data folder')
            if change == old_change and numbers != old_numbers:
                raise ValueError(f'Build {change} has conflicting patch labels ({old_version} and {version})')
        channel = source_channel
    source_revision = revision
    snapshot = folder / 'staging' / source_revision
    stamp_path = snapshot / 'download.json'
    if stamp_path.exists():
        stamp = json.loads(stamp_path.read_text(encoding='utf-8'))
        if stamp.get('game_version', version) != version:
            raise ValueError(f'Source revision already recorded as {stamp["game_version"]}; candidate was labeled {version}')
    else:
        stamp = {'downloaded_at':datetime.now(UTC).isoformat(), 'observed_at':observed_at}
    snapshot.mkdir(parents=True, exist_ok=True)
    hashes, exports = {}, {}
    for name in ("ships.json", "ship-items.json"):
        path = snapshot / name
        if path.exists():
            contents = json.loads(path.read_text(encoding="utf-8"))
        elif (folder / source_revision / name).exists():
            # Preserve older un-enriched snapshots and the calculations saved from them.
            contents = json.loads((folder / source_revision / name).read_text(encoding='utf-8'))
        else:
            contents = get_json(f"https://raw.githubusercontent.com/{SOURCE}/{revision}/{name}")
        check_export_rows(contents, name)
        if not path.exists():
            write_json(path, contents)
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        exports[name] = contents
    from concurrent.futures import ThreadPoolExecutor

    from .local_import import apply_sequences, turret_mounts
    items = exports['ship-items.json']
    sequence_items = [r['stdItem'] for r in items if any(m.get('FireType') == 'sequence'
                      for m in (r.get('stdItem', {}).get('Weapon') or {}).get('Modes', []))]
    def enrich(item):
        name = item['ClassName']
        if not re.fullmatch(r'[\w-]+', name):
            raise ValueError('Invalid sequence component identity')
        path = snapshot / 'raw-sequences' / (name.lower() + '.json')
        if not path.exists():
            raw = get_bytes(f'https://raw.githubusercontent.com/{SOURCE}/{source_revision}/items/{name.lower()}.json')
            # Only complete, valid JSON is cached.
            json.loads(raw)
            write_bytes(path, raw)
        raw = path.read_bytes()
        return name, apply_sequences(item, raw)
    with ThreadPoolExecutor(max_workers=4) as workers:
        sequence_hashes = dict(workers.map(enrich, sequence_items))
    write_json(snapshot / 'ship-items.json', items)
    hashes['ship-items.json'] = hashlib.sha256((snapshot / 'ship-items.json').read_bytes()).hexdigest()
    if version != 'synthetic':
        def raw_mount(name):
            if not re.fullmatch(r'[\w-]+', name):
                raise ValueError('Invalid raw turret identity')
            path = snapshot / 'raw-turrets' / (name.lower() + '.json')
            if path.exists():
                return path.read_bytes()
            try:
                raw = get_bytes(f'https://raw.githubusercontent.com/{SOURCE}/{source_revision}/items/{name.lower()}.json')
            except HTTPError as exc:
                if exc.code == 404:
                    return None
                raise
            json.loads(raw)
            write_bytes(path, raw)
            return raw

        mounts = turret_mounts(exports['ships.json'], items, raw_mount, workers=4)
        if mounts:
            write_json(snapshot / 'turret-mounts.json', mounts)
            hashes['turret-mounts.json'] = hashlib.sha256((snapshot / 'turret-mounts.json').read_bytes()).hexdigest()
    del exports, contents, items
    revision = hashlib.sha1(json.dumps([source_revision, hashes], sort_keys=True).encode()).hexdigest()
    # Parse before activation; incomplete downloads never replace the active manifest.
    manifest = {"source": SOURCE, "revision": revision, "game_version": version,
                "source_revision": source_revision, "sequence_record_sha256": sequence_hashes,
                "downloaded_at": stamp['downloaded_at'], "observed_at": observed_at or stamp.get('observed_at'), "sha256": hashes}
    if channel is not None:
        manifest['channel'] = channel
    candidate = Catalogue(snapshot, manifest=manifest)
    try:
        manifest['validation'] = validate_snapshot(candidate, previous)
    except SnapshotValidationError as exc:
        write_json(snapshot / 'manifest.json', {**manifest, 'validation':exc.report, 'activation_error':str(exc)})
        raise
    manifest['model_version'] = manifest['validation']['model_version']
    manifest['serving_permission'] = 'Unresolved; local use only. No public dataset or imagery distribution authorized.'
    destination = folder / revision
    archive = destination / 'manifest.json'
    if archive.exists():
        archived_version = json.loads(archive.read_text(encoding='utf-8'))['game_version']
        if archived_version != version:
            raise ValueError(f'Snapshot already recorded as {archived_version}; candidate was labeled {version}')
    destination.mkdir(parents=True, exist_ok=True)
    for name in hashes:
        target = destination / name
        if not target.exists():
            write_bytes(target, (snapshot / name).read_bytes())
    Catalogue(destination, manifest=manifest)
    write_json(archive, manifest)
    write_json(stamp_path, {**stamp, 'game_version': version})
    if previous and previous.manifest['revision'] != revision:
        write_json(folder / 'previous-manifest.json', previous.manifest)
    write_json(folder / "manifest.json", manifest)
    return manifest


def kind(item):
    return item.get("Type", "").split(".")[0]


def display_name(item):
    """A missing label never changes an exact component/ship identity."""
    name = item.get("Name")
    return name.strip() if isinstance(name, str) and name.strip() else item["ClassName"]


def _excluded_replacement(item):
    """Skip placeholders, temporary records and AI-only parts when listing alternatives."""
    return display_name(item) == "<= PLACEHOLDER =>" or bool(
        re.search(r"(?:_temp|_test|_npc|_pu_ai)(?:_|$)", item["ClassName"], re.IGNORECASE)
    )


def tags(value):
    if isinstance(value, str):
        value = value.split()
    return {x.lstrip("$").casefold() for x in value or []}


def walk_ports(ports):
    for port in ports:
        # The export stamps each port individually. A locked mount can hold an
        # explicitly editable gun; EditableChildren is not an inherited lock.
        yield port, port.get("Editable", False)
        yield from walk_ports(port.get("Loadout", []))


def compatible(port, item):
    size = item.get("Size")
    if size is None or not port.get("MinSize", 0) <= size <= port.get("MaxSize", -1):
        return False
    item_type, _, subtype = item.get("Type", "").partition(".")
    if not any(t.get("Type") == item_type and
               (not t.get("SubTypes") or subtype in t["SubTypes"])
               for t in port.get("CompatibleTypes", [])):
        return False
    requirements = tags(port.get("RequiredTags"))
    item_tags = tags(item.get("Tags")) | tags(item.get("RequiredTags"))
    if not requirements <= item_tags:
        return False
    if not tags(item.get("RequiredTags")) <= requirements | tags(port.get("PortTags")):
        return False
    return not bool(tags(port.get("ExcludedTags")) & item_tags)


class Catalogue:
    def __init__(self, folder=DEFAULT_DATA, *, manifest=None):
        folder = Path(folder)
        self.data_folder = folder
        self.manifest = manifest or json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        if manifest is None:
            revision = self.manifest["revision"]
            if not re.fullmatch(r"[0-9a-f]{40}", revision):
                raise ValueError("Invalid snapshot revision")
            folder = folder / revision
        for filename, digest in self.manifest.get("sha256", {}).items():
            if filename not in {"ships.json", "ship-items.json", "turret-mounts.json"}:
                raise ValueError("Unexpected snapshot filename")
            if hashlib.sha256((folder / filename).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Snapshot checksum mismatch: {filename}")
        ships = json.loads((folder / "ships.json").read_text(encoding="utf-8"))
        raw_items = json.loads((folder / "ship-items.json").read_text(encoding="utf-8"))
        check_export_rows(ships, "ships.json")
        check_export_rows(raw_items, "ship-items.json")
        for label, records in [('ship', ships), ('component', [x['stdItem'] for x in raw_items if x.get('stdItem')])]:
            ids = [r.get('ClassName') for r in records]
            if any(not isinstance(i, str) or not i.strip() for i in ids) or len({i.casefold() for i in ids}) != len(ids):
                raise ValueError(f'Missing or duplicate exact {label} identity')
        for ship in ships:
            if not isinstance(ship.get('Loadout'), list):
                raise ValueError(f'Missing or invalid Loadout for {ship["ClassName"]}')
            ports = list(walk_ports(ship['Loadout']))
            ids = [p.get('PortId') for p, _ in ports]
            if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
                raise ValueError('Missing or duplicate exact port identity')
        self.turret_mounts = (json.loads((folder / 'turret-mounts.json').read_bytes())
                              if 'turret-mounts.json' in self.manifest.get('sha256', {}) else {})
        self.reviewed_source_revision = reviewed_source(self.manifest, ships, raw_items, self.turret_mounts)
        for ship in ships:
            ship['Name'] = display_name(ship)
        self.ships = {s['ClassName']: s for s in ships}
        self.items = {x['stdItem']['ClassName']: x['stdItem'] for x in raw_items if x.get('stdItem')}
        self.by_type = {k: [i for i in self.items.values() if kind(i) == k] for k in SWAPPABLE}
        self._options = {}
        from .ship_roster import reviewed_ships
        self.reviewed_ships = reviewed_ships(self.manifest["game_version"], self.ships,
                                             source_revision=self.reviewed_source_revision)
        for name, review in self.reviewed_ships.items():
            if 'display_name' in review:
                self.ships[name]['Name'] = review['display_name']
        from .combat import reference_targets
        self.reference_targets = reference_targets(self.ships, self.reviewed_ships)

    @cached_property
    def gun_ownership(self):
        from .gun_ownership import resolve_review
        return resolve_review(self)

    def ship(self, query):
        exact = [s for key, s in self.ships.items() if key.casefold() == query.casefold()]
        if exact:
            return exact[0]
        matches = [s for s in self.ships.values() if query.casefold() in s["Name"].casefold()]
        # An exact, canonical class spelling wins over temporary variants sharing a display name.
        canonical = [s for s in matches if s["ClassName"].replace("_", " ").casefold() == query.casefold()]
        if len(canonical) == 1:
            return canonical[0]
        if len(matches) != 1:
            names = ", ".join(s["ClassName"] for s in matches[:12])
            raise ValueError(f"Ship is unknown or ambiguous: {query}. Use a class id. Matches: {names}")
        return matches[0]

    def options(self, ship, port, editable):
        key = (ship["ClassName"], port["PortId"], editable, json.dumps({k: port.get(k) for k in
            ("ClassName", "Type", "MinSize", "MaxSize", "CompatibleTypes", "RequiredTags", "ExcludedTags", "PortTags")}, sort_keys=True))
        if key not in self._options:
            stock = port.get("ClassName")
            options = [stock] if stock in self.items else []
            if editable and kind(port) in SWAPPABLE:
                for item in self.by_type[kind(port)]:
                    name = item["ClassName"]
                    if name != stock and compatible(port, item) and not _excluded_replacement(item):
                        options.append(name)
            self._options[key] = tuple(sorted(options))
        return self._options[key]

    def list_ships(self, role=None):
        return sorted([{"id": s["ClassName"], "name": s["Name"], "role": s.get("Role"),
                        "crew": s.get("Crew"), "size": s.get("Size"),
                        "review_status": self.reviewed_ships.get(s['ClassName'], {}).get('status', 'unknown')}
                       for s in self.ships.values() if s.get("IsSpaceship") and
                       (not role or role.casefold() == s.get("Role", "").casefold())],
                      key=lambda s: (s["name"], s["id"]))
