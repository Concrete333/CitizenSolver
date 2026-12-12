"""The shared model/data activation contract. Software checks are not game measurements."""
import json
import math
import re
from collections import Counter
from datetime import UTC, datetime

from . import gun_ownership as _ownership
from .catalogue import PATCH_4103_VERSION, SOURCE, kind
from .combat import nonnegative as nonnegative_actual
from .engine import MODEL_VERSION, ModelError, ShipModel, weapon_stats
from .gun_ownership import review_hold
from .ship_roster import review_changes, reviewed_identity_rows, reviewed_removals

CONTRACT_VERSION = 8
IDENTITY_REPORT_FIELDS = ('changed_ship_identities', 'added_ship_ids', 'retired_ship_ids')
IDRIS_P_CONFLICTS = {
    'AEGS_Idris_P': '4b0585b0-b60b-4c52-a744-d812e5e9ad58',
    'AEGS_Idris_P_FW_25': 'e829391e-d1de-408a-ad23-cfa80003f559',
    'AEGS_Idris_P_TSG': '841e3ff7-7e71-4573-82a9-909973ae3c05',
    'AEGS_Idris_P_Collector_Military': 'deb6d97e-38ce-48a2-9e12-d63eb01a0207',
}
# The four ownership records from the pinned 4.10.3 export. Keep this separate
# from the whole-catalogue fingerprint that authorizes positive overrides.
IDRIS_P_OWNERSHIP_DIGESTS = {
    'AEGS_Idris_P': 'c6460f819d254f4d694899e1ac881afac92c4f598c0a1b3ff1c6487f1fd8e6ea',
    'AEGS_Idris_P_FW_25': '8dce53bbf81a52fe8302113a676afa252664627c14cd330b4506167725a3418f',
    'AEGS_Idris_P_TSG': 'd6d5e5d0d9417ae79250082282974b803f3e210b184e3a41e647546414a3a148',
    'AEGS_Idris_P_Collector_Military': 'cf19608f96bbde0c5f9bc13da4e8d476937c1ba76b2b7b4b4d3818b099bff2e6',
}
TURRET_GROUPS = _ownership.TURRETS


def ownership_digest(ship):
    """Fingerprint fitted gun paths, summary controls and their operating stations."""
    def fields(row, keys):
        return tuple(row.get(key) for key in keys)

    def ordered(rows):
        return sorted(rows, key=json.dumps)

    controls = _ownership.controls
    fixed = ship.get('Weaponry', {}).get('FixedWeapons', {}).get('Weapons', [])
    evidence = {
        'fixed': ordered(controls(row) for row in fixed),
        'summary': {group: ordered((controls(row), row.get('TurretClassName'), row.get('TurretType'),
                                    ordered(controls(gun) for gun in row.get('Weapons', [])))
                                   for row in ship.get(group, [])) for group in TURRET_GROUPS},
        'loadout': ordered(tuple(controls(port) for port in path) for path in _ownership.paths(ship['Loadout'])
                           if kind(path[-1]) == 'WeaponGun' and path[-1].get('ClassName')),
        'mounts': ordered((controls(mount), ordered(controls(gun) for gun in payload),
                           ordered(fields(station, ('Kind', 'SeatPortId')) for station in mount.get('OperatingStations', [])))
                          for mount in ship.get('MountingPositions', []) if
                          (payload := [row for row in mount.get('Payload', []) if kind(row) == 'WeaponGun'])),
        'seats': ordered(fields(seat, ('HardpointName', 'ClassName', 'Role', 'SeatType'))
                         for seat in (ship.get('Seating') or {}).get('Seats', [])),
        'weapon_crew': ship.get('WeaponCrew'),
    }
    return _ownership.digest(evidence)


