# CitizenSolver review — 11 November 2026

Reviewed commit `678dc9a`, the local workbench, the active `4.10.2-LIVE.12913470` catalogue, the calculation/search/editor code, existing verification, and current public reference tools. This is a review; application behavior has not been changed.

The foundation is useful: one reusable engine, traceable snapshots, compatibility checks, deterministic bounded search, equipment locks and candid model documentation. The current product is an experimental loadout explorer. Reliable automatic recommendations need broader validation and a simpler entrance before public promotion. The most valuable next work is reliability, guided selection, save/reopen and data maintenance. Natural-language input can follow those.

## Confirmed defects

### P1 — Missing component display names abort ship and fleet searches

`citizensolver/engine.py:378` reads a radar's `Name` directly; loadout serialization at line 393 also assumes names exist. The active catalogue has valid radar records without that field. `RSI_Zeus_ES` uses `RADR_WLOP_S03_Lephari`; `RSI_Polaris` uses `RADR_RSI_S04_Polaris`. Both fail with `KeyError: 'Name'`. The workbench only catches `ModelError` per ship (`citizensolver/workbench.py:91`), so one such ship terminates the comparison instead of returning other results. Searches of their respective roles reproduced the error.

A read-only stock evaluation of the 273 listed ships returned 258 evaluations, six explicit unsupported cases and nine unhandled name errors. The nine affected identities were four Idris-P variants, Centaurus, two Polaris variants and two Zeus ES variants. Of the 258 evaluated stock fits, 254 were feasible under the current model; these counts do not establish gameplay accuracy.

Normalize optional display labels with an exact identity fallback. Validate genuinely required calculation fields separately and report unsupported ships individually. Cover both single-ship and multi-ship searches with a minimal offline missing-name fixture. Do not silently substitute zero for missing physics data or hide every programming error behind a generic exclusion.

### P2 — Unsupported stock weapons prevent supported replacement builds

`citizensolver/optimizer.py:154` evaluates the untouched stock build before searching. The Banu Defender's Singe cannons and San'tok.yāi's sequence weapons raise `ModelError` there. Both have compatible supported replacements: replacing the pilot guns with `AMRS_AAgun_CC_S3` produced a feasible evaluated fit. Optimization still failed even when those exact replacements were supplied as the seed and locked.

Make stock comparison optional when its weapon model is unsupported, and initialize search from supported compatible choices or a valid supplied seed. Retain an explicit explanation for unavailable stock statistics. This does not require inventing calculations for the unsupported weapons. A regression should demonstrate that a valid replacement build survives an unsupported baseline.

## Recommendation accuracy

The documented approximations are material to automatic selection. An optimizer tends to favor whatever the model rewards, including missing trade-offs.

- **All-hit firepower:** the default Meteor search again selected four Predator scatterguns plus two Leonids. That establishes a nominal damage result, not the best general-purpose combat fit. Range alone cannot distinguish damage delivery against small or moving targets. Show the intended use and limits on each recommendation. Keep precision target selection in the later matchup view, as already directed; it should not be required to get initial ship suggestions.
- **Power and defense:** stock Meteor profiles returned the same 6,336 shield HP and the same handling score while shield regeneration ranged from 280.93 to 1,204 HP/s. The recommended 50/50 fit put shields at 1/3 pips each, the flight blade at 1/4 and radar at 1/4. The custom shielding score only measures capacity, and handling does not change with pips. This is documented model scope, not proof of wrong in-game flight numbers. Show regeneration and allocation costs prominently; validate power effects before calling these operationally equivalent fits. Until then, use explicit, visible operating assumptions for recommendations rather than giving unmodeled capabilities full credit.
- **Hull and armor:** total part HP and armor-health ratings are useful source facts but weak beginner survival preferences. Keep them in advanced inspection until they participate in a verified protection model. Do not add hull and shield totals and divide by raw DPS to obtain destruction time.
- **Crew:** maximum rated crew is not required crew or solo practicality. Separate “players available” from published ship capacity. Pilot-only gun scoring is valid within its scope, but cannot compare fully crewed gunships or missile/torpedo specialists fairly. Mark supported activities and weapon contributions clearly.
- **Preference weights:** fixed normalization is better than changing the score whenever a ship enters the candidate set. However, 75% handling is a product starting point, not demonstrated PvP performance. Validate preset rankings with users and representative ships. Show point contributions and nearby alternatives; small score differences should not imply meaningful measured superiority.
- **Data coverage:** the UI lists 273 ship identities and 181 matched price/size records. Exclusions for missing evidence are appropriate, but users need a distinction between “not suitable,” “not available in this mode,” and “not enough data.” Group cosmetic/duplicate variants for browsing while retaining exact identities for calculations and genuinely different equipment.

Expand validation across mechanisms: starter/light fighters, mixed energy/ballistic guns, scatterguns, sequence weapons, capacitor-limited fits, multiple generators, turret ships and cargo hulls. Include low/high power, heat recovery and ammunition depletion. Record tolerances and exact build/version/state for each comparison. Erkul agreement is a useful cross-check; independently measured game behavior is the stronger reference. Distinguish source-derived facts, model estimates, and measurements beside the relevant result.

