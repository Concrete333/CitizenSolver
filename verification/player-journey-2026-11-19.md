# Player journey implementation review

19 November 2026 · Starting revision `89a879c` · Game snapshot `4.10.2-LIVE.12913470`

The [implementation plan and handoff prompt](../plans/MASTER-PLAN.md#player-usability-implementation--19-november-2026) follow the [player audit](product-review-2026-11-19.md). One GPT-6.2 Sol implementer worked at extra-high reasoning effort. The reviewer independently exercised the player-facing actions against the installed catalogue and returned reproducible findings to the implementer.

## Discovery and navigation

| Player action | Observed in the reviewed version |
|---|---|
| Choose Explore at 2m aUEC, select the advanced Cargo preset, return and search | The original five exploration ships, selected activity and 2m ceiling survived the round trip. |
| Choose a 500k purchase budget, then improve an owned RSI Meteor | The named upgrade goal returned one eligible Meteor fit. The earlier custom-weight run returned five. Before the change, the same sequence returned zero. |
| Open a Hull A from the budgeted hauling shortlist, then go back | The original shortlist and budget returned. A separate Meteor-to-Gladius test caught a stale editor above the newer results. The implementer corrected it and the replay passed. |
| Look for an all-rounder under 2m | Seven qualified ships. The shortlist includes the Nomad at 1,436,400 aUEC and the Cutter at 603,288 aUEC. |
| Race under 500k, then apply the suggested budget | The page explains the P-72's carrier requirement. Raising the budget to 1,178,100 aUEC finds the Mustang Gamma. The M50 was the fastest independent racer in the earlier audit. The Gamma is the cheaper independent option. |
| Look for a fighter with a $100 pledge reference | The result cards showed the dollar references and recorded sale status alongside available in-game prices. The $85 Warlock carried a “No pledge sale recorded” label. |
| Rename one save, remove another, open a bad share link, retry a failed startup | The renamed build retained its ID and exact data. Removal affected only the chosen entry. The invalid-link message was visible in the default workspace. A simulated first options request failure recovered through Retry. |

## First-result transfer and consistency

On the same snapshot and server gzip settings, the default Fight shortlist previously requested the ranking index and two complete ship detail files, totalling **1,644,001 bytes**. The new search requested a single stock catalogue of **77,241 bytes**, a **95.3% reduction**. These numbers cover requests issued by Show ships and exclude initial page assets, options, images and HTTP headers. A repeated search in the same session reused the stock catalogue.

The reviewer compared 160 activity, budget and size combinations across the full bank, the cold local stock calculation and the static projection. Ship identities, ordering, displayed scores and sampled stock metrics agreed in every case. With the upgrade bank absent, Fight still produced results. Forcing the first ship-detail request to fail left the shortlist in place. Retry then loaded just that ship.

## Choosing upgrades and comparing experiments

| Player action | Observed in the reviewed version |
|---|---|
| Open the Drake Golem from Mine and choose shields | The card shows 2,160 HP stock and 3,000 HP with 15,000 aUEC of changed parts. A separate 37,500 aUEC fit names the two Deadbolt I cannons and their extra 22,500 aUEC cost for the same shield capacity. |
| Ask the same Golem for speed or handling | An earlier revision suggested spending 37,500 aUEC for the same top speed. After review it offered stock at zero parts cost for both goals. The speed card showed 1,010 m/s before and after. |
| Lock a gun on a Meteor and try a quieter fit | The optimizer used the selected stealth goal and kept the exact gun. Opening the original save and the copy retained their own settings. A reopened stealth fit continued to use stealth on its next optimization. |
| Put the same stock fit in Compare from its result card and its editor, then compare two different power setups | The identical fit occupies one slot. Two Meteor allocations remain separate and show different shield regeneration, 943.1 versus 280.9 HP/s. |
| Change equipment, then change power or undo | The editor shows the current pip bounds, reports an invalid allocation and allows correction. Undo restores the applied configuration and its locks. Sharing with an unapplied lock uses the last applied build. |

## Calculation preview and mobile walkthrough

The [local calculation preview](../README.md#local-calculation-preview) uses the same Python engine and catalogue as the workbench. The static export serves precomputed builds. Its advanced filters work offline against those builds. A C1 Spirit search with an 8,000 EM ceiling returned five fits and made zero calculation API calls.

In Chromium at 390 × 844, the reviewer started on a fresh static preview, chose Mine with the keyboard, submitted the search and reached its focused results heading. Opening the Golem and following **Use this fit in the calculation preview** carried the selected equipment and power into the live local editor. The reviewer saved stock, fitted the Tige radar, changed one powered subsystem to two pips and saved the second build. Both builds survived and could be compared using 40 seconds and an assumed hit fraction of 0.45. The shortlist, opened fit, equipment editor, library and comparison each stayed within the 390 px page width. Chromium reported zero page errors. A separate integration run recalculated a third copy and compared the original saved record field for field.

## Verification and release scope

- Windows passed all 116 Python tests in 5.451 seconds and all six JavaScript suites. The slowest Python tests covered static routes (0.603 s), HTTP evaluation and optimization (0.541 s), the workbench server (0.534 s) and shared-build replay (0.534 s). The complete timings are in the local `player-journey-windows-2026-11-19.log`. Python compilation and JavaScript syntax checks also passed.
- The synthetic desktop and 390 px Chromium journeys passed, including archived import, named save and reopen, duplicate, apply, undo, reset, common-condition comparison, rename and removal. The installed-catalogue phone-width walkthrough above separately exercised the real exporter and calculation server.
- All **10,277 saved builds across 281 ships** reproduced their recorded equipment, power and metrics exactly on the installed snapshot. The 52 reference-ranking scenarios agreed with the Python selection and scoring. The separate 160 guided stock scenarios agreed across the three catalogue paths. The machine-readable replay receipt is `player-journey-replay-2026-11-19.json` in the local verification directory.
- Local functional acceptance is complete. Observing new players using the four [walkthrough tasks](product-review-2026-11-19.md#the-player-walkthrough-i-would-use-for-acceptance) is the remaining check on comprehension and willingness to return. Physical-device and screen-reader testing, live in-game validation, and public hosting with data-serving permission remain open. Prices and equipment findings describe the pinned snapshot.
