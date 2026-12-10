"""Exercise fitted combat on public 4.10.3 through local and generated static routes."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Thread
import time
from unittest.mock import patch
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from citizensolver.catalogue import Catalogue
from citizensolver.equipment import read_equipment
from citizensolver.market import read_market
from citizensolver.precompute import compile_catalogue, export_site
from citizensolver.server import handler
from verification.verify_patch_migration import spec


SHIPS = {'MISC_Freelancer', 'MISC_Freelancer_MAX', 'AEGS_Avenger_Titan', 'AEGS_Gladius',
         'DRAK_Cutlass_Black', 'ANVL_Hurricane', 'RSI_Scorpius', 'RSI_Hermes', 'ARGO_RAFT'}
REQUEST = {'scope': 'ship', 'ship': 'MISC_Freelancer', 'goal': 'fitted_combat', 'upgrade': True,
           'search': {'equipment_mode': 'shop', 'full_flight_power': True, 'beam': 3, 'passes': 1, 'max_evaluations': 3000}}
CLIENT = r"""
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path');
const test=JSON.parse(fs.readFileSync(0,'utf8'));
const R=require(path.resolve(test.assets,'ranking.js')), S=require(path.resolve(test.assets,'session.js'));
const UI=require(path.resolve(test.assets,'ship-ui.js'));
const index={...R.decode(test.stock),market:test.options.market};
const base={scope:'class',max_auec:5000000,require_ingame:true,search:{}};
const area=report=>[...report.results,...report.remaining];
const rounds=(who)=>S.rank(index,base,{who,activities:['combat']});
const solo=rounds('alone'), crew=rounds('friend');
const rowOf=report=>area(report).find(r=>r.ship.id==='MISC_Freelancer');
const text=html=>[...html.matchAll(/<strong>([^<]*)<\/strong>|<p class="role">([^<]*)<\/p>/g)].map(m=>m[1] || m[2]);
const metric='reference_medium_duration_dps';
const display=r=>({id:r.ship.id,name:r.ship.name,dps:r.metrics[metric],shield:r.metrics.shield_hp,
                   guns:r.fitted_combat.guns, price:r.market.auec});
const card=(row,i,r)=>UI.sessionCardHTML(row,i,r,index.activities);
assert.equal(rowOf(solo).fitted_combat.guns,4);
assert.equal(rowOf(crew).fitted_combat.guns,6);
assert.ok(rowOf(crew).score>rowOf(solo).score);
for(const report of [solo,crew]) {
  const row=rowOf(report);
  assert.match(card(row,0,report),/gun damage in 120 seconds against .* armor/);
  assert.doesNotMatch(card(row,0,report),/duels|bounty times|Players say/);
}
assert.notEqual(solo.results[0].ship.id,crew.results[0].ship.id);
const held=R.rank(index,{scope:'ship',ship:'RSI_Hermes',goal:'fitted_combat',people:2,search:{equipment_mode:'stock'}});
assert.match(held.skipped[0].reason,/ownership unresolved for the remote turret/i);
const hermes=R.rank(index,{scope:'ship',ship:'RSI_Hermes',goal:'catalogue',search:{equipment_mode:'stock'}});
assert.equal(hermes.results[0].metrics.cargo_scu,288);
const hauling=S.rank(index,base,{who:'alone',length:'hour',activities:['hauling']});
assert.deepEqual(hauling.results.map(r=>r.ship.id),['ARGO_RAFT','MISC_Freelancer_MAX','MISC_Freelancer']);
const summary={solo:solo.results.map(display), crew:crew.results.map(display),
  freelancer:[text(card(rowOf(solo),0,solo)),text(card(rowOf(crew),0,crew))],
  hermes:{hold:held.skipped[0].reason,cargo:hermes.results[0].metrics.cargo_scu},
  hauling:hauling.results.map(r=>r.ship.id)};
