"""Pinned local acceptance replay. Only the temporary directory receives generated files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from citizensolver import fight
from citizensolver.precompute import digest, identity
from citizensolver.catalogue import Catalogue, DEFAULT_DATA
from citizensolver.engine import ShipModel
from citizensolver.equipment import annotate_equipment, read_equipment
from citizensolver.fight_loadouts import context, evaluate_fit, scenario
from citizensolver.market import read_market
from citizensolver.precompute import candidate_row, fit_key, compact_write, encode_index, export_site, read_fight, stock_index
from citizensolver.workbench import search_workbench


def verify(root):
    c = Catalogue()
    assert c.manifest['revision'] == '1fc283c48f620d2e43974cb99b0dfb6ac68ddb28'
    equipment, market = read_equipment(DEFAULT_DATA), read_market(DEFAULT_DATA)
    print('Price caches:', market['downloaded_at'], equipment['downloaded_at'])
    generation = identity(c, market, equipment)
    source = DEFAULT_DATA / 'precomputed' / generation
    bank = json.loads((source/'index.json').read_bytes())
    fights = read_fight(DEFAULT_DATA, c)
    print('Game, model, bank, fight key:', c.manifest['game_version'],bank['model_version'],generation,fights['key'])
    assert market['downloaded_at']=='2026-11-20T21:28:26.247113+00:00' and equipment['downloaded_at']=='2026-11-20T21:28:16.449282+00:00'
    assert bank['model_version']=='scm-estimate-10' and len(bank['ships'])==281
    assert fights['key']==digest(fight.inputs(c, equipment)), 'The replay needs the current fight rules on the pinned catalogue'
    export_site(c,market,equipment,bank,DEFAULT_DATA,root)
    compact_write(root/'cold.json', stock_index(c,market,fights=fights))
    compact_write(root/'prepared.json', stock_index(c,market,bank,fights))
    new_entries, examples = [], []
    for key, opponent, people, solo in [('DRAK_Buccaneer','players',1,False), ('AEGS_Hammerhead_GS','big',4,False),
                                         ('RSI_Scorpius','players',2,True), ('AEGS_Gladius','players',1,False)]:
        request = dict(scope='ship',ship=key,upgrade=True,goal='pvp' if opponent=='players' else 'pve',
                       combat=dict(people=people,opponent=opponent,solo=solo),search=dict(equipment_mode='shop',full_flight_power=True))
        started = time.perf_counter()
        live = search_workbench(c,request,market=market,component_market=equipment)['results'][0]
        cold = time.perf_counter()-started
        started = time.perf_counter()
        warm = search_workbench(c,request,market=market,component_market=equipment)['results'][0]
        print(key,'seconds cold/warm',round(cold,3), round(time.perf_counter()-started,3))
        assert warm['equipment']==live['equipment']
        from citizensolver.comparison import replay
        replayed = replay(c,dict(ship=key, equipment=live['equipment'],pips=live['power']['allocation'],revision=c.manifest['revision'],
                                model_version=live['model_version'],fight_ports=live.get('fight_ports')))
        assert replayed['metrics']==live['metrics'] and replayed['swaps']==live['swaps']
        examples.append(dict(request=request,score=live['score'],price=live['shopping']['total'],equipment=live['equipment'],pips=live['power']['allocation']))
        old = next(x for x in bank['ships'] if x['ship']['id']==key)
        detail = json.loads((source/old['file']).read_bytes())
        detail.update(generation='comparison',ship=key)
        compact_write(root/(key+'.json'), detail)
        new_entries.append({**old,'candidates':detail['candidates']})
        if key=='DRAK_Buccaneer':
            model = ShipModel(c,c.ships[key])
            cannon = {'loadout.11.loadout.0':'ESPR_BallisticCannon_S1','loadout.22.loadout.0':'ESPR_BallisticCannon_S1',
                      'loadout.34.loadout.0':'ESPR_BallisticCannon_S4','loadout.39.loadout.0':'BEHR_LaserCannon_S3',
                      'loadout.40.loadout.0':'BEHR_LaserCannon_S3','loadout.33':'SHLD_BEHR_S01_5SA_SCItem'}
            repeaters = {p:'BEHR_BallisticRepeater_S'+('1' if p.startswith(('loadout.11.','loadout.22.')) else '3')
                         for p in cannon if p not in ('loadout.33','loadout.34.loadout.0')}
            previous = {**repeaters, 'loadout.33':cannon['loadout.33']}
            expected_scores = dict(zip(('Stock','Cannons + Rhada','Repeaters + WEB','Repeaters + Rhada'),
                                       (.3469973880555909,.2968828346778953,.7652885120424483,.7832999820974426)))
            for name,swaps,price,wins in [('Stock',{},0,31),('Cannons + Rhada',cannon,315935,28),
                                           ('Repeaters + WEB',repeaters,86390,45),('Repeaters + Rhada',previous,101390,46),
                                           ('Selected mixed fit',live['swaps'],94265,46)]:
                fit=model.evaluate(swaps,full_flight_power=True)
                out=evaluate_fit(c,fit,scenario(request['combat']),context(c,equipment))
                annotate_equipment(fit,c,equipment)
                print(name,fit['shopping']['total'],out['wins'],out['trials'],out['score'],flush=True)
                assert (fit['feasible'],fit['shopping']['total'],out['wins'],out['trials'])==(True,price,wins,54)
                assert out['score'] == wins / 54
                if name in expected_scores:
                    assert abs(out['weighted_duels'] - expected_scores[name]) < 1e-12
                if name == 'Cannons + Rhada':
                    locked = {**request, 'search': {**request['search'], 'locks': cannon}}
                    assert not search_workbench(c,locked,market=market,component_market=equipment)['results']
                    offered = candidate_row(fit, fit_key(fit))
                    offered.update(modes=['shop'],combat={'players/0':{**out,'baseline_score':31/54}})
                    compact_write(root/'old-offer.json',offered)
                else:
                    row = next(row for row in detail['candidates'] if row['id'] == fit_key(fit))
                    recorded = row['combat']['players/0']
                    assert (recorded['wins'], recorded['score']) == (wins, out['score'])
                    assert detail['builds'][row['id']]['shopping']['total'] == price
        if key=='RSI_Scorpius':
            out=live['combat_outcome']
            assert (out['baseline_wins'],out['wins'],out['alone']['baseline_wins'],out['alone']['wins'])==(42,47,30,36)
            assert live['shopping']['total']==144280
        if key=='AEGS_Gladius':
            assert (live['combat_outcome']['wins'],live['shopping']['total'])==(26,72140)
            model=ShipModel(c,c.ships[key])
            for port in sorted(model.pilot_ports):
                locked={**request,'search':{**request['search'],'locks':{port:model.stock[port]}}}
                fit=search_workbench(c,locked,market=market,component_market=equipment)['results'][0]
                assert fit['equipment'][port]==model.stock[port]
                assert fit['combat_outcome']['wins']<=live['combat_outcome']['wins']
                print('Gladius stock lock',port,fit['combat_outcome']['wins'],flush=True)
    compact_write(root/'combat-index.json',encode_index({**bank,'ships':new_entries,'generation':'comparison'}))
    compact_write(root/'comparisons.json',examples)
    subprocess.run(['node',str(Path(__file__).with_name('replay_recommendations.js')),str(root)],check=True)
    if '--browser' in sys.argv:
        from functools import partial
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        class QuietHandler(SimpleHTTPRequestHandler):
            def log_message(self,*args):
                pass
        with ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(root))) as server:
            thread=Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                subprocess.run(['node', str(Path(__file__).with_name('check_recommendation_controls.js')),
                                f'http://127.0.0.1:{server.server_port}/'],check=True)
            finally:
                server.shutdown()
                thread.join()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as directory:
        verify(Path(directory))

