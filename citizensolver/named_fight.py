"""Compare exact saved fits and their stock baselines against one stock ship."""
from copy import deepcopy
import math

from . import fight
from .catalogue import walk_ports
from .combat import clears_deflection
from .engine import ModelError, ShipModel
from .fight_loadouts import fitted_defenses, fighting_stations
from .mounts import configured_ship
from .validation import combat_hold


def _measure(catalogue, equipment, key, build=None):
    source = catalogue.ships[key]
    if hold := combat_hold(catalogue, key):
        raise ModelError(hold)
    if build:
        source = configured_ship(catalogue, source, build['mounts'])
        if build['swaps']:
            source = deepcopy(source)
            for port, _ in walk_ports(source['Loadout']):
                if port['PortId'] in build['swaps']:
                    port['ClassName'] = build['swaps'][port['PortId']]
    measure = fight.Measure(*fight.read(catalogue, equipment, fight.load_facts(), catalogue.data_folder,
                                       ships_to_read={key: source}))
    if key not in measure.S:
        raise ModelError('No reviewed fight configuration for this exact ship.')
    ship = measure.S[key]
    if max(ship['vital'], ship['hull']) <= 0 or (source.get('Armor') or {}).get('Health') is None:
        raise ModelError('Hull or armor inputs are missing.')
    return measure


def _duelist(catalogue, measure, build, gunners):
    if not build['feasible']:
        raise ModelError('The stock power setup cannot run. ' + '. '.join(build['violations']))
    ship = fitted_defenses(catalogue, measure.S[build['ship']['id']], build)
    active = {w['port']: w for w in build['weapons']}
    ship['guns'] = [g for g in ship['guns'] if g['port'] in active]
    guns = measure.fit(ship, friends=gunners)
    if {g['port']: g['id'] for g in guns} != {port: w['id'] for port, w in active.items()}:
        raise ModelError('The recorded guns and active crew stations could not be matched.')
    for g in guns:
        g['cycle'] = active[g['port']]
        item = catalogue.items[g['id']]
        g['spread'] = item['Weapon']['Modes'][0].get('Spread') or {}
        g['timing_problem'] = _weapon_timing_problem(g, item)
    return ship, guns


def _weapon_timing_problem(gun, item):
    w = gun['w']
    if w['speed'] <= 0 or w['reach'] <= 0:
        return f"Projectile speed or reach is missing for {w['name']}."
    ammo = item.get('Ammunition') or {}
    if ammo.get('ExplosionRadius'):
        return f"Area damage is unsupported for {w['name']}."
    if ammo.get('FullDamageRange') is not None:
        return f"Distance-dependent damage is unsupported for {w['name']}."
    damage = gun['cycle']['damage_by_type']
    if damage['Thermal'] or damage['Distortion'] or (damage['Energy'] and damage['Physical']):
        return f"The damage mix is unsupported for {w['name']}."
    return None


def _stock(catalogue, equipment, key, gunners, profile='damage', full_flight=False):
    measure = _measure(catalogue, equipment, key)
    model = fighting_stations(ShipModel(catalogue, catalogue.ships[key]), measure, gunners, {})
    build = model.evaluate(profile=profile, full_flight_power=full_flight)
    return _duelist(catalogue, measure, build, gunners), build


def _flight_time(weapon, distance):
    return distance / weapon['speed'] if weapon['speed'] > 0 else None


def _guns(guns, ranges):
    return [{'id': g['id'], 'name': g['w']['name'], 'port': g['port'],
             'fire_seconds': g['cycle']['fire_seconds'], 'recovery_seconds': g['cycle']['recovery_seconds'],
             'ammunition': g['cycle']['ammunition_shots'], 'spread': g['spread'],
             'projectile_speed_m_s': max(0, g['w']['speed']) or None, 'reach_m': max(0, g['w']['reach']) or None,
             'flight_seconds': {distance: _flight_time(g['w'], distance) if distance <= g['w']['reach'] else None
                                for distance in ranges}} for g in guns]


