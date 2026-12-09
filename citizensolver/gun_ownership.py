"""Operating stations reviewed against the 4.10.3 export."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path

from .catalogue import kind


TURRETS = ('RemoteTurrets', 'MannedTurrets', 'PdcTurrets', 'AutonomousTurrets')


def controls(row):
    return tuple(row.get(key) for key in ('HardpointName', 'ClassName', 'UUID', 'Type',
                                          'MountType', 'TurretRole', 'IsPilotSlaveable'))


def paths(ports, ancestry=()):
    for port in ports:
        path = (*ancestry, port)
        yield path
        yield from paths(port.get('Loadout', []), path)


def ordered(rows):
    return sorted(rows, key=lambda row: json.dumps(row, sort_keys=True))


def digest(evidence):
    return hashlib.sha256(json.dumps(evidence, sort_keys=True).encode('utf-8')).hexdigest()


def mount_evidence(catalogue, ship, roots):
    """Fingerprint gun-control inputs, excluding descriptions and positional ordinals."""
    fitted = list(paths(ship['Loadout']))
    by_port = {path[-1]['PortId']: tuple(map(controls, path)) for path in fitted}
    seats = [(s.get('HardpointName'), s.get('ClassName'), s.get('Role'), s.get('SeatType'))
             for s in (ship.get('Seating') or {}).get('Seats', [])]
    seat_ids = {seat[:2] for seat in seats}
    seat_paths = ordered(by_port[p['PortId']] for p in (path[-1] for path in fitted)
                         if (p.get('HardpointName'), p.get('ClassName')) in seat_ids)
    guns = [path for path in fitted if kind(path[-1]) == 'WeaponGun' and path[-1].get('ClassName')]

    def port_path(port):
        return by_port.get(port, ('unresolved', port)) if port else None

    def component(port):
        name = port.get('ClassName')
        item = catalogue.items.get(name) or catalogue.turret_mounts.get(name) or {}
        turret = item.get('Turret') or {}
        return (item.get('UUID'), item.get('Type'), ordered(item.get('Interactions') or []),
                turret.get('RotationStyle'), ordered((move.get('JointName'), move.get('SlavedOnly'))
                                                     for move in turret.get('MovementList', [])))

    def station(row):
        return ({k: v for k, v in row.items() if k != 'SeatPortId'}, port_path(row.get('SeatPortId')))

    positions = ship.get('MountingPositions', [])
    other_links = ordered((m.get('HardpointName'), ordered(map(station, m['OperatingStations'])))
                          for m in positions if m.get('OperatingStations'))
    evidence = {}
    for root, mount in roots.items():
        gun_paths = [path for path in guns if path[0].get('HardpointName') == root]
        # An unlinked review can rely on the bridge layout and the other fitted guns.
        evidence[root] = digest({
            'seats': ordered(seats), 'seat_paths': seat_paths, 'weapon_crew': ship.get('WeaponCrew'),
            'unlinked_context': None if mount['stations'] else
                (other_links, ordered(tuple(map(controls, path)) for path in guns)),
            'guns': ordered(tuple(map(controls, path)) for path in gun_paths),
            'components': ordered((controls(p), component(p)) for path in gun_paths for p in path[:-1]),
            'summary': ordered((group, controls(t), t.get('TurretClassName'), t.get('TurretType'),
                                ordered(map(controls, t.get('Weapons', []))))
                               for group in TURRETS for t in ship.get(group, []) if t.get('HardpointName') == root),
            'positions': ordered((controls(m), port_path(m.get('PortId')),
                                  ordered(map(station, m.get('OperatingStations', []))),
                                  ordered(map(controls, m.get('Payload', []))))
                                 for m in positions if m.get('HardpointName') == root),
        })
    return evidence


@lru_cache(maxsize=1)
def load_review():
    return json.loads(Path(__file__).with_name('gun_ownership.json').read_text(encoding='utf-8'))


def station_supports(mount, ship):
    # The matching fingerprint proves the candidate has these fitted seat links.
    if mount.get('handoff_seat') or len(mount['stations']) != 1:
        return False
    station = mount['stations'][0]
    seat = station['hardpoint']
    role = station['role']
    if not seat or mount.get('seat', seat) != seat:
        return False
    if mount['operator'] == 'pilot':
        return station['kind'] == 'Pilot' and role == 'Helmsman'
    if station['kind'] != 'Crew':
        return False
    if role in {'Turret', 'CoHelmsman'}:
        return True
    # The Zeus export labels the separate dual-stick gunner seat as Helmsman.
    return role == 'Helmsman' and seat == 'hardpoint_seat_gunner' and any(
        s.get('HardpointName') == seat and s.get('SeatType') == 'DUAL_STICK'
        for s in (ship.get('Seating') or {}).get('Seats', []))


def resolve_review(catalogue):
    from .validation import version_parts

    review = load_review()
    version = catalogue.manifest['game_version']
    try:
        _, channel, build = version_parts(version)
    except ValueError:
        return {}
    if channel != 'LIVE' or build < version_parts(review['game_version'])[2]:
        return {}
    same_build = version == review['game_version']
    ships = {}
    for ship_id, row in review['ships'].items():
        ship = catalogue.ships.get(ship_id)
        if not ship or ship.get('UUID') != row['uuid']:
            continue
        evidence = mount_evidence(catalogue, ship, row['mounts'])
        mounts = {}
        for name, mount in row['mounts'].items():
            matches = evidence[name] == row['evidence_sha256'][name]
            if matches and (same_build or mount['operator'] == 'unresolved' or station_supports(mount, ship)):
                mounts[name] = mount
            else:
                why = 'pending' if matches else 'changed'
                mounts[name] = {'operator': 'unresolved', 'label': mount['label'], why: True}
        if mounts:
            ships[ship_id] = mounts
    return ships


def reviewed_mounts(catalogue, ship_id):
    return getattr(catalogue, 'gun_ownership', {}).get(ship_id, {})


def review_hold(catalogue, ship_id):
    mounts = reviewed_mounts(catalogue, ship_id).values()
    changed = ', '.join(dict.fromkeys(m['label'] for m in mounts if m.get('changed')))
    pending = ', '.join(dict.fromkeys(m['label'] for m in mounts if m.get('pending')))
    unknown = ', '.join(dict.fromkeys(m['label'] for m in mounts
                                      if m['operator'] == 'unresolved' and not (m.get('changed') or m.get('pending'))))
    reasons = []
    if changed:
        reasons.append(f'Gun ownership evidence changed for {changed} on this build')
    if pending:
        reasons.append(f'Gun ownership needs current station evidence for {pending} on this build')
    if unknown:
        reasons.append(f'Gun ownership unresolved for {unknown} on this build')
    return '. '.join(reasons) or None


def _decisions(mounts):
    return {name: (m['operator'], m.get('seat'), m.get('handoff_seat'), m['label'],
                   *(reason for reason in ('changed', 'pending') if m.get(reason))) for name, m in mounts.items()}


def ship_key(catalogue, ship_id):
    if mounts := reviewed_mounts(catalogue, ship_id):
        return digest(_decisions(mounts))
    return None


def mark_build(catalogue, result):
    """Record the ownership used by a newly evaluated build."""
    if ownership := ship_key(catalogue, result['ship']['id']):
        result['gun_ownership'] = ownership
    return result


def review_key(catalogue):
    decisions = {ship_id: _decisions(mounts)
                 for ship_id, mounts in getattr(catalogue, 'gun_ownership', {}).items()}
    return digest(decisions) if decisions else None