## A simpler user journey

Keep the existing advanced workbench, but make the first interaction a small set of plain choices:

1. **Find a ship / improve my ship.** Ask for a hull only for the latter.
2. **Activity and people:** for example combat, hauling or general use, with the available crew. Only offer activities the current model can support meaningfully.
3. **Optional budget and needs:** choose the relevant currency; add a concrete requirement such as minimum cargo or equipment acquisition preference. Avoid presenting two currency budgets as mandatory.
4. **Show a shortlist:** approximately three useful alternatives, each with its reason, major compromise, cost coverage, data status and a small number of relevant statistics.
5. **Refine:** open the current weights, detailed constraints, swaps, locks and power controls on demand.
6. **Test a matchup:** select target and conditions after choosing a ship/build; compare saved alternatives under the same conditions.

For example: “Hauling, usually solo, under this aUEC budget, at least this much cargo” should not require knowing EM, IR, hull-part health, beam width or a suitable eight-way weight allocation. Translate supported choices into visible editable constraints and presets. Do not infer that a six-seat ship needs six people, or claim hauling profitability from SCU alone.

The existing layout is coherent and has useful labels, live status and explanatory details. Its first screen is nevertheless dominated by eight weights, technical equipment modes, shop refresh, range and hangar controls. The eight-stat result cards are similarly dense, and several alternatives differ only slightly. Prefer short reasons and deliberate trade-offs over five near-identical cards. Show stock versus chosen build side by side and expose materially different low-cost, low-signature and high-damage choices when the searched data supports them. Preserve uncertainty and incomplete-search labels.

Move these practical improvements ahead of natural-language entry:

- Browser save/reopen, named builds, duplicate build for experiments, undo/reset, and URL sharing. Downloads alone do not complete a normal save workflow.
- Save the snapshot, model version, exact equipment and allocation, preferences, constraints, locks and later scenario. Keep old results readable after a patch; offer an explicit recalculated copy with differences rather than silently changing the saved build.
- A shopping list of changed components with quantities, reported costs, purchase locations, report dates and unresolved items. Do not treat unknown cost as zero. Default guided recommendations toward realistically obtainable equipment; keep unrestricted theorycrafting selectable.
- Automatic refresh of cached reference data, clear patch/update status and continued use of the last valid snapshot during failures. Users should not need to operate a data pipeline.
- Search cancellation, useful partial progress, and concise explanations of which constraint excluded a ship. Preserve settings across reopening. Check keyboard and narrow mobile layouts with real result/editor content; mobile accessibility was not tested in this review.

## Lessons from other tools

