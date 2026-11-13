"""User-facing objective definitions and filtered ship searches."""
from dataclasses import replace
import math
from .optimizer import PRIORITIES, Search, optimize
from .engine import ModelError, required_number, ShipModel
from .combat import missile_inventory
from .catalogue import walk_ports, kind
from .ship_roster import exclusion as roster_exclusion
from .market import BANDS, limits, exclusion, missing_budget_prices
from .equipment import annotate_equipment

OBJECTIVES = [
    {"id": "catalogue", "name": "Known ship facts", "category": "Browse", "detail": "Purchase-price order. Activity performance is not modeled.", "metric": "cargo_scu", "unit": "SCU"},
    {"id": "custom", "name": "My priorities", "category": "Priorities", "detail": "Split 100% across the stats you care about. Higher priority gives a stat more influence on the ranking, not a promised percentage improvement.", "metric": "reference_duration_dps", "unit": "DPS"},
    {"id": "balanced", "name": "Damage + stealth", "category": "Combat", "detail": "Keep most of your firepower while reducing signatures, including hull cross-section.", "metric": "reference_duration_dps", "unit": "DPS"},
    {"id": "damage", "name": "Sustained damage", "category": "Combat", "detail": "Maximize repeating gun damage before ballistic ammo runs out.", "metric": "reference_sustained_dps", "unit": "DPS"},
    {"id": "burst", "name": "Burst damage", "category": "Combat", "detail": "Maximize damage while all guns are firing.", "metric": "reference_burst_dps", "unit": "DPS"},
    {"id": "alpha", "name": "First-strike damage", "category": "Combat", "detail": "Maximize the damage of one complete salvo.", "metric": "reference_alpha", "unit": "damage"},
    {"id": "stealth", "name": "Lowest signatures", "category": "Combat", "detail": "Minimize the axis-average strongest EM, IR or cross-section signal while retaining your chosen damage. This is not detection distance.", "metric": "signature", "unit": "signal"},
    {"id": "shields", "name": "Shield capacity", "category": "Defense", "detail": "Maximize shield HP with a power- and cooling-feasible loadout.", "metric": "shield_hp", "unit": "HP"},
    {"id": "shield_regen", "name": "Shield regeneration", "category": "Defense", "detail": "Maximize modeled shield regeneration per second.", "metric": "shield_regen", "unit": "HP/s"},
    {"id": "handling", "name": "Maneuverability", "category": "Flight", "detail": "Favor rated pitch/yaw (70%), braking (20%) and forward acceleration (10%). Power and atmospheric effects are not simulated.", "metric": "maneuverability_score", "unit": "score"},
    {"id": "speed", "name": "Straight-line speed", "category": "Flight", "detail": "Maximize the exported maximum speed rating. This is not quantum travel speed or loaded atmospheric performance.", "metric": "max_speed", "unit": "m/s"},
    {"id": "scm_speed", "name": "Combat speed", "category": "Flight", "detail": "Maximize the unboosted SCM speed rating.", "metric": "scm_speed", "unit": "m/s"},
    {"id": "cargo", "name": "Cargo capacity", "category": "Utility", "detail": "Compare cargo-grid SCU between ships. Ore bags and personal storage are separate; this does not change the cargo grid.", "metric": "cargo_scu", "unit": "SCU"},
    {"id": "pve", "name": "PvE combat", "category": "Activity presets", "detail": "Favor damage over the engagement and shield capacity, with a small handling preference.", "metric": "reference_duration_dps", "unit": "DPS", "weights": "Damage 70% · shields 25% · handling 5% (normalized stats)"},
    {"id": "pvp", "name": "PvP combat", "category": "Activity presets", "detail": "Handling comes first, followed by engagement damage and shields. An initial preference model, not a prediction of duel outcomes.", "metric": "handling", "unit": "°/s", "weights": "Handling 75% · damage 20% · shields 5% (bounded utility scores)"},
]
ROADMAP = [
    {"name": "Cargo hauling", "detail": "Cargo grids, container sizes, loading access, travel time, fuel and survivability. Cargo capacity is available now; route profit and loading time are not yet modeled."},
    {"name": "Mining", "detail": "Fracturing capability, stability, extraction rate, ore-bag capacity and crew. Ordinary cargo SCU cannot stand in for mining capacity."},
    {"name": "Other player goals", "detail": "Quantum range, fuel endurance, low running cost, solo practicality, salvage throughput, interception and escape performance are candidates for later objectives."},
]

