# B4/B5: ship prices, rentals and optional size filtering

Verified on 12 November 2026 against the real `4.10.2-LIVE.12913470` snapshot, revision `1fc283c48f620d2e43974cb99b0dfb6ac68ddb28`. Baseline code was `ff49e77`. The game snapshot, model `scm-estimate-7`, validation contract 4 and armor references are unchanged. The market cache was refreshed separately.

## Reproductions before changes

The 11 November FleetYards cache had purchase prices for 139 of the 281 spaceship records and no rental fields. Applying a 5,000,000 aUEC purchase ceiling directly to all 281 records excluded 142 for missing prices and 55 for known prices above budget; 84 passed. This is a price-field audit, before B1's identity/acquisition exclusions, not a count of recommendable ships.

A real search with `scope=class`, `goal=cargo`, `ship_size=small`, stock equipment and limit 3 ignored `ship_size`. It returned Hull C (S5, 4,608 SCU), C2 (S5, 696 SCU) and Caterpillar (S5, 576 SCU). The same result appeared with no size constraint.

Local ignored evidence: `prices-size-before-2026-11-12.json`, `prices-size-after-2026-11-12.json`; the previous market cache is preserved as `data/market-before-b4.json`. Public source captures used for identity review are under `data/uex-price-research/`.

## B4 implementation and evidence

The existing refresh now imports UEX vehicles, purchases and rentals, while retaining FleetYards pledge and dock references. It keeps only positive finite NPC quotes with a seller. Purchase and daily rental prices have separate fields and seller lists, each with source, patch, original report timestamp, terminal ID and source record ID. UEX purchases take precedence; FleetYards purchase quotes remain a labeled fallback when UEX has no matched quote. A failed refresh leaves the previous cache intact.

Identity joins use unique exact UUIDs or 39 explicit IDs and expected full names in the build-specific reviewed ship roster. This resolves missing UUIDs, superseded Hammerhead/Constellation identities, two bad duplicate UUID pairs in UEX (Prowler/Utility and Guardian QI/MX), and the Retaliator configuration conflict described below. A reviewed ID claims that vehicle so its old UUID cannot also price a legacy export identity. No runtime fuzzy matching or inheritance from a base ship to an edition is used. A changed expected name leaves the mapping unresolved.

The refreshed cache at `2026-11-12T13:37:40.906486+00:00` matches 161 ships to UEX: 122 unique UUIDs and 39 reviewed IDs. It supplies **139 purchase prices and 38 daily rental prices**; all 139 current purchase prices come from UEX. FleetYards fallback remains covered offline but is not needed for any of these 139 prices. The 120 unresolved UEX identities remain explicit in the cache.

The first integration appeared to add a 140th purchase price: `AEGS_Retaliator`, 7,541,100 aUEC from UEX vehicle 167, **Aegis Retaliator Bomber**. This was a false gain. UEX assigns that configuration the base export UUID `93e1a434-f4fa-43ee-a40c-71bcae5073bc`, but the actual exported ship has `AEGS_Retaliator_Module_Front_Base` and `AEGS_Retaliator_Module_Rear_Base`, with zero carried ordnance. Final checking caught this; the roster now maps the export to UEX base vehicle 166, **Aegis Retaliator**, which has no purchase quote. An offline regression ensures the priced Bomber's UUID cannot override that unpriced reviewed base. The rejected intermediate result is preserved locally in `prices-size-retaliator-rejected-2026-11-12.json`.

Purchase-price coverage therefore remains 139, with all 139 minimum prices agreeing with the previous cache. The improvement is dated UEX purchase provenance, 38 new rental prices, and explicit missing-budget handling, not invented purchase coverage. Across matched purchase seller rows, 197 reports label 4.10.2 and 12 label 4.10.1.

At 5,000,000 aUEC the direct all-record audit still excludes 142 unknown prices and 55 over-budget prices, leaving 84 passes. All 281 records contain 139 purchase routes and one pledge-only route; the other 141 have no recorded acquisition route.

The default Find a ship cargo search at that budget has 41 eligible ships; **one additional ship is excluded specifically for missing aUEC price**, after the roster/route checks. Enabling the new include-unknown option gives 42 eligible ships and allows the pledge-listed Constellation Mk V Centaurus to appear with an explicit unverified-aUEC-budget warning. Its unknown price is never treated as zero. The same option permits an owned Aurora Mk I MR comparison with unknown purchase price; it does not admit an unpriced, route-less Aurora to Find a ship. Known ceilings, purchase-listing requirements and hangar restrictions still apply.