def _impacts(guns, distance, hit, limit, *, unlimited=False):
    """Accumulate independent firing windows at the target, including projectile travel."""
    events, exhausted, damage, problems = {}, {}, 0.0, set()
    for gun in guns:
        w, cycle = gun['w'], gun['cycle']
        if not hit or cycle['shots_per_cycle'] == 0 or 0 < w['reach'] < distance:
            continue
        start = _flight_time(w, distance)
        if start is not None and start >= limit:
            continue
        if problem := gun['timing_problem']:
            problems.add(problem)
            continue
        remaining = math.inf if unlimited or w['ammo'] is None else w['ammo']
        shots = cycle['shots_per_cycle']
        while remaining > 0 and start < limit:
            count = min(remaining, shots if shots is not None else math.inf)
            full = shots is not None and count == shots
            firing = cycle['fire_seconds'] if full else count / w['rate']
            end = min(start + firing, limit)
            fired = count if start + firing <= limit else min(count, (end - start) * w['rate'])
            hits = fired * hit / (end - start)
            groups = fight.projectile_groups(w, hits)
            events.setdefault(start, []).append((True, groups))
            events.setdefault(end, []).append((False, groups))
            damage += fired * hit * (w['p'] + w['e'])
            remaining -= fired
            if remaining == 0:
                exhausted[gun['port']] = end
            start = end + cycle['recovery_seconds']

    def windows():
        active, previous = [], 0.0
        for time, changes in sorted(events.items()):
            if time > previous:
                yield time, active
            for starts, groups in changes:
                if starts:
                    active.extend(groups)
                else:
                    for group in groups:
                        active.remove(group)
            previous = time

    return windows, damage / limit, exhausted, ' '.join(sorted(problems))


def _armor_timing(defender, windows, limit):
    ties = set()

    def stop_ties(impact, threshold, track):
        clears = clears_deflection(impact, threshold)
        if clears is None:
            ties.add((track, threshold))
        return clears

    stopped = fight.damage_time(defender, windows(), armor_gate=stop_ties)
    if ties:
        passed = fight.damage_time(defender, windows(),
                                   armor_gate=lambda impact, threshold, _: clears_deflection(impact, threshold) is not False)
        if min(passed, stopped) <= limit and not math.isclose(passed, stopped, rel_tol=0, abs_tol=1e-9):
            labels = {'p': 'physical', 'e': 'energy'}
            amounts = ', '.join(f'{threshold:g} {labels[track]}' for track, threshold in sorted(ties))
            return None, (f'Per-projectile damage reaching armor equals its deflection threshold ({amounts}). '
                          'The time depends on whether armor stops those hits.')
    return stopped if stopped <= limit else None, None


def _direction(guns, defender, distance, limit, hit, *, unlimited=False):
    windows, pressure, exhausted, problem = _impacts(guns, distance, hit, limit, unlimited=unlimited)
    time, reason = (None, problem) if problem else _armor_timing(defender, windows, limit)
    return time, reason, pressure, exhausted


def _attack(attacker, target, distance, limit, hit):
    defense, guns = attacker
    dealt, target_reason, pressure, exhausted = _direction(guns, target[0], distance, limit, hit)
    received, attacker_reason, _, _ = _direction(target[1], defense, distance, limit, hit)
    output = {'target_seconds': dealt, 'attacker_seconds': received}
    if target_reason:
        output['target_timing_reason'] = target_reason
    if attacker_reason:
        output['attacker_timing_reason'] = attacker_reason
    if not guns:
        output['reason'] = 'The fitted guns are powered off.' if defense.get('weapons_offline') else 'No guns are active for this crew.'
    elif all(0 < g['w']['reach'] < distance for g in guns):
        output['reason'] = 'The active guns are out of range.'
    elif hit == 0:
        output['reason'] = 'The selected hit share is zero.'
    elif dealt is None and not target_reason and exhausted:
        finish, _, _, _ = _direction(guns, target[0], distance, limit, hit, unlimited=True)
        if finish is not None:
            dry = sorted({g['w']['name'] for g in guns if exhausted.get(g['port'], math.inf) < finish})
            if dry:
                output['reason'] = f"Ammunition runs out for {', '.join(dry)}. With unlimited rounds, this fit would finish within the time limit."
    return output, pressure