def _reviewed_ownership(catalogue, ship_id):
    if ship_id not in IDRIS_P_CONFLICTS or catalogue.ships[ship_id].get('UUID') != IDRIS_P_CONFLICTS[ship_id]:
        return None
    version = catalogue.manifest['game_version']
    if version == 'synthetic':
        return None
    _, channel, change = version_parts(version)
    if channel != 'LIVE' or change < version_parts(PATCH_4103_VERSION)[2]:
        return None
    return ownership_digest(catalogue.ships[ship_id]) == IDRIS_P_OWNERSHIP_DIGESTS.get(ship_id)


def combat_hold(catalogue, ship_id):
    """Explain why the selected ship's ownership evidence cannot support combat metrics."""
    if _reviewed_ownership(catalogue, ship_id):
        return 'Pilot gun ownership unresolved: export summary lists zero controllable guns, loadout lists eight'
    return review_hold(catalogue, ship_id)


class SnapshotValidationError(ValueError):
    def __init__(self, message, report):
        super().__init__(message)
        self.report = report


def exported_guns(ship):
    """Independent aggregate evidence; do not derive expectations with the model walker."""
    weapons = list(ship.get('Weaponry', {}).get('FixedWeapons', {}).get('Weapons', []))
    for group in TURRET_GROUPS:
        for turret in ship.get(group, []):
            if turret.get('IsPilotSlaveable') is True:
                weapons.extend(turret.get('Weapons', []))
    return Counter(w['ClassName'] for w in weapons)


def export_checks(model, result=None):
    ship = model.ship
    expected_guns = exported_guns(ship)
    actual_guns = Counter(model.stock[p] for p in model.exported_control_ports)
    all_paths = list(_ownership.paths(ship['Loadout']))
    fitted_hp = sum(model.catalogue.items[p[-1]['ClassName']]['Shield']['MaxShieldHealth']
                    for p in all_paths if p[-1].get('Type', '').split('.')[0] == 'Shield') if result else 0
    active_hp = sum(model.catalogue.items[p['id']]['Shield']['MaxShieldHealth']
                    for p in result['shield_configuration']['active']) if result else 0
    expected_ports = sorted(lineage[-1]['PortId'] for lineage in all_paths
                            if lineage[-1].get('Type', '').split('.')[0] == 'WeaponGun'
                            and all(p.get('IsPilotSlaveable') is not False for p in lineage))
    comparisons = ({'pilot_and_controllable_ports': (expected_ports, sorted(model.exported_control_ports))}
                   if result is None else {
                       'fitted_shield_hp': (fitted_hp, result['metrics']['shield_hp']),
                       'active_shield_hp': (ship.get('ShieldHp'), active_hp),
                       'power_supply': (ship.get('Power', {}).get('GenerationSegments'), result['power']['available']),
                       'missile_count': (ship.get('Weaponry', {}).get('Missiles', {}).get('Count', 0), result['missiles']['count']),
                       'missile_carried_damage': (ship.get('Weaponry', {}).get('TotalMissiles', 0), result['missiles']['carried_damage']),
                       'pilot_and_controllable_guns': (dict(expected_guns), dict(actual_guns)),
                   })
    mismatches = []
    for field, (expected, actual) in comparisons.items():
        # The exporter rounds full carried ordnance damage to one decimal.
        tolerance = .0500001 if field == 'missile_carried_damage' else .01
        equal = (nonnegative_actual(actual) and math.isclose(expected, actual, abs_tol=tolerance, rel_tol=0)
                 if type(expected) in (int, float) else expected == actual)
        if not equal:
            mismatches.append({'ship':ship['ClassName'], 'field':field, 'expected':expected, 'actual':actual})
    return mismatches


def version_parts(version):
    match = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)-(LIVE|PTU|EPTU)\.(\d+)', version)
    if not match:
        raise ValueError('A source build with separate LIVE/PTU channel is required')
    major, minor, patch, channel, change = match.groups()
    return (int(major), int(minor), int(patch)), channel, int(change)