# Exact exported role labels. These are browsing categories, not capability estimates.
ACTIVITIES = {
    'combat': {'name': 'Fight', 'roles': ['Combat', 'Light Fighter', 'Medium Fighter', 'Heavy Fighter', 'Stealth Fighter',
        'Starter / Light Fighter', 'Light Freight / Medium Fighter', 'Medium Freight / Gun Ship', 'Gunship', 'Heavy Gunship',
        'Interceptor', 'Interdiction', 'Bomber', 'Heavy Bomber', 'Stealth Bomber', 'Heavy Fighter / Bomber', 'Corvette', 'Frigate', 'Destroyer'], 'goal': 'custom'},
    'hauling': {'name': 'Haul cargo', 'roles': ['Cargo', 'Light Freight', 'Medium Freight', 'Heavy Freight',
        'Starter / Light Freight', 'Light Freight / Medium Fighter', 'Medium Freight / Gun Ship'], 'goal': 'custom'},
    'mining': {'name': 'Mine', 'roles': ['Mining', 'Light Mining', 'Medium Mining', 'Starter / Light Mining'], 'goal': 'catalogue'},
    'salvage': {'name': 'Salvage', 'roles': ['Light Salvage', 'Medium Salvage', 'Heavy Salvage', 'Starter / Light Salvage'], 'goal': 'catalogue'},
    'exploration': {'name': 'Explore', 'roles': ['Expedition', 'Pathfinder', 'Starter / Pathfinder', 'Light Science'], 'goal': 'catalogue'},
    'medical': {'name': 'Rescue', 'roles': ['Medical', 'Recovery'], 'goal': 'catalogue'},
    'racing': {'name': 'Race', 'roles': ['Racing'], 'goal': 'speed'},
    'general': {'name': 'A bit of everything', 'roles': ['Generalist', 'Modular', 'Starter / Light Fighter',
        'Starter / Light Freight', 'Starter / Pathfinder', 'Light Freight / Medium Fighter', 'Medium Freight / Gun Ship'], 'goal': 'custom'},
}


def has_quantum_drive(ship):
    return any(kind(p) == 'QuantumDrive' and p.get('ClassName') for p, _ in walk_ports(ship['Loadout']))


def explain(result, ship, body):
    m = result['metrics']
    weights = body.get('search', {}).get('weights', {})
    scores = result.get('priority_scores', {})
    leaders = sorted(scores, key=lambda k: scores[k] * weights.get(k, 0), reverse=True)
    activity = body.get('activity', 'custom')
    reason = ('Matched by game role and listed by purchase price; activity performance is not modeled.'
              if body.get('goal') == 'catalogue' else
              'Cargo-grid capacity is the selected measure; loading time and hauling profit are unknown.'
              if result.get('kind') == 'ship' else
              'Largest preference contributions: ' + ', '.join(leaders[:2]) + '.' if leaders else
              'Ranked by your selected objective and constraints.')
    warnings = ['Required crew and solo practicality are unknown. Rated crew capacity is not a minimum crew requirement.']
    if result.get('kind') != 'ship':
        warnings += ['Damage assumes every projectile/pellet hits; scatterguns benefit from this assumption.',
                     'Shield capacity and regeneration are separate trade-offs; recovery during incoming fire is unverified.',
                     'Handling is a source rating, not a power-dependent flight prediction. Hull/armor health is not effective survivability.',
                     'Only verified pilot guns contribute to firepower. Missile single-shot damage and carried payload are shown separately.']
    total = result.get('shopping', {}).get('total')
    result['explanation'] = {'reason': reason, 'activity': activity,
        'compromise': ('Cargo capacity does not establish solo operability or route profit.' if activity == 'hauling' else
                       'Nominal gun damage does not predict hits or combat outcomes; compare regeneration and power allocation.'),
        'crew': {'rated_capacity': ship.get('Crew'),
                 'required': None, 'solo_practicality': 'unknown'},
        'acquisition': ('Changed-part costs incomplete.' if total is None else f'Reported changed-part subtotal: {total:,.0f} aUEC.'),
        'operating_assumptions': 'SCM, undamaged, pilot guns only, all hits; ' +
            ('full flight-controller pips required by this search.' if body.get('search', {}).get('full_flight_power') else 'power-dependent flight unmodeled.'),
        'unknowns': warnings}