Rentals are informational and never satisfy purchase budgets or establish a purchasable optimized build. Rental loadout restrictions are unmodeled. RAFT demonstrates the separation in the browser: purchase from 3,366,560 aUEC (UEX patch 4.10.2), rental 67,331 aUEC/day (UEX patch 4.10.1), with both seller dates displayed.

## B5 implementation and evidence

The owner chose one ranked list and an optional filter. The refinement panel now offers Any size, Small S1–2, Medium S3–4 and Large S5–6 using export `Size`, separately from inferred hangar class. Active bands exclude unknown or out-of-band sizes. Any size keeps every otherwise eligible size. These browsing bands use the existing reference-size definitions; they neither change score scales nor select different armor targets. The guided shortlist's distinct alternatives are also returned in descending score order, even when a cheaper alternative was selected first internally.

Real stock cargo searches, limit 3, after the change:

| Size filter | Eligible | First three ships (size, cargo SCU) |
| --- | ---: | --- |
| Any | 78 | Hull C (5, 4608), C2 (5, 696), Caterpillar (5, 576) |
| Small | 27 | Golem OX (2, 64), Hull A (2, 64), Nomad (2, 24) |
| Medium | 31 | Hull B (4, 512), MOTH (3, 224), RAFT (3, 192) |
| Large | 20 | Hull C (5, 4608), C2 (5, 696), Caterpillar (5, 576) |

The guided browser view still returns only meaningful near-best alternatives; for the small cargo search it returns the Golem OX, not three forced winners. Ship size and the unknown-price option persist in saved requests/browser preferences. Switching to Improve my ship omits the hidden browse-size filter from new requests. Size labels appear on cards and in the exact-ship facts.

## Verification

- Eight new portable tests in `tests/test_prices_size.py`: exact and reviewed identities, duplicate/legacy UUID protection, base/Bomber configuration conflicts, invalid/player-owned quotes, separate daily rentals, UEX precedence and FleetYards fallback, failed-refresh preservation, unknown-price counts/route and budget enforcement, all size boundaries and unknown sizes, unchanged scores and ranked alternatives.
- Full offline Python suite: **92 tests passed in 1.599 seconds**. Python compilation, app/editor JavaScript syntax, 808 priority redistribution edits and saved-library checks passed. The library regression round-trips `ship_size` and `include_unknown_prices` with the request.
- Chrome on an isolated loopback server with the real active catalogue/cache: small cargo search; size selection after reload; 5m budget exclusion count; separate RAFT purchase/rental seller, patch and dates; enabling unknown prices and the Centaurus budget warning. No browser console errors. Screenshot: `prices-size-2026-11-12.jpg` (local, ignored). The isolated server has no automatic data updates and was stopped after verification.
- The model and game data were not re-imported because these changes affect market records and browsing, not calculation mechanics or snapshot validation.

## Review corrections and remaining limits

**The review's requirement to register an app and send a token is incorrect for these read endpoints.** Each endpoint's own documentation lists Authorization as absent, and the real requests succeeded without credentials. The general API page's bearer-token description does not override the per-route documentation:

- [UEX vehicles](https://uexcorp.space/api/documentation/id/get_vehicles/?is_kiosk=1)
- [UEX purchase reports](https://uexcorp.space/api/documentation/id/get_vehicles_purchases_prices/?is_kiosk=1)
- [UEX rental reports](https://uexcorp.space/api/documentation/id/get_vehicles_rentals_prices/?is_kiosk=0&set_lang=en_US)
- [UEX rental terminal: UEC / Day](https://uexcorp.space/terminals/info/name/regal-luxury-rentals-nbis-new-babbage/tab/buy/id_vehicle/10/)

UEX does **not** fill the review's Aurora Mk I, F7C Hornet Mk I family or either Super Hornet purchase gaps: it has no purchase quotes for them. The unmatched UEX spaceship-flagged records with positive purchase quotes in the captured review data are Dragonfly, HoverQuad and Nox (excluded from spaceship browsing by this export), plus the incompatible Retaliator Bomber configuration. We did not manufacture prices or widen identities to raise coverage.

Large-hull score scales remain a product-tuning issue. B5 implements the owner's filter decision; it does not claim size-neutral combat scoring or one winner in each band. A3/A4/A5 mechanics limits, live-price/stock verification, rental modification restrictions, hangar fit, future-build identity review, public serving rights and the review's C/D work remain open. No target questions, time-to-kill or detection distances were added.
