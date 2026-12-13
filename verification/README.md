# Verification

## Current recommendation and equipment checks

The carrier check in `verify_ranked_finder.js` covers all 127 nonempty selections. It checks recorded loads against one simultaneous record, verifies estimated openings and bay space, and restricts separately recorded fits to pairs. It also reverses each selection to check that ranking and confidence stay stable.

For the public carrier Finder, run `node verification/export_carrier_estimates.js <private-stock.json> <carrier-names.tsv>` with the reviewed 4.10.3 preview and the allowlist of exact class IDs and public names, separated by a tab. The output maps each public name to its `profile.estimated_loads` entries. Publish only the named placements alongside the curated fit records. Keep the stock document, class IDs, game measurements and price data local.

The [12 December refactor record](refactor-2026-12-12.md) compares the previous and current rankings, including cold startup and upgrade timings. Use the pinned public 4.10.3 data and saved price files. The checks use temporary copies. Both browser commands need Playwright and Chromium. Omit `--browser` for the data and Node checks alone.

```powershell
node tests/test_finder_order.js
python -B verification/verify_ranked_finder.py data --browser
python -B verification/verify_fitted_finder.py data --browser
python -B verification/verify_finder_updates.py data --carrier-only
python -B verification/verify_finder_updates.py data
```

The [original Finder audit](recommendation-audit-2026-12-12.md) and `audit_finder.*` preserve the old failure examples. Use the new verifiers to check the corrected behavior. For a before-and-after comparison, copy `verification/audit_finder.py`, `audit_finder.js` and `audit_finder_browser.js` into the `verification` directory of a separate extraction of `844981d`. From the current tree, run `python -B verification/verify_ranked_finder.py data --before <extracted-root>`.

The update checks need local snapshots `67ba5ef30b0a2fca4293af2b8d236df9be7371a2` and `a405006add7689986886fe85e70b96b812eee112`, plus `market.json` and `equipment-market.json` under the supplied data folder. The full replay also needs the original updater responses in `staging/1ee423cdec5c9667d1ce9b4f2481cdeb3e9c5dd0/`. Git excludes these local inputs.

## Current fitted combat

```powershell
python verification/verify_fitted_finder.py data
```

This check uses the reviewed public 4.10.3 catalogue with its saved ship and component prices. It reads the local Finder and upgrade routes, prepares a small bank of real ships in a temporary directory, and compares the rendered static results. It checks the solo and crew Freelancer, Hermes's ownership hold, the complete filtered hauling order, uniform crate requirements, Guardian MX quiet and armed replay, and rejection of legacy combat data.

With Playwright and Chromium available, run `python -B verification/verify_shopping_routes.py <reviewed-data-folder>`. The check uses the 4.10.3 Freelancer with six Tarantulas, then reopens a saved mix of five Tarantulas and a Quarreler on the local app and in a generated static preview. It withdraws the Quarreler prices in a private copy and checks incomplete totals. It also verifies that reopening does not rewrite saved quotes.

## Historical recommendation replay

For the historical replay, use a checkout of `8dc77de`, which has the original fight rules. In that checkout run `python verification/verify_recommendations.py historical --data <capture-folder>`. The replay uses the 4.10.2 snapshot at revision `1fc283c48f620d2e43974cb99b0dfb6ac68ddb28` and calculation model `scm-estimate-10`. It checks the 17 saved scenarios and their model-10 picks, exact combat fits and recorded prices. Add `--browser` to replay the controls with Playwright and Chromium. The 4.10.3 checks that pin the previous bank keys can be rerun from `62d61c6`.

Keep the historical capture in an ignored directory. It needs the original manifest, revision directory, fitted turret records under `export-12913470/items`, market and equipment caches from 20 November, and the saved fight measure and complete model-10 bank under `precomputed`. The retained model-9 bank `6e288c19ff9665fb840c84b7547b941cdb4bcc6d14c56e752f3ef89c4d9c843d` preserved the matched records. Its `market` contains the ship prices. Its `equipment_source` and `component_prices` provide metadata and offers for the part prices, keyed by the snapshot's item UUID in `equipment-market.json`. Those records reproduce the model-10 bank identity `8603a412326f2f7f08a3e88d21b3b4a26401e6a273cd5e17f2d6652d184ff6fe` and fight key `0a3c3c8d8d7b278d72062cbf1608aa64b6a5fcce0e59a0d83e6b56f9ca7e93dd`.