def shortlist(ranked, limit, goal='balanced', weights=None, currency='auec'):
    """Only near-best outcomes, differentiated by chosen priorities or cost."""
    if not ranked:
        return []
    best = ranked[0]
    floor = best['score'] - abs(best['score']) * .10
    if goal == 'custom':
        metrics = [PRIORITIES[k][0] for k, weight in (weights or {}).items() if weight]
    elif goal in {'pve', 'pvp'}:
        metrics = ['reference_duration_dps', 'shield_hp', 'maneuverability_score']
    elif goal == 'balanced':
        metrics = ['reference_duration_dps', 'signature']
    else:
        metrics = [next(g['metric'] for g in OBJECTIVES if g['id'] == goal)]
    labels = {'auec':'ship price (aUEC)', 'usd':'reference ship price (USD)',
              'reference_duration_dps':'reference hull damage', 'signature':'signature proxy',
              'cargo_scu':'cargo', 'shield_hp':'shield HP', 'maneuverability_score':'handling'}
    unique, seen = [], set()
    for row in ranked:
        key = (tuple(sorted(row['metrics'].items())), row.get('market', {}).get(currency))
        if row['score'] >= floor and key not in seen:
            unique.append(row)
            seen.add(key)
    def value(row, metric):
        return row.get('market', {}).get(metric) if metric == currency else row['metrics'].get(metric)
    def trade(row):
        changes = []
        for metric in [*metrics, currency]:
            base, alt = value(best, metric), value(row, metric)
            if base is not None and alt is not None and base > 0 and abs(alt - base) > base * .005:
                pct = (alt / base - 1) * 100
                precision = 3 if metric == 'maneuverability_score' else 1
                changes.append(f"{abs(pct):.0f}% {'less' if pct < 0 else 'more'} {labels.get(metric, metric.replace('_', ' '))} ({base:,.{precision}f} → {alt:,.{precision}f})")
        return '; '.join(changes)
    chosen = [best]
    best['alternative'] = 'Best preference match found'
    for metric in [currency, *metrics]:
        if len(chosen) >= limit:
            break
        base = value(best, metric)
        candidates = [r for r in unique if r not in chosen and value(r, metric) is not None]
        if base is None or not candidates:
            continue
        lower = metric in {currency, 'signature'}
        candidate = (min if lower else max)(candidates, key=lambda r: value(r, metric))
        improvement = base - value(candidate, metric) if lower else value(candidate, metric) - base
        if improvement > max(abs(base) * .1, .001):
            gap = (best['score'] - candidate['score']) / abs(best['score']) * 100 if best['score'] else 0
            candidate['alternative'] = trade(candidate) + f'; preference score {gap:.1f}% below best'
            chosen.append(candidate)
    for row in unique:
        if len(chosen) >= limit:
            break
        if row not in chosen:
            row['alternative'] = 'Close runner-up (within 10% of the best preference score)'
            chosen.append(row)
    return sorted(chosen, key=lambda r: r['score'], reverse=True)[:limit]


