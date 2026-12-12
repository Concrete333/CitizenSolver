"""Check Guided on an isolated preview. Supply --before for the prior 844981d snapshot."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]


def check(data, before, browser):
    source = before.resolve() if before else ROOT
    sys.path.insert(0, str(source / 'verification'))
    from audit_finder import preview
    with tempfile.TemporaryDirectory() as folder, preview(data, Path(folder)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            cmd = ['node', str(ROOT / 'verification/verify_ranked_finder.js'),
                   f'http://127.0.0.1:{server.server_port}', str(source)]
            if before:
                cmd.append('--before')
            if browser:
                cmd.append('--browser')
            return subprocess.run(cmd, cwd=source, timeout=240).returncode
        finally:
            server.shutdown()
            thread.join()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', nargs='?', type=Path, default=ROOT / 'data')
    parser.add_argument('--before', type=Path, help='Extracted pre-refactor checkout with original verification/audit_finder.py')
    parser.add_argument('--browser', action='store_true')
    args = parser.parse_args()
    sys.exit(check(args.data.resolve(), args.before, args.browser))
