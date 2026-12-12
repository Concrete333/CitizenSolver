"""Replay complete guided lists and exact fitted builds on a disposable 4.10.3 preview."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from citizensolver.catalogue import Catalogue
from citizensolver.equipment import read_equipment
from citizensolver.market import read_market
from citizensolver.precompute import compile_catalogue, export_site
from citizensolver.server import handler
from verification.verify_patch_migration import assert_exact, spec

SHIPS = {'MISC_Freelancer', 'MISC_Freelancer_MAX', 'AEGS_Avenger_Titan', 'AEGS_Gladius',
         'DRAK_Cutlass_Black', 'ANVL_Hurricane', 'RSI_Scorpius', 'RSI_Hermes', 'ARGO_RAFT',
         'MRAI_Guardian_MX', 'AEGS_Sabre_Firebird', 'ANVL_Liberator', 'ARGO_MOLE', 'ORIG_m50', 'CRUS_Spirit_C1',
         'RSI_Meteor', 'AEGS_Sabre', 'KRIG_L21_Wolf', 'KRIG_L22_AlphaWolf'}
GUARDIAN = 'MRAI_Guardian_MX'
REQUEST = {'scope': 'ship', 'ship': 'MISC_Freelancer', 'goal': 'fitted_combat', 'upgrade': True,
           'search': {'equipment_mode': 'shop', 'full_flight_power': True, 'beam': 3, 'passes': 1, 'max_evaluations': 3000}}
CLIENT = r"""
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path');
const test=JSON.parse(fs.readFileSync(0,'utf8'));
const R=require(path.resolve(test.assets,'ranking.js')), S=require(path.resolve(test.assets,'session.js'));
const UI=require(path.resolve(test.assets,'ship-ui.js'));
const full={...R.decode(test.stock),market:test.options.market};
const index={...full,ships:full.ships.filter(e=>test.included.includes(e.ship.id))};
const base={scope:'class',search:{}};
const area=report=>[...report.results,...report.remaining];
const cases={solo:{who:'alone',activities:['combat']}, crew:{who:'friend',activities:['combat']},
  hauling:{who:'alone',activities:['hauling']}, cargoFight:{who:'alone',activities:['hauling','combat'],load:64},
  twoCrates:{who:'alone',activities:['hauling'],load:64,crate:32},
  armedQuiet:{who:'alone',activities:['stealth','combat']}, quiet:{who:'alone',activities:['stealth']},
  mining:{who:'group',people:4,activities:['mining']}, racing:{who:'group',people:4,activities:['racing']},
  carry:{who:'alone',companion:['small_vehicle','snub']}};
const reports=Object.fromEntries(Object.entries(cases).map(([key,answers])=>[key,S.rank(index,base,answers)]));
const {solo,crew,hauling,armedQuiet,quiet,mining,racing,carry}=reports;
const rowOf=report=>area(report).find(r=>r.ship.id==='MISC_Freelancer');
const text=html=>[...html.matchAll(/<strong>([^<]*)<\/strong>|<p class="role">([^<]*)<\/p>/g)].map(m=>m[1] || m[2]);
const metric='reference_medium_duration_dps';
const display=(r,report)=>({id:r.ship.id,fit:r.combat_fit?.id ?? r.id,rank:r.rank,keys:r.keys,
  dps:r.combat_fit?.metrics[metric],shield:r.combat_fit?.metrics.shield_hp,
  crew:r.combat_fit?.fitted_combat,quiet:r.quiet && {ranges:r.quiet.ranges_m,pips:r.quiet.pips,swaps:r.quiet.swaps},
  reasons:S.reason(r,report)});
