"""Exact, build-specific ship identity decisions, independent of the damage engine."""
import json
from pathlib import Path

from .market import positive


def _load_roster():
    return json.loads(Path(__file__).with_name('ship_roster.json').read_text(encoding='utf-8'))


def _transition(roster, version, source_revision):
    transition = roster['transitions'].get(version, {})
    return transition if transition.get('source_revision') == source_revision else {}


def reviewed_ships(version, ships=None, *, source_revision=None):
    roster = _load_roster()
    rows = roster['ships']
    if roster['game_version'] != version:
        transition = _transition(roster, version, source_revision)
        if not transition or ships is None:
            return {}
        rows = {name: row for name, row in rows.items() if name not in transition['removed']}
        rows.update(transition['ships'])
    if ships is None:
        return rows
    return {name: row for name, row in rows.items() if ships.get(name, {}).get('UUID') == row['uuid']}


def reviewed_removals(version, source_revision):
    roster = _load_roster()
    transition = _transition(roster, version, source_revision)
    return {name: {'uuid': roster['ships'][name]['uuid'], 'reason': reason}
            for name, reason in transition.get('removed', {}).items()}


def acquisition(record):
    """A dated route, not a historical price or a promise of current availability."""
    if record.get('in_game_listing') is True and positive(record.get('auec')):
        return 'Recorded in-game purchase'
    if record.get('pledge_on_sale') is True and positive(record.get('usd')):
        return 'Recorded pledge sale'
    return None


def exclusion(catalogue, ship, market, include_variants=False):
    row = catalogue.reviewed_ships.get(ship['ClassName'], {})
    if row.get('status') == 'hidden':
        return 'Hidden by ship review: ' + row['reason']
    if row.get('status') not in {'player', 'variant'}:
        return 'Ship identity/acquisition unreviewed for this build'
    if not acquisition(market):
        return 'No recorded acquisition route (historical pledge price alone is insufficient)'
    if row.get('status') == 'variant' and not include_variants and not row['stats_differ']:
        return 'Same-stat variant of ' + row['variant_of'] + '; enable variants to include'
    return None