def search_workbench(catalogue, body, progress=lambda *args: None, market=None, component_market=None):
    market = market or {"ships": {}}
    limits(body)
    if type(body.get('include_variants', False)) is not bool:
        raise ValueError('include_variants must be a boolean')
    cargo_min = body.get('min_cargo', 0)
    if type(cargo_min) not in (int, float) or not math.isfinite(cargo_min) or cargo_min < 0:
        raise ValueError('Minimum cargo must be finite and nonnegative')
    scope = body.get("scope", "ship")
    activity = ACTIVITIES.get(body.get('activity')) if body.get('role_first') else None
    if body.get('role_first') and not activity:
        raise ValueError('Unknown activity')
    goal = body.get("goal", "balanced")
    if scope not in {"ship", "class"} or goal not in {x["id"] for x in OBJECTIVES}:
        raise ValueError("Unknown search scope or objective")
    settings = body.get("search", {})
    if not isinstance(settings, dict):
        raise ValueError("Search settings must be an object")
    request = Search(**{**settings, "goal": "balanced" if goal in {'cargo', 'catalogue'} else goal})
    combat = goal not in {'cargo', 'catalogue'} and (body.get('activity') == 'combat' or goal in {'damage', 'burst', 'alpha', 'pve', 'pvp', 'balanced'}
              or goal == 'custom' and request.weights.get('firepower', 0) > 0)
    hauling = body.get('activity') == 'hauling' or goal == 'cargo'
    if combat:
        request = replace(request, min_dps=max(request.min_dps, 1e-9))
    if scope != "ship" and (request.locks or request.seed_swaps or request.mounts):
        raise ValueError("Choose one ship before editing or locking equipment")
    if goal in {'cargo', 'catalogue'} and (any((request.min_shield, request.min_dps, request.min_pitch, request.min_yaw,
                                request.min_range, request.min_velocity)) or request.max_em is not None or request.max_ir is not None):
        raise ValueError("Cargo capacity compares stock cargo grids. Use My priorities to combine cargo with combat constraints.")
    if scope == "ship":
        ships = [catalogue.ship(body["ship"])]
    else:
        crew = body.get("max_crew")
        if crew is not None and (type(crew) is not int or crew < 1):
            raise ValueError("Crew limit must be a positive integer")
        ships = [catalogue.ships[s["id"]] for s in catalogue.list_ships(body.get("role") or None)
                 if (crew is None or isinstance(s["crew"], (int, float)) and s["crew"] <= crew)
                 and (not activity or s['role'] in activity['roles'])]
    results, skipped, reports = [], [], []
    price_exclusions = 0
    considered = len(ships)
    eligible = []
    for ship in ships:
        record = market["ships"].get(ship["ClassName"].casefold(), {})
        size_band = body.get('ship_size')
        if size_band and ship.get('Size') not in BANDS[size_band]:
            reason = 'Ship size unknown' if ship.get('Size') is None else 'Outside selected ship size band'
        else:
            reason = None
        reason = reason or (roster_exclusion(catalogue, ship, record, body.get('include_variants', False))
                  if scope == 'class' else None)
        if not reason and scope == 'class' and not has_quantum_drive(ship):
            reason = 'Needs a carrier ship: no fitted quantum drive'
        if not reason:
            reason = exclusion(record, body)
            if reason and reason.startswith('No recorded ') and reason.endswith(' price'):
                price_exclusions += 1
        if not reason and hauling and (not isinstance(ship.get('Cargo'), (int, float)) or ship['Cargo'] <= 0):
            reason = 'Hauling requires positive known cargo-grid capacity'
        if not reason and cargo_min and (ship.get('Cargo') is None or ship['Cargo'] < cargo_min):
            reason = 'Cargo capacity unknown' if ship.get('Cargo') is None else 'Cargo capacity is below your minimum'
        if reason:
            skipped.append({"ship": ship["ClassName"], "name": ship["Name"], "reason": reason})
        else:
            eligible.append(ship)
    ships = eligible
    baseline = None
    for index, ship in enumerate(ships):
        progress(index, len(ships), ship["Name"])
        if goal in {'cargo', 'catalogue'}:
            cargo = ship.get("Cargo")
            if goal == 'cargo' and (not isinstance(cargo, (int, float)) or cargo < 0):
                skipped.append({"ship": ship["ClassName"], "reason": "Cargo capacity is not known"})
                continue
            flight = ship.get("FlightCharacteristics") or {}
            rates, speeds = flight.get("AngularRates", {}), flight.get("Speeds", {})
            try:
                shield_hp = sum(required_number(catalogue.items.get(p.get('ClassName'), p), 'Shield', 'MaxShieldHealth')
                                for p, _ in walk_ports(ship['Loadout']) if kind(p) == 'Shield')
            except ModelError:
                shield_hp = None
            try:
                combat_result = ShipModel(catalogue, ship).evaluate(duration=request.duration)
                reference_metrics = {k: v for k, v in combat_result["metrics"].items() if k.startswith("reference_")}
                combat_fields = {k: combat_result[k] for k in ("reference_damage", "missiles")}
            except ModelError as exc:
                reference_metrics = {}
                combat_fields = {"reference_damage": {"unavailable": str(exc)}, "missiles": missile_inventory(catalogue, ship)}
            results.append({**combat_fields, "ship": {"id": ship["ClassName"], "name": ship["Name"], "role": ship.get("Role")},
                            "score": cargo if goal == 'cargo' else 0, "kind": "ship", "metrics": {**reference_metrics, "cargo_scu": cargo,
                            "pitch": rates.get("Pitch"), "yaw": rates.get("Yaw"), "max_speed": speeds.get("Max"),
                            "shield_hp": shield_hp}, "data": catalogue.manifest,
                            "cargo_grids": ship.get("CargoGrids", []), "crew": ship.get("Crew"),
                            "assumptions": ["Exported cargo-grid capacity; not ore capacity, loose cargo or personal storage.",
                                            "Stock ship ratings; this ranking does not change equipment or model hauling profit."]})
            continue
        try:
            report = optimize(catalogue, ship, request if scope == "ship" else replace(request, limit=1), component_market)
            if scope == "ship":
                baseline = report["baseline"]
            for result in report["results"]:
                result["stock_comparison"] = {"result": report["baseline"], "unavailable_reason": report["baseline_unavailable"]}
            results.extend(report["results"])
            reports.append({"ship": ship["ClassName"], **report["search"]})
            if not report["results"]:
                skipped.append({"ship": ship["ClassName"], "reason": report["message"]})
        except ModelError as exc:
            skipped.append({"ship": ship["ClassName"], "reason": str(exc)})
    progress(len(ships), len(ships), "Finished")
    for result in results:
        result["market"] = market["ships"].get(result["ship"]["id"].casefold(), {})
        result['ship']['size'] = catalogue.ships[result['ship']['id']].get('Size')
        result['budget_unknown'] = missing_budget_prices(result['market'], body)
        annotate_equipment(result, catalogue, component_market or {})
        explain(result, catalogue.ships[result['ship']['id']], body)
        if result['budget_unknown']:
            result['explanation']['unknowns'].append('Budget cannot be checked: no recorded ' + ' / '.join(result['budget_unknown']) + ' purchase price.')
    results.sort(key=lambda r: r["score"], reverse=True)
    if goal == 'catalogue':
        results.sort(key=lambda r: r['market'].get('auec') or math.inf)
    if goal == 'catalogue':
        selected = results[:min(5, request.limit)]
    else:
        selected = shortlist(results, min(5, request.limit), goal, request.weights,
                             'usd' if body.get('max_usd') is not None else 'auec') if body.get('guided') else results[:request.limit]
    return {"scope": scope, "goal": goal, "results": selected, "baseline": baseline,
            "request": body, "ships_considered": considered, "ships_eligible": len(ships), "skipped": skipped, "searches": reports,
            "market_downloaded_at": market.get("downloaded_at"),
            "price_coverage": {"excluded_for_missing_budget_price": price_exclusions,
                               "returned_with_unknown_budget_price": sum(bool(r['budget_unknown']) for r in selected)},
            "data": catalogue.manifest, "globally_optimal": False if goal != "cargo" else None}
