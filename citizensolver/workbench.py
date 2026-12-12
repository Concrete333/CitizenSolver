"""User-facing objective definitions and filtered ship searches."""
import math
from dataclasses import replace

from .catalogue import kind, walk_ports
from .combat import FINDER_DURATION, FINDER_METRIC, missile_inventory
from .engine import ModelError, ShipModel, required_number
from .equipment import annotate_equipment
from .market import BANDS, exclusion, landing_market, limits, missing_budget_prices
from .optimizer import PRIORITIES, Search, optimize, require_optimization_power
from .ship_facts import profile as ship_profile
from .ship_roster import exclusion as roster_exclusion
from .validation import combat_hold

OBJECTIVES = [
    {"id": "fitted_combat", "name": "Fitted gun damage", "category": "Combat",
     "detail": "Compare gun damage over 120 seconds against the same armor reference.", "metric": FINDER_METRIC, "unit": "DPS"},
    {"id": "catalogue", "name": "Ship facts and prices", "category": "Browse", "detail": "Cheapest first.", "metric": "cargo_scu", "unit": "SCU"},
    {"id": "custom", "name": "My priorities", "category": "Priorities", "detail": "Share 100% between the things you care about.", "metric": "reference_duration_dps", "unit": "DPS"},
    {"id": "balanced", "name": "Damage and stealth", "category": "Combat", "detail": "Keep most of the damage while making the ship harder to spot.", "metric": "reference_duration_dps", "unit": "DPS"},
    {"id": "damage", "name": "Steady damage", "category": "Combat", "detail": "The most damage while the guns keep firing.", "metric": "reference_sustained_dps", "unit": "DPS"},
    {"id": "burst", "name": "Opening damage", "category": "Combat", "detail": "The most damage in the first seconds of a fight.", "metric": "reference_burst_dps", "unit": "DPS"},
    {"id": "alpha", "name": "One big volley", "category": "Combat", "detail": "The most damage from every gun firing once.", "metric": "reference_alpha", "unit": "damage"},
    {"id": "stealth", "name": "Hardest to spot", "category": "Combat", "detail": "The quietest the ship can be on radar while keeping the damage you choose.", "metric": "signature", "unit": "signal"},
    {"id": "shields", "name": "Strongest shields", "category": "Defense", "detail": "The most shield strength the ship can power and cool.", "metric": "shield_hp", "unit": "HP"},
    {"id": "shield_regen", "name": "Fastest shield recharge", "category": "Defense", "detail": "Shields that come back the fastest.", "metric": "shield_regen", "unit": "HP/s"},
    {"id": "handling", "name": "Turning and braking", "category": "Flight", "detail": "Turns, brakes and speeds up the quickest.", "metric": "maneuverability_score", "unit": "score"},
    {"id": "speed", "name": "Top speed", "category": "Flight", "detail": "The highest top speed.", "metric": "max_speed", "unit": "m/s"},
    {"id": "scm_speed", "name": "Combat speed", "category": "Flight", "detail": "The fastest speed in a fight, without boost.", "metric": "scm_speed", "unit": "m/s"},
    {"id": "cargo", "name": "Cargo space", "category": "Utility", "detail": "Compare cargo space between ships. Parts can't add more.", "metric": "cargo_scu", "unit": "SCU"},
    {"id": "pve", "name": "Fighting AI ships", "category": "Activity presets", "detail": "Damage and shields first, then turning.", "metric": "reference_duration_dps", "unit": "DPS", "weights": "Damage 70% · shields 25% · handling 5% (normalized stats)"},
    {"id": "pvp", "name": "Fighting players", "category": "Activity presets", "detail": "Turning first, then damage and shields.", "metric": "handling", "unit": "°/s", "weights": "Handling 75% · damage 20% · shields 5% (bounded utility scores)"},
]
# Exact exported role labels. These are browsing categories, not capability estimates.
ACTIVITIES = {
    'stealth': {'name': 'Stealth', 'roles': [], 'goal': 'catalogue'},
    'combat': {'name': 'Fight', 'roles': ['Combat', 'Light Fighter', 'Medium Fighter', 'Heavy Fighter', 'Stealth Fighter',
        'Starter / Light Fighter', 'Light Freight / Medium Fighter', 'Medium Freight / Gun Ship', 'Gunship', 'Heavy Gunship',
        'Interceptor', 'Interdiction', 'Bomber', 'Heavy Bomber', 'Stealth Bomber', 'Heavy Fighter / Bomber', 'Corvette', 'Frigate', 'Destroyer'],
        'qualify': 'fitted_guns', 'goal': 'fitted_combat'},
    'hauling': {'name': 'Haul cargo', 'roles': ['Cargo', 'Light Freight', 'Medium Freight', 'Heavy Freight',
        'Starter / Light Freight', 'Light Freight / Medium Fighter', 'Medium Freight / Gun Ship'], 'goal': 'custom'},
    'mining': {'name': 'Mine', 'roles': ['Mining', 'Light Mining', 'Medium Mining', 'Starter / Light Mining'], 'goal': 'catalogue'},
    'salvage': {'name': 'Salvage', 'roles': ['Light Salvage', 'Medium Salvage', 'Heavy Salvage', 'Starter / Light Salvage'], 'goal': 'catalogue'},
    'exploration': {'name': 'Wandering and living aboard', 'roles': ['Expedition', 'Pathfinder', 'Starter / Pathfinder', 'Light Science'], 'goal': 'catalogue'},
    # Any role qualifies with a medical bed aboard or a recorded fit for the Ursa Medivac rover.
    'ground': {'name': 'Missions on the ground', 'roles': [], 'qualify': 'ground', 'goal': 'catalogue'},
    'medical': {'name': 'Rescue', 'roles': ['Medical', 'Recovery'], 'goal': 'catalogue'},
    'racing': {'name': 'Race', 'roles': ['Racing'], 'goal': 'speed'},
    'general': {'name': 'A bit of everything', 'qualify': 'general', 'roles': ['Generalist', 'Modular', 'Starter / Light Fighter',
        'Starter / Light Freight', 'Starter / Pathfinder', 'Light Freight / Medium Fighter', 'Medium Freight / Gun Ship'], 'goal': 'custom'},
}


