"""Compare exact saved fits and their stock baselines against one stock ship."""
from copy import deepcopy
import math

from . import fight
from .catalogue import walk_ports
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
    if min(ship['box']) <= 0 or ship['thrust'] <= 0:
        raise ModelError('Ship dimensions or maneuvering thrust are missing.')
    if max(ship['vital'], ship['hull']) <= 0 or (source.get('Armor') or {}).get('Health') is None:
        raise ModelError('Hull or armor inputs are missing.')
    return measure


def _duelist(catalogue, measure, build, gunners):
    if not build['feasible']:
        raise ModelError('The stock power setup cannot run. ' + '. '.join(build['violations']))
    ship = fitted_defenses(catalogue, measure.S[build['ship']['id']], build)
    metrics = build['metrics']
    if not metrics.get('scm_speed') or not metrics.get('pitch') or not metrics.get('yaw'):
        raise ModelError('Combat speed or turn rates are missing.')
    ship.update(scm=metrics['scm_speed'], turn=(metrics['pitch'] + metrics['yaw']) / 2)
    active = {w['port']: w for w in build['weapons']}
    ship['guns'] = [g for g in ship['guns'] if g['port'] in active]
    guns = measure.fit(ship, friends=gunners)
    if {g['port'] for g in guns} != active.keys():
        raise ModelError('The recorded crew and active weapon stations could not be matched.')
    for g in guns:
        if not g['w']['speed'] or not g['w']['reach']:
            raise ModelError(f"Projectile speed or reach is missing for {g['w']['name']}.")
        w = active[g['port']]
        g['duty'] = w['sustained_dps'] / w['burst_dps'] if w['burst_dps'] else 0.0
    return ship, guns


def _stock(catalogue, equipment, key, gunners, profile='damage', full_flight=False):
    measure = _measure(catalogue, equipment, key)
    model = fighting_stations(ShipModel(catalogue, catalogue.ships[key]), measure, gunners, {})
    build = model.evaluate(profile=profile, full_flight_power=full_flight)
    return _duelist(catalogue, measure, build, gunners), build


def _guns(guns):
    return [{'id': g['id'], 'name': g['w']['name'], 'port': g['port']} for g in guns]


def _attack(attacker, target, distance, limit, row):
    ship, guns = attacker
    shares = [fight.lands(ship, g, target, distance, fight.P['dodge']) for g in guns]
    output = {'target_seconds': row[1] if row[1] <= limit else None,
              'attacker_seconds': row[2] if row[2] <= limit else None}
    if not guns:
        output['reason'] = 'No guns are active for this crew.'
    elif not any(shares):
        output['reason'] = ('The active guns are out of range.' if all(distance > g['w']['reach'] for g in guns)
                            else 'The aiming and dodging model gives these guns no hits at this range.')
    elif output['target_seconds'] is None and any(g['w']['ammo'] is not None for g in guns):
        extended = [{**g, 'w': {**g['w'], 'ammo': None}} for g in guns]
        if (finish := fight.kill_time(extended, target, shares)) <= limit:
            dry = sorted({g['w']['name'] for g, share in zip(guns, shares)
                          if share > 0 and g['w']['ammo'] is not None and g['w']['rate'] * g['duty'] * finish > g['w']['ammo']})
            if dry:
                output['reason'] = f"Ammunition runs out for {', '.join(dry)}. With unlimited rounds, this fit would finish within the time limit."
    pressure = sum(share * g['duty'] * g['w']['rate'] * (g['w']['p'] + g['w']['e']) for g, share in zip(guns, shares))
    return output, pressure


def _difference(saved, stock, saved_pressure, stock_pressure, saved_ship, stock_ship):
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


def _match(catalogue, equipment, spec, build, target, ranges, limit):
    conditions = spec.get('combat')
    if conditions is not None and not isinstance(conditions, dict):
        raise ModelError('The saved crew settings could not be read.')
    people = conditions.get('people', 1) if conditions else 1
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
    saved_rows = {row[0]: row for row in fight.duel(*saved, *target, detail=True)[-1]}
    stock_rows = {row[0]: row for row in fight.duel(*stock, *target, detail=True)[-1]}
    rows = []
    for distance in ranges:
        if distance not in saved_rows or distance not in stock_rows:
            rows.append({'range_m': distance, 'status': 'missing_inputs',
                         'reason': 'This separation is too close for the hull sizes in the duel model.'})
            continue
        a, a_pressure = _attack(saved, target[0], distance, limit, saved_rows[distance])
        b, b_pressure = _attack(stock, target[0], distance, limit, stock_rows[distance])
        rows.append({'range_m': distance, 'saved': a, 'stock': b,
                     'difference': _difference(a, b, a_pressure, b_pressure, saved[0], stock[0])})
    return {'people': people, 'status': 'modeled', 'saved_guns': _guns(saved[1]), 'stock_guns': _guns(stock[1]),
            'saved_power': power['allocation'], 'stock_power': stock_build['power']['allocation'],
            'saved_mounts': build['mounts'], 'stock_mounts': stock_build['mounts'], 'ranges': rows}


def compare(catalogue, equipment, target_key, ranges, specs, builds, duration):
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
                        'The duel model estimates aiming and dodging at each fixed range. '
                        'Each direction starts with full defenses. Stock uses factory equipment and mounts with the saved power profile.'}
    try:
        target, _ = _stock(catalogue, equipment, target_key, 0)
        report['target_guns'] = _guns(target[1])
        target_error = None
    except (ModelError, ValueError) as error:
        target_error = str(error)
    results = []
    for spec, build in zip(specs, builds):
        try:
            if target_error:
                raise ModelError('Stock target inputs unavailable. ' + target_error)
            results.append(_match(catalogue, equipment, spec, build, target, ranges, limit))
        except (ModelError, ValueError) as error:
            results.append({'status': 'missing_inputs', 'reason': str(error)})
    return {**report, 'results': results}
