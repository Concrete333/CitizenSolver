"""Bounded, deterministic beam search; never claims a global optimum."""
from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass, field
from functools import cache
from itertools import product

from .catalogue import display_name, kind
from .combat import FINDER_METRIC
from .engine import STEALTH_MODE, ModelError, ShipModel, network, number, validate_component
from .equipment import offers_for, parts_to_buy, reported_unit_price
from .validation import combat_hold

GOALS = ("damage", "burst", "alpha", "stealth", "balanced", "pve", "pvp", "shields", "shield_regen", "handling", "speed", "scm_speed", "custom", "fitted_combat")
PRIORITIES = {"firepower": ("reference_duration_dps", 1500), "shields": ("shield_hp", 10000),
              "stealth": ("signature", 10000), "handling": ("maneuverability_score", 1),
              "speed": ("max_speed", 1000), "hull": ("hull_hp", 20000),
              "armor": ("armor_hp", 10000), "cargo": ("cargo_scu", 100)}


POWER_POLICIES = ("damage", "balanced", "stealth")
SHIELD_PLAN_LIMIT = 12000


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


def full_flight(result):
    pips, bounds = result["power"]["allocation"], result["power"]["bounds"]
    return all(pips[row["port"]] == bounds[row["port"]][1] for row in result["loadout"]
               if row["type"] == "FlightController" and row["port"] in bounds)


def shield_choices_only(request):
    return (request.goal == "shields" and not any((request.min_dps, request.min_pitch, request.min_yaw,
            request.min_range, request.min_velocity)) and request.max_em is None and request.max_ir is None)