def has_quantum_drive(ship):
    return any(kind(p) == 'QuantumDrive' and p.get('ClassName') for p, _ in walk_ports(ship['Loadout']))


def explain(result, ship, body):
    _ = result['metrics']  # Require metrics before attaching an explanation.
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
                     ('The selected gun stations contribute to firepower.' if result.get('fight_ports') else 'Only verified pilot guns contribute to firepower.') + ' Missile single-shot damage and carried payload are shown separately.']
    total = result.get('shopping', {}).get('total')
    result['explanation'] = {'reason': reason, 'activity': activity,
        'compromise': ('Cargo capacity does not establish solo operability or route profit.' if activity == 'hauling' else
                       'Nominal gun damage does not predict hits or combat outcomes; compare regeneration and power allocation.'),
        'crew': {'rated_capacity': ship.get('Crew'),
                 'required': None, 'solo_practicality': 'unknown'},
        'acquisition': ('Changed-part costs incomplete.' if total is None else f'Reported changed-part subtotal: {total:,.0f} aUEC.'),
        'operating_assumptions': 'SCM, undamaged, ' + ('selected gun stations' if result.get('fight_ports') else 'pilot guns only') + ', all hits; ' +
            ('full flight-controller pips required by this search.' if body.get('search', {}).get('full_flight_power') else 'power-dependent flight unmodeled.'),
        'unknowns': warnings}


