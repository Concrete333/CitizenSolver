"""Replay the equipment audit against the installed catalogue and ready-made builds."""

import argparse
import json
import math
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from citizensolver.catalogue import Catalogue, kind  # noqa: E402
from citizensolver.engine import MODEL_VERSION, ShipModel  # noqa: E402
from citizensolver.equipment import annotate_equipment, read_equipment  # noqa: E402
from citizensolver.insights import military_a_radars  # noqa: E402
from citizensolver.market import read_market  # noqa: E402
from citizensolver.optimizer import GOALS, Search  # noqa: E402
from citizensolver.precompute import identity  # noqa: E402
from citizensolver.stealth_finder import quiet_fit  # noqa: E402
from citizensolver.workbench import search_workbench  # noqa: E402

TITAN = 'AEGS_Avenger_Titan'
ECLIPSE = 'AEGS_Eclipse'
GLADIUS = 'AEGS_Gladius'
CUTLASS = 'DRAK_Cutlass_Black'
SYULEN = 'GAMA_Syulen'
FREELANCER = 'MISC_Freelancer'
RHADA = 'SHLD_BEHR_S01_5SA_SCItem'
DPS = 'reference_duration_dps'
QUICK = {'equipment_mode': 'shop', 'full_flight_power': True, 'duration': 120,
         'beam': 3, 'passes': 1, 'max_evaluations': 3000, 'limit': 5}

RENDER_AND_RANK = r"""
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const R=require('./citizensolver/static/ranking.js'), UI=require('./citizensolver/static/ship-ui.js');
const p=JSON.parse(fs.readFileSync(0,'utf8'));
const index=R.decode(JSON.parse(fs.readFileSync(p.index,'utf8')));
const render=(report,row,i)=>UI.cardHTML(row,i,report,'');
const optional=render(p.cutlass,p.cutlass.results[1],1);
assert.match(optional,/Same result, more parts/);
assert.match(optional,/Adds 4 × M5A Cannon for 300,580 aUEC more, with the same shield strength/);
const rhada=UI.shoppingHTML(p.rhada);
assert.match(rhada,/Patch 4\.10\.[01]</);
assert.doesNotMatch(rhada,/Patch 4\.10\.3</);
const hydrated=(body)=>{
  const report=R.rank(index,body);
  const details={};
  for(const {ship,file} of report.results)
    details[ship.id] ??= JSON.parse(fs.readFileSync(path.join(p.directory,file),'utf8'));
  return R.hydrate(index,report,details);
};
const hostedShieldHandoff=report=>report.request.upgrade && ['shields','shield_regen'].includes(report.goal)
  && report.results[0]?.loadout.some(row=>row.changed && row.type!=='Shield');
const rows=p.bankCases.map(body=>{
  const report=hydrated(body);
  for(const b of report.results) {
    assert.equal(b.feasible,true);
    if(body.search.equipment_mode==='stock') assert.equal(b.shopping.total,0);
  }
  return {ship:body.ship,goal:body.goal,mode:body.search.equipment_mode,
          results:report.results.map(r=>({price:r.shopping.total,score:r.score,swaps:r.swaps})),
          skipped:report.skipped.map(row=>row.reason), shieldHandoff:hostedShieldHandoff(report) || false};
});
process.stdout.write(JSON.stringify(rows));
"""


def request(ship, goal, *, budget=None, mode='shop', starting=None, **settings):
    body = {'ship': ship, 'scope': 'ship', 'goal': goal, 'upgrade': True, 'activity': 'custom',
            'max_parts_auec': budget, 'search': {**QUICK, 'equipment_mode': mode, **settings}}
    if starting is not None:
        body.update(base_swaps=starting['swaps'], base_pips=starting['power']['allocation'])
        body['search']['seed_swaps'] = starting['swaps']
    return body


