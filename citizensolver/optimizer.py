"""Bounded, deterministic beam search; never claims a global optimum."""
from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass, field
from functools import cache

from .catalogue import display_name, kind
from .combat import FINDER_METRIC
from .engine import STEALTH_MODE, ModelError, ShipModel, validate_component
from .equipment import offers_for, parts_to_buy, reported_unit_price
from .validation import combat_hold

GOALS = ("damage", "burst", "alpha", "stealth", "balanced", "pve", "pvp", "shields", "shield_regen", "handling", "speed", "scm_speed", "custom", "fitted_combat")
PRIORITIES = {"firepower": ("reference_duration_dps", 1500), "shields": ("shield_hp", 10000),
              "stealth": ("signature", 10000), "handling": ("maneuverability_score", 1),
              "speed": ("max_speed", 1000), "hull": ("hull_hp", 20000),
              "armor": ("armor_hp", 10000), "cargo": ("cargo_scu", 100)}


@dataclass(frozen=True)
class Search:
    goal: str = "balanced"
    duration: float = 120
    beam: int = 6
    passes: int = 2
    limit: int = 5
    damage_floor: float = 0.9
    min_shield: float = 0
    min_dps: float = 0
    min_pitch: float = 0
    min_yaw: float = 0
    min_range: float = 0
    min_velocity: float = 0
    max_em: float | None = None
    max_ir: float | None = None
    max_evaluations: int = 15000
    weights: dict = field(default_factory=lambda: {"firepower": 50, "stealth": 50})
    equipment_mode: str = "best"
    locks: dict = field(default_factory=dict)
    seed_swaps: dict = field(default_factory=dict)
    mounts: dict = field(default_factory=dict)
    full_flight_power: bool = False
    allow_scatterguns: bool = False

    def __post_init__(self):
        if type(self.allow_scatterguns) is not bool:
            raise ValueError("allow_scatterguns must be a boolean")
        if type(self.full_flight_power) is not bool:
            raise ValueError("full_flight_power must be a boolean")
        if self.equipment_mode not in {"best", "shop", "stock"}:
            raise ValueError("Equipment mode must be best, shop or stock")
        for choices in (self.locks, self.seed_swaps, self.mounts):
            if not isinstance(choices, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in choices.items()):
                raise ValueError("Equipment choices must map port ids to component ids")
        if self.goal not in GOALS:
            raise ValueError(f"Goal must be one of {GOALS}")
        for name, low, high in (("beam", 3, 24), ("passes", 1, 4), ("limit", 1, 50), ("max_evaluations", 10, 100000)):
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"{name} must be an integer in {low}..{high}")
        for name in ("duration", "damage_floor", "min_shield", "min_dps", "min_pitch", "min_yaw", "min_range", "min_velocity", "max_em", "max_ir"):
            value = getattr(self, name)
            if value is not None and (type(value) not in (int, float) or not math.isfinite(value) or value < 0):
                raise ValueError(f"{name} must be a finite, nonnegative number")
        if not 1 <= self.duration <= 3600 or not 0 <= self.damage_floor <= 1:
            raise ValueError("Duration must be 1..3600 seconds and damage_floor 0..1")
        if (not isinstance(self.weights, dict) or not self.weights or set(self.weights) - PRIORITIES.keys()
            or any(type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 100 for v in self.weights.values())
            or not math.isclose(sum(self.weights.values()), 100, abs_tol=1e-6)):
            raise ValueError("Priority percentages must total 100")


def score(metrics, goal, weights=None):
    if goal == "fitted_combat":
        return metrics.get(FINDER_METRIC) or 0
    dps = metrics.get("reference_duration_dps") or 0
    signature = metrics.get("signature")
    signature = signature if signature is not None else math.inf
    if goal == "custom":
        return sum(weight / 100 * utility(metrics, key) for key, weight in weights.items() if weight)
    if goal == "damage":
        return metrics.get("reference_sustained_dps") or 0
    if goal == "burst":
        return metrics.get("reference_burst_dps") or 0
    if goal == "alpha":
        return metrics.get("reference_alpha") or 0
    if goal == "stealth":
        return -signature
    if goal == "shields":
        return metrics["shield_hp"]
    if goal == "shield_regen":
        return metrics["shield_regen"]
    if goal == "handling":
        return metrics.get("maneuverability_score") or 0
    if goal in {"speed", "scm_speed"}:
        return metrics["max_speed" if goal == "speed" else "scm_speed"] or 0
    if goal == "pvp":
        # Bounded utility terms keep handling dominant regardless of raw stat scale.
        handling = metrics.get("maneuverability_score") or 0
        damage = dps / (dps + 1500)
        shield = metrics["shield_hp"] / (metrics["shield_hp"] + 5000)
        return .75 * handling + .20 * damage + .05 * shield
    if goal == "pve":
        # Explicit fixed units prevent the cohort changing the meaning of the score.
        return .7 * dps / 1000 + .25 * metrics["shield_hp"] / 10000 + .05 * (metrics.get("maneuverability_score") or 0)
    return dps / (1 + signature / 10000)


