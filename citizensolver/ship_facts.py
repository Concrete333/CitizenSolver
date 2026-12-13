"""What a player decides on: what one seat does, jobs for friends, the wait for a
lost ship, medical beds, what fits inside, hangar size and how cargo goes in.

Game-data facts come from the active snapshot. Facts the game data does not
hold come from the hand-kept ship_facts.json, where each one names its sources
and date. A fact that is not recorded stays out of the profile.
"""
import json
import re
from collections import Counter
from functools import lru_cache
from itertools import permutations
from math import isfinite, prod
from pathlib import Path

from .catalogue import kind, walk_ports
from .engine import ModelError, ShipModel
from .gun_ownership import review_hold, reviewed_mounts

FACTS = Path(__file__).with_name('ship_facts.json')
ART = Path(__file__).with_name('ship_art.json')
BED_TIERS = {'T3': 'small', 'T2': 'medium', 'T1': 'large'}
HANGAR_SIZES = ('Small', 'Medium', 'Large', 'Extra Large')
FIT_KINDS = {'vehicle', 'ship', 'other'}
FIT_CATEGORIES = {
    'vehicle': {'small_vehicle', 'medium_vehicle', 'large_vehicle'},
    'ship': {'snub', 'small_fighter', 'medium_fighter', 'larger_ship'},
    'other': set(),
}
# Representative craft from the Finder categories. Use the catalogue's actual
# dimensions for this build, never the carrier's SCU or external hull size.
CARRY_EXAMPLES = {
    'small_vehicle': ('GRIN_STV', 'MRAI_Pulse', 'GRIN_UTV', 'ORIG_X1'),
    'medium_vehicle': ('RSI_Ursa_Rover', 'GRIN_ROC'),
    'large_vehicle': ('ANVL_Spartan', 'TMBL_Nova'),
    'snub': ('MISC_Fury', 'DRAK_Pitbull'),
    'small_fighter': ('ANVL_Arrow', 'KRIG_L21_Wolf', 'GLSN_Basher', 'DRAK_Buccaneer'),
    'medium_fighter': ('RSI_Salvation', 'DRAK_Golem', 'AEGS_Sabre'),
    'larger_ship': ('MISC_Prospector', 'DRAK_Vulture', 'ANVL_Lightning_F8C'),
}
# A person sits in these to work what they carry.
CREWED = ('TurretBase.MannedTurret', 'UtilityTurret.MannedTurret', 'WeaponMount.WeaponControl')
# Seats that work remote turrets or torpedoes from inside the ship.
OPERATOR_SEAT = re.compile(r'gunner|turret_?console|turretseat|remote_?turret|support|torpedo', re.IGNORECASE)
BEDDING = re.compile(r'bedding|(?:^|_)(?:mattress|pillow)(?:_|$)', re.IGNORECASE)
ESCAPE_POD = re.compile(r'esc(?:ape)?_?pod', re.IGNORECASE)
DATE = re.compile(r'\d{4}-\d{2}-\d{2}')
FIGHTS = ('players', 'small', 'big')
VERDICTS = ('good', 'fair', 'poor')


