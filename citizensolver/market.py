"""Dated UEX purchase/rental quotes and FleetYards pledge/dock references."""
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit

from .catalogue import Catalogue, DEFAULT_DATA, get_json, write_json
from .combat import BANDS

UEX_API = 'https://api.uexcorp.uk/2.0/'
REVIEWED_UEX = 'Reviewed UEX ID and exact expected name'

HANGARS = ("Small", "Medium", "Large", "Extra Large")
# Dock classes smaller than Small also fit a Small hangar. These are source
# classifications, not the unrelated numeric ship-size field in scunpacked.
DOCK_TO_HANGAR = {"extra_extra_small": "Small", "extra_small": "Small", "small": "Small",
                  "medium": "Medium", "large": "Large", "extra_large": "Extra Large"}


def positive(value):
    return value if type(value) in (int, float) and math.isfinite(value) and value > 0 else None


def normalize(rows):
    records = {}
    for row in rows:
        identity = row.get("scIdentifier")
        if not identity:
            continue
        locations = [{"name": p.get("location"), "price": positive(p.get("price")),
                      "updated_at": p.get("updatedAt")} for p in (row.get("availability") or {}).get("soldAt", [])]
        prices = [p["price"] for p in locations if p["price"] is not None]
        dock = (row.get("metrics") or {}).get("dockSize")
        media = row.get('media') or {}
        picture = media.get('angledViewColored') or media.get('angledView') or {}
        image_url = picture.get('smallUrl') or picture.get('url')
        parsed = urlsplit(image_url or '')
        if not (parsed.scheme == 'https' and parsed.hostname == 'api.fleetyards.net'
                and not parsed.username and not parsed.password and (picture.get('contentType') or '').startswith('image/')):
            image_url = None
        records[identity.casefold()] = {
            "usd": positive(row.get("pledgePrice")), "auec": min(prices) if prices else None,
            "in_game_listing": bool(prices), "locations": locations,
            "hangar": DOCK_TO_HANGAR.get(dock), "dock_class": dock,
            "hangar_basis": "FleetYards dock class; smaller classes grouped into Small. Landing configuration and location restrictions still apply.",
            "source": "FleetYards", "url": (row.get("links") or {}).get("self") or "https://fleetyards.net",
            "updated_at": row.get("lastUpdatedAt"), "pledge_on_sale": row.get("onSale"),
            "image_url": image_url, "image_source": "FleetYards" if image_url else None,
        }
    return records


