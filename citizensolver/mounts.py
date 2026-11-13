"""Conservative removal/reinstallation of exported, editable single-gun gimbals."""
from copy import deepcopy
from .catalogue import compatible, kind, tags, walk_ports


def mount_choices(catalogue, ship):
    remote = {p['HardpointName'] for p in ship.get('RemoteTurrets', [])}
    remote -= set(catalogue.reviewed_ships.get(ship['ClassName'], {}).get('pilot_remote_mounts', []))
    choices = {}

    def visit(ports, blocked=False):
        for p in ports:
            blocked_here = blocked or p.get('IsPilotSlaveable') is False or p.get('HardpointName') in remote
            children = p.get('Loadout', [])
            mount = catalogue.items.get(p.get('ClassName'), {})
            sockets = mount.get('Ports', [])
            if (not blocked_here and p.get('Editable') is True and kind(mount) == 'Turret'
                    and 'gimbalmount' in tags(mount.get('Tags')) and len(children) == len(sockets) == 1):
                gun = children[0]
                item = catalogue.items.get(gun.get('ClassName'), {})
                socket = sockets[0]
                # Both the fitted loadout and component record must agree. No
                # guessed sockets, multi-gun turrets, or loss of fitted attachments.
                if (kind(item) == 'WeaponGun' and gun.get('Editable') is True
                        and gun.get('IsPilotSlaveable') is not False and gun.get('HardpointName') not in remote
                        and socket.get('Uneditable') is False and 'editable' in tags(socket.get('Flags'))
                        and socket.get('PortName') == gun.get('HardpointName')
                        and compatible(p, mount) and compatible(p, item)
                        and compatible(gun, item) and compatible(socket, item)
                        and not any(x.get('ClassName') for x, _ in walk_ports(gun.get('Loadout', [])))):
                    choices[p['PortId']] = {'port': p['PortId'], 'name': p['HardpointName'],
                        'gimbal': mount['ClassName'], 'gun_port': gun['PortId'],
                        'fixed_min': p['MinSize'], 'fixed_max': p['MaxSize'],
                        'gimbal_min': max(gun['MinSize'], socket['MinSize']),
                        'gimbal_max': min(gun['MaxSize'], socket['MaxSize'])}
            visit(children, blocked_here)
    visit(ship['Loadout'])
    return choices


def configured_ship(catalogue, ship, mounts):
    if not isinstance(mounts, dict) or any(not isinstance(p, str) or mode != 'fixed' for p, mode in mounts.items()):
        raise ValueError('Mount choices must map verified port ids to fixed; omit a port to retain its stock gimbal')
    if not mounts:
        return ship
    choices = mount_choices(catalogue, ship)
    if mounts.keys() - choices.keys():
        raise ValueError('Unverified or locked mount: ' + ', '.join(sorted(mounts.keys() - choices.keys())))
    ship = deepcopy(ship)
    for p, _ in list(walk_ports(ship['Loadout'])):
        if p['PortId'] in mounts:
            gun = p['Loadout'][0]
            for key in ('ClassName', 'Type', 'Name', 'UUID', 'ManufacturerName', 'Grade'):
                p.pop(key, None)
                if key in gun:
                    p[key] = gun[key]
            p['Loadout'] = []
    return ship