def equipment_audit(folder):
    catalogue = Catalogue(folder)
    equipment = read_equipment(folder)
    market = read_market(folder, catalogue=catalogue)
    assert catalogue.manifest['game_version'] == '4.10.3-LIVE.13165946'
    assert MODEL_VERSION == 'scm-estimate-11'
    coverage = Counter()

    def live(body, component_market=equipment, *, allow_low_flight=False):
        report = search_workbench(catalogue, body, market=market, component_market=component_market)
        coverage['local requests'] += 1
        coverage['local searches with results'] += bool(report['results'])
        coverage['local returned builds'] += len(report['results'])
        coverage['candidate evaluations'] += sum(r['evaluations'] for r in report['searches'])
        checks = Search(**{**body['search'], 'goal': body['goal']})
        budget = body['max_parts_auec']
        for build in report['results']:
            assert build['feasible'], body
            assert all(build['equipment'][port] == item for port, item in checks.locks.items()), body
            metrics, shopping = build['metrics'], build['shopping']
            minimums = [('shield_hp', checks.min_shield), ('pitch', checks.min_pitch), ('yaw', checks.min_yaw),
                        ('minimum_weapon_range', checks.min_range), ('minimum_projectile_speed', checks.min_velocity),
                        ('reference_medium_duration_dps' if checks.goal == 'fitted_combat' else DPS, checks.min_dps)]
            assert all(not minimum or metrics[key] >= minimum for key, minimum in minimums), body
            assert checks.max_em is None or metrics['em'] <= checks.max_em, body
            assert checks.max_ir is None or metrics['ir'] <= checks.max_ir, body
            if budget is not None:
                assert shopping['complete'] and 0 <= shopping['total'] <= budget, body
            if shopping['complete']:
                assert shopping['total'] == sum(row['quantity'] * row['unit_price'] for row in shopping['items'])
            if checks.equipment_mode == 'stock':
                assert shopping['total'] == 0, body
            if checks.equipment_mode == 'shop':
                assert shopping['complete'], body
            if checks.full_flight_power and not allow_low_flight:
                assert all(build['power']['allocation'][r['port']] == build['power']['bounds'][r['port']][1]
                           for r in build['loadout'] if r['type'] == 'FlightController'), body
        return report

    models = {ship: ShipModel(catalogue, catalogue.ships[ship]) for ship in (TITAN, GLADIUS, SYULEN)}
    starting = models[TITAN].evaluate(profile='stealth')
    flight = next(port for port, item in models[TITAN].active.items() if kind(item) == 'FlightController')
    start = live(request(TITAN, 'stealth', budget=0, mode='stock', starting=starting), allow_low_flight=True)
    low = start['results'][0]
    assert low['power']['allocation'][flight] == 1 and low['power']['bounds'][flight][1] == 4
    assert 'full flight-controller pips required' in low['explanation']['operating_assumptions']

    limits = dict(damage_floor=0, min_dps=340, max_em=11100)
    blocked = live(request(GLADIUS, 'stealth', mode='stock', **limits))
    assert not blocked['results'] and blocked['searches'][0]['evaluations'] == 3
    silent = models[GLADIUS].evaluate(profile='stealth', full_flight_power=True)
    manual = models[GLADIUS].evaluate(pips={**silent['power']['allocation'], 'weapons': 2}, full_flight_power=True)
    assert manual['feasible'] and manual['metrics'][DPS] >= limits['min_dps']
    assert manual['metrics']['em'] <= limits['max_em']

    ceilings = [0, 14999, 15000, 29999, 30000, None]
    shields = [live(request(TITAN, 'shields', budget=amount)) for amount in ceilings]
    assert [r['results'][0]['metrics']['shield_hp'] for r in shields] == [4320, 4320, 5160, 5160, 6000, 6000]
    assert [r['results'][0]['shopping']['total'] for r in shields] == [0, 0, 15000, 15000, 30000, 30000]
    rhada_build = shields[4]['results'][0]
    rhada = rhada_build['shopping']['items'][0]
    patch = catalogue.manifest['game_version'].split('-')[0]
    assert rhada['id'] == RHADA and rhada['quantity'] == 2
    assert min(o['price'] for o in rhada['offers'] if o['game_version'] == patch) == 15553
    patch_only = {**equipment, 'items': {key: {**item, 'offers': [o for o in item['offers'] if o['game_version'] == patch]}
                                        for key, item in equipment['items'].items()}}
    same_patch = live(request(TITAN, 'shields', budget=30000), patch_only)
    assert same_patch['results'][0]['metrics']['shield_hp'] < 6000
    offer_patches = Counter(o['game_version'] for item in equipment['items'].values() for o in item['offers'])
    no_current = sum(not item['offers'] for item in patch_only['items'].values())
    first_purchase = shields[2]['results'][0]
    fitted_port = next(port for port, item in first_purchase['swaps'].items() if item == RHADA)
    for amount, total, strength in ((14999, 0, 5160), (15000, 15000, 6000)):
        next_fit = live(request(TITAN, 'shields', budget=amount, starting=first_purchase,
                                locks={fitted_port: RHADA}))['results'][0]
        assert (next_fit['shopping']['total'], next_fit['metrics']['shield_hp']) == (total, strength)
        if total:
            assert next_fit['shopping']['items'][0]['quantity'] == 1

    cutlass = live(request(CUTLASS, 'shields'))
    cheapest, optional = cutlass['results']
    assert cheapest['score'] == optional['score'] == 10000
    assert (cheapest['shopping']['total'], optional['shopping']['total']) == (29992, 330572)
    assert optional['metrics']['shield_regen'] < cheapest['metrics']['shield_regen'] * .57
    assert optional['metrics']['signature'] > cheapest['metrics']['signature']
    assert len(shields[-1]['results']) == 2 and all(b['score'] == 6000 for b in shields[-1]['results'])

    eclipse = [live(request(ECLIPSE, 'stealth', damage_floor=floor)) for floor in (0, .5, .9, 1)]
    eclipse += [live(request(ECLIPSE, 'stealth', budget=limit)) for limit in (23904, 47809, 47810)]
    stocks = [r['results'][0] for r in eclipse]
    assert [b['shopping']['total'] for b in stocks] == [21370, 21370, 47810, 53440, 21370, 34590, 47810]
    assert stocks[0]['metrics'][DPS] > eclipse[0]['baseline']['metrics'][DPS]
    assert stocks[0]['metrics']['signature'] < stocks[2]['metrics']['signature']
    assert stocks[0]['metrics'][DPS] < .9 * eclipse[2]['searches'][0]['best_feasible_reference_duration_dps_found']
    weighted = [live(request(ECLIPSE, 'custom', weights=weights))['results'][0] for weights in
                [{'stealth': 100}, {'stealth': 99, 'firepower': 1}, {'stealth': 98, 'firepower': 2},
                 {'stealth': 80, 'firepower': 20}, {'stealth': 50, 'firepower': 50},
                 {'stealth': 20, 'firepower': 80}, {'firepower': 100}]]
    assert weighted[0]['shopping']['total'] == 21370 and weighted[3]['shopping']['total'] == 53440

    syulen = live(request(SYULEN, 'custom', weights={'stealth': 100}))
    assert syulen['baseline']['feasible'] and syulen['baseline']['metrics']['signature'] is None
    assert syulen['baseline']['metrics']['em'] is not None and syulen['baseline']['metrics']['ir'] is not None
    assert not syulen['results'] and 'required reference damage' in syulen['skipped'][0]['reason']
    assert models[SYULEN].ship.get('CrossSection') is None
    listed = {key for key, item in catalogue.items.items()
              if equipment['items'].get(str(item.get('UUID')).casefold(), {}).get('offers')}
    radars = military_a_radars(catalogue.by_type['Radar'])
    quiet = quiet_fit(catalogue, catalogue.ships[SYULEN], listed, radars)
    assert len(quiet['ranges_m']) == 3 and quiet['pips']['weapons'] == 0

    blade = live(request(GLADIUS, 'handling', mode='best'))['results'][0]
    blade_port = next(port for port, item in models[GLADIUS].active.items() if kind(item) == 'FlightController')
    fitting = next(row for row in blade['loadout'] if row['port'] == blade_port)
    standard = models[GLADIUS].evaluate()
    stock_blade = next(row for row in standard['loadout'] if row['port'] == blade_port)
    assert fitting['name'] == stock_blade['name'] and fitting['id'] != stock_blade['id']
    assert blade['shopping']['total'] is None
    assert any(row['id'] == fitting['id'] and row['unit_price'] is None for row in blade['shopping']['items'])
    stripped = models[GLADIUS].evaluate({blade_port: fitting['id']}, full_flight_power=True)
    annotate_equipment(stripped, catalogue, equipment)
    assert math.isclose(stripped['metrics']['maneuverability_score'], blade['score'])
    assert len(stripped['shopping']['items']) == 1
    assert not live(request(GLADIUS, 'handling', budget=0, mode='best'))['results'][0]['swaps']
    unknown_lock = live(request(GLADIUS, 'handling', budget=0, mode='best', locks={blade_port: fitting['id']}))
    assert not unknown_lock['results'] and 'within the parts budget' in unknown_lock['skipped'][0]['reason']
    no_shops = {'items': {}, 'downloaded_at': None}
    assert live(request(TITAN, 'shields', mode='stock'), no_shops)['results'][0]['shopping']['total'] == 0

    fitters = (TITAN, GLADIUS, ECLIPSE, CUTLASS, FREELANCER, SYULEN, 'ARGO_RAFT', 'DRAK_Vulture')
    for ship in fitters:
        for goal in GOALS:
            live(request(ship, goal, mode='stock'))
    for ship in (TITAN, CUTLASS, FREELANCER):
        for goal in ('fitted_combat', 'shield_regen', 'damage', 'balanced'):
            live(request(ship, goal))
    for duration in (1, 120, 3600):
        for floor in (0, 600, 30000):
            live(request(GLADIUS, 'burst', mode='stock', duration=duration, min_range=floor, min_velocity=floor))
    for people in (1, 2, 3):
        live({**request(FREELANCER, 'fitted_combat', budget=0), 'people': people})
    for bounds in ({'min_shield': 1e6}, {'min_pitch': 1e6}, {'min_yaw': 1e6}, {'max_ir': 0},
                   {'max_em': 0}, {'min_dps': 1e6}, {'min_range': 1e6}, {'min_velocity': 1e6}):
        assert not live(request(TITAN, 'damage', mode='stock', **bounds))['results']

    directory = folder / 'precomputed' / identity(catalogue, market, equipment)
    cases = [request(ship, goal, mode=mode) for ship, goal, mode in
             ((TITAN, 'shields', 'shop'), (CUTLASS, 'shields', 'shop'), (GLADIUS, 'handling', 'best'),
              (SYULEN, 'stealth', 'shop'), (FREELANCER, 'fitted_combat', 'stock'), (ECLIPSE, 'stealth', 'shop'))]
    run = subprocess.run(['node', '-e', RENDER_AND_RANK], cwd=ROOT, input=json.dumps(
        {'index': str(directory / 'index.json'), 'directory': str(directory), 'bankCases': cases,
         'cutlass': cutlass, 'rhada': rhada_build}), text=True, encoding='utf-8',
        capture_output=True, timeout=30)
    assert run.returncode == 0, run.stderr
    bank = json.loads(run.stdout)
    assert bank[0]['results'][0]['price'] == 180290 and bank[0]['shieldHandoff']
    assert bank[1]['results'][0]['price'] == 120000 and not bank[1]['shieldHandoff']
    assert bank[0]['results'][0]['score'] == rhada_build['score']
    assert bank[1]['results'][0]['score'] == cheapest['score']
    coverage['ready-made browser rank and hydration requests'] = len(bank)
    return {
        'game': catalogue.manifest['game_version'], 'model': MODEL_VERSION, 'revision': catalogue.manifest['revision'],
        'component_shop_cache': equipment['downloaded_at'], 'catalogue_ships': len(catalogue.ships),
        'coverage': coverage, 'offer_patches': offer_patches, 'items_in_shop_cache': len(equipment['items']),
        'shop_items_missing_current_patch_quotes': no_current,
        'E01': {'reported_flight_pips': low['power']['allocation'][flight], 'required': low['power']['bounds'][flight][1]},
        'E02': {'manual_dps': manual['metrics'][DPS], 'manual_em': manual['metrics']['em'], 'auto': blocked['skipped']},
        'E03': {'rhada_quotes': rhada['offers'], 'same_patch_result': same_patch['results'][0]['shopping']},
        'E04': [{'cost': r['shopping']['total'], 'dps': r['metrics'][DPS], 'shield_hp': r['score'],
                 'regen': r['metrics']['shield_regen'], 'signature': r['metrics']['signature']} for r in cutlass['results']],
        'E05': {'floor_and_budget_cases': [{'price': b['shopping']['total'], 'dps': b['metrics'][DPS],
                                          'signature': b['metrics']['signature']} for b in stocks],
                'custom_cases_cost': [b['shopping']['total'] for b in weighted]},
        'E06': {'missing': syulen['skipped'], 'passive_ranges_m': quiet['ranges_m']},
        'E07': {'stock': stock_blade['id'], 'selected': fitting['id'], 'display_name': fitting['name'],
                'target_stat': blade['score'], 'parts_to_buy': [r['name'] for r in blade['shopping']['items']]},
        'ready-made': bank,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path, nargs='?', default=ROOT / 'data')
    print(json.dumps(equipment_audit(parser.parse_args().data.resolve()), indent=2, ensure_ascii=True))
