"""Reviewed ship identities and decisions tied to an exact export."""
import json
import re
from pathlib import Path

from .market import positive

PORTABLE_FIELDS = {'uuid', 'status', 'evidence', 'variant_of', 'reason', 'display_name'}


def _load_roster():
    return json.loads(Path(__file__).with_name('ship_roster.json').read_text(encoding='utf-8'))


def _live_build(version):
    match = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)-LIVE\.(\d+)', version)
    return tuple(map(int, match.groups())) if match else ()


def _review_at(roster, version):
    """Reconstruct the most recent LIVE decisions at or before this build."""
    build = _live_build(version)
    base = _live_build(roster['game_version'])
    if build < base:
        return {}, {}, None

    rows, removals = dict(roster['ships']), {}
    evidence_revision = roster['snapshot_revision'] if version == roster['game_version'] else None
    for label in sorted(roster['transitions'], key=_live_build):
        transition_build = _live_build(label)
        if not transition_build:
            continue
        if transition_build > build:
            break
        transition = roster['transitions'][label]
        for name, reason in transition['removed'].items():
            removals[name] = {'uuid': rows.pop(name)['uuid'], 'reason': reason}
        for name, row in transition['ships'].items():
            rows[name] = row
            removals.pop(name, None)
        if label == version:
            evidence_revision = transition['source_revision']
    return rows, removals, evidence_revision


def _portable(rows):
    return {name: {key: value for key, value in row.items() if key in PORTABLE_FIELDS}
            for name, row in rows.items()}


def reviewed_identity_rows(version):
    rows, _, _ = _review_at(_load_roster(), version)
    return _portable(rows)


def reviewed_ships(version, ships=None, *, source_revision=None):
    """Match exact identities; apply scoped fields only with verified export evidence."""
    roster = _load_roster()
    if ships is None:
        return roster['ships'] if version == roster['game_version'] else {}
    rows, _, evidence_revision = _review_at(roster, version)
    if not evidence_revision or source_revision != evidence_revision:
        rows = _portable(rows)
    return {name: row for name, row in rows.items() if ships.get(name, {}).get('UUID') == row['uuid']}


def reviewed_removals(version):
    _, removals, _ = _review_at(_load_roster(), version)
    return removals


def review_changes(version, previous_ships, ships):
    """Compare exact class names and UUIDs with the previous catalogue or review."""
    before = ({name: row.get('UUID') for name, row in previous_ships.items()} if previous_ships is not None
              else {name: row['uuid'] for name, row in reviewed_identity_rows(version).items()})
    return {
        'changed_ship_identities': {name: {'previous_uuid': before[name], 'current_uuid': ships[name].get('UUID')}
                                    for name in sorted(before.keys() & ships.keys())
                                    if before[name] != ships[name].get('UUID')},
        'added_ship_ids': sorted(ships.keys() - before.keys()),
        'retired_ship_ids': sorted(before.keys() - ships.keys()),
    }


def seller_exceptions():
    """Known ambiguous matches across reviews, used only to block ordinary UUID fallback."""
    roster = _load_roster()
    reviews = [roster['ships'], *(transition['ships'] for transition in roster['transitions'].values())]
    rows = [(name, row) for review in reviews for name, row in review.items() if 'uex_vehicle_id' in row]
    return {(name, row['uuid']) for name, row in rows}, {row['uex_vehicle_id'] for _, row in rows}


def acquisition(record):
    """A dated route, not a historical price or a promise of current availability."""
    if record.get('in_game_listing') is True and positive(record.get('auec')):
        return 'Recorded in-game purchase'
    if record.get('pledge_on_sale') is True and positive(record.get('usd')):
        return 'Recorded pledge sale'
    return None


def discovery_exclusion(catalogue, ship, include_variants=False):
    """Review and variant decisions apply independently of sale listings."""
    row = catalogue.reviewed_ships.get(ship['ClassName'], {})
    if row.get('status') == 'hidden':
        return 'Hidden by ship review: ' + row['reason']
    if row.get('status') not in {'player', 'variant'}:
        return 'Ship identity unreviewed for this build'
    if row.get('status') == 'variant' and not include_variants and row.get('stats_differ') is False:
        return 'Same-stat variant of ' + row['variant_of'] + '; enable variants to include'
    return None


def exclusion(catalogue, ship, market, include_variants=False):
    identity = discovery_exclusion(catalogue, ship, include_variants=True)
    if identity:
        return identity
    if not acquisition(market):
        return 'No recorded acquisition route (historical pledge price alone is insufficient)'
    return discovery_exclusion(catalogue, ship, include_variants)
