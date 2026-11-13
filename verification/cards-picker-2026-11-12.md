# C1/C2/C3/C6: clearer result cards and exact-ship picker

Verified on 12 November 2026, starting from `b5e5d6c`, against the real `4.10.2-LIVE.12913470` snapshot `1fc283c48f620d2e43974cb99b0dfb6ac68ddb28`. Model `scm-estimate-7` and contract 4 are unchanged.

## Reproductions

Before editing, the real cargo search returned Hull C, C2 and Caterpillar; all three repeated the same cargo explanation and crew warning. An owned Meteor search returned three fits, each with the same five warning entries and the same principal-compromise sentence. The UI also expanded reference and ordnance sections before selection, making each recommendation lengthy.

Chrome confirmed that searching the old picker for Meteor presented `RSI_Meteor` and `RSI_Meteor_TEMP_LaserRepeater` as option labels, followed by collector names with full class IDs appended. There was no picture. The saved library appeared before the recommendations. These findings confirm the review's C1–C3 observations; no correction to the review was needed for them.

Full baseline requests/results and the 281-ship list are retained locally in `cards-picker-before-2026-11-12.json` (ignored). The cargo request uses `scope=class`, `goal=cargo`, stock equipment, limit 3. The Meteor request uses `scope=ship`, `ship=RSI_Meteor`, custom priorities firepower 65 / shields 25 / handling 10, stock equipment, full flight power, limit 3.

## Changes

- Cards show one ship-specific reason, three headline metrics selected from the existing goal/weights, and purchase price. Custom reasons use the existing priority contributions; alternative reasons retain the backend's numerical trade-offs. No preference score is recomputed or adjusted by the presentation layer.
- The small/medium/large armor-reference values remain visible in a compact row on **every** card, as the owner's A3 requirement still applies. Thus C1's three headline stats are accompanied by those three required reference values. Firepower still uses their equal average.
- Shared warnings appear once above the result list. Budget uncertainty remains an explicit warning on the affected card. Equipment, stock comparisons, missile figures, additional stats, power, price reports and source/calculation details remain in each card's collapsed details. Selected-build tools remain available.
- The native, keyboard-accessible picker shows name, role and known purchase price (or a labeled pledge reference / unknown price), with a picture of the selected exact record when available. Name, role and exact-ID searches work. Same-name records get distinct suffix labels derived from their identifiers; this is display text, not an availability inference. Reviewed player records sort before their same-name legacy/unreviewed peers. Full IDs and review status remain under **Exact game record**; no records are merged and no base image/price is inherited by a variant.
- FleetYards small image URLs and attribution are recorded through the existing market refresh. Only its exact game-class match is used. The real cache supplies pictures for 165/281 ships. Missing/failed pictures have an explicit placeholder. A real HEAD request to the Meteor image returned HTTP 200 `image/webp` at `storage.fltyrd.net`; the page's image policy now permits only that verified host and the FleetYards API, retaining the other restrictions. Images load directly in the browser with no referrer and are not copied into the repository.
- Saved builds move below recommendations. Detailed search and priority controls remain behind Refine. No first-step target question, time-to-kill, detection-distance figure, share service or mount-topology change was added.

## Verification

The baseline requests were repeated against the same snapshot and refreshed market cache. All six results have identical ship IDs/order, scores, every metric, equipment, swaps, power allocations/bounds and reference damage. Eligibility, exclusions and search metadata also agree, excluding elapsed wall-clock time. Comparisons normalize both sides through JSON because in-memory power-bound tuples serialize to arrays. The market refresh adds pictures; it does not change the 139 purchase prices or 38 daily rental prices. Evidence: `cards-picker-after-2026-11-12.json`.

The Meteor stock results retain scores `0.5272493623596419`, `0.5168695322255701`, `0.5168695322255701`. Cargo retains 4,608 / 696 / 576 SCU. Neither the optimizer, engine, combat model nor shortlist code changed.

Chrome checks on an isolated loopback server using the real catalogue and caches:

- Meteor search shows distinct readable labels, price and a loaded 500-pixel FleetYards image. Selecting the temporary laser-repeater record keeps unknown price and picture unavailable, with its exact unreviewed identity available for inspection.
- An empty picker search clears stale picture/identity content and reports no match; returning to Meteor works.
- A guided shop-listed Meteor search renders the compact card and shared caveats. Expanding details exposes missile/equipment/source information. Choose & explore opens the existing selected-build controls.
- Saving `C review verification`, reloading and reopening it from the relocated library succeeds. The archived/live identity, model and scenario controls remain present.
- The narrow viewport check reports document width 375 and viewport width 375: no horizontal overflow. Desktop and narrow screenshots show all three headline metrics and the three reference values. The viewport override was reset. No console errors/warnings were recorded after the image-policy fix.

Screenshots (local, ignored): `cards-picker-desktop-2026-11-12.jpg`, `cards-picker-mobile-2026-11-12.jpg`. The isolated server was stopped after verification; no other service was restarted.

Offline checks: **94 Python tests passed in 1.617 seconds**, including two new picture metadata regressions and the HTTP check for the new presentation asset/image policy. `node tests/test_ship_ui.js` checks headline selection, unchanged numerical inputs, contribution/trade-off reasons, all three reference values, warning deduplication, unknown budgets, exact duplicate identities, role/ID search, safe/missing image paths and library order. Existing priority-budget and saved-library tests pass; Python compilation and app/editor JavaScript syntax pass. Tests need no live game, network or downloaded snapshot.

## Still open

C4 share links and C5 gimbal/fixed mount swaps remain separate open work; this request addresses cards and the picker, with C3/C6's layout changes. Mount support still needs verified compatibility/topology behavior. Existing score scales, armor/spread/missile uncertainties, live-price and image coverage, public serving rights and review D remain unchanged. Nothing here establishes in-game combat accuracy or availability of missing images/prices.

## Picker qualification from the second review

The initial reviewed-record sort only prioritized records sharing an identical display name. It did not put the real Cutlass Black ahead of the differently named PYAM records for a partial-name search. The 13 November follow-up fixes global priority and uses qualified picker labels for exclusions; the earlier broad sort claim was incorrect.
