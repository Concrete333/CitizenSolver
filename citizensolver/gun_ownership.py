"""Operating stations reviewed against the 4.10.3 export."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path


@lru_cache(maxsize=1)
def load_review():
    return json.loads(Path(__file__).with_name('gun_ownership.json').read_text(encoding='utf-8'))


def reviewed_mounts(catalogue, ship_id):
    review = load_review()
    if (catalogue.manifest['game_version'] != review['game_version']
            or getattr(catalogue, 'reviewed_source_revision', None) != review['source_revision']):
        return {}
    row = review['ships'].get(ship_id)
    if row and catalogue.ships[ship_id].get('UUID') == row['uuid']:
        return row['mounts']
    return {}


def review_hold(catalogue, ship_id):
    unknown = [mount['label'] for mount in reviewed_mounts(catalogue, ship_id).values()
               if mount['operator'] == 'unresolved']
    if unknown:
        return 'Gun ownership unresolved for ' + ', '.join(dict.fromkeys(unknown)) + ' on this build'
    return None


def _decisions(mounts):
    return {name: (m['operator'], m.get('seat'), m.get('handoff_seat'), m['label']) for name, m in mounts.items()}


def ship_key(catalogue, ship_id):
    if mounts := reviewed_mounts(catalogue, ship_id):
        return hashlib.sha256(json.dumps(_decisions(mounts), sort_keys=True).encode('utf-8')).hexdigest()
    return None


def mark_build(catalogue, result):
    """Record the ownership used by a newly evaluated build."""
    if ownership := ship_key(catalogue, result['ship']['id']):
        result['gun_ownership'] = ownership
    return result


def review_key(catalogue):
    decisions = {}
    for ship_id in load_review()['ships'].keys() & catalogue.ships.keys():
        if mounts := reviewed_mounts(catalogue, ship_id):
            decisions[ship_id] = _decisions(mounts)
    if decisions:
        return hashlib.sha256(json.dumps(decisions, sort_keys=True).encode('utf-8')).hexdigest()
    return None
