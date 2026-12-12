"""Replay the dated combat audit against the installed catalogue without writing data."""

import argparse
import json
import math
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from citizensolver import fight
from citizensolver.catalogue import DEFAULT_DATA, Catalogue
from citizensolver.combat import FINDER_METRIC
from citizensolver.comparison import compare_loadouts
from citizensolver.engine import MODEL_VERSION, STEALTH_MODE, ShipModel
from citizensolver.equipment import read_equipment
from citizensolver.fight_loadouts import context, fighting_stations, score_build
from citizensolver.fitted_combat import crew_model
from citizensolver.gun_ownership import ship_key
from citizensolver.precompute import CONDITIONS, read_fight
from citizensolver.workbench import search_workbench

GLADIUS = "AEGS_Gladius"
ARROW = "ANVL_Arrow"
HORNET = "ANVL_Hornet_F7A_Mk2"
SUPER_HORNET = "ANVL_Hornet_F7CM_Mk2"
F8C = "ANVL_Lightning_F8C"
M80 = "ORIG_m80"
STALKER = "AEGS_Avenger_Stalker"
BUCCANEER = "DRAK_Buccaneer"
HURRICANE = "ANVL_Hurricane"
VANGUARD = "AEGS_Vanguard"
CORSAIR = "DRAK_Corsair"
CUTLASS = "DRAK_Cutlass_Black"
HAMMERHEAD = "AEGS_Hammerhead_GS"
PERSEUS = "RSI_Perseus"
FIREBIRD = "AEGS_Sabre_Firebird"
ECLIPSE = "AEGS_Eclipse"

MATCHUPS = [
    (GLADIUS, 1, GLADIUS, "stock"),
    (ARROW, 1, GLADIUS, "stock"),
    (ARROW, 2, GLADIUS, "stock"),
    (HORNET, 1, GLADIUS, "stock"),
    (SUPER_HORNET, 2, GLADIUS, "stock"),
    (F8C, 1, GLADIUS, "stock"),
    (M80, 1, GLADIUS, "stock"),
    (STALKER, 1, GLADIUS, "stock"),
    (BUCCANEER, 1, GLADIUS, "stock"),
    (VANGUARD, 1, GLADIUS, "stock"),
    (HURRICANE, 1, GLADIUS, "stock"),
    (HURRICANE, 2, GLADIUS, "stock"),
    (CORSAIR, 2, GLADIUS, "stock"),
    (CUTLASS, 2, GLADIUS, "stock"),
    (HAMMERHEAD, 1, GLADIUS, "stock"),
    (HAMMERHEAD, 3, GLADIUS, "stock"),
    (GLADIUS, 1, HAMMERHEAD, "stock"),
    (GLADIUS, 1, PERSEUS, "stock"),
    (PERSEUS, 3, GLADIUS, "stock"),
    (FIREBIRD, 1, GLADIUS, "stock"),
    (ECLIPSE, 1, GLADIUS, "stock"),
    (GLADIUS, 1, GLADIUS, "shop"),
    (FIREBIRD, 1, GLADIUS, "shop"),
    (PERSEUS, 3, GLADIUS, "shop"),
]
SCENARIOS = [
    (1, 1.0, [500, 2000]),
    (15, 1.0, [100, 3000]),
    (120, 1.0, [500, 1000]),
    (120, 0.35, [500, 1000]),
    (120, 0.0, [500, 1000]),
    (900, 1.0, [2000, 3000]),
]


def finite(value):
    return value if math.isfinite(value) else None


def spec(catalogue, build, people):
    key = build["ship"]["id"]
    return dict(ship=key, people=people, revision=catalogue.manifest["revision"],
                model_version=MODEL_VERSION, equipment=build["equipment"],
                pips=build["power"]["allocation"], mounts=build["mounts"],
                profile=build["scenario"]["power_profile"], fight_ports=build.get("fight_ports"),
                gun_ownership=ship_key(catalogue, key))


def workbench_fit(catalogue, equipment, key, people, mode):
    request = {"scope": "ship", "ship": key, "goal": "fitted_combat", "people": people,
               "upgrade": mode == "shop", "search": {**CONDITIONS, "equipment_mode": mode}}
    report = search_workbench(catalogue, request, component_market=equipment)
    selected = next(iter(report["results"]), None)
    if selected is not None:
        return selected, True, None
    # Preserve the exclusion and use the manual stock evaluator as a separate control.
    return (ShipModel(catalogue, catalogue.ships[key]).evaluate(full_flight_power=True),
            False, report["skipped"][0]["reason"])


