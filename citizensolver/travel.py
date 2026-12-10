"""Read-only standard quantum drive ratings for the selected hull."""
import math
import re

from .catalogue import compatible, display_name, kind, walk_ports
from .engine import number


def _installed(catalogue, port):
    item = catalogue.items.get(port['ClassName'])
    if item and kind(item) == kind(port) and (not port.get('UUID') or port['UUID'] == item.get('UUID')):
        return item
    return {}


def _ratings(item, tank_units):
    drive = item.get('QuantumDrive') or {}
    jump = drive.get('StandardJump') or {}
    fuel = number(drive.get('FuelRate')) * 1e9
    speed = number(jump.get('DriveSpeed'))
    spool = number(jump.get('SpoolUpTime'), -1)
    if not (0 < fuel < math.inf and speed > 0 and spool >= 0):
        return None
    travel_range = tank_units / fuel
    if math.isfinite(travel_range):
        return {'id': item['ClassName'], 'name': display_name(item), 'range_gm': travel_range,
                'fuel_per_gm': fuel, 'speed_m_s': speed, 'spool_seconds': spool}
    return None


def _fits_drive(port, item):
    # The standard drive records use the undefined subtype for the hull's QDrive slot.
    # Keep the shared port checks for size, other subtypes and all tag restrictions.
    return compatible(port, item) or (item['Type'] == 'QuantumDrive.UNDEFINED'
                                      and compatible(port, {**item, 'Type': 'QuantumDrive.QDrive'}))


def quantum_comparison(catalogue, ship):
    ports = [(p, editable) for p, editable in walk_ports(ship['Loadout']) if p.get('ClassName')]
    drives = [(p, editable) for p, editable in ports if kind(p) == 'QuantumDrive']
    if not drives:
        return None
    if len(drives) != 1:
        return {'reason': 'The active quantum drive could not be determined for this hull.'}
    port, editable = drives[0]
    stock = _installed(catalogue, port)
    tanks = [p for p, _ in ports if kind(p) == 'QuantumFuelTank']
    capacities = [number((_installed(catalogue, p).get('QuantumFuelTank') or {}).get('Capacity')) for p in tanks]
    summary = ship.get('QuantumTravel') or {}
    tank_units = number(summary.get('FuelCapacity'))
    tank_scu = sum(capacities)
    # FuelCapacity uses thousandths of a SCU, matching FuelRate's tank units per metre.
    if (tank_units <= 0 or not capacities or min(capacities) <= 0
            or not math.isclose(tank_scu * 1000, tank_units, rel_tol=0, abs_tol=.001)):
        return {'reason': 'Quantum fuel capacity could not be verified for this hull.'}
    fitted = _ratings(stock, tank_units)
    if fitted is None or not math.isclose(fitted['range_gm'] * 1e9, number(summary.get('Range')), rel_tol=0, abs_tol=1):
        return {'reason': 'The stock quantum drive ratings could not be verified for this hull.'}
    choices = [fitted]
    if editable and _fits_drive(port, stock):
        for item in catalogue.items.values():
            if kind(item) != 'QuantumDrive' or item['ClassName'] == stock['ClassName']:
                continue
            if (display_name(item) == '<= PLACEHOLDER =>'
                    or re.search(r'(?:_temp|_test|_npc|_pu_ai)(?:_|$)', item['ClassName'], re.I)
                    or not _fits_drive(port, item)):
                continue
            if row := _ratings(item, tank_units):
                choices.append(row)
    return {'port': port['PortId'], 'tanks': {p['PortId']: p['ClassName'] for p in tanks},
            'tank_units': tank_units, 'tank_scu': tank_scu,
            'choices': sorted(choices, key=lambda row: (row['name'].casefold(), row['id']))}
