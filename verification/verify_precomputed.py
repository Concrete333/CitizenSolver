"""Offline real-snapshot acceptance. Run after `python -m citizensolver precompute`.

Writes ignored evidence beside this script. No downloads, activation or deployment.
"""
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from citizensolver.catalogue import Catalogue, DEFAULT_DATA
from citizensolver.engine import ShipModel, MODEL_VERSION
from citizensolver.market import read_market
from citizensolver.equipment import read_equipment
from citizensolver.precompute import identity
from citizensolver.workbench import OBJECTIVES
from tests.precomputed_oracle import reference_rank, projection


def main(receipt_name='precompute-verified-2026-11-13.json'):
    started = time.monotonic()
    c, market, equipment = Catalogue(), read_market(), read_equipment()
    directory = Path(DEFAULT_DATA) / 'precomputed' / identity(c, market, equipment)
    index = json.loads((directory / 'index.json').read_text(encoding='utf-8'))
    details = {e['ship']['id']: json.loads((directory / e['file']).read_text(encoding='utf-8')) for e in index['ships']}
    replayed = 0
    for ship_id, detail in details.items():
        model = None
        for candidate in detail['builds'].values():
            model = model or ShipModel(c, c.ships[ship_id])
            actual = model.evaluate(candidate['swaps'], pips=candidate['power']['allocation'],
                                    duration=120, full_flight_power=True)
            assert actual['feasible'] and actual['metrics'] == candidate['metrics'], ship_id
            assert actual['equipment'] == candidate['equipment'] and json.loads(json.dumps(actual['power'])) == candidate['power'], ship_id
            replayed += 1
    print(f'Exact replay passed: {replayed} saved builds', flush=True)
    base = {'scope':'class','goal':'custom','guided':True,'activity':'combat','search':{
        'equipment_mode':'shop','full_flight_power':True,'weights':{'firepower':65,'shields':25,'handling':10},'limit':3}}
    requests = [{**base,'goal':o['id'],'activity':'hauling' if o['id']=='cargo' else 'general'} for o in OBJECTIVES]
    requests += [{**base,**f} for f in ({'ship_size':'small'}, {'ship_size':'medium'}, {'ship_size':'large'},
        {'role':'Medium Fighter'}, {'role':'fighter'}, {'max_crew':1}, {'max_crew':2}, {'max_auec':5000000},
        {'max_auec':5000000,'include_unknown_prices':True}, {'max_usd':300}, {'max_auec':5000000,'max_usd':300},
        {'require_ingame':True}, {'hangar':'Small'}, {'include_variants':True}, {'activity':'hauling','min_cargo':100})]
    requests += [{**base,'activity':'general','search':{**base['search'],**s}} for s in (
        {'equipment_mode':'stock'}, {'equipment_mode':'best'}, {'min_range':2000}, {'min_shield':100000},
        {'min_shield':1e12}, {'max_em':1000}, {'max_ir':1000}, {'min_pitch':50}, {'min_yaw':60}, {'min_velocity':1800},
        {'weights':{'hull':50,'armor':50}}, {'weights':{'cargo':65,'shields':15,'speed':15,'handling':5}},
        {'weights':{'stealth':100}}, {'weights':{'handling':75,'firepower':20,'shields':5}})]
    requests += [{**base,'scope':'ship','ship':ship,'guided':guided,'search':{**base['search'],'limit':5}}
                 for ship in ('AEGS_Gladius','DRAK_Cutlass_Black','RSI_Meteor') for guided in (True, False)]
    before_path = Path(__file__).with_name('precompute-before-2026-11-13.json')
    before = json.loads(before_path.read_text(encoding='utf-8')) if before_path.exists() else []
    requests += [r['request'] for r in before]
    cases, selected_ships = [], set()
    for body in requests:
        expected = projection(reference_rank(c,index,details,body,equipment))
        selected_ships.update(r['ship'] for r in expected['results'])
        cases.append({'body':body,'expected':expected})
    payload = {'index':index,'encoded':json.loads((directory/'ranking.json').read_text(encoding='utf-8')),'details':{k:details[k] for k in selected_ships},'cases':cases}
    node = subprocess.run(['node','tests/ranking_parity.js'],input=json.dumps(payload),capture_output=True,
                          text=True,encoding='utf-8',timeout=120)
    if node.returncode:
        raise AssertionError(node.stderr)
    parity = json.loads(node.stdout)
    comparison = []
    for original, case in zip(before, cases[-len(before):] if before else []):
        # The bank can find different candidates; their score formula stays identical.
        old = original.get('report', original.get('result', original))
        comparison.append({'before':[{'ship':r['ship']['id'],'score':r['score']} for r in old['results']],
                           'precomputed':[{'ship':r['ship'],'score':r['score']} for r in case['expected']['results']]})
    receipt = {'revision':c.manifest['revision'],'model_version':MODEL_VERSION,'generation':index['generation'],
        'ships':len(index['ships']),'replayed_builds':replayed,'parity':parity,'original_search_comparison':comparison,
        'index_bytes':(directory/'index.json').stat().st_size,
        'detail_bytes':sum((directory/e['file']).stat().st_size for e in index['ships']),
        'seconds':time.monotonic()-started}
    Path(__file__).with_name(receipt_name).write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print(json.dumps({**receipt,'parity':{'cases':parity['cases'],'median_ms':statistics.median(parity['ranking_ms']),
                                       'max_ms':max(parity['ranking_ms'])}},indent=2),flush=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--receipt', default='precompute-verified-2026-11-13.json')
    main(parser.parse_args().receipt)
