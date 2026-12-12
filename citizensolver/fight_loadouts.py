"""Compare complete feasible fits against the same prepared opponents as the finder."""
import math
import statistics

from . import fight
from .catalogue import kind
from .engine import STEALTH_MODE, ModelError, ShipModel, powered_fraction
from .equipment import offers_for, reported_unit_price
from .insights import finite
from .optimizer import meets

VERSION = 4


def scenario(value):
    opponent = value.get('opponent')
    people = value.get('people', 1)
    if opponent not in ('players', 'small', 'big', 'any') or type(people) is not int or people < 1:
        raise ValueError('Choose a fight and a positive crew headcount including the pilot')
    solo = value.get('solo', False)
    if type(solo) is not bool:
        raise ValueError('Solo requirement must be true or false')
    return {'opponent': opponent, 'people': people, 'gunners': min(people - 1, 2), 'solo': solo}


def context(catalogue, equipment):
    from .precompute import read_fight
    folder = catalogue.data_folder
    prepared = read_fight(folder, catalogue, equipment)
    last = getattr(catalogue, '_fight_context', None)
    if last and last[0] is equipment and last[1] is prepared:
        return last[2]
    model = fight.Measure(*fight.read(catalogue, equipment, fight.load_facts(), folder))
    field = [k for k, s in model.S.items() if s['player'] and s['role'] in fight.FIGHTERS and model.fit(s)]
    rows = {k: (prepared or {}).get('detail', {}).get(k, {}).get('players', [None])[0] for k in field}
    if field and all(r and r['fit'] in model.fits(model.S[k]) for k, r in rows.items()):
        names = {k: r['fit'] for k, r in rows.items()}
        model._field = field, {k: model.fits(model.S[k])[names[k]] for k in field}, names
    field, opponents, names = model.field()
    if field and all(rows.get(k) and rows[k]['fit']==names[k] and 'beats' in rows[k] and 'loses' in rows[k] for k in field):
        leads = {k:{b:2 if b in rows[k]['beats'] else .5 if b in rows[k]['loses'] else 1
                    for b in field if b!=k} for k in field}
    else:
        leads = {k: model.leads(k, names[k], 0) for k in field}
    shares, weights = model.won(leads, field)
    value = model, opponents, weights, {k: max(s, .05) for k, s in shares.items()}
    catalogue._fight_context = equipment, prepared, value
    return value


def configured_context(catalogue, equipment, model):
    ctx = context(catalogue, equipment)
    if not model.mounts:
        return ctx
    key = model.ship['ClassName']
    ships, guns = fight.read(catalogue, equipment, fight.load_facts(), catalogue.data_folder,
                             ships_to_read={key: model.ship})
    measure = fight.Measure({**ctx[0].S, **ships}, {**ctx[0].G, **guns})
    return (measure, *ctx[1:])


def score_build(catalogue, equipment, build, conditions):
    model = ShipModel(catalogue, catalogue.ships[build['ship']['id']], build['mounts'])
    return evaluate_fit(catalogue, build, scenario(conditions), configured_context(catalogue, equipment, model))


def fighting_stations(model, measure, gunners, swaps):
    if model.combat_hold:
        raise ModelError(model.combat_hold)
    ship = model.ship
    raw = measure.S.get(ship['ClassName'])
    if not raw:
        raise ModelError('No measured fight configuration for this exact ship.')
    guns = [{**g, 'stock': swaps.get(g['port'], g['stock'])} for g in raw['guns']]
    if any(g['stock'] and not measure.G.get(g['stock']) for g in guns):
        raise ModelError('A fitted gun has no measured performance.')
    armed = {g['port'] for g in measure.fit({**raw, 'guns': guns}, friends=gunners)}
    if model.fight_ports is not None and armed == set(model.fight_ports):
        return model
    if model.fight_ports is None and armed == model.pilot_ports and not any(g['port'] in swaps and g['port'] not in armed for g in guns):
        return model
    return ShipModel(model.catalogue, model.catalogue.ships[ship['ClassName']], model.mounts, fight_ports=sorted(armed))


