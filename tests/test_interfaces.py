import io
import json
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from citizensolver.catalogue import Catalogue, sync, write_bytes, write_json
from citizensolver.cli import main
from citizensolver.server import handler
from tests.helpers import REVISION, CatalogueTestCase, running_server


class Interfaces(CatalogueTestCase):
    def cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out), patch('citizensolver.combat.reference_targets', return_value=self.catalogue.reference_targets):
            code = main(["--data", str(self.root), *args])
        return code, out.getvalue()

    def test_save_replay_and_revision_check(self):
        file = self.root / "build.json"
        code, _ = self.cli("optimize", "TEST_Ship", "--limit", "1", "--out", str(file))
        self.assertEqual(code, 0)
        saved = json.loads(file.read_text(encoding="utf-8"))
        code, text = self.cli("evaluate", "TEST_Ship", "--build", str(file), "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(text)["metrics"], saved["results"][0]["metrics"])
        saved["results"][0]["data"]["revision"] = "b" * 40
        write_json(file, saved)
        code, text = self.cli("evaluate", "TEST_Ship", "--build", str(file))
        self.assertEqual(code, 2)
        self.assertIn("different data revision", text)

    def test_ambiguous_names_require_id(self):
        self.catalogue.ships["TEST_Other"] = {**self.catalogue.ships["TEST_Ship"], "ClassName": "TEST_Other"}
        with self.assertRaises(ValueError):
            self.catalogue.ship("Ship")
        self.assertEqual(self.catalogue.ship("TEST_Ship")["ClassName"], "TEST_Ship")

    def test_failed_writes_leave_the_previous_file_intact(self):
        path = self.root / "cache" / "record.json"
        original = b"\x00\xff\r\n"
        write_bytes(path, original)
        with self.assertRaises(ValueError):
            write_json(path, {"invalid": float("nan")})
        self.assertEqual(path.read_bytes(), original)
        with patch("citizensolver.catalogue.os.replace", side_effect=OSError("busy")), self.assertRaises(OSError):
            write_bytes(path, b"replacement")
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_failed_sync_preserves_active_revision(self):
        with patch("citizensolver.catalogue.get_json", return_value=[]), self.assertRaises(ValueError):
            sync(self.root, revision="b" * 40)
        self.assertEqual(Catalogue(self.root).manifest["revision"], REVISION)

    def test_snapshot_checksums_detect_corruption(self):
        manifest = sync(self.root, revision=REVISION, version="synthetic")
        self.assertEqual(len(manifest["sha256"]), 2)
        path = self.root / manifest['revision'] / "ships.json"
        path.write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "checksum"):
            Catalogue(self.root)

    def test_http_health_evaluate_optimize_and_errors(self):
        with running_server(handler(self.catalogue, data_folder=self.root)) as base:
            with urlopen(base + "/api/health", timeout=10) as r:
                self.assertEqual(json.load(r)["status"], "ok")
            with urlopen(base + "/api/components?ship=TEST_Ship", timeout=10) as r:
                components = json.load(r)
                self.assertEqual(components["revision"], REVISION)
                plant = next(p for p in components["ports"] if p["port"] == "p1")
                self.assertIn("quiet", [c["id"] for c in plant["choices"]])
            with urlopen(base + "/editor.js", timeout=10) as r:
                self.assertIn("text/javascript", r.headers["Content-Type"])
            req = Request(base + "/api/evaluate", data=json.dumps({"ship":"TEST_Ship", "revision":"stale"}).encode(), headers={"Content-Type":"application/json"})
            with self.assertRaises(HTTPError) as ctx:
                urlopen(req, timeout=10)
            self.assertEqual(ctx.exception.code, 400)
            self.assertIn("Game data changed", ctx.exception.read().decode())
            ctx.exception.close()
            for endpoint in ("evaluate", "optimize"):
                req = Request(base + "/api/" + endpoint, data=json.dumps({"ship": "TEST_Ship"}).encode(), headers={"Content-Type": "application/json"})
                with urlopen(req, timeout=10) as r:
                    value = json.load(r)
                    self.assertTrue(value.get("feasible") or value.get("results"))
            req = Request(base + "/api/evaluate", data=b'{"ship":"bad"}', headers={"Content-Type": "application/json"})
            with self.assertRaises(HTTPError) as ctx:
                urlopen(req, timeout=10)
            self.assertEqual(ctx.exception.code, 400)
            ctx.exception.close()
            req = Request(base + "/api/evaluate", data=b'{}', headers={"Content-Type": "application/json", "Origin": "https://example.org"})
            with self.assertRaises(HTTPError) as ctx:
                urlopen(req, timeout=10)
            self.assertEqual(ctx.exception.code, 403)
            ctx.exception.close()

    def test_http_rejected_update_retains_market_and_replay(self):
        market = {'identity_revision': REVISION, 'ships': {'test_ship': {'auec': 500}}}
        write_json(self.root / 'market.json', market)
        prices = (self.root / 'market.json').read_bytes()
        active = (self.root / 'manifest.json').read_bytes()
        with running_server(handler(self.catalogue, market, data_folder=self.root)) as base:
            def request(path, body=None):
                req = Request(f"{base}/api/{path}",
                              data=json.dumps(body).encode() if body is not None else None,
                              headers={"Content-Type": "application/json"})
                with urlopen(req, timeout=5) as response:
                    return json.load(response)

            build = request('evaluate', {'ship': 'TEST_Ship'})
            spec = {'ship': 'TEST_Ship', 'revision': REVISION, 'model_version': build['model_version'],
                    'pips': build['power']['allocation'], 'equipment': build['equipment']}
            with patch('citizensolver.updates.get_json', side_effect=OSError('offline')), patch(
                    'citizensolver.server.Thread', side_effect=lambda target, args, daemon:
                    SimpleNamespace(start=lambda: target(*args))), patch('citizensolver.server.compile_catalogue') as prepare:
                job = request('updates/refresh', {})
                status = request('jobs/' + job['id'])
                prepare.assert_not_called()
            self.assertEqual(status['status'], 'complete')
            self.assertEqual(status['result']['state'], 'failed')
            self.assertIn('offline', status['result']['message'])
            self.assertEqual(request('options')['market']['ships'], market['ships'])
            self.assertEqual(request('replay', spec)['metrics'], build['metrics'])
            self.assertEqual((self.root / 'manifest.json').read_bytes(), active)
            self.assertEqual((self.root / 'market.json').read_bytes(), prices)

    def test_maintenance_keeps_quotes_on_rejection_then_refreshes_independently(self):
        status = {'state': 'held', 'checked_at': '2026-12-09T16:00:00Z'}
        with patch('citizensolver.server.Thread') as thread, patch('citizensolver.server.Event') as event, patch(
                'citizensolver.server.sync_market', return_value={'ships': {}}) as market, patch(
                'citizensolver.server.sync_equipment', return_value={'items': {}}) as equipment, patch(
                'citizensolver.server.compile_catalogue') as prepare:
            handler(self.catalogue, data_folder=self.root, automatic_updates=True)
            event.return_value.is_set.side_effect = lambda: event.return_value.wait.call_count >= 2

            def check(*args, **kwargs):
                market.assert_not_called()
                equipment.assert_not_called()
                prepare.assert_not_called()
                return status

            with patch('citizensolver.server.check_updates', side_effect=check):
                thread.call_args.kwargs['target']()
            market.assert_called_once()
            equipment.assert_called_once()
            prepare.assert_called_once()