def validate(facts):
    """Every fact needs known sources and a date; ship keys are class names."""
    sources = facts.get('sources')
    if not isinstance(sources, dict) or not sources:
        raise ValueError('Ship facts need a source list')

    def check(where, row, required=()):
        if not isinstance(row, dict):
            raise ValueError(f'{where}: expected an object')
        named = row.get('sources')
        if not isinstance(named, list) or not named or any(s not in sources for s in named):
            raise ValueError(f'{where}: every fact needs known sources')
        if not isinstance(row.get('date'), str) or not DATE.fullmatch(row['date']):
            raise ValueError(f'{where}: every fact needs a YYYY-MM-DD date')
        versions = row.get('game_versions', [])
        if not isinstance(versions, list) or any(not isinstance(version, str) or not version for version in versions):
            raise ValueError(f'{where}: expected a list of reviewed game builds')
        for key in required:
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f'{where}: missing {key}')

    beds = facts.get('medical_beds') or {}
    check('medical_beds', beds)
    if set(beds.get('sizes', {})) != set(BED_TIERS.values()):
        raise ValueError('medical_beds: give small, medium and large beds')
    for name, ship in (facts.get('ships') or {}).items():
        if not re.fullmatch(r'[\w-]+', name) or not isinstance(ship, dict):
            raise ValueError(f'Invalid ship facts key: {name!r}')
        for i, bay in enumerate(ship.get('carry_bays', [])):
            where = f'{name}.carry_bays[{i}]'
            check(where, bay, ('name',))
            if not bay.get('game_versions') or bay.get('kind') not in ('vehicle', 'ship', 'both'):
                raise ValueError(f'{where}: specify the reviewed builds and type of access')
            for key, count in (('size_m', 3), ('door_m', 2)):
                if not _dimensions(bay.get(key), count):
                    raise ValueError(f'{where}: expected {count} positive measurements for {key}')
        for i, row in enumerate(ship.get('fits_inside', [])):
            where = f'{name}.fits_inside[{i}]'
            check(where, row, ('what',))
            if row.get('kind') not in FIT_KINDS:
                raise ValueError(f'{where}: kind must be vehicle, ship or other')
            categories = row.get('categories', [])
            allowed = FIT_CATEGORIES[row['kind']]
            if not isinstance(categories, list) or any(
                not isinstance(category, str) or category not in allowed for category in categories
            ):
                raise ValueError(f'{where}: expected a category list for {row["kind"]} fits')
            if 'activity' in row and (
                row['kind'] != 'ship' or not row.get('fits', True) or row['activity'] not in ('mining', 'salvage')
            ):
                raise ValueError(f'{where}: activity must be mining or salvage on a positive ship fit')
        fit_names = Counter(row['what'] for row in ship.get('fits_inside', []) if row.get('fits', True) and row.get('categories'))
        loads = ship.get('fits_together', [])
        if not isinstance(loads, list):
            raise ValueError(f'{name}.fits_together: expected a list of loads')
        for i, row in enumerate(loads):
            where = f'{name}.fits_together[{i}]'
            check(where, row, ('note',) if isinstance(row, dict) and 'note' in row else ())
            items = row.get('items')
            if (not isinstance(items, list) or len(items) < 2 or
                    any(not isinstance(item, str) or fit_names[item] != 1 for item in items) or
                    len(set(items)) != len(items)):
                raise ValueError(f'{where}: a load needs at least two distinct documented fit examples')
        for i, row in enumerate(ship.get('gives_up', [])):
            check(f'{name}.gives_up[{i}]', row, ('text',))
        for i, row in enumerate(ship.get('compare', [])):
            check(f'{name}.compare[{i}]', row, ('ship',) + (('why',) if 'why' in row else ()))
        if 'loading' in ship:
            check(f'{name}.loading', ship['loading'], ('text',))
        if 'solo_work' in ship:
            check(f'{name}.solo_work', ship['solo_work'])
            work = {k: v for k, v in ship['solo_work'].items() if k in {'mining', 'salvage'}}
            if not work or any(v != 'seat_change' for v in work.values()):
                raise ValueError(f'{name}.solo_work: expected a documented mining or salvage seat change')
        if 'hangar' in ship:
            check(f'{name}.hangar', ship['hangar'])
            if ship['hangar'].get('size') not in HANGAR_SIZES:
                raise ValueError(f'{name}.hangar: unknown hangar size')
        for i, row in enumerate(ship.get('fight', [])):
            check(f'{name}.fight[{i}]', row, ('text',))
            if row.get('fight') not in FIGHTS or row.get('verdict') not in VERDICTS:
                raise ValueError(f'{name}.fight[{i}]: fight is players, small or big; verdict is good, fair or poor')
        if 'crew_guns' in ship:
            check(f'{name}.crew_guns', ship['crew_guns'], ('text',))
            names = ship['crew_guns'].get('pilot_fires', []) + ship['crew_guns'].get('needs_gunner', []) + ship['crew_guns'].get('shared_turrets', [])
            for field in ('seats', 'pilot_handoff'):
                mapping = ship['crew_guns'].get(field, {})
                if not isinstance(mapping, dict) or not all(isinstance(s, str) and s for s in mapping.values()):
                    raise ValueError(f'{name}.crew_guns: expected hardpoint-to-seat assignments')
                names += list(mapping)
            if not names or not all(isinstance(n, str) and n for n in names):
                raise ValueError(f'{name}.crew_guns: name the hardpoints the pilot fires or that need a gunner')
        for key, numbers in (('size_m', ('length', 'width', 'height')), ('armor_threshold', ('ballistic', 'laser'))):
            if key in ship:
                check(f'{name}.{key}', ship[key])
                if not all(isinstance(ship[key].get(n), (int, float)) and ship[key][n] > 0 for n in numbers):
                    raise ValueError(f'{name}.{key}: give {", ".join(numbers)}')
    return facts