The current [Erkul calculator](https://erkul.games/calculator) visibly separates pilot, manned-turret, remote-turret and PDS damage; shows power, regeneration, defenses and component details; and offers local build slots, sharing and a non-stock-items shopping cart. Its [Ship Finder](https://erkul.games/ships) supports name/role/maker search, purchase/rental choices, price sorting, locations and a visible update time. Adopt these interaction patterns where they solve user problems. CitizenSolver can add value by guiding users to a small explained shortlist before requiring component knowledge.

Erkul describes its numbers as its interpretation of game data, updates LIVE/PTU separately, and uses UEX prices. Its private backend is not authorized for third-party automation. Continue using it as a manual reference, with an independent data pipeline and implementation. [Erkul About](https://erkul.games/about)

[SC Damage Simulator](https://sc-damage-simulator.com/) provides another useful comparison: separate single-weapon explanations, combat simulation and attack/defense matrices. Its own interpretation caveat reinforces that raw game files alone do not validate a simulator. Use it to inspect scenario presentation and compare independently reproduced cases, not as an assumed ground truth or an undocumented API.

## Data sources and automated maintenance

| Purpose | Recommended source/use | Important boundary |
| --- | --- | --- |
| Ship/component mechanics | Continue versioned local extraction and ScDataDumper; use scunpacked-data as an independently versioned feed when adequate | Exported schema, actual game build and supported calculations must agree |
| NPC component prices and locations | Existing UEX integration | Reports carry their own patch/date; a new download does not make old observations current |
| Ship purchases and rentals | Add UEX purchase/rental evidence alongside the existing FleetYards references | Keep rental, purchase, reference pledge and store offers distinct |
| Names, specifications, dock references | Continue exact FleetYards joins | Inferred dock class is not a proven spawn/loaded-fit guarantee |
| Mechanical validation | Same-build controlled game measurements, with manual Erkul comparisons | Historical design notes and another calculator are not current measured truth |

[ScDataDumper](https://github.com/octfx/ScDataDumper) documents structured exports, optional raw vehicle data and schema-diff tooling. [scunpacked-data](https://github.com/StarCitizenWiki/scunpacked-data) publishes that export family. Retain raw fields needed for timing, shield layers, penetration, part hierarchy and power behavior so unsupported mechanics can be investigated without inventing values.

UEX documents [item reports](https://uexcorp.space/api/documentation/id/get_items_prices/), [in-game purchase prices](https://uexcorp.space/api/documentation/id/get_vehicles_purchases_prices/) and [rental prices](https://uexcorp.space/api/documentation/id/get_vehicles_rentals_prices/), including UUID filters, report versions/dates and terminal information. Its [API guide](https://uexcorp.space/api/documentation/) explicitly identifies the data as community-reported. Use provider caching guidance and shared caches for a hosted service; every visitor should not refresh upstream data independently.

A small publishing pipeline should detect a new source build, import into staging, check schema/identities/completeness, run corpus and known-case checks, record the diff, and activate a version atomically. Retain the last working version. Separate LIVE/PTU, data revision, model revision, report observation time and download time. Label new mechanics pending validation. A checksum proves file integrity, not interpretation accuracy.

Fresh installation currently differs from the working demonstration: `launcher.prepare()` calls pinned public sync only when no manifest exists. That pinned build is `4.10.2-LIVE.12881860`, whereas the reviewed local build is `12913470` with additional firing-sequence data. A new user therefore does not automatically receive the calibrated experience. Ship an explicitly tested snapshot/update channel, with the same model/data contract for local and hosted clients. Do not replace this with an unchecked fetch of whatever upstream calls latest.

Before distributing a public dataset or imagery, establish the relevant serving/redistribution permissions and attribution. Exporter software licensing is separate from underlying game content. This review has not resolved those permissions.

## Matchup development

Keep this after selection. A useful first version compares two saved loadouts under identical explicit conditions. Start with controlled weapons-versus-target-layer calculations and separately labeled damage potential. Then add validated shield faces/absorption/resistance/delays, armor interaction, critical parts and a defined outcome such as disabled versus destroyed. Preserve physical, energy and distortion effects separately through the calculation.

Only then add distance, aspect, target motion/size, firing windows, dispersion, heat/capacitors, crew and environment to the extent their inputs are supported. Show a damage/shield timeline, ammunition remaining, and what caused the outcome. Hit-rate assumptions can be editable scenario inputs; they must not be presented as measured automatic accuracy predictions. If inputs are missing, show the supported part of the comparison without fabricating a destruction time. Sensitivity across several plausible conditions is more useful than a precise-looking universal winner.

Detection needs its own validation: transmitter signatures/state, receiver, aspect and environment. The existing axis-average signature is suitable only as its stated ranking proxy. Do not turn it directly into kilometers. Model retreat/boost/fire states separately when evidence supports them.

## Standalone and website delivery

Keep one calculation core and shared build/scenario format. The current Python package and plain browser frontend are a reasonable basis. A web rewrite is not necessary merely to integrate with concrete-foundry.com.

For public use, add a production adapter with request-wide computation limits, cancellation, cache keys that include model/data/settings, and fair access between users. The present process-wide solve lock is appropriate to a local workbench but allows one visitor to block everyone else. The development API also hardcodes a loopback Origin and `frame-ancestors 'none'`; embedding it as-is will fail. Select a normal site route or subdomain and intentionally configure hosting/asset/API paths. Keep public services independent of private resale accounts and databases. Optional store links should be visibly distinct from the calculation's recommendation criteria.

For standalone distribution, package the launcher/runtime or provide a comparably simple install, expose a stop/restart action, retain usable cached data offline and show update failures clearly. Confirm fresh-install behavior, not just the developer machine's prepared environment.

## Suggested order and acceptance

1. Fix the two confirmed defects. Add offline regressions and a read-only catalogue coverage report; one unsupported ship must not remove other candidates.
2. Establish broader mechanical validation and operating assumptions, then simplify guided entry and recommendation explanations. Users should understand why each shortlisted ship fits and its main compromise without opening a formula reference.
3. Add save/reopen, comparison, complete changed-part purchasing information and a tested data update channel. A fresh install and hosted build should use compatible versions and reproduce the same saved calculation.
4. Deliver a small validated matchup model, extending it only as mechanisms are checked. Compare calculations with measurements and explain unknowns.
5. Add production hosting, standalone packaging and broader activity models. Natural-language entry can translate to the same visible request schema after it is stable.

These are recommendations, not approval to expand implementation scope or deploy. Open follow-ups are recorded in [the existing master plan](../plans/MASTER-PLAN.md).

## Verification performed

- Windows: `python -m unittest discover -s tests -q --durations 10` — 43 passed in 1.290 seconds. Slowest: browser-assets/background-search HTTP test 0.583 s; HTTP/editor integration 0.551 s; saved replay 0.020 s; local import 0.018 s.
- `node tests/test_priorities.js` — 808 sequential edits preserved exactly 100%.
- Read-only active-catalogue stock evaluation of 273 listed identities; targeted role-search failures and supported replacement probes described above. These are local diagnostic observations, not portable test fixtures or game measurements.
- Fresh Meteor quick search: 906 evaluated candidates in about 0.247 s, one completed pass, no evaluation-limit hit. This is not a fleet-scale or hosting benchmark.
- Visually inspected the current CitizenSolver desktop workbench and Erkul calculator/finder/about pages. No new in-game validation, mobile test, full matchup simulation or public deployment was performed.
- Local probe details: `verification/review-probes-2026-11-11.json` (ignored). Application files were left unchanged.