const ordered=report=>area(report).map(r=>display(r,report));
const reduced=Object.fromEntries(Object.entries(reports).map(([key,report])=>[key,ordered(report)]));
const ids=report=>area(report).map(r=>r.ship.id);
const card=(row,i,r)=>UI.sessionCardHTML(row,i,r,index.activities);
assert.equal(rowOf(solo).fitted_combat.guns,4);
assert.equal(rowOf(crew).fitted_combat.guns,6);
assert.ok(rowOf(crew).score>rowOf(solo).score);
for(const report of [solo,crew]) {
  const row=rowOf(report);
  assert.match(card(row,0,report),/gun damage in 120 seconds against .* armor/);
  assert.doesNotMatch(card(row,0,report),/duels|bounty times|Players say/);
}
const held=R.rank(index,{scope:'ship',ship:'RSI_Hermes',goal:'fitted_combat',people:2,search:{equipment_mode:'stock'}});
assert.match(held.skipped[0].reason,/ownership unresolved for the remote turret/i);
const hermes=R.rank(index,{scope:'ship',ship:'RSI_Hermes',goal:'catalogue',search:{equipment_mode:'stock'}});
assert.equal(hermes.results[0].metrics.cargo_scu,288);
const packed=ids(reports.twoCrates);
assert.ok(packed.includes('CRUS_Spirit_C1') && packed.includes('MISC_Freelancer_MAX'));
assert.ok(!packed.includes('MISC_Freelancer'));
const freighters=ids(hauling);
assert.ok(freighters.indexOf('ARGO_RAFT') < freighters.indexOf('MISC_Freelancer_MAX'));
assert.ok(freighters.indexOf('MISC_Freelancer_MAX') < freighters.indexOf('MISC_Freelancer'));
assert.ok(freighters.includes('RSI_Hermes'));
assert.ok(ids(mining).includes('ARGO_MOLE'));
assert.ok(!ids(racing).includes('ORIG_m50'));
assert.ok(ids(carry).includes('ANVL_Liberator'));
const guardian=area(armedQuiet).find(r=>r.ship.id==='MRAI_Guardian_MX');
assert.ok(guardian.combat_fit.score>0 && guardian.quiet.ranges_m.length===3);
assert.deepEqual(guardian.quiet.swaps,{});
assert.equal(guardian.quiet.pips.weapons,0);
assert.ok(ids(quiet).includes(guardian.ship.id));
assert.match(card(guardian,0,armedQuiet),/Passive detection in quiet space/);
assert.deepEqual(ordered(S.rank(index,base,{...cases.armedQuiet,activities:['combat','stealth']})),reduced.armedQuiet);

const summary={orders:reduced,freelancer:[rowOf(solo).combat_fit.id,rowOf(crew).combat_fit.id],
  hermes:{hold:held.skipped[0].reason,cargo:hermes.results[0].metrics.cargo_scu}};
if(test.local) {
  const t=performance.now(), fullReport=S.rank(full,base,cases.hauling);
  const rankMS=performance.now()-t;
  assert.ok(fullReport.ships_qualified>50);
  assert.deepEqual(ids(fullReport).filter(id=>test.included.includes(id)),ids(hauling));
  const cappedBody={...base,max_auec:5000000,require_ingame:true};
  const start=performance.now(), capped=S.present(fullReport,cappedBody);
  const filterMS=performance.now()-start;
  assert.deepEqual(ordered(capped),ordered(S.rank(full,cappedBody,cases.hauling)));
  assert.deepEqual(ids(capped),area(fullReport).filter(r=>r.market.in_game_listing===true && r.market.auec>0 && r.market.auec<=5000000).map(r=>r.ship.id));
  const missingQuotes={...full,market:{ships:{}}};
  assert.deepEqual(ordered(S.rank(missingQuotes,base,cases.hauling)),ordered(fullReport));
  assert.equal(S.rank(missingQuotes,cappedBody,cases.hauling).ships_qualified,0);
  summary.full_local={hauling_count:fullReport.ships_qualified,hauling_top_three:ids(fullReport).slice(0,3),capped:ids(capped),rank_ms:rankMS,filter_ms:filterMS};
}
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


def request_at(server, path, payload=None, *, measurement=None):
    request = Request(f'http://127.0.0.1:{server.server_port}{path}',
                      data=None if payload is None else json.dumps(payload).encode(),
                      headers={'Content-Type': 'application/json'})
    started = time.perf_counter()
    with urlopen(request, timeout=30) as response:
        raw = response.read()
    if measurement is not None:
        measurement.update(seconds=round(time.perf_counter() - started, 4), bytes=len(raw))
    return json.loads(raw)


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


def run_client(**data):
    result = subprocess.run(['node', '-e', CLIENT], input=json.dumps(data), text=True, encoding='utf-8',
                            capture_output=True, timeout=30)
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def ship_entry(document, ship):
    return next(row for row in document['ships'] if row['ship']['id'] == ship)


def configuration_tests(server, stock, report, manifest):
    entry = ship_entry(stock, GUARDIAN)
    quiet = entry['stock_quiet']
    build_id = next(row['fit'] for row in report['orders']['armedQuiet'] if row['id'] == GUARDIAN)
    detail = request_at(server, f'/api/stock-detail?ship={GUARDIAN}&generation={stock["generation"]}')
    armed = detail['builds'][build_id]
    identity = {'ship': GUARDIAN, 'revision': manifest['revision'], 'model_version': stock['model_version']}
    local_quiet = request_at(server, '/api/evaluate', {**identity, 'swaps': quiet['swaps'], 'pips': quiet['pips'], 'profile': 'stealth_mode'})
    local_armed = request_at(server, '/api/evaluate', {**identity, 'swaps': armed['swaps'], 'pips': armed['power']['allocation'],
        'profile': armed['scenario']['power_profile'], 'fight_ports': armed.get('fight_ports'), 'full_flight_power': True})
    assert_exact(armed, local_armed)
    assert local_armed['feasible'] and local_quiet['feasible']
    assert armed['swaps'] == local_quiet['swaps'] == {}
    assert armed['equipment'] == local_quiet['equipment']
    assert local_quiet['power']['allocation'] == quiet['pips'] and quiet['pips']['weapons'] == 0
    assert quiet['em'] == local_quiet['metrics']['em'] and quiet['ir'] == local_quiet['metrics']['ir']
    return local_quiet, armed, build_id