def uex_prices(catalogue, vehicles, purchases, rentals):
    """Exact UUIDs or reviewed IDs only; never inherit a base ship's quote."""
    from .ship_roster import seller_exceptions
    exceptional_ships, claimed = seller_exceptions()
    by_id = {v['id']: v for v in vehicles}
    if len(by_id) != len(vehicles):
        raise ValueError('Duplicate UEX vehicle IDs; previous cache retained')
    by_uuid = defaultdict(list)
    for vehicle in vehicles:
        if vehicle.get('uuid'):
            by_uuid[vehicle['uuid'].casefold()].append(vehicle)
    claimed.update(r['uex_vehicle_id'] for r in catalogue.reviewed_ships.values() if 'uex_vehicle_id' in r)
    offers = {'purchase': defaultdict(list), 'rental': defaultdict(list)}
    for mode, rows, field in [('purchase', purchases, 'price_buy'), ('rental', rentals, 'price_rent')]:
        for row in rows:
            if (row.get('id_vehicle') not in by_id or not positive(row.get(field))
                    or row.get('terminal_is_player_owned') != 0 or not row.get('terminal_name')):
                continue
            offers[mode][row['id_vehicle']].append({
                'name': row['terminal_name'], 'price': row[field], 'source': 'UEX',
                'system': row.get('star_system_name'), 'game_version': row.get('game_version'),
                'updated_at': row.get('date_modified'), 'source_id': row.get('id'),
                'terminal_id': row.get('id_terminal'), **({'period_days': 1} if mode == 'rental' else {})})
    records, unresolved = {}, []
    for ship in catalogue.ships.values():
        if not ship.get('IsSpaceship'):
            continue
        reviewed = catalogue.reviewed_ships.get(ship['ClassName'], {})
        if 'uex_vehicle_id' in reviewed:
            vehicle = by_id.get(reviewed['uex_vehicle_id'])
            if vehicle and vehicle.get('name_full') != reviewed['uex_vehicle_name']:
                vehicle = None
            basis = REVIEWED_UEX
        elif (ship['ClassName'], ship.get('UUID')) in exceptional_ships:
            # A past explicit exception may be protecting against a misleading UUID.
            unresolved.append(ship['ClassName'])
            continue
        else:
            candidates = by_uuid.get((ship.get('UUID') or '').casefold(), [])
            vehicle = candidates[0] if len(candidates) == 1 and candidates[0]['id'] not in claimed else None
            basis = 'Unique exact game UUID'
        if vehicle is None:
            unresolved.append(ship['ClassName'])
            continue
        buy = sorted(offers['purchase'][vehicle['id']], key=lambda r: (r['price'], r['name']))
        rent = sorted(offers['rental'][vehicle['id']], key=lambda r: (r['price'], r['name']))
        records[ship['ClassName'].casefold()] = {
            'uex_identity': {'id': vehicle['id'], 'name': vehicle['name_full'], 'uuid': vehicle.get('uuid'), 'basis': basis},
            'auec': buy[0]['price'] if buy else None, 'locations': buy,
            'rental_auec_per_day': rent[0]['price'] if rent else None, 'rental_locations': rent}
    return records, unresolved


def sync_market(folder=DEFAULT_DATA):
    catalogue = Catalogue(folder)
    rows, page = [], 1
    while True:
        response = get_json(f"https://api.fleetyards.net/v1/models?perPage=240&page={page}")
        rows.extend(response["items"])
        if page >= response["meta"]["pagination"]["totalPages"]:
            break
        page += 1
        if page > 20:
            raise ValueError("Unexpected market pagination")
    records = normalize(rows)
    if not records:
        raise ValueError("Empty market response; previous cache retained")
    def read(route):
        response = get_json(UEX_API + route)
        if response.get('status') != 'ok' or not isinstance(response.get('data'), list) or not response['data']:
            raise ValueError('UEX vehicle/price records could not be read; previous cache retained')
        return response['data']
    uex, unresolved = uex_prices(catalogue, read('vehicles'), read('vehicles_purchases_prices'), read('vehicles_rentals_prices'))
    for key in records.keys() | uex.keys():
        record = records.setdefault(key, {})
        record['price_source'] = 'FleetYards' if positive(record.get('auec')) else None
        if key not in uex:
            continue
        quote = dict(uex[key])
        buy, locations = quote.pop('auec'), quote.pop('locations')
        record.update(quote)
        if buy is not None:
            record.update(fleetyards_auec=record.get('auec'), fleetyards_locations=record.get('locations', []),
                          auec=buy, locations=locations, in_game_listing=True, price_source='UEX')
    result = {'schema_version': 2, 'source': 'UEX + FleetYards',
              'downloaded_at': datetime.now(timezone.utc).isoformat(),
              'identity_game_version': catalogue.manifest['game_version'],
              'identity_revision': catalogue.manifest['revision'], 'ships': records,
              'uex_unresolved_ship_ids': unresolved,
              'note': 'UEX purchase quotes take precedence. FleetYards purchase listings remain a labeled fallback where UEX has no matched quote. Rental quotes are per day and do not satisfy purchase budgets. Community reports may be older than the active build.'}
    write_json(Path(folder) / "market.json", result)
    return result


def _without_reviewed_uex(record):
    row = {key: value for key, value in record.items()
           if key not in {'uex_identity', 'rental_auec_per_day', 'rental_locations'}}
    if row.get('price_source') == 'UEX':
        buy = positive(row.pop('fleetyards_auec', None))
        locations = row.pop('fleetyards_locations', [])
        row.update(auec=buy, locations=locations if buy else [], in_game_listing=bool(buy),
                   price_source='FleetYards' if buy else None)
    return row


