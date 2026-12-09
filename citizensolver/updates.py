"""Cached public update discovery and validated activation; shared by local/hosted adapters."""
from datetime import datetime, timezone
import json
from pathlib import Path

from .catalogue import Catalogue, DEFAULT_DATA, SOURCE, get_json, sync, write_json
from .engine import MODEL_VERSION
from .validation import validate_snapshot, version_parts

CHECK_SECONDS = 6 * 60 * 60
CACHE_SECONDS = 24 * 60 * 60


def stale(timestamp, seconds):
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(timestamp)).total_seconds() >= seconds
    except (TypeError, ValueError):
        return True


def read_status(folder=DEFAULT_DATA):
    path = Path(folder) / 'update-status.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'message':'Update check pending; cached data remains usable.'}


def check_updates(folder=DEFAULT_DATA, *, force=False):
    folder = Path(folder)
    status = read_status(folder)
    if not force and status.get('model_version') == MODEL_VERSION and status.get('state') != 'checking' and not stale(status.get('checked_at'), CHECK_SECONDS):
        return status
    status = {'checked_at':datetime.now(timezone.utc).isoformat(), 'model_version':MODEL_VERSION,
              'state':'checking', 'message':'Checking public candidates; saved calculations are unchanged.'}
    write_json(folder / 'update-status.json', status)
    try:
        active = Catalogue(folder) if (folder / 'manifest.json').exists() else None
        if active:
            try:
                status['active_validation'] = validate_snapshot(active)
            except ValueError as exc:
                # Older imports may lack raw timing. They must still be able to
                # discover a compatible, enriched replacement.
                status['active_validation_warning'] = str(exc)
        commit = get_json(f'https://api.github.com/repos/{SOURCE}/commits/master')
        revision = commit['sha']
        version = commit['commit']['message'].splitlines()[0].strip()
        _, channel, change = version_parts(version)
        status['candidate'] = {'revision':revision, 'game_version':version, 'channel':channel,
                               'observed_at':commit['commit']['committer']['date']}
        if active is None and channel != 'LIVE':
            status.update(state='held', message=f'Public candidate is {channel}. Fresh installations use the pinned LIVE fallback.')
        elif active:
            _, old_channel, old_change = version_parts(active.manifest['game_version'])
            if channel != old_channel:
                status.update(state='held', message=f'Public candidate is {channel}; active {old_channel} retained. Channels use separate data folders.')
            elif change < old_change:
                status.update(state='current', message=f'Local {active.manifest["game_version"]} is newer than public {version}; retained.')
            elif revision == active.manifest.get('source_revision'):
                status.update(state='current', message='Latest public revision already active; software validation checked. Gameplay coverage remains limited.')
            else:
                active = None  # Candidate needs staging and full contract checks.
        if active is None and status['state'] == 'checking':
            manifest = sync(folder, revision, version, observed_at=status['candidate']['observed_at'], channel=channel)
            status.update(state='activated', active_validation=manifest['validation'],
                          message=f'Validated {version} activated. Saved builds retain their original calculations.')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        status.update(state='failed', message=f'Update not activated; last working snapshot retained: {exc}')
    write_json(folder / 'update-status.json', status)
    return status


def ensure_data(folder=DEFAULT_DATA):
    """Fresh installs check a candidate first; pinned fallback passes the same contract."""
    folder = Path(folder)
    if not (folder / 'manifest.json').exists():
        status = check_updates(folder, force=True)
        if not (folder / 'manifest.json').exists():
            manifest = sync(folder)
            status.update(state='fallback', message='Using validated pinned fallback; latest candidate unavailable. ' + status['message'],
                          active_validation=manifest['validation'])
            write_json(folder / 'update-status.json', status)
    return Catalogue(folder)