@lru_cache(maxsize=4)
def load_facts(path=FACTS):
    return validate(json.loads(Path(path).read_text(encoding='utf-8')))


@lru_cache(maxsize=4)
def load_art(path=ART):
    art = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(art.get('ships'), dict) or any(not re.fullmatch(r'[a-z0-9-]+', v) for v in art['ships'].values()):
        raise ValueError('Ship pictures need a slug per class name')
    return art


def _tools(port):
    found = []
    for part, _ in walk_ports([port]):
        if not part.get('ClassName'):
            continue
        category = kind(part)
        if category in {'WeaponGun', 'MissileLauncher'}:
            found.append('gun')
        elif category == 'WeaponMining':
            found.append('mining')
        elif category == 'SalvageHead':
            found.append('salvage')
    return found


def crew(ship):
    """Jobs a friend can take, and the tools the pilot works from the pilot seat."""
    jobs = {'gun': 0, 'mining': 0, 'salvage': 0}
    pilot = {'mining': 0, 'salvage': 0}
    remote = {t.get('HardpointName') for t in ship.get('RemoteTurrets') or []}
    remote_guns = False

    def visit(ports, crewed=False):
        nonlocal remote_guns
        for port in ports:
            category, here = port.get('Type', ''), crewed
            tools = _tools(port)
            if category.startswith(CREWED) and tools:
                jobs[tools[0]] += 1
                here = True
            elif port.get('HardpointName') in remote or category.startswith(('Turret.TopTurret', 'Turret.BottomTurret', 'Turret.Utility')) and port.get('IsPilotSlaveable') is True:
                if 'gun' in tools:
                    remote_guns = True
                for tool in ('mining', 'salvage'):
                    jobs[tool] += tool in tools
                here = True
            if not here and port.get('ClassName'):
                if kind(port) == 'WeaponMining':
                    pilot['mining'] += 1
                elif kind(port) == 'SalvageHead':
                    pilot['salvage'] += 1
            visit(port.get('Loadout', []), here)

    visit(ship['Loadout'])
    seats = [s.get('HardpointName', '') for s in (ship.get('Seating') or {}).get('Seats', [])]
    operators = [s for s in seats if OPERATOR_SEAT.search(s) and 'pilot' not in s]
    if remote_guns or any('torpedo' in s for s in operators):
        jobs['gun'] += len(operators)
    return jobs, pilot


def recorded(catalogue, name, facts):
    """Hand-kept facts for an exact ship; an edition copy takes its base ship's (the roster's variant list)."""
    roster = catalogue.reviewed_ships
    if name not in roster:
        return {}
    ships = facts['ships']
    base = roster[name].get('variant_of')
    kept = ships.get(name) or (ships.get(base, {}) if base in roster else {})
    evidence = getattr(catalogue, 'reviewed_source_revision', None)
    game_version = catalogue.manifest.get('game_version')
    version = game_version if evidence else None

    def applies(row):
        return not isinstance(row, dict) or 'game_versions' not in row or version in row['game_versions']

    applicable = {}
    for key, value in kept.items():
        if not evidence and game_version != 'synthetic' and key in {'crew_guns', 'size_m', 'armor_threshold', 'fight'}:
            continue
        if isinstance(value, list):
            rows = [row for row in value if applies(row)]
            if rows or not value:
                applicable[key] = rows
        elif applies(value):
            applicable[key] = value
    return kept if applicable == kept else applicable