def named_matrix(catalogue, equipment):
    rows, specs = [], {}
    for key, people, target, mode in MATCHUPS:
        build, eligible, excluded = workbench_fit(catalogue, equipment, key, people, mode)
        saved = spec(catalogue, build, people)
        specs[key, people, mode] = saved
        row = {"ship": key, "target": target, "role": build["ship"]["role"], "people": people,
               "mode": mode, "fitted": eligible, "fitted_exclusion": excluded,
               "reference_dps": build["metrics"][FINDER_METRIC],
               "shield_hp": build["metrics"]["shield_hp"], "shield_regen": build["metrics"]["shield_regen"],
               "fitted_crew": build.get("fitted_combat"), "ordnance": build["missiles"]["count"],
               "cost_auec": (build.get("shopping") or {}).get("total"), "runs": []}
        for duration, hit, ranges in SCENARIOS:
            request = {"builds": [saved], "stock_target": target, "ranges_m": ranges,
                       "scenario": {"duration": duration, "hit_fraction": hit}}
            report = compare_loadouts(catalogue, request, equipment=equipment)
            matchup = report["named_matchup"]
            result, = matchup["results"]
            outgoing, = report["results"]
            assert len(outgoing["timeline"]) == 31
            assert outgoing["timeline"][-1]["seconds"] == duration
            if result["status"] == "modeled":
                assert {(g["port"], g["id"]) for g in result["saved_guns"]} == {
                    (g["port"], g["id"]) for g in outgoing["weapons"]}
                if hit == 0:
                    assert all(all(r["saved"][k] is None for k in ("target_seconds", "attacker_seconds"))
                               for r in result["ranges"])
            run = {"seconds": duration, "hit": hit, "ranges_m": ranges,
                   "named_limit": matchup["time_limit_seconds"], "status": result["status"]}
            run.update({k: result[k] for k in ("reason", "ranges") if k in result})
            row["runs"].append(run)
            if "saved_guns" in result and "gun_ports" not in row:
                row["gun_ports"] = {k: {g["port"]: g["name"] for g in result[k]}
                                    for k in ("saved_guns", "stock_guns")}
                row["target_guns"] = len(matchup["target_guns"])
            if result["status"] == "modeled" and key == target == GLADIUS and mode == "stock":
                assert all(r["saved"] == r["stock"] and r["saved"]["target_seconds"] ==
                           r["saved"]["attacker_seconds"] for r in result["ranges"])
        rows.append(row)
    return rows, specs


def timeline_control(catalogue, equipment, specs):
    stock, upgraded = [specs[GLADIUS, 1, mode] for mode in ("stock", "shop")]
    results = {}
    for length in (1, 15, 120, 360):
        for hit in (1.0, 0.35, 0.0):
            request = {"builds": [stock, upgraded, stock], "target": stock,
                       "scenario": {"duration": length, "hit_fraction": hit}}
            report = compare_loadouts(catalogue, request, equipment=equipment)
            baseline, upgrade, duplicate = report["results"]
            assert baseline == duplicate
            assert report["target_defense"]["shield_hp"] == baseline["metrics"]["shield_hp"]
            assert report["destruction_seconds"] is report["disabled_seconds"] is None
            actual = [r["timeline"][-1] for r in (baseline, upgrade)]
            if hit != 1:
                for assumed, all_hits in zip(actual, results[length, 1.0]):
                    assert assumed["ammunition_remaining"] == all_hits["ammunition_remaining"]
                    assert all(math.isclose(damage, hit * all_hits["potential_damage"][kind])
                               for kind, damage in assumed["potential_damage"].items())
            results[length, hit] = actual
    return [{"seconds": length, "hit": hit, "stock": rows[0], "shop": rows[1]}
            for (length, hit), rows in results.items()]


def stealth_control(catalogue, equipment):
    model = ShipModel(catalogue, catalogue.ships[FIREBIRD])
    normal = model.evaluate(full_flight_power=True)
    pips = normal["power"]["allocation"]
    online = model.evaluate(profile=STEALTH_MODE, pips=pips)
    offline = model.evaluate(profile=STEALTH_MODE, pips={**pips, "weapons": 0})
    assert normal["equipment"] == online["equipment"] == offline["equipment"]
    request = {"builds": [spec(catalogue, b, 1) for b in (normal, online, offline)],
               "stock_target": GLADIUS, "ranges_m": [100, 500]}
    report = compare_loadouts(catalogue, request, equipment=equipment)
    rows = []
    for build, named, outgoing in zip((normal, online, offline), report["named_matchup"]["results"],
                                      report["results"]):
        rows.append({"profile": build["scenario"]["power_profile"], "em": build["metrics"]["em"],
                     "saved_weapon_pips": named["saved_power"]["weapons"],
                     "stock_weapon_pips": named["stock_power"]["weapons"], "ranges": named["ranges"],
                     "final": outgoing["timeline"][-1]})
    assert rows[-1]["final"]["ammunition_remaining"] and not any(rows[-1]["final"]["potential_damage"].values())
    return rows