Current constrained coverage and download measurements are in the [13 November catalogue follow-up](catalogue-coverage-2026-11-13.md); the guided flow and cache repair are in the [second-review follow-up](review2-fixes-2026-11-13.md). These supersede the initial [precomputation report](precompute-browser-2026-11-13.md) where stated. The pinned snapshot is **4.10.2-LIVE.12913470**, model 7 / validation contract 4. The figures below are dated checkpoints, not current coverage claims.

The latest check passed 114 Python tests, six JavaScript suites, 10,277 exact build replays and 224 Python/browser comparisons. All twelve reproduced constrained cases meet or beat fresh quick searches; the ranking download is 51.4% smaller before gzip and 20.6% smaller at the local server’s gzip setting. All 160 guided stock results and scores remain unchanged. The bank remains finite; the linked report records the scope and limits.

Housekeeping on 13 November removed the hidden roadmap implementation and unused mount-switch UI code, retaining mount replay/API compatibility. CI now installs Node before the Python parity tests and runs all six JavaScript suites. The optional browser journey first reproduced a stale activity-dropdown assertion; it now exercises role selection, stock results, choosing a ship, upgrades, exact save/reopen, editing, comparison, archived import, keyboard access and 390px mobile layout. It passed with the existing Playwright installation and Chromium headless shell 1254, with no application page errors. Screenshots are `browser-journey-desktop.jpg` and `browser-journey-mobile.jpg` (ignored); earlier dated screenshots were preserved. All **112 Python tests** passed in **5.768 s**, all **six Node suites** passed, and Python/JavaScript compilation checks passed.

The same housekeeping pass refreshed the local static preview without calling the optimizer. SHA-256 comparisons confirmed all **564 bank JSON files plus the active manifest** were unchanged, with **8,494 fits** and both current/previous banks retained. Receipt: `housekeeping-2026-11-13.json` (ignored). Deleted only the unused `data/precomputed/current.json` pointer and two stopped temporary preview launchers under `builds/`. Source exports, extracted game data, historical snapshots, saved builds and review evidence remain. No score/model change or deployment.

The offline suite uses only synthetic fixture data and temporary directories. It checks weapon cycles, finite ammunition, distortion separation, heat recovery, compatibility tags, editable guns inside locked mounts, power feasibility, pilot/turret separation, search constraints/bounds/determinism, saved-build replay, importer failure/checksums, and the local HTTP API.

On 11 November 2026, the initial 22-test Windows run passed in 0.606 seconds on Python 3.13.17. Slowest: HTTP integration 0.548 seconds; save/replay 0.015 seconds; bounded search 0.007 seconds. Local verification logs retain later run timings and are ignored by Git.

Development smoke checks used the pinned public 4.10.2 snapshot: stock Meteor evaluation, optimized Meteor builds, medium-fighter comparisons and saved-build replay. These prove the pipeline runs; they do not establish in-game numerical accuracy. At that initial stage, neither in-game validation nor same-patch erkul comparison had been completed.

The [11 November Meteor comparison](meteor-erkul-2026-11-11.md) matched the recommended 50% firepower / 50% stealth fit and eight-pip allocation in erkul. Alpha, shields, hull, armor and base flight ratings agreed; CitizenSolver overstated burst DPS by 17.2% and sustained DPS by 16.9%, with higher EM/IR estimates. Echion firing rate, low-power capacitor load and weapon signature scaling differed. Erkul used a newer 4.10.2 build, so this records a failed cross-calculator accuracy check rather than a same-patch or in-game validation. The report documents the exact loadout, versions, evidence and unresolved causes.

The browser-workbench update on 11 November passed 30 Windows tests in 1.148 seconds. Slowest: existing HTTP integration 0.536 s; browser-assets/background-search integration 0.522 s; save/replay 0.015 s. Python compilation and JavaScript syntax passed. The Node priority test exercised 808 sequential edits, endpoints and rounding, retaining exactly 100%.

Chrome checks covered Meteor optimization, real control redistribution, switching pips/sliders, a PvP medium-fighter comparison with both price ceilings and Small hangar fit (2 eligible of 21), and cargo ranking with both ceilings and a Medium hangar limit (84 eligible of 273). The downloaded Meteor JSON replayed successfully through the engine. Responsive layout was inspected at 390 px; it had no horizontal overflow. Browser console inspection found no application errors. The launcher's startup core started the hidden server and verified its health; the Windows file-association/double-click path was not separately automated.

Initial local market coverage: 181 exact class matches out of 273 visible game ship records. Coverage varies by field; a matched record does not guarantee a price or known fit. Cache and API smoke results are evidence of integration only, not validation of live shop prices, spawn fit or combat accuracy.