def documented_carrier_loads(catalogue):
    """The exact craft in each verified simultaneous load on a reviewed hull."""
    facts = load_facts()
    loads = set()
    for name in facts['ships'].keys() & catalogue.reviewed_ships.keys():
        if catalogue.reviewed_ships[name]['status'] not in {'player', 'variant'}:
            continue
        kept = recorded(catalogue, name, facts)
        fits = {fit['what'] for fit in kept.get('fits_inside', []) if fit.get('fits', True) and fit.get('categories')}
        loads.update((name, tuple(sorted(load['items']))) for load in kept.get('fits_together', [])
                     if fits.issuperset(load['items']))
    return loads


def gun_controls(catalogue, ship_id, kept):
    controls = kept.get('crew_guns', {})
    mounts = reviewed_mounts(catalogue, ship_id)
    if not mounts:
        return controls
    seats = {name:m['seat'] for name, m in mounts.items() if m['operator'] == 'gunner' and m.get('seat')}
    handoffs = {name:m['handoff_seat'] for name, m in mounts.items() if m.get('handoff_seat')}
    if not seats and not handoffs:
        return controls
    return {**controls, 'seats': {**controls.get('seats', {}), **seats, **handoffs},
            'shared_turrets': [*controls.get('shared_turrets', []), *handoffs]}


def seat_assignment(controls, chain):
    """Return the operator seat and the group of guns it can aim together."""
    for port in chain:
        name = port.get('HardpointName')
        if name in controls.get('seats', {}):
            return controls['seats'][name], name
        if name in controls.get('pilot_handoff', {}):
            seat = controls['pilot_handoff'][name]
            return seat, seat + ':forward'
    return None


def gun_ports(catalogue, ship, kept=None):
    """Gun ports, their ancestry and their operator when the pilot flies alone."""
    if kept is None:
        kept = recorded(catalogue, ship['ClassName'], load_facts())
    fixes = gun_controls(catalogue, ship['ClassName'], kept)
    mounts = reviewed_mounts(catalogue, ship['ClassName'])
    remote = {t['HardpointName'] for t in ship.get('RemoteTurrets', [])}
    pilot, gunner = set(fixes.get('pilot_fires', []) + fixes.get('shared_turrets', [])), set(fixes.get('needs_gunner', []))
    pilot.update(fixes.get('pilot_handoff', {}))
    pilot.update(catalogue.reviewed_ships.get(ship['ClassName'], {}).get('pilot_remote_mounts', []))
    gunner.update(fixes.get('seats', {}))
    found = []

    def visit(ports, chain):
        for port in ports:
            here = chain + [port]
            if kind(port) == 'WeaponGun':
                names = {p.get('HardpointName') for p in here}
                reviewed = mounts.get(here[0].get('HardpointName'), {}).get('operator')
                if any((p.get('Type') or '').startswith('Turret.PDCTurret') for p in here):
                    who = 'auto'
                elif reviewed == 'pilot':
                    who = 'pilot'
                elif reviewed == 'gunner':
                    who = 'crew'
                elif names & pilot:
                    who = 'pilot'
                elif names & gunner or any(p.get('IsPilotSlaveable') is False for p in here):
                    who = 'crew'
                else:
                    who = 'remote' if names & remote else 'pilot'
                found.append((here, who))
            visit(port.get('Loadout', []), here)

    visit(ship['Loadout'], [])
    return found