const fitted=report=>{
  const r=report.results[0], html=UI.cardHTML(r,0,report,'');
  assert.match(html,/gun damage in 120 seconds against .* armor/);
  assert.match(html,/Shield strength/);
  assert.doesNotMatch(html,/duels|bounty times/);
  return {guns:r.fitted_combat.guns,dps:r.metrics[metric],shield:r.metrics.shield_hp,
          price:r.shopping.total, swaps:r.swaps, baseline:report.baseline.metrics[metric], visible:text(html)};
};
if(test.local) summary.upgrades=test.local.map(fitted);
if(test.bank) {
  const bank=R.decode(test.bank);
  const entry=bank.ships.find(row=>row.ship.id===test.request.ship);
  summary.upgrades=[1,2].map(people=>fitted(R.hydrate(bank,R.rank(bank,{...test.request,people}),{[entry.ship.id]:test.details})));
  const stale={...bank}; delete stale.fitted_reference;
  assert.throws(()=>R.rank(stale,{...test.request,people:2}),/Prepare new builds/);
}
assert.equal(summary.upgrades[0].guns,4);
assert.equal(summary.upgrades[1].guns,6);
process.stdout.write(JSON.stringify(summary));
"""


def request_at(server, path, payload=None):
    request = Request(f'http://127.0.0.1:{server.server_port}{path}',
                      data=None if payload is None else json.dumps(payload).encode(),
                      headers={'Content-Type': 'application/json'})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def local_upgrade(server, people):
    job = request_at(server, '/api/search', {**REQUEST, 'people': people})['id']
    end = time.monotonic() + 30
    while time.monotonic() < end:
        status = request_at(server, '/api/jobs/' + job)
        if status['status'] == 'complete':
            return status['result']
        if status['status'] == 'error':
            raise AssertionError(status)
        time.sleep(.15)
    raise AssertionError('Local search did not finish before the verification deadline')


def browser(**data):
    result = subprocess.run(['node', '-e', CLIENT], input=json.dumps(data), text=True, encoding='utf-8',
                            capture_output=True, timeout=30)
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def verify(source, root):
    folder = root / 'data'
    folder.mkdir()
    revision = json.loads((source / 'manifest.json').read_bytes())['revision']
    shutil.copytree(source / revision, folder / revision)
    for name in ('manifest.json', 'market.json', 'equipment-market.json'):
        shutil.copyfile(source / name, folder / name)
    catalogue = Catalogue(folder)
    assert catalogue.manifest['game_version'] == '4.10.3-LIVE.13165946'
    market, equipment = read_market(folder, catalogue=catalogue), read_equipment(folder)
    with ThreadingHTTPServer(('127.0.0.1', 0), handler(catalogue, market, folder, preview=True)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            options = request_at(server, '/options.json')
            stock = request_at(server, '/stock.json')
            upgrades = [local_upgrade(server, n) for n in (1, 2)]
            local = browser(assets='citizensolver/static', stock=stock, options=options, local=upgrades)
            builds = []
            for n, report in enumerate(upgrades, 1):
                fit = report['results'][0]
                builds.append({**spec(fit, catalogue.manifest), 'people': n, 'fight_ports': fit.get('fight_ports'),
                               'gun_ownership': fit.get('gun_ownership')})
            compared = request_at(server, '/api/compare', {'builds': builds, 'stock_target': 'AEGS_Avenger_Titan'})
            assert [len(row['weapons']) for row in compared['results']] == [4, 6]
            assert all(len(row['timeline']) == 31 for row in compared['results'])
            assert [len(row['saved_guns']) for row in compared['named_matchup']['results']] == [4, 6]
            local['saved_build_replay'] = {'active_guns': [4, 6], 'timeline_samples': 31}
        finally:
            server.shutdown()
            thread.join()

    # Keep the full local shortlist in the reduced bank for a comparable static preview.
    included = SHIPS | {row['id'] for mode in ('solo', 'crew') for row in local[mode]}

    def limited(role=None):
        return [row for row in list_ships(role) if row['id'] in included]

    list_ships = catalogue.list_ships
    site = root / 'site'
    with patch.object(catalogue, 'list_ships', limited):
        bank = compile_catalogue(catalogue, market, equipment, folder, recipes=({'goal': 'shields'},))
        export_site(catalogue, market, equipment, bank, folder, site)
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(SimpleHTTPRequestHandler, directory=site)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            options = request_at(server, '/options.json')
            assert not options['local_api']
            ranking = request_at(server, options['precomputed']['url'])
            entry = next(row for row in ranking['ships'] if row['ship']['id'] == REQUEST['ship'])
            details = request_at(server, f'/precomputed/{ranking["generation"]}/{entry["file"]}')
            static = browser(assets=str(site), options=options, stock=request_at(server, '/stock.json'),
                             bank=ranking, details=details, request=REQUEST)
        finally:
            server.shutdown()
            thread.join()
    assert local['freelancer'] == static['freelancer'] and local['upgrades'] == static['upgrades']
    return {'build': catalogue.manifest['game_version'], 'snapshot': revision, 'bank': bank['generation'],
            'static_ships': sorted(included), 'local': local, 'static': static}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path, help='Read-only reviewed 4.10.3 data folder')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='citizensolver-fitted-') as folder:
        print(json.dumps(verify(args.data, Path(folder)), indent=2))