def utility(metrics, key):
    metric, scale = PRIORITIES[key]
    value = metrics.get(metric)
    if value is None or value < 0:
        return 0
    if key == "handling":
        return value
    return scale / (scale + value) if key == "stealth" else value / (scale + value)


def known_priorities(metrics, weights):
    for key, weight in weights.items():
        if not weight:
            continue
        required = (PRIORITIES[key][0],)
        if any(metrics.get(k) is None for k in required):
            return False
    return True


def meets(metrics, request):
    dps = metrics.get(FINDER_METRIC if request.goal == 'fitted_combat' else 'reference_duration_dps')
    return (metrics["shield_hp"] >= request.min_shield and (not request.min_dps or dps is not None and dps >= request.min_dps)
            and (metrics["pitch"] or 0) >= request.min_pitch and (metrics["yaw"] or 0) >= request.min_yaw
            and (not request.min_range or metrics['minimum_weapon_range'] is not None and metrics["minimum_weapon_range"] >= request.min_range)
            and (not request.min_velocity or metrics['minimum_projectile_speed'] is not None and metrics["minimum_projectile_speed"] >= request.min_velocity)
            and (request.max_em is None or metrics['em'] is not None and metrics["em"] <= request.max_em)
            and (request.max_ir is None or metrics["ir"] is not None and metrics["ir"] <= request.max_ir))


def dominates(a, b):
    """Trade-offs among finite-duration damage, EM, IR and shield HP."""
    def vector(m):
        return (m.get("reference_duration_dps") or 0, -(m['em'] if m['em'] is not None else math.inf), -(m["ir"] if m["ir"] is not None else math.inf), m["shield_hp"])
    va, vb = vector(a), vector(b)
    return all(x >= y for x, y in zip(va, vb)) and any(x > y for x, y in zip(va, vb))


def require_optimization_power(pips, profile=None):
    if profile == STEALTH_MODE or isinstance(pips, dict) and 0 in pips.values():
        raise ValueError("Restore ordinary power before searching for upgrades from a Stealth mode fit.")


