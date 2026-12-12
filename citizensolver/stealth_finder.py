"""Compare ships under the owner's automatic Stealth mode allocation."""

from .catalogue import kind
from .engine import STEALTH_MODE, ModelError, ShipModel


def fit_rating(model, swaps, radars):
    build = model.evaluate(swaps, profile=STEALTH_MODE)
    em, ir = build['metrics']['em'], build['metrics']['ir']
    cooling = build['cooling']
    pips = build['power']['allocation']
    online = {row['type'] for row in build['loadout'] if pips.get(row['port'], 0) > 0}
    if (not build['feasible'] or em is None or ir is None or not 0 <= cooling['demand'] < cooling['available']
            or not {'Radar', 'FlightController', 'Shield', 'Cooler'} <= online or pips.get('weapons', 0)):
        return None
    ranges = [max(em * radars[size]['em'], ir * radars[size]['ir']) for size in (1, 2, 3)]
    return {'ranges_m': ranges, 'em': em, 'ir': ir, 'cooling': cooling, 'pips': pips,
            'swaps': build['swaps'], 'parts': [r['name'] for r in build['loadout'] if r['changed']]}


def quiet_fit(catalogue, ship, listed, radars):
    model = ShipModel(catalogue, ship)
    # Guns stay fitted and off. Only equipment with a recorded NPC sale can replace stock.
    groups = {}
    for port, choices in model.variables:
        if port in model.active and kind(model.active[port]) in {'Radar', 'Cooler', 'PowerPlant', 'Shield', 'FlightController'}:
            choices = tuple(i for i in choices if i in listed or i == model.stock[port])
            if choices and (len(choices) > 1 or choices[0] != model.stock[port]):
                groups.setdefault((kind(model.active[port]), choices), []).append(port)
    def key(fit):
        return (sum(fit['ranges_m']), len(fit['swaps'])) if fit else (float('inf'), 0)
    reason = 'No rated fit with engines, radar and a shield online and cooling below 100%.'
    try:
        best = stock = fit_rating(model, {}, radars)
    except ModelError as exc:
        best = stock = None
        reason = str(exc)
    # Try one socket and matching sets. A second pass can exploit another system's lower draw.
    for _ in range(2):
        before = best
        for (_, choices), ports in groups.items():
            start = best['swaps'] if best else {}
            for part in choices:
                for sockets in [[p] for p in ports] + ([ports] if len(ports) > 1 else []):
                    swaps = dict(start)
                    for port in sockets:
                        if part == model.stock[port]:
                            swaps.pop(port, None)
                        else:
                            swaps[port] = part
                    if swaps == start:
                        continue
                    try:
                        candidate = fit_rating(model, swaps, radars)
                    except ModelError:
                        continue
                    if key(candidate) < key(best):
                        best = candidate
        if best is before:
            break
    if best:
        return {**best, 'stock_ranges_m': stock['ranges_m'] if stock else None}
    return {'reason': reason}
