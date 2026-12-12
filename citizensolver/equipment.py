"""Recorded NPC component sellers, joined to game items by UUID, never by name."""
import math
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from .catalogue import DEFAULT_DATA, display_name, get_json, walk_ports, write_json

API = "https://api.uexcorp.uk/2.0/"
CATEGORIES = {"Coolers", "Power Plants", "Shield Generators", "Flight Blade", "Radar", "Life Support Generator"}


def read_equipment(folder=DEFAULT_DATA):
    path = Path(folder) / "equipment-market.json"
    if not path.exists():
        return {"source": "UEX", "downloaded_at": None, "items": {}}
    import json
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_equipment(items, prices):
    by_id = {i["id"]: i for i in items if i.get("uuid")}
    result = {}
    for row in prices:
        item = by_id.get(row.get("id_item"))
        price = row.get("price_buy")
        if (not item or type(price) not in (int, float) or not math.isfinite(price) or price <= 0
                or row.get("terminal_is_player_owned") != 0 or not row.get("terminal_name")):
            continue
        key = item["uuid"].casefold()
        offer = {"shop": row["terminal_name"], "system": row.get("star_system_name"),
                 "price": price, "game_version": row.get("game_version"),
                 "reported_at": row.get("date_modified"), "source_id": row.get("id")}
        if row.get("id_terminal"):
            offer["terminal_id"] = row["id_terminal"]
        location = [row[field] for field in ("planet_name", "moon_name", "city_name", "space_station_name", "outpost_name")
                    if row.get(field)]
        if location:
            offer["location"] = location
        result.setdefault(key, {"name": item.get("name"), "offers": []})["offers"].append(offer)
    for item in result.values():
        item["offers"].sort(key=lambda r: (r["price"], r["shop"]))
    return result


def sync_equipment(folder=DEFAULT_DATA):
    def read(route):
        response = get_json(API + route)
        if response.get("status") != "ok" or not isinstance(response.get("data"), list):
            raise ValueError("UEX component records could not be read; previous cache retained")
        return response["data"]
    categories = read("categories")
    ids = [c["id"] for c in categories if c.get("name") in CATEGORIES
           or (c.get("section") == "Vehicle Weapons" and c.get("name") == "Guns")]
    if not ids:
        raise ValueError("No supported component categories in UEX")
    items, prices = [], []
    for category in ids:
        items.extend(read(f"items?id_category={category}"))
        prices.extend(read(f"items_prices?id_category={category}"))
    normalized = normalize_equipment(items, prices)
    if not normalized:
        raise ValueError("No NPC purchase listings returned; previous cache retained")
    result = {"source": "UEX", "source_url": "https://uexcorp.space/api/documentation/",
              "downloaded_at": datetime.now(UTC).isoformat(), "items": normalized,
              "note": "Recorded NPC listings, not live stock. Individual report patches and dates may be older than the active game build."}
    write_json(Path(folder) / "equipment-market.json", result)
    return result


def offers_for(item, market):
    return market.get("items", {}).get(str(item.get("UUID", "")).casefold(), {}).get("offers", [])


def reported_unit_price(offers):
    return min((o['price'] for o in offers if isinstance(o.get('shop'), str) and o['shop'].strip()
                and type(o.get('price')) in (int, float) and math.isfinite(o['price']) and o['price'] > 0), default=None)


def parts_to_buy(equipment, owned):
    return Counter(equipment.values()) - Counter(owned.values())


def game_patch(value):
    match = re.match(r'^(\d+)\.(\d+)\.(\d+)(?=$|[-. ])', value or '') if isinstance(value, str) else None
    return tuple(map(int, match.groups())) if match else None


def quote_patch(items, version):
    active = game_patch(version)
    if not active or not items:
        return None
    total = 0
    earlier = other = False
    for row in items:
        matching = reported_unit_price([o for o in row['offers'] if game_patch(o.get('game_version')) == active])
        if matching is None:
            total = None
        elif total is not None:
            total += matching * row['quantity']
        if row['unit_price'] is not None and (matching is None or matching > row['unit_price']):
            earlier_quote = reported_unit_price([o for o in row['offers'] if
                (patch := game_patch(o.get('game_version'))) and patch < active])
            if earlier_quote == row['unit_price']:
                earlier = True
            else:
                other = True
    return {'active_patch': '.'.join(map(str, active)), 'matching_patch_total': total,
            'needs_earlier_patch': earlier, 'needs_other_patch': other}


def annotate_equipment(result, catalogue, market):
    loadout = result.get('loadout', [])
    needed = (parts_to_buy(result['equipment'], result['parts_owned']) if 'parts_owned' in result
              else Counter(row['id'] for row in loadout if row['changed']))
    ship = catalogue.ships.get(result.get('ship', {}).get('id'), {})
    standard = {p.get('PortId'): p.get('ClassName') for p, _ in walk_ports(ship.get('Loadout', []))} if needed else {}
    shopping = {}
    for row in loadout:
        offers = offers_for(catalogue.items[row["id"]], market)
        stock_item = catalogue.items.get(standard.get(row['port']))
        if row['changed'] and stock_item and display_name(stock_item) == row['name']:
            row['component_class'] = row['id']
        row["purchase"] = {"status": "stock" if not row["changed"] else "listed" if offers else "unknown",
                           "offers": offers}
        if needed[row['id']] and row['id'] not in shopping:
            shopping[row['id']] = {'id': row['id'], 'name': row['name'], 'quantity': needed[row['id']],
                                   'offers': offers, 'unit_price': reported_unit_price(offers)}
        if row['id'] in shopping and row.get('component_class'):
            shopping[row['id']]['component_class'] = row['component_class']
    rows = list(shopping.values())
    for row in rows:
        row['subtotal'] = row['unit_price'] * row['quantity'] if row['unit_price'] is not None else None
    incomplete = any(r['subtotal'] is None for r in rows)
    known = sum(r['subtotal'] for r in rows if r['subtotal'] is not None)
    result['shopping'] = {'items': rows, 'known_subtotal': known, 'total': None if incomplete else known,
                          'complete': not incomplete, 'currency': 'aUEC', 'basis': 'Reported NPC prices; excludes ship, travel, tax and live availability.'}
    if patch_note := quote_patch(rows, catalogue.manifest.get('game_version')):
        result['shopping']['quote_patch'] = patch_note
    result["equipment_source"] = {k: v for k, v in market.items() if k != "items"}
    return result