def verify(source, root, browser=False):
    folder = root / 'data'
    folder.mkdir()
    revision = json.loads((source / 'manifest.json').read_bytes())['revision']
    shutil.copytree(source / revision, folder / revision)
    for name in ('manifest.json', 'market.json', 'equipment-market.json'):
        shutil.copyfile(source / name, folder / name)
    catalogue = Catalogue(folder)
    assert catalogue.manifest['game_version'] == '4.10.3-LIVE.13165946'
    market, equipment = read_market(folder, catalogue=catalogue), read_equipment(folder)
    included = {row['id'] for row in catalogue.list_ships()} & SHIPS
    timings = {key: {} for key in ('local_cold_stock', 'local_repeat_stock', 'static_stock', 'static_quiet')}
    with ThreadingHTTPServer(('127.0.0.1', 0), handler(catalogue, market, folder, preview=True)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            options = request_at(server, '/options.json')
            stock = request_at(server, '/stock.json', measurement=timings['local_cold_stock'])
            assert request_at(server, '/stock.json', measurement=timings['local_repeat_stock']) == stock
            start_upgrade = time.perf_counter()
            upgrades = [local_upgrade(server, n) for n in (1, 2)]
            timings['two_local_upgrades_seconds'] = round(time.perf_counter() - start_upgrade, 4)
            local = run_client(assets=str(ROOT / 'citizensolver' / 'static'), stock=stock, options=options, local=upgrades,
                               included=sorted(included))
            local_quiet, local_armed, guardian_id = configuration_tests(server, stock, local, catalogue.manifest)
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

    def limited(role=None):
        return [row for row in list_ships(role) if row['id'] in included]

    list_ships = catalogue.list_ships
    site = root / 'site'
    with patch.object(catalogue, 'list_ships', limited):
        started = time.perf_counter()
        bank = compile_catalogue(catalogue, market, equipment, folder, recipes=({'goal': 'shields'},))
        timings['reduced_bank_seconds'] = round(time.perf_counter() - started, 4)
        started = time.perf_counter()
        export_site(catalogue, market, equipment, bank, folder, site)
        timings['static_export_seconds'] = round(time.perf_counter() - started, 4)
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(SimpleHTTPRequestHandler, directory=site)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            options = request_at(server, '/options.json')
            assert not options['local_api']
            ranking = request_at(server, options['precomputed']['url'])
            entry = ship_entry(ranking, REQUEST['ship'])
            details = request_at(server, f'/precomputed/{ranking["generation"]}/{entry["file"]}')
            stock = request_at(server, '/stock.json', measurement=timings['static_stock'])
            static = run_client(assets=str(site), options=options, stock=stock, bank=ranking, details=details, request=REQUEST,
                                included=sorted(included))
            guardian = ship_entry(stock, GUARDIAN)
            quiet = request_at(server, '/' + guardian['stock_quiet']['file'], measurement=timings['static_quiet'])
            assert quiet['data']['revision'] == revision and quiet['model_version'] == stock['model_version']
            assert quiet['ship']['id'] == GUARDIAN and quiet['feasible'] and quiet['swaps'] == {}
            assert_exact(local_quiet, quiet)
            file = request_at(server, f'/precomputed/{ranking["generation"]}/{guardian["file"]}')
            assert_exact(local_armed, file['builds'][guardian_id])
            if browser:
                subprocess.run(['node', str(ROOT / 'verification/verify_ranked_finder.js'),
                                f'http://127.0.0.1:{server.server_port}', str(ROOT), '--static-browser'],
                               cwd=ROOT, check=True, timeout=90)
                timings['static_browser_passed'] = True
        finally:
            server.shutdown()
            thread.join()
    assert local['orders'] == static['orders']
    assert local['freelancer'] == static['freelancer'] and local['upgrades'] == static['upgrades']
    return {'build': catalogue.manifest['game_version'], 'snapshot': revision, 'bank': bank['generation'],
            'static_ships': sorted(included), 'timings': timings, 'local': local, 'static': static,
            'guardian_mx': {'armed_fit': guardian_id, 'quiet_and_armed_replay_exactly': True,
                            'same_stock_equipment': True, 'quiet_file': guardian['stock_quiet']['file']}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path, help='Read-only reviewed 4.10.3 data folder')
    parser.add_argument('--browser', action='store_true', help='Exercise the exported UI with Playwright')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='citizensolver-fitted-') as folder:
        print(json.dumps(verify(args.data, Path(folder), args.browser), indent=2))
