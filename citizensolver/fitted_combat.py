"""Fitted gun damage for Finder and upgrades, using verified crew stations."""
from .catalogue import kind, walk_ports
from .combat import FINDER_BAND, FINDER_DURATION, FINDER_VERSION, weapon_references
from .engine import ModelError, ShipModel, weapon_stats
from .optimizer import optimize
from .ship_facts import gun_controls, gun_ports, load_facts, recorded, seat_assignment


def reference(catalogue):
    return {'version': FINDER_VERSION, 'duration': FINDER_DURATION,
            'target': catalogue.reference_targets[FINDER_BAND]}


def crew_model(catalogue, ship, people, mounts=None):
    model = ShipModel(catalogue, ship, mounts)
    if model.combat_hold:
        raise ModelError(model.combat_hold)
    if people == 1:
        return model, 0
    ship = model.ship
    kept = recorded(catalogue, ship['ClassName'], load_facts())
    controls = gun_controls(catalogue, ship['ClassName'], kept)
    seats = {(s.get('HardpointName'), s.get('ClassName')) for s in (ship.get('Seating') or {}).get('Seats', [])}
    fitted_seats = {p['PortId']: p['HardpointName'] for p, _ in walk_ports(ship['Loadout'])
                    if p.get('ClassName') and p.get('HardpointName')
                    and (kind(p) == 'Seat' or (p['HardpointName'], p['ClassName']) in seats)}
    links = {}
    for position in ship.get('MountingPositions', []):
        seats = {fitted_seats[s['SeatPortId']] for s in position.get('OperatingStations', [])
                 if s.get('Kind') == 'Crew' and s.get('SeatPortId') in fitted_seats}
        if len(seats) == 1:
            links[position['PortId']] = next(iter(seats))
    manned = {m['HardpointName'] for m in ship.get('MannedTurrets', [])}
    groups, pilot = {}, set()
    for chain, operator in gun_ports(catalogue, ship, kept):
        gun = chain[-1]
        if not gun.get('ClassName') or operator == 'auto':
            continue
        if operator == 'pilot':
            pilot.add(gun['PortId'])
        assignment = seat_assignment(controls, chain)
        if not assignment and operator != 'pilot':
            assignment = next(((links[p['PortId']], p['PortId']) for p in chain if p['PortId'] in links), None)
            if not assignment and operator == 'crew':
                assignment = next(((p['PortId'], p['PortId']) for p in chain if p.get('HardpointName') in manned), None)
        if assignment:
            groups.setdefault(assignment, []).append((gun, operator))

    def order(group):
        guns = groups[group]
        total = 0
        for gun, _ in guns:
            item = catalogue.items.get(gun['ClassName'])
            if item:
                try:
                    stats = weapon_stats(item, duration=FINDER_DURATION)
                    total += weapon_references(item, stats, catalogue.reference_targets)[FINDER_BAND]['duration_dps'] or 0
                except ModelError:
                    pass
        return all(operator == 'pilot' for _, operator in guns), -total, group

    ports, occupied = set(pilot), set()
    for seat, group in sorted(groups, key=order):
        if seat in occupied:
            continue
        occupied.add(seat)
        for (other_seat, _), guns in groups.items():
            if other_seat == seat:
                ports.difference_update(g['PortId'] for g, _ in guns)
        ports.update(g['PortId'] for g, _ in groups[seat, group])
        if len(occupied) == people - 1:
            break
    if ports == pilot:
        return model, len(occupied)
    return ShipModel(catalogue, catalogue.ships[ship['ClassName']], mounts, fight_ports=sorted(ports)), len(occupied)


def search(catalogue, ship, request, equipment, people, *, purchase=False,
           base_swaps=None, base_pips=None, base_ports=None, max_parts_auec=None):
    model, occupied = crew_model(catalogue, ship, min(3, people), request.mounts)
    if model.fight_ports is None and any(port not in model.active for port in (base_swaps or {})):
        model = ShipModel(catalogue, ship, request.mounts, fight_ports=sorted(model.pilot_ports))
    if base_ports != model.fight_ports:
        base_pips = None
    report = optimize(catalogue, ship, request, equipment, purchase=purchase, model=model,
                      base_swaps=base_swaps, base_pips=base_pips, max_parts_auec=max_parts_auec)
    for build in report['results']:
        build['fitted_combat'] = {'people': people, 'gunners': occupied, 'guns': len(build['weapons'])}
    if not report['results']:
        start = report['baseline'] or {}
        reference_row = start.get('reference_damage', {}).get('targets', {}).get(FINDER_BAND, {})
        detail = '; '.join(reference_row.get('unknowns', []))
        if detail or report['baseline_unavailable']:
            report['message'] = detail or report['baseline_unavailable']
        elif max_parts_auec is None:
            report['message'] = 'No feasible fit provides positive gun damage against this armor reference with the selected stations.'
    return report