def fitted_defenses(catalogue, ship, build):
    m = build['metrics']
    shields = [catalogue.items[r['id']]['Shield'] for r in build['shield_configuration']['active']]
    hp = sum(s['MaxShieldHealth'] for s in shields)
    def weighted(stat):
        return sum(s['MaxShieldHealth'] * s.get(stat, {}).get('Physical', {}).get('Maximum', 0) for s in shields) / hp if hp else 0
    defense = {**ship, 'shield': m['shield_hp'], 'refill': m['shield_regen'],
            'refill_wait': min((s.get('DamagedDelay', 0) for s in shields), default=0),
            'downed_wait': min((s.get('DownedDelay', s.get('DamagedDelay', 0)) for s in shields), default=0),
            'soak': weighted('Absorption'), 'soak_resist': weighted('Resistance')}
    if build.get('scenario', {}).get('power_profile') == STEALTH_MODE:
        ranges = []
        for radar in build['stealth']['own_radars']:
            ratings = radar['aim_assist'] or {}
            low = finite(ratings.get('DistanceMinAssignment'))
            high = finite(ratings.get('DistanceMaxAssignment'))
            if low is not None and high is not None and 0 <= low <= high:
                fraction = powered_fraction(catalogue.items[radar['id']], radar['pips'])
                ranges.append(low + (high - low) * fraction)
        defense['assist'] = max(ranges, default=0)
        defense['weapons_offline'] = build['power']['allocation'].get('weapons') == 0
    return defense


def evaluate_fit(catalogue, build, conditions, ctx):
    """Only attached weapons on the selected ports count. Shields use the fitted generators."""
    model, opponents, solo_weights, crew_weights = ctx
    key = build['ship']['id']
    ship = model.S.get(key)
    if not ship or not build['feasible']:
        return None
    ship = fitted_defenses(catalogue, ship, build)
    ports = build['equipment']
    powered = {w['port'] for w in build['weapons']}
    if any(ports.get(g['port']) not in model.G for g in ship['guns']):
        return None
    # Turrets are selected from the actual fitted guns.
    ship['guns'] = [{**g, 'stock': ports[g['port']]} for g in ship['guns']
                    if g['port'] in powered]
    ratios = {w['port']: w['power_ratio'] for w in build['weapons']}
    def outcome(gunners):
        guns = model.fit(ship, friends=gunners)
        if not guns:
            return None
        for g in guns:
            if g['w']['ammo'] is None:
                g['duty'] = g['w']['duty'] * ratios.get(g['port'], ship['power'])
        scores, out = [], {}
        for fight_type in (fight.FIGHTS if conditions['opponent']=='any' else [conditions['opponent']]):
            if fight_type == 'players':
                leads = {b: fight.duel(ship, guns, model.S[b], other) for b, other in opponents.items() if b != key}
                if not leads:
                    return None
                wins = sum(x > 1 for x in leads.values())
                score = wins / len(leads)
                out.update(wins=wins, trials=len(leads),
                           weighted_duels=model.share({key: leads}, crew_weights if gunners else solo_weights)[key])
            else:
                contracts = model.contracts(fight_type)
                if not contracts:
                    return None
                results = []
                for target, escort, count in contracts:
                    seconds, detail = model.contract_time(ship, guns, target, escort, count, detail=True)
                    stretched = detail['stretched']
                    results.append({'target': fight.short(model.S[target]['name']), 'stretched': stretched,
                                    'seconds': seconds if math.isfinite(seconds) and not stretched else None})
                out[fight_type+'_contracts'] = results
                out[fight_type+'_completed'] = sum(result['seconds'] is not None for result in results)
                cap = fight.P['no_finish']
                duration = statistics.geometric_mean(max(1, min(result['seconds'], cap)) if result['seconds'] is not None
                                                     else cap for result in results)
                out[fight_type+'_seconds'] = duration
                score = 1 - math.log(duration)/math.log(fight.P['no_finish'])
            scores.append(score)
        return {**out, 'score': statistics.mean(scores)}
    main = outcome(conditions['gunners'])
    if main and conditions['solo'] and conditions['gunners']:
        solo_model = fighting_stations(ShipModel(catalogue, catalogue.ships[key], build['mounts']), model, 0, build['swaps'])
        if set(solo_model.pilot_ports if solo_model.fight_ports is None else solo_model.fight_ports) == powered:
            alone = outcome(0)
        else:
            # The same equipment flies with only the pilot's weapons powered.
            power = build['power']
            full_flight = all(power['allocation'][p] == power['bounds'][p][1] for p in power['bounds']
                              if p in solo_model.active and kind(solo_model.active[p]) == 'FlightController')
            solo_build = solo_model.evaluate(build['swaps'], profile=build['scenario']['power_profile'],
                                             duration=build['scenario']['duration_seconds'], full_flight_power=full_flight)
            alone = evaluate_fit(catalogue, solo_build, scenario({'opponent': conditions['opponent']}), ctx)
        if not alone:
            return None
        main = {**main, 'alone': alone, 'crewed_score': main['score'], 'solo_score': alone['score'],
                'score': statistics.mean((main['score'], alone['score']))}
    if not main:
        return None
    assumptions = []
    if conditions['opponent'] in ('players', 'any'):
        assumptions.append('Legacy duels estimate hits from flight and mount geometry. Relative boost speed weights the best '
                           'and worst modeled outcomes across the sampled distances.')
    if conditions['opponent'] != 'players':
        assumptions.append('Legacy bounties use modeled passes against stock targets and escorts. A completion requires '
                           'surviving the engagement.')
    return {'version': VERSION, **conditions, 'modeled_gunners': min(conditions['gunners'], model.turrets(ship)),
            'assumptions': assumptions, **main}