def shortlist(ranked, limit, goal='balanced', weights=None, currency='auec', purchase=False):
    """Near-best outcomes plus a lower-cost choice for guided ship purchases."""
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
    if purchase and limit > 1:
        base = value(best, currency)
        if base:
            cheaper = min((r for r in ranked[1:] if value(r, currency) and value(r, currency) < base * .9),
                          key=lambda r: value(r, currency), default=None)
        elif currency == 'auec':
            cheaper = min((r for r in ranked[1:] if r.get('market', {}).get('in_game_listing') and value(r, currency)),
                          key=lambda r: value(r, currency), default=None)
        else:
            cheaper = None
        if cheaper:
            label, comparison = ('Lower purchase budget' if base else 'Recorded in-game purchase'), trade(cheaper)
            cheaper['alternative'] = label + (' · ' + comparison if comparison else '')
            chosen.append(cheaper)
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
    require_optimization_power(body.get('base_pips', body.get('pips')), body.get('base_profile', body.get('profile')))
    market = market or {"ships": {}}
    if body.get("hangar"):
        market = landing_market(catalogue,market)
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
    if scope == 'ship' and (body.get('upgrade') or body.get('combat')) and goal in {'pvp', 'pve'}:
        combat_settings = body.get('combat') or {}
        if not isinstance(combat_settings, dict):
            raise ValueError('Combat settings must be an object.')
        body = {**body, 'goal': 'fitted_combat', 'people': combat_settings.get('people', 1)}
        body.pop('combat', None)
        goal = body['goal']
    if scope not in {"ship", "class"} or goal not in {x["id"] for x in OBJECTIVES}:
        raise ValueError("Unknown search scope or objective")
    max_parts_auec = body.get('max_parts_auec')
    if max_parts_auec is not None:
        if type(max_parts_auec) not in (int, float) or not math.isfinite(max_parts_auec) or max_parts_auec < 0:
            raise ValueError('The parts budget must be a finite nonnegative amount in aUEC.')
        if scope != 'ship' or body.get('upgrade') is not True:
            raise ValueError('A parts budget is available only when improving one ship.')
    settings = body.get("search", {})
    if not isinstance(settings, dict):
        raise ValueError("Search settings must be an object")
    fitted = goal == 'fitted_combat'
    people = body.get('people', 1)
    if fitted:
        if type(people) is not int or people < 1:
            raise ValueError('People aboard must be an integer including the pilot.')
        if settings.get('duration', FINDER_DURATION) != FINDER_DURATION:
            raise ValueError('Fitted gun damage uses a shared 120-second window.')
        settings = {**settings, 'duration': FINDER_DURATION}
        body = {**body, 'search': settings}
    request = Search(**{**settings, "goal": "balanced" if goal in {'cargo', 'catalogue'} else goal})
    combat = goal not in {'cargo', 'catalogue'} and (body.get('activity') == 'combat' or goal in {'damage', 'burst', 'alpha', 'pve', 'pvp', 'balanced'}
              or fitted or goal == 'custom' and request.weights.get('firepower', 0) > 0)
    hauling = body.get('activity') == 'hauling' or goal == 'cargo'
    if combat and not fitted:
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
                 and (not activity or s['role'] in activity['roles']
                      or activity.get('qualify') and ship_profile(catalogue, catalogue.ships[s['id']])[activity['qualify']])]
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
        if combat and not reason:
            reason = combat_hold(catalogue, ship['ClassName'])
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
            if fitted:
                from .fitted_combat import search
                report = search(catalogue, ship, request if scope == 'ship' else replace(request, limit=1),
                                component_market or {}, people, purchase=scope == 'ship' and bool(body.get('upgrade')),
                                base_swaps=body.get('base_swaps'), base_pips=body.get('base_pips'),
                                base_ports=body.get('base_ports'), max_parts_auec=max_parts_auec)
            elif scope == 'ship' and body.get('upgrade') is True:
                base_swaps = body.get('base_swaps')
                model = ShipModel(catalogue, ship, request.mounts, fight_ports=body.get('base_ports')) if base_swaps is not None else None
                report = optimize(catalogue, ship, request, component_market, purchase=True, model=model,
                                  base_swaps=base_swaps, base_pips=body.get('base_pips'), max_parts_auec=max_parts_auec)
            else:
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
    if not (scope == 'ship' and body.get('upgrade') is True):
        results.sort(key=lambda r: r["score"], reverse=True)
    currency = 'usd' if body.get('max_usd') is not None else 'auec'
    if goal == 'catalogue':
        results.sort(key=lambda r: r['market'].get(currency) or math.inf)
        selected = results[:min(5, request.limit)]
    else:
        selected = shortlist(results, min(5, request.limit), goal, request.weights, currency, purchase=bool(activity)) if body.get('guided') else results[:request.limit]
    from .fitted_combat import reference
    return {"scope": scope, "goal": goal, "results": selected, "baseline": baseline,
            **({'fitted_reference': reference(catalogue)} if fitted else {}),
            "request": body, "ships_considered": considered, "ships_eligible": len(ships), "ships_qualified": len(results), "skipped": skipped, "searches": reports,
            "market_downloaded_at": market.get("downloaded_at"),
            "price_coverage": {"excluded_for_missing_budget_price": price_exclusions,
                               "returned_with_unknown_budget_price": sum(bool(r['budget_unknown']) for r in selected)},
            "data": catalogue.manifest, "globally_optimal": False if goal != "cargo" else None}
