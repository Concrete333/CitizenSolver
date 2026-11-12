"""Replay exact fits and compare supported damage potential, never inferred destruction times."""
import math
from .engine import MODEL_VERSION, ModelError, ShipModel, _finite_damage


def replay(catalogue, spec, *, recalculate=False, duration=None):
    if not recalculate and (spec.get('revision') != catalogue.manifest['revision'] or spec.get('model_version') != MODEL_VERSION):
        raise ValueError('Saved version differs. Retain the original and explicitly recalculate a copy first.')
    ship = catalogue.ship(spec['ship'])
    model = ShipModel(catalogue, ship)
    equipment = spec.get('equipment')
    if not isinstance(equipment, dict) or set(equipment) != set(model.stock):
        raise ValueError('Exact equipment topology differs or is missing. A new manual build is required; original retained.')
    swaps = {p: name for p, name in equipment.items() if name != model.stock[p]}
    result = model.evaluate(swaps, pips=spec['pips'], profile=spec.get('profile', 'damage'),
                            duration=duration if duration is not None else spec.get('duration', 120))
    if not result['feasible']:
        raise ModelError('; '.join(result['violations']))
    return result


def compare_loadouts(catalogue, body):
    specs, scenario = body.get('builds'), body.get('scenario', {})
    if not isinstance(specs, list) or not 1 <= len(specs) <= 4:
        raise ValueError('Compare one to four saved loadouts')
    duration, hit = scenario.get('duration', 120), scenario.get('hit_fraction', 1)
    if type(duration) not in (int, float) or not math.isfinite(duration) or not 1 <= duration <= 3600:
        raise ValueError('Duration must be 1..3600 seconds')
    if type(hit) not in (int, float) or not math.isfinite(hit) or not 0 <= hit <= 1:
        raise ValueError('Assumed hit fraction must be 0..1')
    results = []
    for spec in specs:
        result = replay(catalogue, spec, duration=duration)
        timeline = []
        for n in range(31):
            time = duration * n / 30
            typed = dict.fromkeys(('Physical', 'Energy', 'Thermal', 'Distortion'), 0.0)
            ammo = {}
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
                        'power': result['power'], 'weapons': result['weapons']})
    target = body.get('target')
    defense = None
    if target is not None:
        target_result = replay(catalogue, target, duration=duration)
        defense = {'ship': target_result['ship'], 'shield_hp': target_result['metrics']['shield_hp'],
                   'nominal_regen_per_second': target_result['metrics']['shield_regen'],
                   'basis': 'Installed shield sum and power-scaled regeneration. No incoming-damage response is calculated.'}
    return {'scenario': {'duration': duration, 'hit_fraction': hit, 'mode': 'SCM', 'crew': 'pilot guns only'},
            'results': results, 'target_defense': defense, 'destruction_seconds': None, 'disabled_seconds': None,
            'scope': 'Damage potential under identical assumed firing conditions; not damage delivered through defenses.',
            'unknowns': ['Shield faces, absorption, resistances, damage interruptions and regeneration delays are unverified.',
                         'Armor interaction, penetration, critical parts and disabled/destroyed criteria are unverified.',
                         'Distance, aspect, motion, target size, firing windows and environment are not simulated.',
                         'Hit fraction is an editable assumption, not measured accuracy. Distortion remains separate.',
                         'Continuous cycle approximation includes modeled cooling, capacitor pauses and ammo limits; ship capacitor pools need measurements.',
                         'Signatures remain ranking proxies, not detection distance.']}