def _difference(saved, stock, saved_pressure, stock_pressure, saved_ship, stock_ship):
    if any(fit.get(k) for fit in (saved, stock) for k in ('target_timing_reason', 'attacker_timing_reason')):
        return 'Some timing estimates are unavailable at this range.'
    if all(fit[k] is None for fit in (saved, stock) for k in ('target_seconds', 'attacker_seconds')):
        return 'Neither side finishes within the time limit with either fit.'
    if all(saved[k] == stock[k] for k in ('target_seconds', 'attacker_seconds')):
        return 'Both fits give the same estimated outcome at this range.'
    if not math.isclose(saved_pressure, stock_pressure, abs_tol=.05):
        return (f'The guns and firing conditions give the saved fit {saved_pressure:,.1f} estimated damage per second before defenses, '
                f'compared with {stock_pressure:,.1f} for stock.')
    if saved_ship['shield'] != stock_ship['shield']:
        return f"The saved fit starts with {saved_ship['shield']:,.0f} shield HP versus {stock_ship['shield']:,.0f} for stock."
    if saved_ship['refill'] != stock_ship['refill']:
        return f"The saved fit recharges {saved_ship['refill']:,.1f} shield HP per second versus {stock_ship['refill']:,.1f} for stock before the damage delay."
    return 'The estimated times differ with the fitted weapons, power or defenses shown for these builds.'


def _match(catalogue, equipment, spec, build, target, ranges, limit, hit):
    conditions = spec.get('combat')
    if conditions is not None and not isinstance(conditions, dict):
        raise ModelError('The saved crew settings could not be read.')
    people = conditions.get('people', 1) if conditions else spec.get('people', 1)
    if type(people) is not int or people < 1:
        raise ModelError('The saved crew headcount is missing or invalid.')
    gunners = min(people - 1, 2)
    key = build['ship']['id']
    saved = _duelist(catalogue, _measure(catalogue, equipment, key, build), build, gunners)
    power = build['power']
    flight_ports = [part['port'] for part in build['loadout']
                    if part['type'] == 'FlightController' and part['port'] in power['bounds']]
    full_flight = bool(flight_ports) and all(power['allocation'][p] == power['bounds'][p][1] for p in flight_ports)
    stock, stock_build = _stock(catalogue, equipment, key, gunners, build['scenario']['power_profile'], full_flight)
    rows = []
    for distance in ranges:
        a, a_pressure = _attack(saved, target, distance, limit, hit)
        b, b_pressure = _attack(stock, target, distance, limit, hit)
        rows.append({'range_m': distance, 'saved': a, 'stock': b,
                     'difference': _difference(a, b, a_pressure, b_pressure, saved[0], stock[0])})
    return {'people': people, 'status': 'modeled', 'saved_guns': _guns(saved[1], ranges), 'stock_guns': _guns(stock[1], ranges),
            'saved_assist_m': saved[0]['assist'] or None,
            'saved_radars': [{'name': radar['name'], 'aim_assist': radar['aim_assist']}
                             for radar in build['stealth']['own_radars']],
            'saved_power': power['allocation'], 'stock_power': stock_build['power']['allocation'],
            'saved_mounts': build['mounts'], 'stock_mounts': stock_build['mounts'], 'ranges': rows}


def compare(catalogue, equipment, target_key, ranges, specs, builds, duration, hit):
    if not isinstance(target_key, str) or target_key not in catalogue.ships or not catalogue.ships[target_key].get('IsSpaceship'):
        raise ValueError('Choose an exact stock ship from the active catalogue.')
    if ranges is None:
        ranges = [500, 1000]
    if not isinstance(ranges, list) or len(ranges) != 2 or any(type(r) is not int or r not in fight.P['distances'] for r in ranges) or ranges[0] == ranges[1]:
        raise ValueError('Choose two different distances supported by the duel model.')
    limit = min(duration, fight.P['patience'])
    report = {'target': {'id': target_key, 'name': catalogue.ships[target_key]['Name']}, 'target_people': 1,
              'target_guns': None, 'time_limit_seconds': limit,
              'firing': 'Guns only in combat flight mode. The model assigns up to two gunners on the saved ship and its stock baseline. '
                        f'At each range, {hit * 100:.6g}% of in-range shots are assumed to land. Each gun starts ready and pauses for recharge or cooling. '
                        'Travel time and finite ammunition are included. Each direction starts with full defenses. '
                        'Times use catalogue impact damage within projectile reach and the target’s estimated hull threshold.'}
    try:
        target, _ = _stock(catalogue, equipment, target_key, 0)
        report['target_guns'] = _guns(target[1], ranges)
        target_error = None
    except (ModelError, ValueError) as error:
        target_error = str(error)
    results = []
    for spec, build in zip(specs, builds):
        try:
            if target_error:
                raise ModelError('Stock target inputs unavailable. ' + target_error)
            results.append(_match(catalogue, equipment, spec, build, target, ranges, limit, hit))
        except (ModelError, ValueError) as error:
            results.append({'status': 'missing_inputs', 'reason': str(error)})
    return {**report, 'results': results}
