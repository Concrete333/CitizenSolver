"""The shared model/data activation contract. Software checks are not game measurements."""
import json
import math
import re
from datetime import datetime, timezone

from .engine import MODEL_VERSION, ModelError, ShipModel

CONTRACT_VERSION = 1
SUPPORTED_SERIES = {(4, 10)}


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
    return {'passed': 2, 'applicable': 2, 'status': 'Two manual-reference Meteor fits; not in-game measurements',
            'evidence': 'verification/meteor-erkul-12913470.md', 'absolute_tolerance': .02}


def coverage(catalogue):
    supported, unsupported, feasible = [], [], 0
    for ship in catalogue.list_ships():
        try:
            model = ShipModel(catalogue, catalogue.ship(ship['id']))
            result = model.evaluate()
            json.dumps(result, allow_nan=False)
            replay = model.evaluate(pips=result['power']['allocation'])
            if result['metrics'] != replay['metrics']:
                raise ValueError(f"Exact replay differs: {ship['id']}")
            supported.append(ship['id'])
            feasible += result['feasible']
        except ModelError as exc:
            unsupported.append({'ship':ship['id'], 'reason':str(exc)})
    return {'ships': len(supported) + len(unsupported), 'supported_stock': len(supported),
            'feasible_stock': feasible, 'supported_ids': supported, 'unsupported': unsupported,
            'components': len(catalogue.items)}


def validate_snapshot(catalogue, previous=None):
    version = catalogue.manifest['game_version']
    if version != 'synthetic':
        numbers, channel, _ = version_parts(version)
        if numbers[:2] not in SUPPORTED_SERIES:
            raise ValueError('Model/data contract has not been validated for this game series; last working snapshot retained')
    else:
        channel = 'TEST'
    report = coverage(catalogue)
    if not report['ships'] or report['supported_stock'] / report['ships'] < .8:
        raise ValueError('Less than 80% of listed stock ships are modelable; last working snapshot retained')
    if previous:
        before = coverage(previous)
        lost = set(before['supported_ids']) - set(report['supported_ids'])
        report['lost_supported_ids'] = sorted(lost)
        report['added_ship_ids'] = sorted(set(catalogue.ships) - set(previous.ships))
        if lost or report['components'] < before['components'] * .95:
            raise ValueError(f'Coverage regression ({len(lost)} previously supported ships or >5% fewer components); last working snapshot retained')
    report.update(contract_version=CONTRACT_VERSION, model_version=MODEL_VERSION, channel=channel,
                  checked_at=datetime.now(timezone.utc).isoformat(), calibration=calibration_cases(catalogue),
                  scope='Schema, identities, required fields, stock coverage, exact replay and applicable reference cases. Not gameplay certification.')
    return report
