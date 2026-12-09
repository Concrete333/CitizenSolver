"""Check finite ammunition on the 4.10.2 control and 4.10.3 reviewed snapshots.

Run with the two catalogue data folders as positional arguments, control first.
The stock weapon and ship records are read-only. Short magazines are in memory.
"""
import argparse
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from citizensolver import fight
from citizensolver.catalogue import Catalogue
from citizensolver.comparison import compare_loadouts
from citizensolver.engine import MODEL_VERSION, ShipModel
from citizensolver.equipment import read_equipment


GLADIUS = 'AEGS_Gladius'
TITAN = 'AEGS_Avenger_Titan'
MANTIS = 'GATS_BallisticGatling_S3'
PANTHER = 'KLWE_LaserRepeater_S3'


def verify_timeline(catalogue, mantis, panther):
    duration = 300
    model = ShipModel(catalogue, catalogue.ship(GLADIUS), fight_ports=[mantis['port'], panther['port']])
    build = model.evaluate(duration=duration)
    saved = dict(ship=GLADIUS, revision=catalogue.manifest['revision'], model_version=MODEL_VERSION,
                 equipment=build['equipment'], pips=build['power']['allocation'], mounts=build['mounts'],
                 fight_ports=build['fight_ports'], profile=build['scenario']['power_profile'], duration=duration)
    ammo, alpha = mantis['w']['ammo'], mantis['w']['p']
    full_remaining = []
    for hit in (1.0, 0.5, 0.0):
        request = {'builds': [saved], 'scenario': {'duration': duration, 'hit_fraction': hit}}
        result = compare_loadouts(catalogue, request)['results'][0]
        assert {gun['id'] for gun in result['weapons']} == {MANTIS, PANTHER}
        timeline = result['timeline']
        remaining = [row['ammunition_remaining'][mantis['port']] for row in timeline]
        assert remaining[0] == ammo and remaining[-1] == 0
        if hit == 1.0:
            full_remaining = remaining
        assert remaining == full_remaining
        for row, rounds_left in zip(timeline, remaining):
            assert math.isclose(row['potential_damage']['Physical'], (ammo - rounds_left) * alpha * hit)
        empty = timeline[remaining.index(0)]
        ending = timeline[-1]
        assert ending['seconds'] > empty['seconds']
        if hit:
            assert ending['potential_damage']['Energy'] > empty['potential_damage']['Energy']
        print(f"  Saved fight at {hit:.0%} hits: empty at {empty['seconds']:.0f} s sample, "
              f"{ending['potential_damage']['Physical']:.0f} physical and "
              f"{ending['potential_damage']['Energy']:.2f} energy potential at {duration} s")


def verify(folder, version, revision):
    catalogue = Catalogue(folder)
    assert catalogue.manifest['game_version'] == version, catalogue.manifest['game_version']
    assert catalogue.manifest['revision'] == revision, catalogue.manifest['revision']
    print(f'{version} ({revision})')
    selected = {name: catalogue.ship(name) for name in (GLADIUS, TITAN)}
    ships, guns = fight.read(catalogue, read_equipment(folder), fight.load_facts(), folder, ships_to_read=selected)
    gladius, titan = ships[GLADIUS], ships[TITAN]
    fit = fight.Measure(ships, guns).fit(gladius)
    mantis = next(gun for gun in fit if gun['id'] == MANTIS)
    panther = next(gun for gun in fit if gun['id'] == PANTHER)
    assert (mantis['w']['ammo'], mantis['w']['p'], mantis['w']['pellets']) == (4314, 32, 1)
    assert (titan['vital'], titan['shield']) == (2500, 4320)

    def finish(rounds, hit=1.0, *, mixed=False):
        gun = {**mantis, 'w': {**mantis['w'], 'ammo': rounds}}
        return fight.kill_time([gun, panther] if mixed else [gun], titan, [hit, hit] if mixed else [hit])

    full = finish(4314)
    half_hits = finish(4314, 0.5)
    assert math.isclose(full, 7.843665972300931)
    assert math.isclose(half_hits, 15.687331944601862)
    assert math.isclose(finish(160), full)
    for rounds, hit in ((1, 1.0), (0, 1.0), (160, 0.5), (4314, 0.0)):
        seconds = finish(rounds, hit)
        assert math.isinf(seconds), (rounds, hit, seconds)
    print(f'  Lone Mantis at 100% hits: 4,314 or 160 rounds finish in {full:.4f} s, '
          'one or zero cannot finish')
    print(f'  Lone Mantis at 50% hits: 4,314 rounds finish in {half_hits:.4f} s, 160 cannot finish')

    full_mix, one_mix, empty_mix = (finish(ammo, mixed=True) for ammo in (4314, 1, 0))
    panther_only = fight.kill_time([panther], titan, [1.0])
    assert 1 / (mantis['w']['rate'] * mantis['duty']) < one_mix < empty_mix < math.inf
    assert full_mix < one_mix and math.isclose(empty_mix, panther_only)
    print(f'  Mantis + Panther at 100% hits: full {full_mix:.4f} s, one {one_mix:.4f} s, '
          f'empty {empty_mix:.4f} s, Panther alone {panther_only:.4f} s')
    verify_timeline(catalogue, mantis, panther)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('control', type=Path)
    parser.add_argument('reviewed', type=Path)
    args = parser.parse_args()
    verify(args.control, '4.10.2-LIVE.12913470', '1fc283c48f620d2e43974cb99b0dfb6ac68ddb28')
    verify(args.reviewed, '4.10.3-LIVE.13165946', '67ba5ef30b0a2fca4293af2b8d236df9be7371a2')