def calibration_cases(catalogue):
    if catalogue.manifest['game_version'] != '4.10.2-LIVE.12913470':
        return {'passed': 0, 'applicable': 0, 'status': 'No same-build reference cases; gameplay validation pending'}
    swaps = {'loadout.16':'COOL_TYDT_S01_HeatSafe_SCItem', 'loadout.17':'COOL_TYDT_S01_HeatSafe_SCItem',
             'loadout.22':'POWR_TYDT_S01_DeltaMax_SCItem', 'loadout.24':'RADR_WLOP_S01_Abetti',
             **{p:'APAR_BallisticScatterGun_S3' for p in ('loadout.30.loadout.0','loadout.31.loadout.0',
                                                       'loadout.57.loadout.0','loadout.58.loadout.0')}}
    model = ShipModel(catalogue, catalogue.ship('RSI_Meteor'))
    for replacement, expected in [(False, (6560, 6982.64, 5923.35)), (True, (3550, 5028.29, 4969.92))]:
        if replacement:
            swaps.update({p:'RSI_Meteor_LaserRepeater_S5' for p in ('loadout.38.loadout.0','loadout.45.loadout.0')})
        result = model.evaluate(swaps, profile='stealth')
        for key, value in zip(('alpha','burst_dps','sustained_dps'), expected):
            if not math.isclose(result['metrics'][key], value, abs_tol=.02):
                raise ValueError(f'Same-build Meteor reference failed: {key}')
    # Rounded UI burst readings, separately from exporter PilotDps and sustained
    # figures that include ship capacitor buffs our model does not yet implement.
    references = [('CRUS_Star_Runner', 2, 1091), ('DRAK_Cutlass_Black', 4, 2798),
                  ('ORIG_400i', 2, 1636), ('RSI_Scorpius', 4, 2183),
                  ('DRAK_Corsair', 6, 7174), ('AEGS_Avenger_Titan', 3, 2360)]
    for name, count, burst in references:
        result = ShipModel(catalogue, catalogue.ship(name)).evaluate()
        if len(result['weapons']) != count or not math.isclose(result['metrics']['burst_dps'], burst, abs_tol=1):
            raise ValueError(f'Same-build pilot reference failed: {name}')
    # The Erkul Corsair total includes both tail guns. Keep its eight-gun
    # burst reference as well as the six-gun solo check above.
    corsair = ShipModel(catalogue, catalogue.ship('DRAK_Corsair'))
    exported = [weapon_stats(catalogue.items[corsair.stock[p]]) for p in corsair.exported_control_ports]
    if len(exported) != 8 or not math.isclose(sum(w['burst_dps'] for w in exported), 7831, abs_tol=1):
        raise ValueError('Same-build Corsair eight-gun reference failed')
    redeemer = ShipModel(catalogue, catalogue.ship('AEGS_Redeemer')).evaluate()
    if (len(redeemer['weapons']) != 4 or len(redeemer['shield_configuration']['active']) != 2
            or not math.isclose(redeemer['metrics']['alpha'], 2770, abs_tol=1)
            or redeemer['metrics']['shield_hp'] != 63360):
        raise ValueError('Same-build Redeemer control/shield reference failed')
    return {'passed': 9, 'applicable': 9,
            'status': 'Two Meteor fits, six stock gun/burst cases (including the Corsair with and without its tail guns), and Redeemer gun/active-shield counts and fitted HP. Not in-game measurements.',
            'evidence': ['verification/meteor-erkul-12913470.md', 'verification/review-fixes-2026-11-12.md'],
            'burst_absolute_tolerance': 1, 'meteor_absolute_tolerance': .02,
            'unresolved': ['Erkul includes the Corsair tail guns in its burst reading. The reviewed solo loadout uses six forward guns.',
                           'Redeemer C-788 raw sequence is 40 RPM; Erkul and export summary use 50 RPM.',
                           'Shield HP follows Erkul (all fitted); export ShieldHp excludes spares. Disagreement retained.',
                           'Ship capacitor buffs and some turret pilot permissions remain unverified.']}