def search(catalogue, ship, request, equipment, conditions, *, base_swaps=None, base_pips=None, base_ports=None, retain=None):
    conditions = scenario(conditions)
    if request.equipment_mode=='shop' and not equipment.get('downloaded_at'):
        raise ValueError('Refresh component shops before choosing shop-listed upgrades')
    model = ShipModel(catalogue, ship, request.mounts)
    ctx = configured_context(catalogue, equipment, model)
    key = ship['ClassName']
    measure = ctx[0]
    raw = measure.S.get(key)
    seed = {**request.seed_swaps, **request.locks}
    applied = request.seed_swaps if base_swaps is None else base_swaps
    model = fighting_stations(model, measure, conditions['gunners'], applied)
    assigned_seats = conditions['gunners'] and any('seat' in g for g in raw['guns'])
    model.selection(seed)
    def evaluate(swaps, pips=None):
        occupied = fighting_stations(model, measure, conditions['gunners'], swaps) if assigned_seats else model
        return occupied.evaluate(swaps, pips=pips, duration=request.duration, full_flight_power=request.full_flight_power)
    if base_pips is not None and base_ports != model.fight_ports:
        base_pips = None  # Newly occupied stations change which subsystems need power.
    baseline = evaluate(applied, base_pips)
    base = evaluate_fit(catalogue, baseline, conditions, ctx)
    if not base:
        raise ModelError('The selected fight cannot be scored for the starting fit.')
    baseline.update(combat_outcome=base,upgrade_baseline_score=base['score'],upgrade_improves_stock=False)
    if retain:
        retain(baseline,baseline)
    variables = dict(model.variables)
    if assigned_seats:
        variables.update({g['port']: g['fits'] for g in raw['guns'] if 'seat' in g})
    def allowed(port, item):
        return (item == model.stock[port] or item == applied.get(port) or request.equipment_mode=='best' or
                request.equipment_mode=='shop' and offers_for(catalogue.items[item], equipment))
    for port,item in seed.items():
        if not allowed(port,item):
            raise ModelError('A selected replacement is unavailable in this equipment mode.')
    families = [seed]
    if all(baseline['equipment'][port] == item for port, item in request.locks.items()):
        families.insert(0, applied)
    for guns in measure.fits(raw, conditions['gunners']).values():
        changes = {g['port']: g['id'] for g in guns if g['id'] in variables.get(g['port'], ())
                   and allowed(g['port'], g['id']) and g['id'] != baseline['equipment'][g['port']]}
        patterns = [changes]
        if conditions['opponent'] in ('players', 'any'):
            # A locked standard gun can reveal a useful mixed fit. Search those fits unlocked too.
            patterns.extend({p: v for p, v in changes.items() if p != keep} for keep in changes)
            patterns.extend({p: v} for p, v in changes.items())
            if conditions['gunners']:
                for pilot in (True, False):
                    patterns.append({p: v for p, v in changes.items() if (p in model.pilot_ports) == pilot})
        for pattern in patterns:
            families.append({**applied, **seed, **pattern, **request.locks})
    shields = {}
    for port, items in model.variables:
        if port in request.locks or kind(model.active[port]) != 'Shield':
            continue
        choices = [i for i in items if allowed(port,i)]
        if choices:
            def shield_rank(i):
                price = 0 if i==baseline['equipment'][port] else reported_unit_price(offers_for(catalogue.items[i],equipment))
                return catalogue.items[i]['Shield']['MaxShieldHealth'], -(price if price is not None else math.inf)
            shields[port] = max(choices, key=shield_rank)
    best, best_rank, seen = None, None, set()
    for weapons in families:
        for swaps in (weapons, {**weapons, **shields}):
            signature = tuple(sorted((p,i) for p,i in swaps.items() if i!=model.stock[p]))
            if signature in seen or len(seen) >= request.max_evaluations:
                continue
            seen.add(signature)
            try:
                build = baseline.copy() if dict(signature)==baseline['swaps'] else evaluate(swaps)
            except ModelError:
                continue
            if not build['feasible'] or not meets(build['metrics'], request):
                continue
            if not request.allow_scatterguns and any(w['pellets_per_shot']>1 and w['port'] not in request.locks for w in build['weapons']):
                continue
            out = evaluate_fit(catalogue, build, conditions, ctx)
            if not out:
                continue
            out['baseline_stock'] = not (baseline['swaps'] or model.mounts or base_pips)
            comparable = [(out, base)]
            if 'alone' in base:
                comparable.append((out['alone'], base['alone']))
            no_loss = True
            for result, start in comparable:
                if 'wins' in start:
                    result['baseline_wins'] = start['wins']
                    no_loss &= result['wins'] >= start['wins']
                for size in ('small', 'big'):
                    key_seconds = size + '_seconds'
                    if key_seconds not in start:
                        continue
                    result['baseline_' + key_seconds] = start[key_seconds]
                    no_loss &= result[key_seconds] <= start[key_seconds] + 1e-9
                    for old, new in zip(start[size+'_contracts'], result[size+'_contracts']):
                        if old['seconds'] is not None and new['seconds'] is None:
                            no_loss = False
                    result[size+'_summary'] = fight.bounty_result(size, result[size+'_contracts'], result[key_seconds],
                                                               start, out['baseline_stock'])
            changes = [r for r in build['loadout'] if r['id']!=baseline['equipment'].get(r['port'])]
            prices = [reported_unit_price(offers_for(catalogue.items[r['id']], equipment)) for r in changes]
            cost = math.inf if None in prices else sum(prices)
            improved = no_loss and out['score'] > base['score'] + 1e-10
            build.update(combat_outcome=out, score=out['score'], upgrade_baseline_score=base['score'],
                         upgrade_improves_stock=improved, upgrade_offer='Best fight result among searched fits' if improved else 'Keep the starting fit')
            if changes and not improved:
                continue
            if retain:
                retain(build,baseline)
            rank = math.floor(out['score'] * 1e10 + 0.5), -cost
            if best_rank is None or rank > best_rank:
                best, best_rank = build, rank
            elif rank == best_rank:
                from .precompute import fit_key
                if fit_key(build) < fit_key(best):
                    best = build
    if best and applied:
        best['parts_owned'] = baseline['equipment']
    return {'results':[best] if best else [], 'search':{'evaluations':len(seen),'globally_optimal':False},
            'baseline':baseline,'baseline_unavailable':None,'message':'No improving fit satisfies these limits.'}

