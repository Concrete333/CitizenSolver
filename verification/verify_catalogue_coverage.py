"""Pinned-snapshot coverage and transport acceptance; no external reads.

--before saves the twelve fresh-search reproductions. The normal run checks the
current bank against that receipt and tests lossless transport in Node.
"""
import argparse
import gzip
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from citizensolver.catalogue import DEFAULT_DATA, Catalogue
from citizensolver.equipment import read_equipment
from citizensolver.market import read_market
from citizensolver.optimizer import Search, optimize
from citizensolver.precompute import identity
from citizensolver.workbench import ACTIVITIES
from tests.precomputed_oracle import projection, reference_rank

RECEIPT = Path(__file__).with_name('catalogue-coverage-before-2026-11-13.json')
BEFORE_GENERATION = '81b9fb4491ec8ca19ec72a708bf039f80133b42474b89bf066e3fe40e43d13ed'


def node(source, payload):
    process = subprocess.run(['node', '-e', source], input=json.dumps(payload),
                             text=True, encoding='utf-8', capture_output=True, timeout=120)
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def main(before):
    c, market, equipment = Catalogue(), read_market(), read_equipment()
    assert c.manifest['revision'] == '1fc283c48f620d2e43974cb99b0dfb6ac68ddb28'
    directory = Path(DEFAULT_DATA) / 'precomputed' / (BEFORE_GENERATION if before else identity(c, market, equipment))
    index = json.loads((directory / 'index.json').read_text(encoding='utf-8'))
    weights = {'firepower': 65, 'shields': 25, 'handling': 10}
    requests = [{'scope': 'ship', 'ship': ship, 'goal': 'custom', 'guided': False,
                 'search': {'equipment_mode': 'shop', 'weights': weights, 'full_flight_power': True,
                            'limit': 1, **setting}}
                for ship in ('AEGS_Gladius', 'DRAK_Cutlass_Black', 'MISC_Freelancer_MAX', 'CRUS_Spirit_C1')
                for setting in ({'min_range': 2500}, {'max_em': 8000}, {'weights': {'firepower': 20, 'stealth': 80}})]
    scores = node("""const R=require('./citizensolver/static/ranking.js'),p=JSON.parse(require('fs').readFileSync(0,'utf8'));
console.log(JSON.stringify(p.requests.map(b=>R.rank(p.index,b).results.map(r=>({score:r.score,metrics:r.metrics})))));""",
                  {'index': index, 'requests': requests})
    result = {'revision': c.manifest['revision'], 'model': index['model_version'],
              'generation': index['generation'], 'cases': []}
    if before:
        deadline = time.monotonic() + 600
        for request, saved in zip(requests, scores):
            assert time.monotonic() < deadline, 'Fresh comparison exceeded its bound'
            fresh = optimize(c, c.ship(request['ship']), Search(goal='custom', beam=3, passes=1,
                             max_evaluations=3000, **request['search']), equipment)
            row = {'request': request, 'saved': saved,
                   'fresh': [{'score': r['score'], 'metrics': r['metrics']} for r in fresh['results']]}
            result['cases'].append(row)
            print(request['ship'], {k: request['search'][k] for k in ('min_range', 'max_em', 'weights') if k in request['search']},
                  'saved', [r['score'] for r in saved], 'fresh', [r['score'] for r in row['fresh']], flush=True)
        result['index_bytes'] = (directory / 'index.json').stat().st_size
        result['index_gzip_bytes'] = len(gzip.compress((directory / 'index.json').read_bytes(), mtime=0))
        result['gzip_level'] = 9
        path = RECEIPT
    else:
        original = json.loads(RECEIPT.read_text(encoding='utf-8'))
        assert (original['revision'], original['model']) == (result['revision'], result['model'])
        for request, saved, previous in zip(requests, scores, original['cases']):
            assert request == previous['request']
            assert previous['fresh'] and saved, request
            assert saved[0]['score'] >= previous['fresh'][0]['score'] - 1e-12, request
            result['cases'].append({'request': request, 'before': previous['saved'], 'after': saved,
                                    'fresh': previous['fresh']})
        wire = json.loads((directory / 'ranking.json').read_text(encoding='utf-8'))
        result['transport'] = node("""const assert=require('assert/strict'),R=require('./citizensolver/static/ranking.js');
const p=JSON.parse(require('fs').readFileSync(0,'utf8')),decoded=R.decode(p.wire);
assert.deepEqual(decoded,p.index);
for(const b of p.requests) assert.deepEqual(R.rank(decoded,b),R.rank(p.index,b));
console.log(JSON.stringify({lossless:true,ranking_cases:p.requests.length}));""",
                                  {'index': index, 'wire': wire, 'requests': requests})
        previous_dir = directory.parent / original['generation']
        previous_index = json.loads((previous_dir / 'index.json').read_text(encoding='utf-8'))
        result['previous_server_gzip_bytes'] = len(gzip.compress(
            (previous_dir / 'index.json').read_bytes(), compresslevel=5, mtime=0))
        details, preserved = {}, 0
        for entry in index['ships']:
            detail = json.loads((directory / entry['file']).read_text(encoding='utf-8'))
            previous = json.loads((previous_dir / entry['file']).read_text(encoding='utf-8'))
            details[entry['ship']['id']] = detail
            for key, old in previous['builds'].items():
                current = detail['builds'][key]
                for field in ('metrics', 'equipment', 'power', 'swaps', 'mounts'):
                    assert old.get(field) == current.get(field), (entry['ship']['id'], key, field)
                preserved += 1
        result['preserved_builds'] = preserved
        guided = [{'scope': 'class', 'goal': definition['goal'], 'activity': activity,
                   'guided': True, 'role_first': True, 'max_auec': budget, 'ship_size': size,
                   'search': {'equipment_mode': 'stock', 'full_flight_power': True, 'limit': 5,
                              'weights': {'cargo':40,'shields':20,'speed':20,'handling':20} if activity == 'general'
                              else {'cargo':65,'shields':15,'speed':15,'handling':5} if activity == 'hauling' else weights}}
                  for activity, definition in ACTIVITIES.items()
                  for budget in (None, 500000, 2000000, 5000000, 10000000)
                  for size in (None, 'small', 'medium', 'large')]
        result['guided_unchanged'] = node("""const assert=require('assert/strict'),R=require('./citizensolver/static/ranking.js');
const p=JSON.parse(require('fs').readFileSync(0,'utf8')),decoded=R.decode(p.wire);
const project=r=>r.results.map(({ship,id,score,metrics,budget_unknown})=>({ship,id,score,metrics,budget_unknown}));
for(const b of p.requests) assert.deepEqual(project(R.rank(decoded,b)),project(R.rank(p.previous,b)));
console.log(JSON.stringify({cases:p.requests.length}));""",
                                        {'wire': wire, 'previous': previous_index, 'requests': guided})
        cases = [{'body': b, 'expected': projection(reference_rank(c, index, details, b, equipment))}
                 for b in guided + requests]
        parity = subprocess.run(['node', 'tests/ranking_parity.js'], input=json.dumps(
            {'index': index, 'encoded': wire, 'details': details, 'cases': cases}),
            text=True, encoding='utf-8', capture_output=True, timeout=120)
        assert parity.returncode == 0, parity.stderr
        result['python_parity'] = json.loads(parity.stdout)
        for name in ('index', 'ranking'):
            data = (directory / (name + '.json')).read_bytes()
            result[name + '_bytes'] = len(data)
            result[name + '_gzip_bytes'] = len(gzip.compress(data, mtime=0))
            result[name + '_server_gzip_bytes'] = len(gzip.compress(data, compresslevel=5, mtime=0))
        assert result['ranking_bytes'] < original['index_bytes'] * .6
        assert result['ranking_gzip_bytes'] < original['index_gzip_bytes']
        path = RECEIPT.with_name('catalogue-coverage-verified-2026-11-13.json')
    path.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({'receipt': str(path), 'cases': len(result['cases']),
                      **{k: v for k, v in result.items() if k.endswith('_bytes') or k == 'transport'}}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--before', action='store_true')
    main(parser.parse_args().before)