def coverage(catalogue):
    supported, unsupported, feasible = [], [], 0
    mismatches, infeasible, shield_disagreements = [], [], []
    checked_guns = 0
    unknown_reference_damage = []
    for ship in catalogue.list_ships():
        try:
            model = ShipModel(catalogue, catalogue.ship(ship['id']))
            mismatches.extend(export_checks(model))
            checked_guns += 1
            result = model.evaluate()
            json.dumps(result, allow_nan=False)
            replay = model.evaluate(pips=result['power']['allocation'])
            if result['metrics'] != replay['metrics']:
                raise ValueError(f"Exact replay differs: {ship['id']}")
            mismatches.extend(export_checks(model, result))
            if not math.isclose(result['metrics']['shield_hp'], model.ship.get('ShieldHp', -1), abs_tol=.01):
                shield_disagreements.append({'ship':ship['id'], 'export_active_hp':model.ship.get('ShieldHp'),
                                             'modeled_fitted_hp':result['metrics']['shield_hp']})
            if not result['feasible']:
                infeasible.append({'ship':ship['id'], 'reasons':result['violations']})
            if result['metrics']['reference_duration_dps'] is None:
                unknown_reference_damage.append({'ship':ship['id'], 'targets':result['reference_damage']['targets']})
            supported.append(ship['id'])
            feasible += result['feasible']
        except ModelError as exc:
            unsupported.append({'ship':ship['id'], 'reason':str(exc)})
        except (AttributeError, IndexError, KeyError, TypeError) as exc:
            raise ValueError(f'Incompatible modeled fields for {ship["id"]}: {exc}') from exc
    reviewed = [m for m in mismatches if m['field'] == 'pilot_and_controllable_guns'
                and m['expected'] == {} and m['actual'] == {'APAR_BallisticGatling_S4': 8}
                and _reviewed_ownership(catalogue, m['ship'])]
    unexplained = [m for m in mismatches if m not in reviewed]
    return {'ships': len(supported) + len(unsupported), 'supported_stock': len(supported),
            'feasible_stock': feasible, 'supported_ids': supported, 'unsupported': unsupported,
            'components': len(catalogue.items), 'infeasible':infeasible,
            'reference_targets': catalogue.reference_targets, 'unknown_reference_damage': unknown_reference_damage,
            'changed_combat_evidence': sorted(name for name in IDRIS_P_CONFLICTS.keys() & catalogue.ships.keys()
                                              if _reviewed_ownership(catalogue, name) is False),
            'shield_hp_source_disagreements': shield_disagreements,
            'export_checks': {'checked_ships':len(supported), 'checked_gun_ships':checked_guns, 'mismatches':mismatches,
                              'counts':dict(Counter(m['field'] for m in mismatches)),
                              'reviewed_disagreements':reviewed,
                              'unexplained_counts':dict(Counter(m['field'] for m in unexplained))}}