def guns(catalogue, ship, kept=None):
    """Guns the pilot fires and guns that need someone else."""
    try:
        model = ShipModel(catalogue, ship)
        if model.combat_hold:
            return None
    except (ModelError, KeyError, ValueError, TypeError):
        # Records the engine cannot model leave the gun lines out.
        return None
    fitted = [(chain, who) for chain, who in gun_ports(catalogue, ship, kept) if chain[-1].get('ClassName')]
    pilot = [here[-1] for here, who in fitted if who == 'pilot']
    sizes = [catalogue.items[p['ClassName']].get('Size') for p in pilot if p['ClassName'] in catalogue.items]
    return {'pilot_guns': len(pilot), 'gun_size': max([s for s in sizes if isinstance(s, int)], default=None),
            'crew_guns': sum(who in {'crew', 'remote'} for _, who in fitted)}


def medical(ship, facts):
    beds = [b for b in (ship.get('Seating') or {}).get('MedicalBeds') or [] if b.get('Tier') in BED_TIERS and b.get('Count')]
    if not beds:
        return None
    best = min(beds, key=lambda b: b['Tier'])
    size = BED_TIERS[best['Tier']]
    table = facts['medical_beds']['sizes'][size]
    return {'beds': sum(b['Count'] for b in beds), 'size': size, 'reach_km': table['reach_km'],
            'returns': table['returns_per_refill']}


def claim(ship):
    insurance = ship.get('Insurance') or {}
    minutes, fast, fee = (insurance.get(k) for k in ('StandardClaimTime', 'ExpeditedClaimTime', 'ExpeditedCost'))
    if not isinstance(minutes, (int, float)) or minutes <= 0:
        return None
    out = {'minutes': round(minutes, 2)}
    if isinstance(fast, (int, float)) and fast > 0 and isinstance(fee, (int, float)) and fee > 0:
        out.update(fast_minutes=round(fast, 2), fee=round(fee))
    return out


def landing_hangar(ship, kept):
    sizes = {1: 'Small', 2: 'Small', 3: 'Medium', 4: 'Medium', 5: 'Large', 6: 'Extra Large'}
    if 'hangar' in kept:
        return kept['hangar']
    if ship.get('Size') in sizes:
        return {'size': sizes[ship['Size']], 'basis': 'Landing hangar by ship size'}
    return {}


# Standard cargo footprints in 1.25 m cells, as recorded in the exported grid limits.
CRATE_SHAPES = {prod(shape): set(permutations(shape)) for shape in (
    (1, 1, 1), (1, 2, 1), (2, 2, 1), (2, 2, 2), (2, 4, 2), (2, 6, 2), (2, 8, 2))}


