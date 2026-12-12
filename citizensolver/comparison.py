"""Replay exact fits, project outgoing damage, and compare named matchups."""
import math

from .engine import (
    MODEL_VERSION,
    STEALTH_MODE,
    ModelError,
    ShipModel,
    _finite_damage,
    weapon_stats,
)
from .gun_ownership import ship_key


def replay(catalogue, spec, *, recalculate=False, duration=None, equipment_market=None):
    if not recalculate and (spec.get('revision') != catalogue.manifest['revision'] or spec.get('model_version') != MODEL_VERSION):
        raise ValueError('Saved version differs. Retain the original and explicitly recalculate a copy first.')
    if not isinstance(spec.get('pips'), dict):
        raise ValueError('Exact power allocation is required to replay a build')
    ship = catalogue.ships.get(spec['ship'])
    if ship is None:
        raise ValueError('Unknown exact ship identity in saved build')
    ownership = ship_key(catalogue, spec['ship'])
    changed = spec.get('gun_ownership') != ownership
    if changed and not recalculate:
        raise ValueError('Gun controls changed for this saved build. Keep the original and update a copy before replaying it.')
    saved_ports = spec.get('fight_ports')
    model = ShipModel(catalogue, ship, spec.get('mounts', {}), fight_ports=None if changed else saved_ports)
    equipment = spec.get('equipment')
    if not isinstance(equipment, dict) or set(equipment) != set(model.stock):
        raise ValueError('Exact equipment topology differs or is missing. A new manual build is required; original retained.')
    swaps = {p: name for p, name in equipment.items() if name != model.stock[p]}
    if changed and (saved_ports is not None or spec.get('combat')):
        if spec.get('combat'):
            from . import fight
            from .fight_loadouts import fighting_stations, scenario

            conditions = scenario(spec['combat'])
            measure = fight.Measure(*fight.read(catalogue, equipment_market or {}, fight.load_facts(), catalogue.data_folder,
                                               ships_to_read={spec['ship']: model.ship}))
            model = fighting_stations(model, measure, conditions['gunners'], swaps)
        else:
            from .fitted_combat import configured_crew

            people = spec.get('people', 1)
            if type(people) is not int or people < 1:
                raise ValueError('The saved crew headcount is missing or invalid.')
            model, crew = configured_crew(model, people)
            if model.fight_ports is None and any(port not in model.active for port in swaps):
                model = ShipModel(catalogue, ship, model.mounts, fight_ports=crew['ports'])
    result = model.evaluate(swaps, pips=spec['pips'], profile=spec.get('profile', 'damage'),
                            duration=duration if duration is not None else spec.get('duration', 120))
    if not result['feasible']:
        raise ModelError('; '.join(result['violations']))
    if ownership is not None:
        result['gun_ownership'] = ownership
    return result


def change_mounts(catalogue, spec, mounts):
    """Move each applied gun between its verified sockets, preserving exact pips."""
    from .catalogue import compatible, walk_ports
    from .mounts import configured_ship, mount_choices
    before = replay(catalogue, spec)
    ship = catalogue.ship(spec['ship'])
    configured_ship(catalogue, ship, mounts)  # Validate before moving equipment.
    choices = mount_choices(catalogue, ship)
    original_ports = dict((p['PortId'], p) for p, _ in walk_ports(ship['Loadout']))
    equipment = dict(before['equipment'])
    port_map = {}
    for root, choice in choices.items():
        old_port = root if root in before['mounts'] else choice['gun_port']
        new_port = root if root in mounts else choice['gun_port']
        if old_port == new_port:
            continue
        gun = equipment.pop(old_port)
        if new_port != root:
            socket = catalogue.items[choice['gimbal']]['Ports'][0]
            if not compatible(socket, catalogue.items[gun]) or not compatible(original_ports[new_port], catalogue.items[gun]):
                raise ValueError('The applied gun does not fit the stock gimbal; choose a compatible gun first')
            equipment[root] = choice['gimbal']
        equipment[new_port] = gun
        port_map[old_port] = new_port
    mapped = {'fight_ports': [port_map.get(p, p) for p in spec['fight_ports']]} if spec.get('fight_ports') is not None else {}
    result = replay(catalogue, {**spec, **mapped, 'equipment': equipment, 'mounts': mounts})
    return {'result': result, 'port_map': port_map}


