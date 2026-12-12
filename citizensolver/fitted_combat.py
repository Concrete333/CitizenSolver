"""Fitted gun damage for Finder and upgrades, using verified crew stations."""
from .catalogue import kind, walk_ports
from .combat import FINDER_BAND, FINDER_DURATION, FINDER_VERSION, weapon_references
from .engine import ModelError, ShipModel, weapon_stats
from .optimizer import optimize
from .ship_facts import gun_controls, gun_ports, load_facts, recorded, seat_assignment

GUNNER_LIMIT = 2


def reference(catalogue):
    return {'version': FINDER_VERSION, 'duration': FINDER_DURATION,
            'target': catalogue.reference_targets[FINDER_BAND]}


def _gun_groups(catalogue, ship):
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
    groups, unresolved = {}, []
    for chain, operator in gun_ports(catalogue, ship, kept):
        gun = chain[-1]
        if not gun.get('ClassName') or operator == 'auto':
            continue
        assignment = seat_assignment(controls, chain)
        if not assignment and operator != 'pilot':
            assignment = next(((links[p['PortId']], p['PortId']) for p in chain if p['PortId'] in links), None)
            if not assignment and operator == 'crew':
                assignment = next(((p['PortId'], p['PortId']) for p in chain if p.get('HardpointName') in manned), None)
        if assignment:
            groups.setdefault(assignment, []).append((gun, operator))
        elif operator != 'pilot':
            unresolved.append(gun['PortId'])
    return groups, sorted(unresolved)


def crew_assignment(model, people, *, recorded_ports=None):
    """Assign verified stations, or describe the stations on an exact saved list of ports."""
    if model.combat_hold:
        raise ModelError(model.combat_hold)
    catalogue, ship = model.catalogue, model.ship
    rated = ship.get('Crew')
    slots = min(people - 1, GUNNER_LIMIT)
    if type(rated) is int and rated > 0:
        slots = min(slots, rated - 1)
    groups, unresolved = _gun_groups(catalogue, ship)
    pilot = model.pilot_ports & model.stock.keys()
    ports = set(pilot if recorded_ports is None else recorded_ports)
    verified = pilot.copy()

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

    occupied = {}
    if slots:
        for seat, group in sorted(groups, key=order):
            if seat in occupied:
                continue
            group_ports = {g['PortId'] for g, _ in groups[seat, group]}
            if recorded_ports is None:
                for (other_seat, _), guns in groups.items():
                    if other_seat == seat:
                        ports.difference_update(g['PortId'] for g, _ in guns)
                ports.update(group_ports)
                verified.update(group_ports)
            elif group_ports <= ports or (group_ports - pilot) & ports:
                verified.update(group_ports & ports)
            else:
                continue
            occupied[seat] = {'seat': seat, 'group': group, 'ports': sorted(group_ports & ports)}
            if len(occupied) == slots:
                break
    return {'people': people, 'rated_capacity': rated, 'gunner_limit': GUNNER_LIMIT,
            'gunners': len(occupied), 'stations': list(occupied.values()), 'ports': sorted(ports),
            'unresolved_ports': unresolved, 'unverified_active_ports': sorted(ports - verified)}


def configured_crew(model, people, *, preferred_ports=None):
    crew = crew_assignment(model, people, recorded_ports=preferred_ports)
    if crew['unverified_active_ports']:
        crew = crew_assignment(model, people)
    current = model.pilot_ports & model.stock.keys() if model.fight_ports is None else set(model.fight_ports)
    if set(crew['ports']) != current:
        ship = model.catalogue.ships[model.ship['ClassName']]
        model = ShipModel(model.catalogue, ship, model.mounts, fight_ports=crew['ports'])
    return model, crew


def crew_model(catalogue, ship, people, mounts=None):
    model, crew = configured_crew(ShipModel(catalogue, ship, mounts), people)
    return model, crew['gunners']


def search(catalogue, ship, request, equipment, people, *, purchase=False,
           base_swaps=None, base_pips=None, base_ports=None, max_parts_auec=None):
    model, crew = configured_crew(ShipModel(catalogue, ship, request.mounts), people)
    if model.fight_ports is None and any(port not in model.active for port in (base_swaps or {})):
        model = ShipModel(catalogue, ship, request.mounts, fight_ports=sorted(model.pilot_ports))
    if base_ports != model.fight_ports:
        base_pips = None
    report = optimize(catalogue, ship, request, equipment, purchase=purchase, model=model,
                      base_swaps=base_swaps, base_pips=base_pips, max_parts_auec=max_parts_auec)
    staffing = {key: crew[key] for key in ('people', 'rated_capacity', 'gunner_limit', 'gunners')}
    staffing['unresolved_guns'] = len(crew['unresolved_ports'])
    for build in (report['baseline'], *report['results']):
        if build is not None:
            build['fitted_combat'] = {**staffing, 'guns': len(build['weapons'])}
    if not report['results']:
        start = report['baseline'] or {}
        reference_row = start.get('reference_damage', {}).get('targets', {}).get(FINDER_BAND, {})
        detail = '; '.join(reference_row.get('unknowns', []))
        if detail or report['baseline_unavailable']:
            report['message'] = detail or report['baseline_unavailable']
        elif max_parts_auec is None:
            report['message'] = 'No feasible fit provides positive gun damage against this armor reference with the selected stations.'
    return report