def optimize(catalogue, ship, request=None, component_market=None, *, purchase=False,
             model=None, base_swaps=None, base_pips=None, max_parts_auec=None):
    request = request or Search()
    require_optimization_power(base_pips)
    if (request.goal in {'damage', 'burst', 'alpha', 'pve', 'pvp', 'balanced', 'stealth', 'fitted_combat'}
            or request.goal == 'custom' and request.weights.get('firepower', 0)
            or request.min_dps or request.min_range or request.min_velocity):
        if reason := combat_hold(catalogue, ship['ClassName']):
            raise ModelError(reason)
    started = time.monotonic()
    model = model if model is not None else ShipModel(catalogue, ship, request.mounts)
    owned = {**model.stock, **(base_swaps or {})}
    component_market = component_market or {"items": {}}
    if request.equipment_mode == "shop" and not component_market.get("downloaded_at"):
        raise ValueError("Refresh component shops before choosing shop-listed upgrades")
    seed = {**request.seed_swaps, **request.locks}
    model.selection(seed)  # Reject incompatible, unknown or unmodeled locks before searching.
    def scattergun(name):
        modes = (catalogue.items[name].get("Weapon") or {}).get("Modes") or [{}]
        return (modes[0].get("PelletsPerShot") or 1) > 1
    def allowed(port, name):
        return (request.equipment_mode == "best" or name in (model.stock.get(port), owned.get(port))
                or request.equipment_mode == 'shop' and bool(offers_for(catalogue.items[name], component_market)))
    for port, name in seed.items():
        if not allowed(port, name):
            raise ValueError(f"No recorded NPC seller for {display_name(catalogue.items[name])}; use best-compatible mode to keep it")
    variables = [(port, tuple(name for name in choices if allowed(port, name) and (request.allow_scatterguns or not scattergun(name))))
                 for port, choices in model.variables if port not in request.locks]
    if request.goal in {"damage", "burst", "alpha", "pve", "pvp", "balanced"} and not model.pilot_ports:
        raise ModelError("No verified pilot-controlled guns for this combat objective")
    baseline, baseline_unavailable = None, None
    try:
        baseline = model.evaluate(base_swaps, pips=base_pips, duration=request.duration, full_flight_power=request.full_flight_power)
    except ModelError as exc:
        baseline_unavailable = str(exc)
    keep_baseline = (purchase and baseline and (request.goal == 'fitted_combat' or base_swaps is not None)
                     and all(baseline['equipment'].get(port) == item for port, item in request.locks.items())
                     and (request.allow_scatterguns or all(w['pellets_per_shot'] <= 1 or w['port'] in request.locks
                                                         for w in baseline['weapons'])))
    evaluation_limit = request.max_evaluations
    if max_parts_auec is not None and keep_baseline:
        evaluation_limit -= 1
    # Repair unsupported untouched stock before exploring single dimensions.
    # A supplied seed or lock is intentional and must never be silently replaced.
    choices_by_port = dict(variables)
    for port, item in model.selection(seed).items():
        try:
            validate_component(item)
        except ModelError:
            if port in seed or not choices_by_port.get(port):
                raise
            seed[port] = choices_by_port[port][0]
    # Replace unlocked scattergun stock/seeds for automatic searches only.
    # Manual evaluation/replay and explicit locks remain available.
    if not request.allow_scatterguns:
        for port, item in model.selection(seed).items():
            if scattergun(item["ClassName"]) and port not in request.locks:
                choices = choices_by_port.get(port, ())
                if choices:
                    seed[port] = choices[0]
    archive = {}
    errors = dict(model.excluded)
    exhausted = False
    prices = {}

    @cache
    def cost_for(swaps_key):
        swaps = dict(swaps_key)
        parts = (parts_to_buy(swaps, {}) if base_swaps is None
                 else parts_to_buy({**model.stock, **swaps}, owned))
        cost = 0
        for name, quantity in parts.items():
            if name not in prices:
                prices[name] = reported_unit_price(offers_for(catalogue.items[name], component_market))
            if prices[name] is None:
                return math.inf
            cost += prices[name] * quantity
        return cost

    def purchase_cost(state):
        return cost_for(state['key'][0])

    def affordable(state):
        return max_parts_auec is None or purchase_cost(state) <= max_parts_auec

    def changed_swaps(swaps):
        return {port: name for port, name in swaps.items() if name != model.stock.get(port)}

    def evaluate(swaps):
        nonlocal exhausted
        states = []
        if not request.allow_scatterguns and any(scattergun(i["ClassName"]) and p not in request.locks
                                                for p, i in model.selection(swaps).items()):
            return states
        swaps = changed_swaps(swaps)
        signature = tuple(sorted(swaps.items()))
        for profile in ("damage", "balanced", "stealth"):
            key = (signature, profile)
            if key not in archive:
                if len(archive) >= evaluation_limit:
                    exhausted = True
                    break
                try:
                    result = model.evaluate(swaps, profile=profile, duration=request.duration, full_flight_power=request.full_flight_power)
                except ModelError as exc:
                    errors[str(signature)] = str(exc)
                    continue
                archive[key] = {"swaps": swaps, "profile": profile, "metrics": result["metrics"],
                                "feasible": result["feasible"], "key": key}
            states.append(archive[key])
        return states

    def beam_from(states):
        unique = {s["key"]: s for s in states}
        pool = list(unique.values())
        chosen = []
        # Keep damage and signature extremes alive even while searching for a compromise.
        goals = [request.goal, "damage", "stealth"]
        lists = [sorted(pool, key=lambda s: (s["feasible"], affordable(s), meets(s["metrics"], request), score(s["metrics"], g, request.weights)), reverse=True)
                 for g in goals]
        seen = set()
        index = 0
        while len(chosen) < request.beam and any(index < len(rows) for rows in lists):
            for rows in lists:
                if index < len(rows):
                    state = rows[index]
                    equipment = state["key"][0]
                    if equipment not in seen:
                        chosen.append(state)
                        seen.add(equipment)
                        if len(chosen) == request.beam:
                            break
            index += 1
        return chosen

    initial = evaluate(seed)
    if purchase:
        # Include isolated changes so the best shield or gun can stand on its own
        # even if the beam keeps a more expensive combination for its other stats.
        upgrade_seed = {**baseline['swaps'], **request.locks} if max_parts_auec is not None and baseline else seed
        if upgrade_seed != seed:
            initial.extend(evaluate(upgrade_seed))
        relevant = {'shields':'Shield', 'shield_regen':'Shield', 'damage':'WeaponGun',
                    'burst':'WeaponGun', 'alpha':'WeaponGun'}.get(request.goal)
        for port, choices in variables:
            if relevant and kind(model.active[port]) != relevant:
                continue
            for choice in choices:
                states = evaluate({**upgrade_seed, port:choice})
                if max_parts_auec is not None:
                    initial.extend(states)
                if exhausted:
                    break
            if exhausted:
                break
    beam = beam_from(initial)
    # First pass changes interchangeable slots together. Under a budget, also
    # try each affordable quantity in slot order without enumerating permutations.
    groups = {}
    for port, choices in variables:
        groups.setdefault(choices, []).append(port)
    completed_passes = 0
    for pass_index in range(request.passes):
        dimensions = [(ports, choices) for choices, ports in groups.items()] if pass_index == 0 else [([port], choices) for port, choices in variables]
        for ports, choices in dimensions:
            candidates = list(beam)
            quantities = (len(ports),) if max_parts_auec is None else range(1, len(ports) + 1)
            for state in beam:
                for choice in choices:
                    for quantity in quantities:
                        swaps = {**state["swaps"], **dict.fromkeys(ports[:quantity], choice)}
                        if max_parts_auec is not None and quantity < len(ports):
                            signature = tuple(sorted(changed_swaps(swaps).items()))
                            if cost_for(signature) > max_parts_auec:
                                continue
                        candidates.extend(evaluate(swaps))
                        if exhausted:
                            break
                    if exhausted:
                        break
                if exhausted:
                    break
            beam = beam_from(candidates)
            if exhausted:
                break
        if exhausted:
            break
        completed_passes += 1
    if keep_baseline:
        key = (tuple(sorted(baseline['swaps'].items())), 'starting')
        archive[key] = {'swaps': baseline['swaps'], 'profile': 'starting', 'metrics': baseline['metrics'],
                        'feasible': baseline['feasible'], 'key': key}
    selected, best_damage = select_results((state for state in archive.values() if affordable(state)), request,
        lambda state: baseline.copy() if state['profile']=='starting' else model.evaluate(
        state["swaps"], profile=state["profile"], duration=request.duration, full_flight_power=request.full_flight_power),
        purchase_cost=purchase_cost if purchase else None, baseline=baseline if purchase else None)
    if base_swaps is not None:
        for result in selected:
            result['parts_owned'] = owned
    return {"request": asdict(request), "baseline": baseline, "baseline_unavailable": baseline_unavailable, "results": selected,
            "search": {"algorithm": "deterministic beam, grouped then individual slots; three power profiles",
                       "globally_optimal": False, "evaluations": len(archive),
                       "completed_passes": completed_passes, "evaluation_limit_reached": exhausted,
                       "seconds": time.monotonic() - started,
                       "best_feasible_reference_duration_dps_found": best_damage,
                       "scattergun_policy": "Allowed: all pellets assumed to hit" if request.allow_scatterguns else "Excluded from automatic replacements; explicit locks are honored",
                       "excluded_components": errors,
                       "scope": "Installed pilot guns, shields, power plants, coolers, radar and flight blades. Verified mount configuration is retained; other equipment stays stock."},
            "message": "Candidates found" if selected else (
                "No feasible build meets these limits within the parts budget using recorded prices."
                if max_parts_auec is not None else "No modeled feasible build satisfies the constraints, scattergun policy and required reference damage")}