def offline_ammunition(catalogue, build):
    if build['scenario']['power_profile'] != STEALTH_MODE or build['power']['allocation'].get('weapons') != 0:
        return {}
    ammo = {}
    for row in build['loadout']:
        if row['type'] == 'WeaponGun':
            try:
                rounds = weapon_stats(catalogue.items[row['id']])['ammunition_shots']
            except ModelError:
                continue
            if rounds is not None:
                ammo[row['port']] = rounds
    return ammo


def compare_loadouts(catalogue, body, *, equipment=None):
    specs, scenario = body.get('builds'), body.get('scenario', {})
    if not isinstance(specs, list) or not 1 <= len(specs) <= 4:
        raise ValueError('Compare one to four saved loadouts')
    duration, hit = scenario.get('duration', 120), scenario.get('hit_fraction', 1)
    if type(duration) not in (int, float) or not math.isfinite(duration) or not 1 <= duration <= 3600:
        raise ValueError('Duration must be 1..3600 seconds')
    if type(hit) not in (int, float) or not math.isfinite(hit) or not 0 <= hit <= 1:
        raise ValueError('Assumed hit fraction must be 0..1')
    results, builds = [], []
    for spec in specs:
        result = replay(catalogue, spec, duration=duration)
        builds.append(result)
        unused_ammo = offline_ammunition(catalogue, result)
        timeline = []
        for n in range(31):
            time = duration * n / 30
            typed = dict.fromkeys(('Physical', 'Energy', 'Thermal', 'Distortion'), 0.0)
            ammo = dict(unused_ammo)
            for weapon in result['weapons']:
                shots = _finite_damage(1, weapon['rounds_per_minute'] / 60,
                    weapon['shots_per_cycle'] if weapon['shots_per_cycle'] is not None else math.inf,
                    weapon['recovery_seconds'], time, weapon['ammunition_shots'], weapon['fire_seconds'])
                for typ, alpha in weapon['damage_by_type'].items():
                    typed[typ] += shots * alpha * hit
                if weapon['ammunition_shots'] is not None:
                    ammo[weapon['port']] = max(0, weapon['ammunition_shots'] - shots)
            timeline.append({'seconds': time, 'potential_damage': typed, 'ammunition_remaining': ammo})
        results.append({'ship': result['ship'], 'metrics': result['metrics'], 'timeline': timeline,
                        'power': result['power'], 'weapons': result['weapons'], 'fight_ports': result.get('fight_ports')})
    target = body.get('target')
    stock_target = body.get('stock_target')
    if target is not None and stock_target is not None:
        raise ValueError('Choose one target for the fight test.')
    defense = None
    if target is not None:
        target_result = replay(catalogue, target, duration=duration)
        defense = {'ship': target_result['ship'], 'shield_hp': target_result['metrics']['shield_hp'],
                   'nominal_regen_per_second': target_result['metrics']['shield_regen'],
                   'basis': 'Installed shield sum and power-scaled regeneration. No incoming-damage response is calculated.'}
    named = {}
    if stock_target is not None:
        from .named_fight import compare
        named['named_matchup'] = compare(catalogue, equipment or {}, stock_target, body.get('ranges_m'), specs, builds, duration, hit)
    return {'scenario': {'duration': duration, 'hit_fraction': hit, 'mode': 'SCM', 'crew': 'guns on the selected stations' if any(s.get('fight_ports') is not None for s in specs) else 'pilot guns only'},
            'results': results, 'target_defense': defense, 'destruction_seconds': None, 'disabled_seconds': None,
            'scope': 'Damage potential under identical assumed firing conditions; not damage delivered through defenses.',
            'unknowns': ['Shield faces, absorption, resistances, damage interruptions and regeneration delays are unverified.',
                         'Armor interaction, penetration, critical parts and disabled/destroyed criteria are unverified.',
                         'Distance, aspect, motion, target size, firing windows and environment are not simulated.',
                         'Hit fraction is an editable assumption, not measured accuracy. Distortion remains separate.',
                         'Continuous cycle approximation includes modeled cooling, capacitor pauses and ammo limits; ship capacitor pools need measurements.',
                         'Signatures remain ranking proxies, not detection distance.'], **named}