The [same-build recalibration](meteor-erkul-12913470.md) subsequently passed on `4.10.2-LIVE.12913470`: both the original Echion fit and the new Leonids recommendation match erkul's displayed damage, with component signatures agreeing to displayed precision. The suite then had 36 passing tests (1.160 s); browser and source-provenance checks are documented in the report. In-game and broader ship validation remain open.

The weapon-range UI update on 11 November passed 37 offline tests in 1.165 s (HTTP 0.543 s, background-search UI integration 0.513 s, saved replay 0.017 s), Python compilation, JavaScript syntax and the Node priority checks. A synthetic regression confirms that a range requirement replaces a higher-DPS short-range gun with a lower-DPS eligible weapon. Browser checks confirmed the visible range input, grouped damage/reach/pellet table, scattergun caveat, dirty-state notification and a new search at 2,000 m; no application console errors were recorded.

On the active 4.10.2-LIVE.12913470 snapshot, the same 50/50 Meteor search at any range selects four Predators plus two Leonids (5,923.35 sustained DPS; shortest reach 1,501 m). At a 2,000 m minimum it selects four Mantis GT-220 Gatlings plus two Leonids (5,094.33 sustained DPS; shortest reach 2,398 m). Engagement DPS is respectively 6,045.95 and 5,220.20 over 120 seconds. These are still nominal all-hit values, not damage predicted at a particular target distance. Local evidence: `meteor-range-comparison-2026-11-11.json`, `meteor-range-2026-11-11.jpg` and `weapon-range-tests.log` (ignored).

The selected-build refinement on 11 November passed 43 offline Windows tests in 1.252 s. Slowest: HTTP/editor integration 0.555 s, background-search UI integration 0.527 s, saved-build replay 0.028 s. Python compilation, JavaScript syntax, 808 priority-redistribution edits and diff checks passed. New regressions cover exact UUID seller matching, NPC-only finite prices, stale report provenance, failed-refresh preservation, stock eligibility, disallowed upgrades, component locks, unknown cross-section/acceleration, cross-section multipliers and braking-sensitive ship ranking. HTTP checks include component choices and rejecting stale editor revisions. Log: `refinement-tests.log` (ignored).

Chrome checks covered best-compatible Meteor search, selection and stealth/handling explanations, a manual Mantis swap, a locked weapon surviving optimization, component-shop refresh, shop-listed search, visible seller patch/date evidence, disabled unlisted upgrades, and distinct nested mount labels. No application console errors were recorded. That check ended with a shop-listed Meteor selected. Screenshot: `meteor-refinement-2026-11-11.jpg` (ignored). The shop cache at that checkpoint contained 229 UUIDs that match local component records; this is coverage evidence, not current stock validation.

On the active build, both 50/50 searches retain four Predators and two Leonids with 6,045.95 engagement DPS. Best-compatible uses Abetti (8 pips, EM 3,776.9, IR 1,165); shop-listed selects V801-11 (9 pips, EM 4,282.9, IR 1,376.8). Effective Meteor cross-section X/Y/Z is 7,800/3,600/14,000. These are signatures, not detection meters. `scm-estimate-3` changes the signature/handling ranking proxies and adds explanation fields; it does not change the previously calibrated damage/EM/IR equations. The shop-listed fit and new ranking proxies have not been compared to in-game measurements or newly revalidated in erkul.

The [12 November B4/B5 follow-up](prices-size-2026-11-12.md) adds UEX ship purchase/daily-rental reports, explicit unknown-budget handling and an optional size filter while keeping one ranked list. Real coverage is 139 purchase prices and 38 rental prices across 281 ships; 92 offline tests pass. The report records before/after reproductions, browser checks, source identity limits and the correction to the review's token requirement.

The [12 November card/picker follow-up](cards-picker-2026-11-12.md) completes C1/C2/C3/C6 with shared caveats, compact cards, exact ship labels/pictures and the relocated library. Six real results retain identical calculations and rank order; 94 Python tests and the offline presentation tests pass. Desktop/mobile, missing-image and save/reopen checks are recorded there. C4/C5 follow-up is recorded below.

The [13 November share/mount follow-up](share-mounts-2026-11-13.md) adds local build links and export-verified single-gun gimbal/fixed swaps. All 319 eligible mounts on 114 real ships pass round trips with unchanged metrics/power; six prior ranking results remain identical. The offline suite has 102 Python tests and five Node checks. Browser checks cover sharing, exact settings/locks, undo/reset and stale-link rejection. Arbitrary mounts, aiming-mode effects and public hosting remain open.
