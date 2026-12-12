"""Offline acceptance for the second review, using the pinned real snapshot.

--before reproduces the reviewed behavior from dcac122 without changing caches.
The normal run checks current discovery, prices, role coverage and exact scores.
"""
import argparse
import json
import subprocess
import sys
import time
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from citizensolver.catalogue import DEFAULT_DATA, Catalogue
from citizensolver.equipment import read_equipment
from citizensolver.market import read_market
from citizensolver.optimizer import Search, optimize, score
from citizensolver.precompute import compile_catalogue, descriptor, identity
from citizensolver.workbench import ACTIVITIES
from tests.precomputed_oracle import projection, reference_rank


def node(script, payload):
    result = subprocess.run(['node', '-e', script], input=json.dumps(payload), text=True,
                            encoding='utf-8', capture_output=True, timeout=120)
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def main(before=False, fits=False):
    c, market, equipment = Catalogue(), read_market(), read_equipment()
    original = '8b58bd8724c6f7c31ece1ac08588f860ea7d6ca5aaed9ee685f310593a158595'
    generation = original if before else identity(c, market, equipment)
    directory = Path(DEFAULT_DATA)/'precomputed'/generation
    index = json.loads((directory/'index.json').read_text(encoding='utf-8'))
    base = {'scope':'class','goal':'custom','activity':'combat','guided':True,
            'search':{'equipment_mode':'shop','weights':{'firepower':65,'shields':25,'handling':10},
                      'full_flight_power':True,'limit':5}}
    if fits:
        old_directory=Path(DEFAULT_DATA)/'precomputed'/original
        old_index=json.loads((old_directory/'index.json').read_text(encoding='utf-8'))
        requests=[]
        for ship in ('AEGS_Gladius','DRAK_Cutlass_Black','MISC_Freelancer_MAX','CRUS_Spirit_C1'):
            for setting in ({'min_range':2500},{'max_em':8000},{'weights':{'firepower':20,'stealth':80}}):
                requests.append({**base,'scope':'ship','ship':ship,'guided':False,
                                 'search':{**base['search'],**setting,'limit':1}})
        script="""const R=require('./citizensolver/static/ranking.js'),p=JSON.parse(require('fs').readFileSync(0,'utf8'));
console.log(JSON.stringify(p.requests.map(b=>({ship:b.ship,before:R.rank(p.old,b).results.map(r=>r.score),after:R.rank(p.index,b).results.map(r=>r.score)}))));"""
        rows=node(script,{'old':old_index,'index':index,'requests':requests})
        deadline=time.monotonic()+300
        for row,body in zip(rows,requests):
            assert time.monotonic()<deadline,'Bounded fit comparison timed out'
            fresh=optimize(c,c.ship(body['ship']),Search(**{**body['search'],'goal':body['goal'],'beam':3,'passes':1,'max_evaluations':3000}),equipment)
            row.update(constraints=body['search'],fresh=[r['score'] for r in fresh['results']])
        result={'fits':rows}
        path=Path(__file__).with_name('review2-fits-2026-11-13.json')
    elif before:
        sources = '\n'.join(subprocess.check_output(['git','show',f'dcac122:citizensolver/static/{name}'],
                            text=True,encoding='utf-8') for name in ('ranking.js','ship-ui.js'))
        requests = [base, {**base,'max_auec':500000}, {**base,'max_auec':5000000},
                    {**base,'guided':False,'search':{**base['search'],'limit':15}}]
        script = sources + """
const p=JSON.parse(require('fs').readFileSync(0,'utf8'));
console.log(JSON.stringify({searches:p.requests.map(b=>BuildRanking.rank(p.index,b)),
  cutlass:ShipUI.pickerRows(p.index.ships.map(e=>e.ship),p.index.market,'cutlass').slice(0,3)}));
"""
        result = node(script, {'index':index,'requests':requests})
        for report in result['searches']:
            for row in report['results']:
                detail=json.loads((directory/row['file']).read_text(encoding='utf-8'))
                build=detail['builds'][row['id']]
                row.update(stock_damage=detail['baseline']['metrics']['reference_duration_dps'] if detail['baseline'] else None,
                           upgrade_cost=build['shopping']['total'])
            report['results']=[{k:r[k] for k in ('ship','score','stock_damage','upgrade_cost','metrics')} for r in report['results']]
            report.pop('data',None)
            report.pop('searches',None)
        result['carrier_dependent']=[e['ship']['id'] for e in index['ships'] if e.get('quantum_drive') is False and not e['roster_exclusions'][0]]
        path=Path(__file__).with_name('review2-reproduced-2026-11-13.json')
    else:
        details={e['ship']['id']:json.loads((directory/e['file']).read_text(encoding='utf-8')) for e in index['ships']}
        requests=[]
        for activity, definition in ACTIVITIES.items():
            for budget in (None,500000,2000000,5000000,10000000):
                for size in (None,'small','medium','large'):
                    requests.append({**base,'activity':activity,'goal':definition['goal'],'role_first':True,
                        'max_auec':budget,'ship_size':size,'search':{**base['search'],'equipment_mode':'stock',
                        'weights':{'cargo':40,'shields':20,'speed':20,'handling':20} if activity=='general' else
                            {'cargo':65,'shields':15,'speed':15,'handling':5} if activity=='hauling' else base['search']['weights']}})
        cases=[{'body':body,'expected':projection(reference_rank(c,index,details,body,equipment))} for body in requests]
        parity=subprocess.run(['node','tests/ranking_parity.js'],input=json.dumps({'index':index,'details':details,'cases':cases}),
                              text=True,encoding='utf-8',capture_output=True,timeout=120)
        assert parity.returncode==0,parity.stderr
        summaries={}
        nonempty=singles=0
        for body,case in zip(requests,cases):
            results=case['expected']['results']
            nonempty+=bool(results); singles+=len(results)==1
            for row in results:
                entry=next(e for e in index['ships'] if e['ship']['id']==row['ship'])
                assert entry['quantum_drive'] and entry['ship']['role'] in ACTIVITIES[body['activity']]['roles']
                assert not entry['roster_exclusions'][0]
                if body['max_auec'] is not None:
                    assert 0<index['market']['ships'][row['ship'].casefold()]['auec']<=body['max_auec']
                if row['equipment']:
                    assert any(d['equipment']==row['equipment'] and not d['swaps'] for d in details[row['ship']]['builds'].values())
                if body['goal'] not in {'catalogue','cargo'}:
                    assert row['score']==score(row['metrics'],body['goal'],body['search']['weights'])
            if body['max_auec'] is None and body['ship_size'] is None:
                summaries[body['activity']]=[{'ship':r['ship'],'score':r['score'],'damage':r['metrics'].get('reference_duration_dps')} for r in results]
        refreshed=deepcopy(market); refreshed['downloaded_at']='2099-01-01T00:00:00Z'
        changed=deepcopy(equipment);changed['downloaded_at']='2099-01-01T00:00:00Z'
        key=next(iter(refreshed['ships']));refreshed['ships'][key]['auec']=12345
        quoted=next(v for v in changed['items'].values() if v['offers']);quoted['offers'][0]['price']+=123
        started=time.monotonic()
        try:
            with patch('citizensolver.precompute.optimize',side_effect=AssertionError('Price refresh called optimizer')):
                current=compile_catalogue(c,refreshed,changed)
            assert current['generation']==generation and descriptor(c,refreshed,changed)['ready']
            refresh_seconds=time.monotonic()-started
        finally:
            compile_catalogue(c,market,equipment)
        result={'generation':generation,'cases':len(cases),'nonempty':nonempty,'single_result':singles,
                'summaries':summaries,'price_only_refresh_seconds':refresh_seconds,'parity':json.loads(parity.stdout)}
        path=Path(__file__).with_name('review2-verified-2026-11-13.json')
    path.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'receipt':str(path),'generation':generation,'searches':len(result.get('searches',[])),
                      **{k:v for k,v in result.items() if k in ('carrier_dependent','summaries','cases','nonempty','single_result','price_only_refresh_seconds')}},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--before',action='store_true');parser.add_argument('--fits',action='store_true')
    args=parser.parse_args();main(args.before,args.fits)
