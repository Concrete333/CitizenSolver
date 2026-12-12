"""Benchmark purchase-aware shield-only search on five stock hulls."""

import argparse
import json
import subprocess
import sys
from itertools import product
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from citizensolver.catalogue import Catalogue, kind  # noqa: E402
from citizensolver.engine import MODEL_VERSION, ShipModel, required_number  # noqa: E402
from citizensolver.equipment import annotate_equipment, offers_for, read_equipment, reported_unit_price  # noqa: E402
from citizensolver.market import read_market  # noqa: E402
from citizensolver.optimizer import Search, optimize  # noqa: E402
from citizensolver.precompute import identity  # noqa: E402

SHIPS = ('AEGS_Avenger_Titan', 'DRAK_Cutlass_Black', 'MISC_Freelancer', 'ARGO_RAFT', 'ANVL_Arrow')
REQUEST = Search(goal='shields', equipment_mode='shop', full_flight_power=True,
                 beam=3, passes=1, max_evaluations=3000)
PROFILES = ('damage', 'balanced', 'stealth')
METRICS = ('shield_hp', 'shield_regen', 'reference_duration_dps', 'signature')

BANK = """
const fs=require('node:fs'), path=require('node:path');
const R=require('./citizensolver/static/ranking.js');
const data=JSON.parse(fs.readFileSync(0,'utf8'));
const index=R.decode(JSON.parse(fs.readFileSync(path.join(data.directory,'index.json'),'utf8')));
process.stdout.write(JSON.stringify(data.ships.map(ship=>{
  const report=R.rank(index,{scope:'ship',ship,goal:'shields',upgrade:true,search:data.search});
  const details={};
  for(const {file} of report.results)
    details[ship] ??= JSON.parse(fs.readFileSync(path.join(data.directory,file),'utf8'));
  return R.hydrate(index,report,details).results;
})));
"""


def summary(build):
    return {**{key: round(build['metrics'][key], 3) if build['metrics'][key] is not None else None for key in METRICS},
            'cost': build['shopping']['total'],
            'purchases': {part['name']: part['quantity'] for part in build['shopping']['items']},
            'other_swaps': [part['name'] for part in build['loadout'] if part['changed'] and part['type'] != 'Shield']}


def shield_plans(model, market):
    """Order the slots by a health upper bound and the exact recorded quote."""
    variable = dict(model.variables)
    choices = []
    for port, stock in model.active.items():
        if kind(stock) != 'Shield':
            continue
        options = []
        for name in dict.fromkeys((stock['ClassName'], *variable.get(port, ()))):
            item = model.catalogue.items[name]
            price = 0 if name == stock['ClassName'] else reported_unit_price(offers_for(item, market))
            if price is not None:
                options.append((port, name, price, required_number(item, 'Shield', 'MaxShieldHealth')))
        choices.append(options)
    plans = []
    for combination in product(*choices):
        cost = sum(selection[2] for selection in combination)
        upper_hp = model.spare_shield_hp + sum(selection[3] for selection in combination)
        swaps = {port: name for port, name, _, _ in combination if name != model.stock[port]}
        plans.append((upper_hp, cost, swaps))
    return sorted(plans, key=lambda plan: (-plan[0], plan[1], len(plan[2])))


def shield_only(model, market, plans, budget=None, *, prune=True):
    best = None
    best_rank = (float('-inf'), float('-inf'), float('-inf'))
    examined = 0
    for upper_hp, price, swaps in plans:
        if prune and (upper_hp, -price) < best_rank[:2]:
            break
        if budget is not None and price > budget:
            continue
        examined += 1
        for profile in PROFILES:
            fit = model.evaluate(swaps, profile=profile, duration=REQUEST.duration,
                                 full_flight_power=REQUEST.full_flight_power)
            hp = fit['metrics']['shield_hp']
            assert hp <= upper_hp
            if fit['feasible']:
                rank = (hp, -price, fit['metrics']['reference_duration_dps'] or 0)
                if rank > best_rank:
                    best, best_rank = fit, rank
    assert best is not None and not any(weapon['pellets_per_shot'] > 1 for weapon in best['weapons'])
    annotate_equipment(best, model.catalogue, market)
    assert best['shopping']['total'] == -best_rank[1]
    return {**summary(best), 'evaluated_socket_plans': examined, 'engine_calls': examined * len(PROFILES)}


def benchmark(folder, with_bank):
    catalogue = Catalogue(folder)
    equipment = read_equipment(folder)
    assert equipment['downloaded_at']
    bank_fits = [[] for _ in SHIPS]
    generation = None
    if with_bank:
        generation = identity(catalogue, read_market(folder, catalogue=catalogue), equipment)
        directory = folder / 'precomputed' / generation
        run = subprocess.run(
            ['node', '-e', BANK], cwd=ROOT, input=json.dumps({'directory': str(directory), 'ships': SHIPS,
                'search': {'equipment_mode': REQUEST.equipment_mode, 'duration': REQUEST.duration,
                           'full_flight_power': REQUEST.full_flight_power}}),
            text=True, encoding='utf-8', capture_output=True, timeout=30)
        assert run.returncode == 0, run.stderr
        bank_fits = json.loads(run.stdout)

    results = []
    for ship_id, prepared in zip(SHIPS, bank_fits, strict=True):
        ship = catalogue.ships[ship_id]
        model = ShipModel(catalogue, ship)
        plans = shield_plans(model, equipment)
        isolated = shield_only(model, equipment, plans)
        exhaustive = shield_only(model, equipment, plans, prune=False)
        assert all(exhaustive[key] == value for key, value in isolated.items()
                   if key not in {'evaluated_socket_plans', 'engine_calls'})
        with patch.object(model, 'evaluate', wraps=model.evaluate) as engine:
            fresh = optimize(catalogue, ship, REQUEST, equipment, purchase=True, model=model)
            calls = engine.call_count
        for fit in [fresh['baseline'], *fresh['results']]:
            annotate_equipment(fit, catalogue, equipment)
        primary = summary(fresh['results'][0])
        assert (isolated['shield_hp'], isolated['cost']) == (primary['shield_hp'], primary['cost']), ship_id
        ready = [summary(fit) for fit in prepared]
        results.append({
            'ship': ship['Name'], 'id': ship_id, 'nominal_socket_plans': len(plans),
            'stock': summary(fresh['baseline']),
            'shield_only': isolated, 'exhaustive_shield_oracle_calls': exhaustive['engine_calls'],
            'fresh': {'engine_calls': calls, 'search_archive_evaluations': fresh['search']['evaluations'],
                      'results': list(map(summary, fresh['results']))},
            'ready_made': ready,
            'hosted_shield_handoff': bool(ready and ready[0]['other_swaps']),
        })
        if ship_id == 'AEGS_Avenger_Titan':
            results[-1]['shield_only_caps'] = {amount: shield_only(model, equipment, plans, amount)
                                               for amount in (0, 14999, 15000, 29999, 30000)}
    return {'version': catalogue.manifest['game_version'], 'model': MODEL_VERSION,
            'shop_cache': equipment['downloaded_at'], 'bank_generation': generation, 'ships': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', nargs='?', type=Path, default=ROOT / 'data')
    parser.add_argument('--skip-bank', action='store_true', help='Run the Python comparison without the saved bank.')
    args = parser.parse_args()
    print(json.dumps(benchmark(args.data.resolve(), not args.skip_bank), indent=2, ensure_ascii=True))
