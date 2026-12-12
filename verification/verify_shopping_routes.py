"""Check real Freelancer shopping routes in the local and static Chromium UI."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from citizensolver.catalogue import Catalogue
from citizensolver.equipment import annotate_equipment, read_equipment
from citizensolver.fitted_combat import crew_model
from citizensolver.gun_ownership import mark_build
from citizensolver.market import read_market
from citizensolver.precompute import (
    compact_write,
    compile_catalogue,
    export_site,
    refresh_index,
)
from citizensolver.server import handler

SHIP = 'MISC_Freelancer'
TARANTULA = 'GATS_BallisticCannon_S3'
QUARRELER = 'KRIG_LaserCannon_S3'

CHECK = r"""
const assert=require('node:assert/strict'), fs=require('node:fs');
const {chromium}=require('playwright');
const test=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  const result={};
  try {
    for(const [label,url] of Object.entries(test.urls)) {
      const page=await browser.newPage({viewport:{width:1350,height:1000},locale:'en-GB'});
      await page.route(/^https:\/\//,route=>route.abort());
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.addInitScript(entries=>localStorage.setItem('citizensolver-builds-v1',JSON.stringify(entries)),test.entries);
      await page.goto(url);
      await page.waitForFunction(()=>!document.querySelector('#solve').disabled);
      const shopping=page.locator('#selected-fit .shopping-list');
      const visible=text=>shopping.getByText(text,{exact:false}).first().waitFor();
      let recommended;
      if(!label.includes('missing')) {
        await page.click('#owned-view');
        await page.selectOption('#ship','MISC_Freelancer');
        await page.selectOption('#goal','fitted_combat');
        await page.fill('#fight-people','2');
        await page.selectOption('#equipment-mode','shop');
        await page.click('#solve');
        await page.locator('#results [data-choose="0"]').click();
        await visible('360,690 aUEC');
        await visible('6 × Tarantula GT-870 Mark 3 Cannon');
        await visible('Ship Weapons - Crusader Showroom - Orison');
        await visible('26 Oct 2026');
        assert.equal(await shopping.getByText('Fewest seller stops').count(),0);
        recommended=await shopping.innerText();
      }
      await page.click('#library-view');
      await page.locator('[data-library-action="open"][data-id="mixed-freelancer"]').click();
      if(label.includes('missing')) {
        await visible('Total incomplete');
        await visible('No price recorded at');
        await visible('300,575 aUEC');
        assert.equal(await shopping.getByText('Fewest seller stops').count(),0);
      } else {
        await visible('379,478 aUEC');
        await visible('383,630 aUEC');
        await visible('Ship Weapons - HUR-L5');
        await visible('Quarreler Cannon');
        assert.equal(await shopping.getByText('2 seller stops').count(),1);
        assert.match(await shopping.innerText(),/383,630 aUEC · 1 seller stop/);
      }
      const saved=await shopping.innerText();
      await page.click('#library-view');
      await page.locator('[data-library-action="open"][data-id="archive"]').click();
      await visible('Quotes kept with this build');
      await visible('Captured quote');
      assert.doesNotMatch(await shopping.innerText(),/379,478|383,630/);
      const stored=await page.evaluate(()=>JSON.parse(localStorage.getItem('citizensolver-builds-v1')));
      assert.deepEqual(stored,test.entries);
      assert.deepEqual(errors,[]);
      result[label]={recommended,saved,archive_quotes:await shopping.innerText(),saved_unchanged:true};
      await page.close();
    }
    assert.deepEqual(result.local,result.static);
    assert.deepEqual(result.local_missing,result.static_missing);
  } finally {await browser.close();}
  process.stdout.write(JSON.stringify(result));
})().catch(error=>{console.error(error);process.exitCode=1;});
"""


@contextmanager
def running(application):
    with ThreadingHTTPServer(('127.0.0.1', 0), application) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/'
        finally:
            server.shutdown()
            thread.join()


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
    model, _ = crew_model(catalogue, catalogue.ships[SHIP], 2)
    swaps = dict.fromkeys(model.fight_ports, TARANTULA)
    swaps[model.fight_ports[0]] = QUARRELER
    fit = model.evaluate(swaps, full_flight_power=True)
    assert fit['feasible']
    mark_build(catalogue, annotate_equipment(fit, catalogue, equipment))
    # An older saved quote makes a stale or accidentally rewritten library entry visible to this test.
    for item in fit['shopping']['items']:
        item['offers'] = [{'shop': 'Captured quote', 'system': 'Stanton', 'price': 10}]
    fit['equipment_source'] = {'downloaded_at': '2025-01-02T00:00:00Z'}
    entry = {'schema': 1, 'id': 'mixed-freelancer', 'name': 'Mixed Freelancer', 'result': fit, 'locks': {},
             'request': {'scope': 'ship', 'ship': SHIP, 'goal': 'fitted_combat', 'people': 2,
                         'search': {'equipment_mode': 'shop', 'full_flight_power': True}},
             'scenario': {'duration': 120, 'hit_fraction': 1}}
    archive = {**entry, 'name': 'Archived Freelancer', 'id': 'archive',
               'result': {**fit, 'model_version': 'archived fixture'}}

    list_ships = catalogue.list_ships

    def one_ship(role=None):
        return [row for row in list_ships(role) if row['id'] == SHIP]

    ready, missing = root / 'static', root / 'static-missing'
    with patch.object(catalogue, 'list_ships', one_ship):
        index = compile_catalogue(catalogue, market, equipment, folder, recipes=({'goal': 'shields'},))
        export_site(catalogue, market, equipment, index, folder, ready)
    source_key = str(catalogue.items[QUARRELER]['UUID']).casefold()
    equipment['items'][source_key]['offers'] = [
        {**offer, 'price': None} for offer in equipment['items'][source_key]['offers']]
    index_path = folder / 'precomputed' / index['generation']
    refresh_index(index, catalogue, market, equipment, index_path)
    with patch.object(catalogue, 'list_ships', one_ship):
        export_site(catalogue, market, equipment, index, folder, missing)

    with running(handler(catalogue, market, folder, preview=True)) as local, \
         running(partial(SimpleHTTPRequestHandler, directory=ready)) as static, \
         running(partial(SimpleHTTPRequestHandler, directory=missing)) as static_missing:
        compact_write(folder / 'equipment-market.json', equipment)
        with running(handler(catalogue, market, folder, preview=True)) as local_missing:
            urls = dict(local=local, static=static, local_missing=local_missing, static_missing=static_missing)
            browser = subprocess.run(['node', '-e', CHECK], input=json.dumps({'urls': urls, 'entries': [entry, archive]}),
                                     capture_output=True, text=True, encoding='utf-8', timeout=90)
            if browser.returncode:
                raise AssertionError(browser.stderr)
    return {'build': catalogue.manifest['game_version'], 'snapshot': revision,
            'market_snapshot': equipment['downloaded_at'], 'results': json.loads(browser.stdout)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Read-only 4.10.3 catalogue and equipment quote cache')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='citizensolver-shopping-') as folder:
        print(json.dumps(verify(args.source, Path(folder)), ensure_ascii=False, indent=2))
