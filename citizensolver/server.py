"""Browser workbench and loopback API, using the same calculation engine."""
import gzip
import hashlib
import json
import logging
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Lock, Thread
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from .catalogue import DEFAULT_DATA, Catalogue, display_name
from .comparison import change_mounts, compare_loadouts, replay
from .engine import MODEL_VERSION, STEALTH_MODE, ShipModel
from .equipment import annotate_equipment, offers_for, read_equipment, sync_equipment
from .gun_ownership import mark_build
from .market import market_for_catalogue, read_market, sync_market
from .mounts import mount_choices
from .optimizer import Search, optimize, require_optimization_power
from .precompute import (
    PreparationPaused,
    PreparationStopped,
    build_ship,
    cached_stock_index,
    compile_catalogue,
    descriptor,
    options_payload,
    quiet_upgrade,
    stealth_catalogue,
    stock_generation,
    stock_index,
    stock_market_overlay,
)
from .travel import quantum_comparison
from .updates import CACHE_SECONDS, check_updates, read_status, stale
from .workbench import search_workbench

STATIC = Path(__file__).with_name("static")
_STATIC_ROUTES = {
    "/", "/style.css",
    "/priorities.js", "/library.js", "/ship-ui.js", "/ranking.js", "/session.js",
    "/api.js", "/preferences.js", "/finder.js", "/comparison.js",
    "/app.js", "/editor.js", "/saved.js",
}
PREPARE_SECONDS = 1800
LOG = logging.getLogger(__name__)


