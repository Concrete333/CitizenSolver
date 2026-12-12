"""Run the Finder audit on a disposable local preview. Pass --browser for Chromium."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from citizensolver.catalogue import Catalogue  # noqa: E402
from citizensolver.market import read_market  # noqa: E402
from citizensolver.precompute import stock_index  # noqa: E402
from citizensolver.server import handler  # noqa: E402

CONTROL = '67ba5ef30b0a2fca4293af2b8d236df9be7371a2'
ACTIVE = 'a405006add7689986886fe85e70b96b812eee112'


def control_index(source, catalogue, market, folder):
    """Use the real reviewed export with the same price inputs, never bypass the review gate."""
    old = source / CONTROL
    path = folder / 'control.json'
    if not old.is_dir() or catalogue.manifest['revision'] != ACTIVE:
        return
    control = Catalogue(old, manifest=json.loads((old / 'manifest.json').read_bytes()))
    for file in ('ships.json', 'ship-items.json', 'turret-mounts.json'):
        before = json.loads((old / file).read_bytes())
        after = json.loads((folder / ACTIVE / file).read_bytes())
        # The upstream commit changes two item names. Check *all* fields, including nested loadouts.
        normalized = json.dumps(after).replace('600i Ship Armor', '350r Ship Armor').replace(
            '890 Jump Ship Armor', '350r Ship Armor')
        assert json.dumps(before) == normalized, file
    path.write_text(json.dumps(stock_index(control, market)), encoding='utf-8')


def preview(source, folder):
    revision = json.loads((source / 'manifest.json').read_bytes())['revision']
    for name in ('manifest.json', 'market.json', 'equipment-market.json', 'precomputed/stealth.json'):
        if (source / name).exists():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, folder / name)
    shutil.copytree(source / revision, folder / revision)
    catalogue = Catalogue(folder)
    market = read_market(folder, catalogue=catalogue)
    control_index(source, catalogue, market, folder)
    bedding = {}
    for name, ship in catalogue.ships.items():
        beds = [b['ClassName'] for b in (ship.get('Seating') or {}).get('Beds', []) if not b.get('IsMedical')]
        if any(b in ('Bed_Pillow_Template', 'Bed_Mattress_Template') for b in beds):
            bedding[name] = beds
    (folder / 'source.json').write_text(json.dumps({
        'reviewed_source': catalogue.reviewed_source_revision, 'bedding': bedding,
    }), encoding='utf-8')
    return ThreadingHTTPServer(('127.0.0.1', 0), handler(catalogue, market, folder, preview=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path, nargs='?', default=ROOT / 'data')
    parser.add_argument('--browser', action='store_true')
    parser.add_argument('--strict', action='store_true', help='Exit nonzero on buyer-contract failures')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp, preview(args.data, Path(tmp)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            cmd = ['node', 'verification/audit_finder.js', f'http://127.0.0.1:{server.server_port}', tmp]
            if args.browser:
                cmd.append('--browser')
            if args.strict:
                cmd.append('--strict')
            return subprocess.run(cmd, cwd=ROOT, timeout=180).returncode
        finally:
            server.shutdown()
            thread.join()


if __name__ == '__main__':
    sys.exit(main())