def select_results(states, request, evaluate, *, purchase_cost=None, baseline=None):
    """Shared final candidate selection for live searches and bank parity checks."""
    feasible = [s for s in states if s["feasible"] and meets(s["metrics"], request)]
    if request.goal == "custom":
        feasible = [s for s in feasible if known_priorities(s["metrics"], request.weights)]
    required = {"handling": "maneuverability_score", "pvp": "maneuverability_score", "speed": "max_speed", "scm_speed": "scm_speed", "stealth": "signature", "balanced": "signature"}.get(request.goal)
    if required:
        feasible = [s for s in feasible if s["metrics"].get(required) is not None
                    and (request.goal != "handling" or s["metrics"].get("yaw") is not None)]
    needs_firepower = request.goal in {"damage", "burst", "alpha", "pve", "pvp", "balanced", "stealth"}
    if needs_firepower:
        feasible = [s for s in feasible if s["metrics"].get("reference_duration_dps") is not None]
    if request.goal == 'fitted_combat':
        feasible = [s for s in feasible if (s["metrics"].get(FINDER_METRIC) or 0) > 0]
    best_damage = max((s["metrics"].get("reference_duration_dps") or 0 for s in feasible), default=0)
    if request.goal in {"stealth", "balanced"}:
        feasible = [s for s in feasible if s["metrics"]["reference_duration_dps"] >= request.damage_floor * best_damage - 1e-8]
    ranked = sorted(feasible, key=lambda s: (score(s["metrics"], request.goal, request.weights),
                    0 if request.goal == 'fitted_combat' else (s["metrics"].get("reference_duration_dps") or 0)), reverse=True)
    labels = {}
    baseline_score = None
    if purchase_cost and ranked:
        best = ranked[0]
        highest = score(best['metrics'], request.goal, request.weights)
        if baseline and baseline['feasible']:
            baseline_score = score(baseline['metrics'], request.goal, request.weights)
        improves_stock = baseline_score is None or highest > baseline_score + 1e-8
        mixed = request.goal in {'balanced', 'custom', 'pve', 'pvp'}
        lowest = min((s for s in ranked if math.isclose(score(s['metrics'], request.goal, request.weights),
                                                       highest, rel_tol=0, abs_tol=1e-8)), key=purchase_cost)
        if math.isfinite(purchase_cost(lowest)):
            if not improves_stock:
                labels[lowest['key']] = ('No gain over stock found for this goal' if purchase_cost(lowest) == 0
                                          else 'Meets the search requirements with no gain in this goal')
            else:
                labels[lowest['key']] = ('Lowest complete parts cost found at this score' if mixed
                                          else 'Lowest complete parts cost found for this benefit')
            ranked = [lowest]
            if improves_stock and request.limit > 1 and best is not lowest:
                ranked.append(best)
                labels[best['key']] = 'Optional extras at the same score' if mixed else 'Optional extras for the same main benefit'
        else:
            ranked = [best]
    selected = []
    seen_results = set()
    seen_metrics = set()
    for state in ranked:
        result = evaluate(state)
        # Profiles producing identical equipment and pips are the same build.
        identity = (tuple(sorted(result["equipment"].items())), tuple(sorted(result["power"]["allocation"].items())))
        # Stat-identical alternatives obscure the trade-offs; keep one exact fit.
        metric_identity = tuple((k, round(v, 6) if v is not None else None) for k, v in sorted(result["metrics"].items()))
        if identity in seen_results or metric_identity in seen_metrics:
            continue
        seen_results.add(identity)
        seen_metrics.add(metric_identity)
        result["score"] = score(result["metrics"], request.goal, request.weights)
        if request.goal == "custom":
            result["priority_scores"] = {k: utility(result["metrics"], k) * 100 for k, w in request.weights.items() if w}
        result["nondominated_in_searched_candidates"] = not any(dominates(s["metrics"], state["metrics"]) for s in feasible)
        if labels and state['key'] in labels:
            result['upgrade_offer'] = labels[state['key']]
            result['upgrade_improves_stock'] = improves_stock
            if baseline_score is not None and math.isfinite(baseline_score):
                result['upgrade_baseline_score'] = baseline_score
        selected.append(result)
        if len(selected) == request.limit:
            break
    return selected, best_damage


def compare(catalogue, role="Medium Fighter", request=None, ship_ids=None):
    request = request or Search(goal="pve")
    ids = ship_ids or [s["id"] for s in catalogue.list_ships(role)]
    results, skipped = [], []
    for ship_id in ids:
        try:
            report = optimize(catalogue, catalogue.ship(ship_id), request)
            results.extend(report["results"][:1])
            if not report["results"]:
                skipped.append({"ship": ship_id, "reason": report["message"]})
        except ModelError as exc:
            skipped.append({"ship": ship_id, "reason": str(exc)})
    results.sort(key=lambda r: r["score"], reverse=True)
    return {"request": asdict(request), "role": role, "results": results[:request.limit],
            "ships_considered": len(ids), "skipped": skipped, "globally_optimal": False,
            "data": catalogue.manifest}