def handler(catalogue, market=None, data_folder=DEFAULT_DATA, *, automatic_updates=False, preview=False):
    solve_lock, state_lock, maintenance_lock, stock_lock = Lock(), Lock(), Lock(), Lock()
    state = {"market": market_for_catalogue(catalogue, market or {"ships": {}, "downloaded_at": None}), "jobs": {},
             "equipment": read_equipment(data_folder), 'catalogue':catalogue, 'updates':read_status(data_folder),
             'preparation':{'state':'idle'}}
    stop_maintenance = Event()
    stock_cache = None
    stealth_lock = Lock()

    def stock_document():
        nonlocal stock_cache
        with stock_lock:
            with state_lock:
                current, market = state['catalogue'], state['market']
            if stock_cache is None or stock_cache[0] is not current:
                value = (cached_stock_index(current, market, data_folder) if automatic_updates
                         else stock_index(current, market))
            elif stock_cache[1] is not market:
                value = stock_market_overlay(stock_cache[2], current, market)
            else:
                return stock_cache[3]
            body = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')
            stock_cache = current, market, value, body
            return body

    def prepare(progress=lambda *args: None):
        with state_lock:
            current, market, equipment = state['catalogue'], state['market'], state['equipment']
            preparation = state['preparation'] = {'state':'running', 'done':0, 'total':0}

        def report(done, total, ship):
            with state_lock:
                if done < preparation['done']:
                    return
                preparation.update(done=done, total=total, ship=ship)
            progress(done, total, ship)

        try:
            try:
                index = compile_catalogue(current, market, equipment, data_folder, progress=report,
                                          deadline=time.monotonic() + PREPARE_SECONDS, stop=stop_maintenance)
            except PreparationPaused:
                # Keep the same inputs and lock. The resumed pass runs to completion or shutdown.
                with state_lock:
                    preparation['resuming'] = True
                index = compile_catalogue(current, market, equipment, data_folder, progress=report, stop=stop_maintenance)
        except PreparationStopped:
            with state_lock:
                state['preparation'] = {'state':'idle'}
            raise
        except Exception as exc:
            with state_lock:
                state['preparation'] = {'state':'failed', 'error':str(exc)}
            LOG.exception('Ready-made build preparation failed')
            raise
        with state_lock:
            state['preparation'] = {'state':'ready'}
        return index

    def update_data(force=False):
        status = check_updates(data_folder, force=force)
        if status.get('state') in {'failed', 'held'}:
            with state_lock:
                state['updates'] = status
            return status
        current = Catalogue(data_folder)
        changed = state['catalogue'].manifest['revision'] != current.manifest['revision']
        market = read_market(data_folder, catalogue=current) if changed else state['market']
        with state_lock:
            state['updates'] = status
            state['catalogue'] = current
            state['market'] = market
        return status

    def maintain():
        while not stop_maintenance.is_set():
            if not maintenance_lock.acquire(blocking=False):
                stop_maintenance.wait(60)
                continue
            try:
                ready_to_prepare = False
                try:
                    checked_at = state['updates'].get('checked_at')
                    status = update_data()
                    if status.get('state') not in {'failed', 'held'} or status.get('checked_at') == checked_at:
                        for key, refresh in [('equipment', sync_equipment), ('market', sync_market)]:
                            if stop_maintenance.is_set():
                                return
                            if stale(state[key].get('downloaded_at'), CACHE_SECONDS):
                                try:
                                    result = refresh(data_folder)
                                    with state_lock:
                                        state[key] = result
                                except (OSError, ValueError, KeyError, TypeError) as exc:
                                    with state_lock:
                                        state['updates']['market_warning'] = f'{key} refresh failed; cached reports retained: {exc}'
                        ready_to_prepare = True
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    with state_lock:
                        state['updates'] = {'state':'failed', 'message':f'Update failed; current session retained: {exc}'}
                if ready_to_prepare:
                    try:
                        prepare()
                    except PreparationStopped:
                        return
                    except Exception:
                        # prepare() already recorded the actual preparation failure.
                        pass
            finally:
                maintenance_lock.release()
            stop_maintenance.wait(3600)

    def run(job, body, refresh=False):
        def progress(done, total, name):
            with state_lock:
                job["progress"] = {"done": done, "total": total, "ship": name}
        try:
            if refresh == 'updates':
                with maintenance_lock:
                    result = update_data(force=True)
                    if result.get('state') not in {'failed', 'held'}:
                        prepare(progress)
            elif refresh == 'precompute':
                with maintenance_lock:
                    index = prepare(progress)
                result = {'generation': index['generation'], 'ships': len(index['ships'])}
            elif refresh:
                with maintenance_lock:
                    result = sync_equipment(data_folder) if refresh == "equipment" else sync_market(data_folder)
                    with state_lock:
                        state[refresh] = result
                    prepare(progress)
                result = {"downloaded_at": result["downloaded_at"], "count": len(result.get("ships", result.get("items", {})))}
            else:
                with state_lock:
                    current, market, equipment = state['catalogue'], state['market'], state['equipment']
                if body.get('revision', current.manifest['revision']) != current.manifest['revision']:
                    raise ValueError('Data changed before the search started; refresh options and search again')
                result = search_workbench(current, body, progress, market=market, component_market=equipment)
                for build in result['results']:
                    mark_build(current, build)
                if result.get('baseline'):
                    mark_build(current, result['baseline'])
            with state_lock:
                job.update(status="complete", result=result)
        except Exception as exc:
            with state_lock:
                job.update(status="error", error=str(exc))
        finally:
            solve_lock.release()

    def components(catalogue, ship, mounts=None, fight_ports=None, quote_items=None):
        model = ShipModel(catalogue, ship, mounts, fight_ports=fight_ports)
        equipment = state["equipment"]
        choices = dict(model.variables)
        ports = [{"port": port, "stock": model.stock[port],
                  "choices": [{"id": name, "name": display_name(catalogue.items[name]),
                               "offers": offers_for(catalogue.items[name], equipment)}
                              for name in choices.get(port, (item["ClassName"],))]}
                 for port, item in model.active.items()]
        prices = {}
        if quote_items is not None:
            if not isinstance(quote_items, list) or len(quote_items) > len(model.stock) or any(
                    not isinstance(item, str) for item in quote_items):
                raise ValueError('Expected fitted item ids for shopping quotes.')
            prices = {'component_prices': {item: offers_for(catalogue.items[item], equipment)
                                          for item in quote_items if item in catalogue.items},
                      'equipment_source': {key: value for key, value in equipment.items() if key != 'items'}}
        return {"ports": ports, "mounts": list(mount_choices(catalogue, ship).values()), **prices,
                "quantum_comparison": quantum_comparison(catalogue, model.ship),
                "revision": catalogue.manifest["revision"], "model_version": MODEL_VERSION, "ship": ship['ClassName']}

    class Handler(BaseHTTPRequestHandler):
        def send_body(self, status, body, content_type, cache='no-store'):
            encoding = len(body) > 1024 and 'gzip' in self.headers.get('Accept-Encoding', '')
            if encoding:
                body = gzip.compress(body, compresslevel=5, mtime=0)
            etag = '"' + hashlib.sha256(body).hexdigest() + '"'
            if cache != 'no-store' and self.headers.get('If-None-Match') == etag:
                self.send_response(304)
                self.send_header('ETag', etag)
                self.send_header('Cache-Control', cache)
                self.send_header('Vary', 'Accept-Encoding')
                self.end_headers()
                return
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", cache)
            self.send_header('Vary', 'Accept-Encoding')
            if encoding:
                self.send_header('Content-Encoding', 'gzip')
            if cache != 'no-store':
                self.send_header('ETag', etag)
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' https://theconcretefoundry.com https://api.fleetyards.net https://storage.fltyrd.net; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def reply(self, status, value):
            self.send_body(status, json.dumps(value, allow_nan=False, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self):
            catalogue = state['catalogue']
            url = urlsplit(self.path)
            if url.path == "/api/health":
                self.reply(200, {"app": "CitizenSolver", "status": "ok", "model_version": MODEL_VERSION, "data": catalogue.manifest})
            elif url.path == "/api/ships":
                self.reply(200, catalogue.list_ships(parse_qs(url.query).get("role", [None])[0]))
            elif url.path in {"/api/options", "/options.json"}:
                with state_lock:
                    catalogue = state['catalogue']
                    value = options_payload(catalogue, state['market'], state['equipment'],
                        descriptor(catalogue, state['market'], state['equipment'], data_folder),
                        updates=state['updates'], preview=preview)
                    value['preparation'] = dict(state['preparation'])
                self.reply(200, value)
            elif url.path == '/stock.json':
                self.send_body(200, stock_document(), 'application/json; charset=utf-8', 'no-cache')
            elif url.path == '/stealth.json':
                with state_lock:
                    current, equipment = state['catalogue'], state['equipment']
                with stealth_lock:
                    value = stealth_catalogue(current, equipment, data_folder)
                self.reply(200, value)
            elif url.path == '/api/stock-detail':
                try:
                    with state_lock:
                        catalogue, market, equipment = state['catalogue'], state['market'], state['equipment']
                    params = parse_qs(url.query)
                    generation = stock_generation(catalogue)
                    if params.get('generation') != [generation]:
                        raise ValueError('Stock details need the same snapshot and model. Search again to update the shortlist.')
                    ship = catalogue.ship(params.get('ship', [''])[0])
                    detail = build_ship(catalogue, ship, market, equipment, recipes=())
                    detail.update(ship=ship['ClassName'], generation=generation)
                    self.reply(200, detail)
                except (ValueError, KeyError) as exc:
                    self.reply(400, {'error': str(exc)})
            elif re.fullmatch(r'/precomputed/[0-9a-f]{64}/(?:index|ranking|[0-9a-f]{64})\.json', url.path):
                path = Path(data_folder) / url.path[1:]
                if path.is_file():
                    self.send_body(200, path.read_bytes(), 'application/json; charset=utf-8',
                                   'no-cache' if path.name in {'index.json', 'ranking.json'} else 'public, max-age=31536000, immutable')
                else:
                    self.reply(404, {'error': 'Build catalogue is not ready; refresh options'})
            elif url.path == "/api/components":
                try:
                    params = parse_qs(url.query)
                    ship = catalogue.ship(params.get("ship", [""])[0])
                    mounts = json.loads(params.get('mounts', ['{}'])[0])
                    self.reply(200, components(catalogue, ship, mounts, json.loads(params.get('fight_ports', ['null'])[0]),
                                               json.loads(params.get('quote_items', ['null'])[0])))
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    self.reply(400, {"error": str(exc)})
            elif url.path.startswith("/api/jobs/"):
                with state_lock:
                    job = state["jobs"].get(url.path.rsplit("/", 1)[-1])
                    self.reply(200 if job else 404, job or {"error": "Search not found"})
            elif url.path in _STATIC_ROUTES:
                name = "index.html" if url.path == "/" else url.path[1:]
                types = {"html": "text/html", "js": "text/javascript", "css": "text/css"}
                self.send_body(200, (STATIC / name).read_bytes(), types[name.rsplit(".", 1)[-1]] + "; charset=utf-8", 'no-cache')
            elif re.fullmatch(r'/brand/[a-z0-9-]+\.(?:webp|png|ico)', url.path) and (STATIC / url.path[1:]).is_file():
                types = {'webp': 'image/webp', 'png': 'image/png', 'ico': 'image/x-icon'}
                self.send_body(200, (STATIC / url.path[1:]).read_bytes(), types[url.path.rsplit('.', 1)[-1]], 'public, max-age=86400')
            else:
                self.reply(404, {"error": "Unknown endpoint"})

        def do_POST(self):
            catalogue = state['catalogue']
            if self.path not in {"/api/quiet-fit", "/api/evaluate", "/api/optimize", "/api/search", "/api/precompute", "/api/recalculate", "/api/replay", "/api/mounts", "/api/compare", '/api/updates/refresh', "/api/market/refresh", "/api/equipment/refresh"}:
                self.reply(404, {"error": "Unknown endpoint"})
                return
            if self.headers.get("Origin") and self.headers["Origin"] != f"http://127.0.0.1:{self.server.server_port}":
                self.reply(403, {"error": "This development API accepts same-origin requests only"})
                return
            if self.headers.get_content_type() != "application/json":
                self.reply(415, {"error": "Use application/json"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                maximum = 1048576 if self.path in {'/api/compare','/api/recalculate'} else 65536
                if not 0 < size <= maximum:
                    raise ValueError(f"Request body must be 1..{maximum} bytes")
                self.connection.settimeout(10)
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError("Expected a JSON object")
                if self.path != '/api/recalculate' and body.get("revision", catalogue.manifest["revision"]) != catalogue.manifest["revision"]:
                    raise ValueError("Game data changed. Reload the page and choose a new build.")
                if self.path != '/api/recalculate' and body.get('model_version', MODEL_VERSION) != MODEL_VERSION:
                    raise ValueError('Calculation model changed. Reopen the original or explicitly recalculate a copy.')
                if self.path == '/api/mounts':
                    report = change_mounts(catalogue, body['build'], body['mounts'])
                    annotate_equipment(report['result'], catalogue, state['equipment'])
                    report['components'] = components(catalogue, catalogue.ship(body['build']['ship']), body['mounts'])
                    self.reply(200, report)
                    return
                if self.path in {'/api/recalculate', '/api/replay', '/api/compare'}:
                    result = (compare_loadouts(catalogue, body, equipment=state['equipment']) if self.path == '/api/compare'
                              else replay(catalogue, body, recalculate=self.path == '/api/recalculate',
                                          equipment_market=state['equipment']))
                    if self.path != '/api/compare':
                        if body.get('combat'):
                            from .fight_loadouts import score_build
                            result['combat_outcome'] = score_build(catalogue, state['equipment'], result, body['combat'])
                        annotate_equipment(result, catalogue, state['equipment'])
                    self.reply(200, result)
                    return
                if self.path in {"/api/search", "/api/precompute", '/api/updates/refresh', "/api/market/refresh", "/api/equipment/refresh"}:
                    if self.path == '/api/precompute':
                        with state_lock:
                            preparing = state['preparation']['state'] == 'running'
                        if preparing:
                            self.reply(409, {"error": "Ready-made builds are already being prepared"})
                            return
                    if not solve_lock.acquire(blocking=False):
                        self.reply(409, {"error": "A search or market refresh is already running"})
                        return
                    job = {"id": uuid4().hex, "status": "running", "progress": {"done": 0, "total": 0, "ship": "Preparing"}}
                    with state_lock:
                        while len(state["jobs"]) >= 4:
                            del state["jobs"][next(iter(state["jobs"]))]
                        state["jobs"][job["id"]] = job
                    refresh = self.path.split("/")[2] if self.path.endswith("refresh") or self.path == '/api/precompute' else False
                    Thread(target=run, args=(job, body, refresh), daemon=True).start()
                    self.reply(202, {"id": job["id"]})
                    return
                ship = catalogue.ship(body["ship"])
                if self.path == "/api/quiet-fit":
                    self.reply(200, quiet_upgrade(catalogue, ship, state['equipment']))
                    return
                if self.path == "/api/evaluate":
                    profile = body.get("profile", "damage")
                    mounts = body.get('mounts', {})
                    fight_ports = body.get('fight_ports')
                    if body.get('combat'):
                        from .fight_loadouts import (
                            configured_context,
                            evaluate_fit,
                            fighting_stations,
                            scenario,
                        )
                        conditions = scenario(body['combat'])
                        model = ShipModel(catalogue, ship, mounts, fight_ports=fight_ports if profile == STEALTH_MODE else None)
                        ctx = configured_context(catalogue, state['equipment'], model)
                        if profile != STEALTH_MODE:
                            model = fighting_stations(model, ctx[0], conditions['gunners'], body.get('swaps') or {})
                    else:
                        model = ShipModel(catalogue, ship, mounts, fight_ports=fight_ports)
                    result = model.evaluate(body.get("swaps"), pips=body.get("pips"),
                        profile=profile, duration=body.get("duration", 120),
                        full_flight_power=body.get('full_flight_power', False))
                    if body.get('combat'):
                        result['combat_outcome'] = evaluate_fit(catalogue, result, conditions, ctx)
                    annotate_equipment(result, catalogue, state["equipment"])
                    mark_build(catalogue, result)
                else:
                    require_optimization_power(body.get('base_pips', body.get('pips')),
                                               body.get('base_profile', body.get('profile')))
                    request = Search(**body.get("search", {}))
                    if not solve_lock.acquire(blocking=False):
                        self.reply(409, {"error": "A search is already running"})
                        return
                    try:
                        result = optimize(catalogue, ship, request, state["equipment"])
                        for build in result['results']:
                            mark_build(catalogue, build)
                        if result.get('baseline'):
                            mark_build(catalogue, result['baseline'])
                    finally:
                        solve_lock.release()
                self.reply(200, result)
            except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
                self.reply(400, {"error": str(exc)})

    Handler.stop_maintenance = stop_maintenance
    if automatic_updates:
        Thread(target=maintain, daemon=True, name='data-maintenance').start()
    return Handler


def serve(catalogue, port=8765, data_folder=DEFAULT_DATA, *, preview=False):
    # Own the launcher port before starting background preparation.
    with ThreadingHTTPServer(("127.0.0.1", port), BaseHTTPRequestHandler) as server:
        server.RequestHandlerClass = handler(catalogue, read_market(data_folder), data_folder,
                                             automatic_updates=not preview, preview=preview)
        print(f"CitizenSolver: http://127.0.0.1:{server.server_port} (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.RequestHandlerClass.stop_maintenance.set()
