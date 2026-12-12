"""Compare existing reference rankings with named outgoing timings for fixed stock fits.

Run with python -B verification/audit_target_choice.py. All inputs are read-only.
Named timings use 120 seconds, two fixed ranges, and a common hit share in both
directions. This is a comparison between calculations, not in-game validation.
"""

import argparse
import json
import math
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from citizensolver.catalogue import DEFAULT_DATA, Catalogue
from citizensolver.combat import BANDS, FINDER_BAND, FINDER_DURATION
from citizensolver.engine import MODEL_VERSION, ModelError, ShipModel
from citizensolver.equipment import read_equipment
from citizensolver.named_fight import compare
from citizensolver.validation import combat_hold
from citizensolver.workbench import ACTIVITIES

TARGETS = ("AEGS_Gladius", "ARGO_MOLE", "AEGS_Retaliator", "DRAK_Ironclad_Assault", "AEGS_Hammerhead_GS")
RANGES = [500, 1000]
HIT_SHARES = (1.0, 0.35)
ARMOR_DPS = {band: f"reference_{band}_duration_dps" for band in BANDS}


def stock_cohort(catalogue):
    """Use one evaluated stock pilot fit for each eligible base combat hull."""
    builds, excluded = {}, {}
    evaluations = 0
    for row in catalogue.list_ships():
        key = row["id"]
        if row["review_status"] != "player" or row["role"] not in ACTIVITIES["combat"]["roles"]:
            continue
        if reason := combat_hold(catalogue, key):
            excluded[key] = "combat hold: " + reason
            continue
        evaluations += 1
        try:
            build = ShipModel(catalogue, catalogue.ships[key]).evaluate(
                duration=FINDER_DURATION, full_flight_power=True)
        except ModelError as error:
            excluded[key] = str(error)
            continue
        if not build["feasible"]:
            excluded[key] = "; ".join(build["violations"])
        elif not build["weapons"]:
            excluded[key] = "No active pilot gun"
        elif any(build["metrics"][metric] is None for metric in ARMOR_DPS.values()):
            excluded[key] = "At least one reference armor metric is unavailable"
        else:
            builds[key] = build
    return builds, excluded, evaluations


def extract_times(report, builds, range_index):
    times, unknown = {}, {}
    for key, result in zip(builds, report["results"], strict=True):
        if result["status"] != "modeled":
            unknown[key] = result["reason"]
        else:
            salvo = result["ranges"][range_index]["saved"]
            if reason := salvo.get("target_timing_reason"):
                unknown[key] = reason
            else:
                times[key] = salvo["target_seconds"]
    return times, unknown


def faster(a, b, times):
    if times[a] is None and times[b] is None:
        return None
    if times[a] is None:
        return b
    if times[b] is None:
        return a
    if round(times[a], 1) == round(times[b], 1):
        return None
    return a if times[a] < times[b] else b


def pair_order(builds, times, size_band):
    """Use the same orderable named pairs for all three reference ranks."""
    counts = {band: Counter(agrees=0, reverses=0, tied=0) for band in BANDS}
    both_censored = timing_ties = 0
    examples = {}
    for a, b in combinations(times, 2):
        winner = faster(a, b, times)
        if winner is None:
            if times[a] is None:
                both_censored += 1
            else:
                timing_ties += 1
            continue
        verdicts = {}
        for band, metric in ARMOR_DPS.items():
            first, second = (builds[key]["metrics"][metric] for key in (a, b))
            higher = a if first > second else b
            if math.isclose(first, second, rel_tol=0, abs_tol=1e-9):
                verdict = "tied"
            else:
                verdict = "agrees" if higher == winner else "reverses"
            counts[band][verdict] += 1
            verdicts[band] = verdict
        if size_band != FINDER_BAND and verdicts[size_band] != verdicts[FINDER_BAND]:
            switch = f"{verdicts[FINDER_BAND]} to {verdicts[size_band]}"
            example = {"ships": [a, b], "threshold_seconds": [times[a], times[b]], "faster": winner,
                       "medium_dps": [builds[key]["metrics"][ARMOR_DPS[FINDER_BAND]] for key in (a, b)],
                       "size_matched_dps": [builds[key]["metrics"][ARMOR_DPS[size_band]] for key in (a, b)]}
            examples.setdefault(switch, example)
    orderable = sum(counts[FINDER_BAND].values())
    assert sum(counts[size_band].values()) == orderable
    eligible = math.comb(len(builds), 2)
    unavailable = eligible - math.comb(len(times), 2)
    assert eligible == orderable + unavailable + both_censored + timing_ties
    return {"orderable": orderable, "unavailable_pairs": unavailable,
            "both_censored": both_censored, "timing_ties_1dp": timing_ties,
            "by_reference": {band: {**count, "agreement": count["agrees"] / orderable if orderable else None}
                             for band, count in counts.items()},
            "examples": examples}


def benchmark(folder):
    catalogue, equipment = Catalogue(folder), read_equipment(folder)
    builds, excluded, evaluations = stock_cohort(catalogue)
    specs = [{"people": 1} for _ in builds]
    rows = []
    for key in TARGETS:
        target = catalogue.ships[key]
        size_band = next(band for band, sizes in BANDS.items() if target["Size"] in sizes)
        for hit in HIT_SHARES:
            report = compare(catalogue, equipment, key, RANGES, specs, builds.values(), FINDER_DURATION, hit)
            for i, distance in enumerate(RANGES):
                times, unknown = extract_times(report, builds, i)
                rows.append({"target": key, "size": target["Size"], "matched_band": size_band,
                             "range_m": distance, "hit_fraction": hit,
                             "finishes": sum(t is not None for t in times.values()),
                             "censored": sum(t is None for t in times.values()), "unavailable": unknown,
                             "medium_zero_but_finishes": [k for k, t in times.items() if t is not None
                                                         and builds[k]["metrics"][ARMOR_DPS[FINDER_BAND]] == 0],
                             **pair_order(builds, times, size_band)})
    return {"game_version": catalogue.manifest["game_version"], "local_revision": catalogue.manifest["revision"],
            "runtime_model": MODEL_VERSION, "build_ids": sorted(builds), "build_evaluations": evaluations,
            "excluded": excluded, "reference_ship_ids": {k: t["id"] for k, t in catalogue.reference_targets.items()},
            "named_compare_calls": len(TARGETS) * len(HIT_SHARES),
            "named_saved_range_rows": len(rows) * len(builds), "pairs_per_condition": math.comb(len(builds), 2),
            "conditions": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    print(json.dumps(benchmark(parser.parse_args().data), indent=2, allow_nan=False))