def shield_ratings(item):
    # A powered fraction is at most one. A registered range can multiply it.
    regen_cap = max((number(row["Modifier"], 1) for state in network(item).get("States", [])
                     if state.get("Name") == "Online" for row in state.get("PowerRanges", [])
                     if row.get("RegisterRange")), default=1)
    shield = item["Shield"]
    return shield["MaxShieldHealth"], shield["MaxShieldRegen"] * max(1, regen_cap)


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
    seed = {**(base_swaps or {}), **request.seed_swaps, **request.locks} if purchase else {**request.seed_swaps, **request.locks}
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
    # With no owned alternatives, stock has one equipment set and only power varies.
    stock_only = request.equipment_mode == 'stock' and not base_swaps
    variables = []
    if not stock_only:
        variables = [(port, tuple(name for name in choices if allowed(port, name)
                                  and (request.allow_scatterguns or not scattergun(name))))
                     for port, choices in model.variables if port not in request.locks]
    if request.goal in {"damage", "burst", "alpha", "pve", "pvp", "balanced"} and not model.pilot_ports:
        raise ModelError("No verified pilot-controlled guns for this combat objective")
    engine_calls = 0

    def measure(swaps, **power):
        nonlocal engine_calls
        engine_calls += 1
        return model.evaluate(swaps, duration=request.duration, full_flight_power=request.full_flight_power, **power)

    baseline, baseline_unavailable = None, None
    try:
        baseline = measure(base_swaps, pips=base_pips)
    except ModelError as exc:
        baseline_unavailable = str(exc)
    keep_baseline = (purchase and baseline and (request.goal == 'fitted_combat' or base_swaps is not None)
                     and (not request.full_flight_power or full_flight(baseline))
                     and all(baseline['equipment'].get(port) == item for port, item in request.locks.items())
                     and (request.allow_scatterguns or all(w['pellets_per_shot'] <= 1 or w['port'] in request.locks
                                                         for w in baseline['weapons'])))
    evaluation_limit = request.max_evaluations
    if keep_baseline:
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
    failures = set()
    evaluated_fits = {}
    errors = {} if stock_only else dict(model.excluded)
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

    def evaluate_power(swaps, signature, policy, pips=None, *, retain=False):
        nonlocal exhausted
        key = (signature, policy if pips is None else tuple(sorted(pips.items())))
        if key in failures:
            return None
        if key not in archive:
            if len(archive) + len(failures) >= evaluation_limit:
                exhausted = True
                return None
            try:
                if stock_only and baseline and base_pips is None and policy == 'damage' and pips is None:
                    result = baseline.copy()
                else:
                    result = measure(swaps, profile=policy, pips=pips)
            except ModelError as exc:
                errors[str(signature)] = str(exc)
                failures.add(key)
                return None
            archive[key] = {"swaps": swaps, "profile": policy, "pips": pips, "metrics": result["metrics"],
                            "feasible": result["feasible"] and (not request.full_flight_power or full_flight(result)),
                            "key": key}
            if retain and len(evaluated_fits) < 96:
                evaluated_fits[key] = result
        return archive[key]

    def evaluate(swaps, *, retain=False):
        states = []
        if not request.allow_scatterguns and any(scattergun(i["ClassName"]) and p not in request.locks
                                                for p, i in model.selection(swaps).items()):
            return states
        swaps = changed_swaps(swaps)
        signature = tuple(sorted(swaps.items()))
        for profile in POWER_POLICIES:
            if state := evaluate_power(swaps, signature, profile, retain=retain):
                states.append(state)
            if exhausted:
                break
        return states

    def isolated_shields():
        """Prove the HP and cost result before skipping supporting subsystems."""
        fixed = {port: name for port, name in seed.items() if kind(catalogue.items[name]) != "Shield"}
        if cost_for(tuple(sorted(changed_swaps(fixed).items()))) != 0:
            return False, 0
        sockets = []
        for port, item in model.selection(seed).items():
            if kind(item) == "Shield":
                sockets.append([(port, name, *shield_ratings(catalogue.items[name]))
                                for name in dict.fromkeys((item["ClassName"], *choices_by_port.get(port, ())))])
        count = math.prod(map(len, sockets))
        if count > SHIELD_PLAN_LIMIT:
            return False, count
        plans = []
        for choices in product(*sockets):
            hp = float(model.spare_shield_hp)
            for choice in choices:
                hp += choice[2]
            if hp < request.min_shield:
                continue
            swaps = {**fixed, **{port: name for port, name, *_ in choices}}
            cost = cost_for(tuple(sorted(changed_swaps(swaps).items())))
            if max_parts_auec is None or cost <= max_parts_auec:
                plans.append((hp, cost, sum(choice[3] for choice in choices), swaps))
        plans.sort(key=lambda plan: (-plan[0], plan[1], -plan[2]))
        if not plans:
            return False, count

        # A cheaper top-capacity fit might need power or cooling changes. If
        # none of the cheapest fits works as installed, the beam still gets to try.
        hp, cost = plans[0][:2]
        base_hp = baseline["metrics"]["shield_hp"] if baseline and baseline["feasible"] else -math.inf
        alternatives = request.limit > 1 and hp > base_hp and math.isfinite(cost)
        best_regen = None
        for health, price, recharge, swaps in plans:
            if health != hp:
                break
            if price != cost and best_regen is None:
                return False, count
            if price != cost and (not alternatives or not math.isfinite(price) or recharge <= best_regen):
                continue
            for state in evaluate(swaps, retain=True):
                if state["feasible"] and state["metrics"]["shield_hp"] == hp:
                    regen = state["metrics"]["shield_regen"]
                    best_regen = regen if best_regen is None else max(best_regen, regen)
            if exhausted:
                return False, count
        if best_regen is None:
            return False, count

        # Keep one cheaper improvement if stock/owned shields can be upgraded
        # in steps. Once a feasible HP tier is found, lower tiers cannot beat it.
        if alternatives and base_hp >= 0:
            cheaper_rank = None
            for health, price, _, swaps in plans:
                if not base_hp < health < hp or price >= cost:
                    continue
                if cheaper_rank and (health, -price) < cheaper_rank:
                    break
                if any(s["feasible"] and s["metrics"]["shield_hp"] == health for s in evaluate(swaps, retain=True)):
                    cheaper_rank = (health, -price)
                if exhausted:
                    break
        return True, count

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

    isolated, shield_plans = False, 0
    if purchase and shield_choices_only(request):
        isolated, shield_plans = isolated_shields()
    completed_passes = 0
    adjacent_checks = 0

    def adjacent_weapon(state):
        nonlocal adjacent_checks
        items = model.selection(state["swaps"])
        bounds = model.bounds(items)
        if "weapons" not in bounds:
            return None
        pips = model.allocate(items, "stealth", request.full_flight_power)
        pips["weapons"] += 1
        if not all(lo <= pips[port] <= hi for port, (lo, hi) in bounds.items()):
            return None
        before = engine_calls
        neighbor = evaluate_power(state["swaps"], state["key"][0], "stealth", pips)
        adjacent_checks += engine_calls - before
        return neighbor

    if not isolated:
        initial = evaluate(seed, retain=stock_only)
        competing_limits = request.min_dps and (request.max_em is not None or request.max_ir is not None)
        # An extra weapon pip in the low-signature policy can restore damage
        # without adding components. Seed the beam with this state when viable.
        if competing_limits and initial and not exhausted and affordable(initial[0]):
            if neighbor := adjacent_weapon(initial[0]):
                initial.append(neighbor)
        if purchase:
            # Keep a one-part option even if the beam favors a larger package.
            relevant = {'shields':'Shield', 'shield_regen':'Shield', 'damage':'WeaponGun',
                        'burst':'WeaponGun', 'alpha':'WeaponGun', 'handling':'FlightController'}.get(request.goal)
            for port, choices in variables:
                if relevant and kind(model.active[port]) != relevant:
                    continue
                for choice in choices:
                    states = evaluate({**seed, port:choice})
                    if max_parts_auec is not None:
                        initial.extend(states)
                    if exhausted:
                        break
                if exhausted:
                    break
        beam = beam_from(initial)
        # First pass changes interchangeable slots together. Under a budget,
        # try each affordable quantity without enumerating slot permutations.
        groups = {}
        for port, choices in variables:
            groups.setdefault(choices, []).append(port)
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
        if competing_limits:
            for state in beam:
                if not exhausted and affordable(state):
                    adjacent_weapon(state)
    if keep_baseline:
        key = (tuple(sorted(baseline['swaps'].items())), 'starting')
        archive[key] = {'swaps': baseline['swaps'], 'profile': 'starting', 'metrics': baseline['metrics'],
                        'feasible': baseline['feasible'], 'key': key}
    def replay(state):
        if state["profile"] == "starting":
            return baseline.copy()
        return evaluated_fits.get(state["key"]) or measure(state["swaps"], profile=state["profile"], pips=state["pips"])

    selected, best_damage = select_results((state for state in archive.values() if affordable(state)), request, replay,
        purchase_cost=purchase_cost if purchase else None, baseline=baseline if purchase else None)
    if base_swaps is not None:
        for result in selected:
            result['parts_owned'] = owned
    signature_needed = (request.goal in {"stealth", "balanced"} or
                        request.goal == "custom" and request.weights.get("stealth"))
    empty_message = "No modeled feasible build meets these limits under the tested power allocations."
    if signature_needed and baseline and any(axis is None for axis in baseline["stealth"]["axes"].values()):
        empty_message = "The signature proxy needs hull cross-section on all three axes. A passive estimate may be available in Finder."
    elif signature_needed and archive and all(state["metrics"]["signature"] is None for state in archive.values()):
        empty_message = "The signature proxy needs modeled EM and IR. At least one emission input is missing."
    elif max_parts_auec is not None:
        empty_message = "No feasible build meets these limits within the parts budget using recorded prices."
    return {"request": asdict(request), "baseline": baseline, "baseline_unavailable": baseline_unavailable, "results": selected,
            "search": {"algorithm": "isolated shield capacity and costs" if isolated else "deterministic beam, grouped then individual slots",
                       "globally_optimal": False, "evaluations": len(archive), "engine_calls": engine_calls,
                       "shield_socket_plans": shield_plans, "isolated_shields": isolated,
                       "completed_passes": completed_passes, "evaluation_limit_reached": exhausted,
                       "seconds": time.monotonic() - started,
                       "power_policies": POWER_POLICIES, "adjacent_weapon_pip_checks": adjacent_checks,
                       "best_feasible_reference_duration_dps_found": best_damage,
                       "reference_duration_dps_floor": (request.damage_floor * best_damage
                                                        if request.goal in {"stealth", "balanced"} else None),
                       "scattergun_policy": "Allowed: all pellets assumed to hit" if request.allow_scatterguns else "Excluded from automatic replacements; explicit locks are honored",
                       "excluded_components": errors,
                       "scope": "Installed pilot guns, shields, power plants, coolers, radar and flight blades. Verified mount configuration is retained; other equipment stays stock."},
            "message": "Candidates found" if selected else empty_message}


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
        before = baseline["swaps"] if baseline else {}

        def change_count(state):
            after = state["swaps"]
            return sum(before.get(port) != after.get(port) for port in before.keys() | after.keys())

        improves_stock = baseline_score is None or highest > baseline_score + 1e-8
        mixed = request.goal in {'balanced', 'custom', 'pve', 'pvp'}
        ties = [s for s in ranked if math.isclose(score(s['metrics'], request.goal, request.weights),
                                                highest, rel_tol=0, abs_tol=1e-8)]
        shield_goal = request.goal in {"shields", "shield_regen"}
        shield_secondary = "shield_regen" if request.goal == "shields" else "shield_hp"
        lowest = min(ties, key=lambda s: (purchase_cost(s), change_count(s)))
        if math.isfinite(purchase_cost(lowest)):
            if not improves_stock:
                labels[lowest['key']] = ('No gain over stock found for this goal' if purchase_cost(lowest) == 0
                                          else 'Meets the search requirements with no gain in this goal')
            else:
                labels[lowest['key']] = ('Lowest complete parts cost found at this score' if mixed
                                          else 'Lowest complete parts cost found for this benefit')
            candidates, ranked = ranked, [lowest]
            if improves_stock and request.limit > 1:
                if shield_goal:
                    better = [s for s in ties if math.isfinite(purchase_cost(s)) and
                              s["metrics"][shield_secondary] > lowest["metrics"][shield_secondary] + 1e-8]
                    if better:
                        extra = min(better, key=lambda s: (-s["metrics"][shield_secondary], purchase_cost(s), change_count(s)))
                        ranked.append(extra)
                        labels[extra["key"]] = ("Same shield strength, faster recharge" if request.goal == "shields"
                                                else "Same shield recharge, more shield strength")
                elif best is not lowest:
                    ranked.append(best)
                    labels[best['key']] = 'Optional extras at the same score' if mixed else 'Optional extras for the same main benefit'
                near_stealth = request.goal == "stealth" or request.goal == "custom" and request.weights.get("stealth")
                if len(ranked) < request.limit and baseline_score is not None and (shield_goal or near_stealth):
                    cheaper = [s for s in candidates if purchase_cost(s) < purchase_cost(lowest) and
                               baseline_score + 1e-8 < score(s["metrics"], request.goal, request.weights) < highest - 1e-8 and
                               (shield_goal or highest - score(s["metrics"], request.goal, request.weights) <= abs(highest) * .01)]
                    if cheaper:
                        step = min(cheaper, key=lambda s: (-score(s["metrics"], request.goal, request.weights),
                                    purchase_cost(s), change_count(s)))
                        ranked.append(step)
                        labels[step["key"]] = "Lower-cost shield improvement" if shield_goal else "Lower-cost close result"
        else:
            ranked = [min(ties, key=change_count)]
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
