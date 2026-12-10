"""Optional browser journey fixture; no external data or requests."""
import json
from pathlib import Path
import sys
import tempfile
from http.server import ThreadingHTTPServer
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from citizensolver.server import handler
from citizensolver.precompute import compact_write, compile_catalogue, fight_path, read_fight
from citizensolver.equipment import read_equipment
from tests.helpers import fixture, market_fixture

with tempfile.TemporaryDirectory() as folder:
    catalogue=fixture(folder)
    catalogue.items['laser']['Weapon']['Modes'][0]['Spread'] = {'Minimum': .45, 'Maximum': .45}
    ship=catalogue.ship('TEST_Ship')
    ship.update(Cargo=12, Health=1000, Size=2, Length=21, Width=15, Height=7)
    ship['FlightCharacteristics'].update(Speeds={'Scm':200, 'BoostForward':400},
        AngularRates={'Pitch':50, 'Yaw':40})
    ship['FlightCharacteristics']['Acceleration']['Raw']['Maneuver']=60
    ship['Armor'].update(Health=150, Deflection={'Physical':1, 'Energy':1})
    variant='TEST_Ship_Variant'
    catalogue.ships[variant]={**ship, 'ClassName':variant, 'Armor':{**ship['Armor'], 'Health':None}}
    catalogue.reviewed_ships[variant]={'status':'variant', 'variant_of':ship['ClassName'], 'stats_differ':False,
        'evidence':'synthetic fixture'}
    catalogue.items['flight']['Ifcs'].update(ScmSpeed=200,MaxSpeed=1000)
    equipment=read_equipment(folder)
    compile_catalogue(catalogue, market_fixture(catalogue), equipment, folder)
    fight={**read_fight(folder,catalogue,equipment), 'ships': {
        ship['ClassName']:{opponent:{'rows':[{'band':1,'place':1}]} for opponent in ('any','players')}}}
    compact_write(fight_path(folder),fight)
    with ThreadingHTTPServer(('127.0.0.1',0),handler(catalogue,market=market_fixture(catalogue),data_folder=folder)) as server:
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        print(json.dumps({'url':f'http://127.0.0.1:{server.server_port}'}),flush=True)
        sys.stdin.readline()
        server.shutdown(); thread.join(timeout=5)