def station_differences(catalogue, measure):
    total, diffs = 0, []
    for key in measure.S:
        ship = catalogue.ships[key]
        for people in (1, 2, 3):
            fitted, occupied = crew_model(catalogue, ship, people)
            older = fighting_stations(ShipModel(catalogue, ship), measure, people - 1, {})
            fports = set(fitted.fight_ports) if fitted.fight_ports is not None else fitted.pilot_ports
            oports = set(older.fight_ports) if older.fight_ports is not None else older.pilot_ports
            total += 1
            if fports != oports:
                diffs.append({"ship": key, "people": people, "rated_crew": ship["Crew"],
                              "fitted_gunners": occupied, "fitted": sorted(fports), "older": sorted(oports)})
    return {"compared": total, "different": len(diffs), "differences": diffs}


def field_audit(measure):
    keys, _, _ = measure.field()
    stock = {key: measure.fit(measure.S[key]) for key in keys}
    both_win, largest_error = [], 0
    for a, b in combinations(keys, 2):
        first, second = measure.S[a], measure.S[b]
        left = fight.duel(first, stock[a], second, stock[b])
        right = fight.duel(second, stock[b], first, stock[a])
        largest_error = max(largest_error, abs(left * right - 1))
        if left > 1 and right > 1 or left < 1 and right < 1:
            both_win.append({"ships": [a, b], "leads": [left, right],
                             "boost_m_s": [first["boost"], second["boost"]]})
    first, second = measure.S[GLADIUS], measure.S[F8C]
    lead, choice, best, worst, ranges = fight.duel(first, stock[GLADIUS], second, stock[F8C], detail=True)
    profile = {"lead": lead, "choice": choice, "boost_m_s": [first["boost"], second["boost"]],
               "ranges": [[r, finite(t_a), finite(t_b), rlead] for r, t_a, t_b, rlead in ranges],
               "best_range": best[0], "worst_range": worst[0],
               "hits_at_500m": [[fight.lands(first, gun, second, 500, fight.P["dodge"]) for gun in stock[GLADIUS]],
                               [fight.lands(second, gun, first, 500, fight.P["dodge"]) for gun in stock[F8C]]]}
    return {"field_fighters": len(keys), "pairs": len(keys) * (len(keys) - 1) // 2,
            "largest_reciprocity_error": largest_error, "double_outcomes": both_win, "gladius_vs_f8c": profile}


def contract_audit(catalogue, equipment, measure):
    outcomes = {}
    for key, people in [(ARROW, 1), (GLADIUS, 1), (F8C, 1), (VANGUARD, 1),
                        (FIREBIRD, 1), (HURRICANE, 2), (HAMMERHEAD, 3), (PERSEUS, 3)]:
        ship = measure.S[key]
        fit = fighting_stations(ShipModel(catalogue, catalogue.ships[key]), measure, people - 1, {})
        build = fit.evaluate(full_flight_power=True)
        guns = measure.fit(ship, friends=people - 1)
        opponent = "big" if key == F8C else "any"
        result = score_build(catalogue, equipment, build, {"opponent": opponent, "people": people})
        details = []
        for band in ("small", "big"):
            for target, escort, count in measure.contracts(band):
                seconds, detail = measure.contract_time(ship, guns, target, escort, count, detail=True)
                details.append({"band": band, "target": target, "escort": escort, "count": count,
                                "seconds": finite(seconds), **detail})
        outcomes[key] = {"people": people, "exact_fit_outcome": result, "stock_diagnostics": details}
        if result and result.get("big_contracts"):
            outcomes[key]["big_summary"] = fight.bounty_result(
                "big", result["big_contracts"], result["big_seconds"], result, stock=True)
    return outcomes


def audit(folder):
    catalogue, equipment = Catalogue(folder), read_equipment(folder)
    has_bank = read_fight(folder, catalogue, equipment) is not None
    measure, *_ = context(catalogue, equipment)
    matrix, specs = named_matrix(catalogue, equipment)
    malformed = {"builds": [specs[GLADIUS, 1, "stock"]], "stock_target": GLADIUS, "ranges_m": [500, 500]}
    try:
        compare_loadouts(catalogue, malformed, equipment=equipment)
    except ValueError as error:
        invalid_range = str(error)
    else:
        raise AssertionError("Duplicate ranges accepted")
    manifest = catalogue.manifest
    return {"snapshot": {k: manifest.get(k) for k in ("game_version", "revision", "source_revision", "model_version")},
            "reviewed_source_revision": catalogue.reviewed_source_revision,
            "runtime_model_version": MODEL_VERSION, "accepted_fight_bank": has_bank,
            "medium_armor_reference": catalogue.reference_targets["medium"], "invalid_range": invalid_range,
            "named_matrix": matrix, "timeline_control": timeline_control(catalogue, equipment, specs),
            "stealth_control": stealth_control(catalogue, equipment),
            "station_differences": station_differences(catalogue, measure), "legacy_field": field_audit(measure),
            "legacy_contracts": contract_audit(catalogue, equipment, measure)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    print(json.dumps(audit(parser.parse_args().data), indent=2, allow_nan=False))