def validate_snapshot(catalogue, previous=None):
    from .ship_facts import documented_carrier_loads

    version = catalogue.manifest['game_version']
    if version != 'synthetic':
        _, channel, _ = version_parts(version)
    else:
        channel = 'TEST'
    public_live = channel == 'LIVE' and catalogue.manifest.get('source') == SOURCE
    report = coverage(catalogue)
    report.update(contract_version=CONTRACT_VERSION, model_version=MODEL_VERSION, channel=channel,
                  checked_at=datetime.now(UTC).isoformat(),
                  scope='Fitted shield sum, active shield export total, power, gun and missile inventory, reference damage coverage, exact replay and applicable references. Not gameplay certification.')
    report.update(review_changes(version, previous.ships if previous else None, catalogue.ships))
    report['reviewed_ship_count'] = len(catalogue.reviewed_ships)
    current_loads = documented_carrier_loads(catalogue)
    report['reviewed_carrier_loads'] = len(current_loads)
    if previous:
        lost_loads = documented_carrier_loads(previous) - current_loads
        if lost_loads:
            report['lost_carrier_loads'] = [{'ship': name, 'items': items} for name, items in sorted(lost_loads)]
            report['carrier_coverage_warning'] = (
                f'{len(lost_loads)} previously documented simultaneous carrier loads require review for this export.'
            )
    current_reviews = reviewed_identity_rows(version)
    prior_reviews = previous.reviewed_ships if previous else current_reviews
    changed = [name for name in report['changed_ship_identities']
               if any(rows.get(name, {}).get('status') in {'player', 'variant'} for rows in (prior_reviews, current_reviews))]
    if changed:
        raise SnapshotValidationError(f'Reviewed ship UUID changed: {", ".join(changed)}', report)
    if not report['ships'] or report['supported_stock'] / report['ships'] < .8:
        raise SnapshotValidationError('Less than 80% of listed stock ships are modelable; last working snapshot retained', report)
    if previous:
        before = coverage(previous)
        lost = set(before['supported_ids']) - set(report['supported_ids'])
        removals = reviewed_removals(version)
        retired = {name for name in lost & removals.keys() if name not in catalogue.ships
                   and previous.ships[name].get('UUID') == removals[name]['uuid']}
        report['reviewed_removed_ids'] = sorted(retired)
        lost -= retired
        report['lost_supported_ids'] = sorted(lost)
        if lost or report['components'] < before['components'] * .95:
            reason = f'Lost supported ship records: {", ".join(sorted(lost))}' if lost else 'Component coverage fell by more than 5%'
            raise SnapshotValidationError(reason, report)
    else:
        before = {'reference_targets': {}, 'export_checks': {'unexplained_counts': {}}}
    missing_targets = [band for band, target in report['reference_targets'].items() if not target
                       and (before['reference_targets'].get(band) or public_live)]
    if missing_targets:
        raise SnapshotValidationError(f'Reference armor targets missing: {", ".join(missing_targets)}; last working snapshot retained', report)
    if public_live:
        from .workbench import has_quantum_drive
        infeasible = {row['ship'] for row in report['infeasible']}
        report['reviewed_finder_stock'] = sum(
            name not in infeasible and catalogue.reviewed_ships.get(name, {}).get('status') in {'player', 'variant'}
            and has_quantum_drive(catalogue.ships[name]) for name in report['supported_ids'])
        if not report['reviewed_finder_stock']:
            raise SnapshotValidationError('No reviewed, feasible Finder stock fits with a quantum drive', report)
    previous_counts = before['export_checks']['unexplained_counts']
    if previous:
        saved = previous.manifest.get('validation', {})
        if saved.get('contract_version') == CONTRACT_VERSION:
            previous_counts = saved.get('export_checks', {}).get('unexplained_counts', previous_counts)
    report['export_checks']['previous_counts'] = previous_counts
    growth = {field: count for field, count in report['export_checks']['unexplained_counts'].items()
              if count > previous_counts.get(field, 0)}
    changed = set(report['changed_combat_evidence'])
    conflicting = {row['ship'] for row in report['export_checks']['mismatches']
                   if row['ship'] in changed and row['field'] in {'pilot_and_controllable_ports', 'pilot_and_controllable_guns'}}
    if conflicting:
        raise SnapshotValidationError(
            f'Combat ownership evidence changed for {", ".join(sorted(conflicting))}; '
            'control totals still disagree and require review', report)
    if growth:
        raise SnapshotValidationError(f'Export-total mismatches increased: {growth}; last working snapshot retained', report)
    try:
        report['calibration'] = calibration_cases(catalogue)
    except ValueError as exc:
        raise SnapshotValidationError(str(exc), report) from exc
    return report