def market_for_catalogue(catalogue, market):
    """Keep dated quotes only for exact identities shared with a cache's source snapshot."""
    revision = market.get('identity_revision')
    if not revision or revision == catalogue.manifest['revision']:
        return market
    if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f]{40}', revision):
        return {**market, 'ships': {}}
    try:
        previous = json.loads((catalogue.data_folder / revision / 'ships.json').read_bytes())
    except (OSError, ValueError):
        return {**market, 'ships': {}}
    if not isinstance(previous, list):
        return {**market, 'ships': {}}
    previous_ids = {ship['ClassName']: ship.get('UUID') for ship in previous
                    if isinstance(ship, dict) and isinstance(ship.get('ClassName'), str)}
    records = {}
    for name, ship in catalogue.ships.items():
        uuid = ship.get('UUID')
        key = name.casefold()
        if not uuid or previous_ids.get(name) != uuid or key not in market['ships']:
            continue
        record = market['ships'][key]
        external = record.get('uex_identity') or {}
        if external.get('basis') == REVIEWED_UEX:
            review = catalogue.reviewed_ships.get(name, {})
            if (external.get('id'), external.get('name')) != (review.get('uex_vehicle_id'), review.get('uex_vehicle_name')):
                record = _without_reviewed_uex(record)
        records[key] = record
    return {**market, 'ships': records}


def read_market(folder=DEFAULT_DATA, *, catalogue=None):
    path = Path(folder) / "market.json"
    market = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"ships": {}, "downloaded_at": None}
    return market if catalogue is None else market_for_catalogue(catalogue, market)


def landing_market(catalogue, market):
    """Resolve cached dock-class references against this exact ship's landing size."""
    from .ship_facts import landing_hangar, load_facts, recorded
    records = dict(market['ships'])
    facts = load_facts()
    for key, ship in catalogue.ships.items():
        row = records.get(key.casefold(), {})
        if 'dock_class' in row:
            hangar = landing_hangar(ship, recorded(catalogue,key,facts))
            records[key.casefold()] = {**row, 'hangar':hangar.get('size'), 'hangar_basis':hangar.get('basis', 'Recorded landing configuration')}
    return {**market, 'ships':records}


def limits(body):
    for key in ("max_usd", "max_auec"):
        value = body.get(key)
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value) or value < 0):
            raise ValueError("Budgets must be finite nonnegative numbers")
    if body.get("hangar") not in (None, "", *HANGARS):
        raise ValueError("Unknown hangar size")
    if type(body.get("require_ingame", False)) is not bool:
        raise ValueError("In-game availability must be true or false")
    if type(body.get('include_unknown_prices', False)) is not bool:
        raise ValueError('include_unknown_prices must be a boolean')
    if body.get('ship_size') not in (None, '', *BANDS):
        raise ValueError('Unknown ship size band')


def missing_budget_prices(record, body):
    return [currency.upper() for currency in ('usd', 'auec')
            if body.get('max_' + currency) is not None and not positive(record.get(currency))]


def exclusion(record, body):
    for currency in ("usd", "auec"):
        ceiling = body.get("max_" + currency)
        if ceiling is not None:
            if not positive(record.get(currency)):
                if body.get('include_unknown_prices'):
                    continue
                return f"No recorded {currency.upper()} price"
            if record[currency] > ceiling:
                return f"Over the {currency.upper()} budget"
    if body.get("require_ingame") and not record.get("in_game_listing"):
        return "No recorded in-game shop listing"
    maximum = body.get("hangar")
    if maximum:
        if record.get("hangar") not in HANGARS:
            return "Hangar fit is not known"
        if HANGARS.index(record["hangar"]) > HANGARS.index(maximum):
            return "Requires a larger hangar"
    return None