def crate_capacity(ship):
    """SCU in uniform, axis-aligned stacks on each grid. Access to the grid is a separate question."""
    grids = ship.get('CargoGrids')
    if not grids or not ship.get('Cargo'):
        return None
    capacity = dict.fromkeys(CRATE_SHAPES, 0)
    total = 0
    for grid in grids:
        dimensions = [[(record or {}).get(axis) for axis in 'XYZ']
                      for record in (grid, grid.get('MinSize'), grid.get('MaxSize'))]
        scu = grid.get('SCU')
        if (type(scu) not in (int, float) or scu <= 0 or not isfinite(scu)
                or any(type(n) not in (int, float) or not isfinite(n) or n < 0 for dims in dimensions for n in dims)):
            return None
        extent, minimum, maximum = dimensions
        # Compare the allowed box dimensions independently of its orientation in the bay.
        minimum, maximum = sorted(minimum), sorted(maximum)
        if any(lo > hi or hi <= 0 or length <= 0 for lo, hi, length in zip(minimum, maximum, extent)):
            return None
        total += scu
        for size, orientations in CRATE_SHAPES.items():
            fits = (prod(int(length // (cells * 1.25)) for length, cells in zip(extent, shape))
                    for shape in orientations
                    if all(lo <= cells * 1.25 <= hi for lo, cells, hi in zip(minimum, sorted(shape), maximum)))
            capacity[size] += size * min(int(scu // size), max(fits, default=0))
    return capacity if total == ship['Cargo'] else None


def _dimensions(values, count):
    return (isinstance(values, list) and len(values) == count and
            all(type(x) in (int, float) and isfinite(x) and x > 0 for x in values))


def _carry_bays(catalogue, kept):
    """Keep dimensional candidates separate from recorded fits and deployed tools."""
    excluded = [f['what'].casefold() for f in kept.get('fits_inside', []) if f.get('fits') is False]
    for bay in kept.get('carry_bays', []):
        length, width, height = bay['size_m']
        door_w, door_h = bay['door_m']
        examples = []
        for category, classes in CARRY_EXAMPLES.items():
            kind = 'vehicle' if category in FIT_CATEGORIES['vehicle'] else 'ship'
            if bay['kind'] not in ('both', kind):
                continue
            for name in classes:
                craft = catalogue.ships.get(name)
                if not craft or not craft.get('Name') or any(craft['Name'].casefold() in text for text in excluded):
                    continue
                size = [craft.get(k) for k in ('Length', 'Width', 'Height')]
                if (_dimensions(size, 3) and size[0] < length and size[1] < min(width, door_w)
                        and size[2] < min(height, door_h)):
                    examples.append({'what': craft['Name'], 'category': category, 'kind': kind, 'size_m': size})
        if examples:
            yield {'name': bay['name'], 'size_m': bay['size_m'], 'door_m': bay['door_m'], 'examples': examples}


def profile(catalogue, ship, facts=None):
    """Plain facts for one exact ship record; unknown values stay absent."""
    facts = facts or load_facts()
    kept = recorded(catalogue, ship['ClassName'], facts)
    jobs, pilot = crew(ship)
    out = {'size': ship.get('Size'), 'seats': ship.get('Seats'), 'jobs': jobs, 'pilot_mines': pilot['mining'] > 0,
           'pilot_salvages': pilot['salvage'] > 0, 'auto_guns': len(ship.get('PdcTurrets') or []),
           'cargo': ship.get('Cargo') if isinstance(ship.get('Cargo'), (int, float)) else None,
           'tractor': any(kind(p) == 'TractorBeam' and p.get('ClassName') for p, _ in walk_ports(ship['Loadout'])),
           'outside_racks': any(g.get('IsExternalContainer') for g in ship.get('CargoGrids') or [])}
    if capacities := crate_capacity(ship):
        out['crate_scu'] = capacities
    out.update(guns(catalogue, ship, kept) or {})
    out['fitted_guns'] = any(kind(p) == 'WeaponGun' and p.get('ClassName') for p, _ in walk_ports(ship['Loadout']))
    controls = kept.get('crew_guns', {})
    if controls.get('pilot_fires') and 'pilot_guns' in out:
        out['turret_control'] = controls['text']
    seats = controls.get('seats', {})
    if seats:
        jobs['gun'] = len({seats[p['HardpointName']] for p, _ in walk_ports(ship['Loadout'])
                           if p.get('HardpointName') in seats and 'gun' in _tools(p)})
        out['turret_control'] = controls['text']
    shared = set(controls.get('shared_turrets', []))
    if shared:
        count = sum(1 for p, _ in walk_ports(ship['Loadout']) if p.get('HardpointName') in shared
                    and (catalogue.items.get(p.get('ClassName'), {}).get('Turret') or {}).get('MovementList') and 'gun' in _tools(p))
        if count:
            out['shared_gun_stations'] = count
            jobs['gun'] = max(jobs['gun'], count, ship.get('WeaponCrew') or 0)
            out['turret_control'] = kept['crew_guns']['text']
    if reviewed_mounts(catalogue, ship['ClassName']):
        if reason := review_hold(catalogue, ship['ClassName']):
            out['turret_control'] = reason
        else:
            stations = set()
            controls = gun_controls(catalogue, ship['ClassName'], kept)
            shared = set(controls.get('shared_turrets', []))
            for chain, operator in gun_ports(catalogue, ship, kept):
                if chain[-1].get('ClassName') and (operator in {'remote', 'crew'} or
                                                  any(p.get('HardpointName') in shared for p in chain)):
                    seat = seat_assignment(controls, chain)
                    stations.add(seat[0] if seat else chain[0]['PortId'])
            jobs['gun'] = len(stations)
    seating = ship.get('Seating') or {}
    seats = seating.get('Seats') or []
    # Some escape-pod bunks are exported as seats, along with their loose bedding.
    seat_beds = [s for s in seats if re.search(r'_seat_bed(?:_|$)', s.get('ClassName', ''), re.IGNORECASE)]
    usable_beds = [bed for bed in seating.get('Beds') or []
                   if bed.get('ClassName') and not bed.get('IsMedical') and not BEDDING.search(bed['ClassName'])]
    out['bunks'] = max(len(seat_beds), len(usable_beds)) if seating else None
    places = ship.get('Seats')
    if seats:
        places = sum(s not in seat_beds and not BEDDING.search(s.get('ClassName', '')) and
                     not any(ESCAPE_POD.search(s.get(k, '')) for k in ('ClassName', 'HardpointName')) for s in seats)
        out['travel_seats'] = places
    # Dedicated industrial tools can have their seats omitted from the normal seat export.
    industrial = max(jobs['mining'], jobs['salvage'])
    places = places if type(places) is int and places >= 0 else None
    out['crew_places'] = max(places or 0, industrial + 1) if industrial else places
    rated = ship.get('Crew')
    if out['crew_places'] is None:
        out['crew_places_reason'] = 'The export does not verify how many people can be seated aboard.'
    elif type(rated) is int and rated > out['crew_places']:
        out['crew_places_reason'] = f'Rated crew is {rated}; the export verifies {out["crew_places"]} places aboard.'
    for job in ('mining', 'salvage'):
        if pilot[job]:
            out[f'solo_{job}'] = 'pilot'
        elif jobs[job] and kept.get('solo_work', {}).get(job) == 'seat_change':
            out[f'solo_{job}'] = 'seat_change'
    out['ore_pods'] = any(kind(p) == 'Container' and p.get('ClassName') and
                          'ore pod' in (p.get('Name') or '').lower() and not p['ClassName'].lower().endswith('_collapsed')
                          for p, _ in walk_ports(ship['Loadout']))
    travel_range = (ship.get('QuantumTravel') or {}).get('Range')
    out['quantum_range_km'] = travel_range / 1000 if type(travel_range) in (int, float) else None
    flight = ship.get('FlightCharacteristics') or {}
    speeds, ifcs = flight.get('Speeds') or {}, flight.get('IFCS') or {}
    for metric, speed, backup in (('max_speed', 'Max', 'MaxSpeed'), ('scm_speed', 'Scm', 'ScmSpeed')):
        out[metric] = speeds.get(speed) if speeds.get(speed) is not None else ifcs.get(backup)
    for key, value in (('claim', claim(ship)), ('medical', medical(ship, facts))):
        if value:
            out[key] = value
    for key in ('fits_inside', 'fits_together', 'loading', 'hangar', 'gives_up', 'compare'):
        if key in kept:
            out[key] = kept[key]
    if ship['ClassName'] not in facts['ships']:
        out.pop('fits_inside', None)
        out.pop('fits_together', None)
    elif kept.get('carry_bays'):
        out['carry_bays'] = list(_carry_bays(catalogue, kept))
    fits = out.get('fits_inside', [])
    out['deploys'] = ship.get('Role') in {'Dropship', 'Troop Transport', 'Troop transport'}
    hangar = landing_hangar(ship,kept)
    if hangar:
        out['hangar'] = hangar
    out['general'] = bool(out.get('pilot_guns') and out['cargo'] and not out['outside_racks'])
    out['vehicle'] = any(f['kind'] == 'vehicle' and f.get('fits', True) for f in fits)
    out['small_ship'] = any(f['kind'] == 'ship' and f.get('fits', True) for f in fits)
    out['ground'] = bool(out['deploys'] or out.get('medical') or out['vehicle'] or (out['cargo'] and not out['outside_racks']))
    # Players rate it for a fight, so it is listed for fighting whatever its game role.
    out['fights'] = any(v['verdict'] in ('good', 'fair') for v in kept.get('fight', []))
    return out


def ship_art(ship_id):
    return load_art()['ships'].get(ship_id)
