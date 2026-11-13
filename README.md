# CitizenSolver

An independent, local Star Citizen loadout optimizer, intended to power a free tool on **concrete-foundry.com**. This repository contains the browser workbench, calculation/search engine, optional command-line interface and local JSON API.

**Version 0.1 is experimental.** It finds promising builds under an explicit approximation of SCM combat. It is not an in-game validated simulator, an erkul clone, or a guarantee of the best possible loadout. Read [the model and its limits](docs/model.md) before treating a recommendation as a purchase decision. The [same-build Meteor comparison](verification/meteor-erkul-12913470.md) documents the corrected damage/signature model and its current validation scope.

## Start on Windows

With Python 3.11 or newer installed, double-click **Open CitizenSolver.vbs** (or **CitizenSolver.cmd** with no arguments). It prepares the local catalogue, starts a hidden local server and opens **http://127.0.0.1:8765**. No commands are needed to use the workbench. Reopening the launcher reuses the running server. The server remains available after closing a browser tab and ends when Windows restarts; startup errors are in `data/server.log`.

1. **Find a ship** starts with an activity: fight, haul, mine, salvage, explore, rescue, race or a bit of everything. Budget, size and maximum rated capacity are optional. Capacity is informational, not a minimum crew requirement.
2. Discovery matches explicit game-role labels and shows stock equipment. Combat and general-use scores keep their existing formulas; hauling keeps its cargo-led priority preset and racing uses rated maximum speed. Mining, salvage, exploration and rescue show known facts in purchase-price order because their activity performance is not modeled. Cargo grid SCU is not ore capacity.
3. Compare the pictures, purchase prices, rated capacity and stock facts. The shortlist includes meaningful trade-offs and close runners-up within 10% of the best score, up to five; restrictive filters can still produce fewer. Ships without a fitted quantum drive are excluded here because they need a carrier. Exact ships remain available in **Improve my ship**.
4. **Choose ship & see upgrades** searches recorded NPC sellers plus stock. Each upgrade card shows stock damage, changed-fit damage, changed ports and parts cost. **Compare** adds a ship or build directly to a comparison table. Scores are preferences, not proven combat performance.
5. **Advanced workbench** contains equipment acquisition, weights, goals and detailed limits. Choose a fit to edit equipment, locks and pips; firing duration and hit assumptions remain after selection. No target questions appear in discovery. **Saved builds** opens browser saves, share links and JSON import/export; sharing uploads nothing.
6. Save builds for common-conditions firing tests in the local app. Typed damage, distortion, ammunition and timelines are supported; shield response, armor/critical-part interaction, destruction times and detection distances remain unverified.

The browser ranks a finite candidate bank keyed by snapshot, model, reviewed roster, recipes, conditions and the set of components with sellers. Ship/component prices and report dates update an index overlay without another equipment solve. Shop candidates are checked against current sellers, including while a replacement bank is being prepared. The latest complete bank on the same snapshot/model remains available until publication; a different snapshot/model is never mixed with it. Only the current and previous generations are retained after successful preparation. Downloads store repeated metric values once per ship and restore the exact numbers before scoring. The finite bank includes low-EM, longer-reach combat and stealth-heavy recipes; it cannot guarantee every winner of a fresh constrained search.

Saved candidates use 120 seconds, full flight-controller power, stock mounts and no scatterguns. **Prepare saved builds** resumes unfinished preparation. **Custom local search** in the advanced workbench handles other conditions, locked equipment and deeper exploration. The bank cannot promise the winner of every fresh constrained search. Static previews hide unsupported condition controls. The local server compresses responses and supports cache revalidation; deployment hosts still need their own compression/cache configuration.

### Local static preview

```powershell
python -m citizensolver precompute --site builds/static-preview
python -m http.server 8766 --bind 127.0.0.1 --directory builds/static-preview
```

Open `http://127.0.0.1:8766`. These files rank/filter in the browser and fetch only the selected ships' full build details. No solver API is required. Inspecting, saving, JSON transfer and sharing an exact catalogue build work here. Equipment editing, common-conditions tests, recalculation and links to edited builds require the local workbench. The command writes local files only; **nothing is deployed**. Public data-serving rights remain unresolved.

Preparation pauses between ships after `--time-limit` seconds (default 1800); rerunning resumes completed ship files. Cache generations live under ignored `data/precomputed/`, and previews under ignored `builds/`. To refresh a preview after changing app code, rerun the same command: it reuses the completed catalogue and recopies the assets.

The gimbal/fixed switch is hidden: all 319 verified mount swaps in the current snapshot preserve gun size and calculated numbers. Exact mount replay and the validated local API remain available for existing builds. No aiming-mode accuracy or fire-rate effect is invented.

Saved builds retain exact mounts, equipment (including unchanged stock), pips, source/model versions, preferences, constraints, locks and test conditions. An archived result opens without recalculation. **Recalculate a copy** explicitly evaluates the exact equipment/pips on the current snapshot, preserves the original and shows differences. Changed topology or incompatible parts require a new manual build; they are never silently substituted.

Ship cards show UEX purchase prices and daily rentals with seller, patch and report dates. FleetYards supplies pledge references, dock classes and a labeled purchase-price fallback. Rentals are informational and do not satisfy a purchase budget. Missing purchase prices are counted in exclusions; the optional **Include ships with unknown purchase prices** control admits otherwise eligible ships with an explicit unverified-budget warning. It does not bypass the acquisition-route check or known price ceilings.

### Optional command line

No runtime dependencies or installation are required. In PowerShell:

```powershell
cd C:\Users\cwbec\CitizenSolver
python -m citizensolver sync
python -m citizensolver evaluate RSI_Meteor
python -m citizensolver optimize RSI_Meteor --goal balanced --out builds/meteor.json
```

`CitizenSolver.cmd` with arguments forwards to `python -m citizensolver`. Downloads and project-local builds are git-ignored. Browser exports go to your browser's download folder. Fresh installation checks the public candidate and uses the pinned `4.10.2-LIVE.12881860` source only as a validated fallback. Raw sequence records are imported from the same commit. Every calculation captures one immutable snapshot.

## Useful searches

Keep at least 90% of the best 120-second damage found, then minimize the EM/IR/cross-section ranking signal:

```powershell
python -m citizensolver optimize RSI_Meteor --goal stealth --damage-floor .9 --out builds/meteor-stealth.json
```

Find high sustained damage, while requiring every gun to have at least 2 km rated range:

```powershell
python -m citizensolver optimize RSI_Meteor --goal damage --min-range 2000 --out builds/meteor-damage.json
```

Compare optimized medium fighters for a three-minute PvE engagement:

```powershell
python -m citizensolver compare --role "Medium Fighter" --goal pve --duration 180 --min-range 2000 --out builds/medium-fighters.json
```

Or compare only ships you actually want to consider:

```powershell
python -m citizensolver compare --ships RSI_Meteor ANVL_Hornet_F7C_Mk2 --goal pve
```

Inspect compatible choices or replay the first result of a saved search:

```powershell
python -m citizensolver components RSI_Meteor --json
python -m citizensolver evaluate RSI_Meteor --build builds/meteor-stealth.json
python -m citizensolver ships --role "Medium Fighter"
```

Use class ids when display names are ambiguous. The source contains collector editions and variants with the same display names; the comparison retains their identities. Every imported spaceship remains in the exact picker. Find a ship uses the reviewed roster and recorded acquisition routes; unreviewed or unavailable records stay in exclusions. Reviewed player records with a route sort first across the picker. Inclusion does not prove live availability.

## What it does

- Checks port size, type/subtype, per-port editability, and required/excluded tags, including bespoke Meteor equipment.
- Searches installed pilot guns, shields, power plants, coolers, radars, and flight blades. Identical slots are searched together first, then individually to allow mixed fits.
- Returns alpha, burst and sustained hull DPS, finite-engagement damage, separate distortion damage, per-gun cycles/ammunition/range/velocity, estimated EM/IR, shield HP/regen, rated flight stats, and directional cross-section.
- Provides custom weighted priorities and damage, burst, alpha, stealth, shield capacity/regen, handling, SCM/max speed and cargo objectives; hard limits for signatures, shields, damage, rated pitch/yaw, gun range and projectile speed.
- Keeps damage/signature alternatives in a bounded deterministic beam search. Reports search limits, unsupported components and whether a returned result is dominated by another eligible candidate searched.
- Saves complete JSON results with source revision, model version, equipment and exact pips. Saved-build replay rejects mismatched ship, source or model versions.

The CLI summary is deliberately short. `--json` or `--out` includes the complete loadout and assumptions. `sustained_dps` is the repeating fire/recovery cycle **before ballistic ammunition is depleted**; `duration_dps` includes depletion over `--duration`.

Natural-language interpretation, owned-inventory matching, crafting, target-specific hit/armor simulation and the public website are future work, tracked in [the master plan](plans/MASTER-PLAN.md).

## Local API

```powershell
python -m citizensolver serve
```

This runs in the foreground at `http://127.0.0.1:8765`. Stop with Ctrl+C. `Start-API.cmd` is a shortcut. See [API examples](docs/api.md). The standard-library HTTP server is for local development; public hosting is a separate deployment task.

## Data updates and provenance

Game data can come from [StarCitizenWiki/scunpacked-data](https://github.com/StarCitizenWiki/scunpacked-data), generated with [ScDataDumper](https://github.com/octfx/ScDataDumper), or a complete export of a locally installed client. No erkul endpoints, scripts, UI or assets are used. Snapshots are checksummed and activated only after validation. Local imports also retain raw firing-sequence timing, the installed build manifest, extracted database hash and exporter revision. The UI shows the active source and version. See [local extraction details](docs/data-sources.md#local-client-extraction). FleetYards reference prices, shop listings and dock classes are cached separately, matched by exact game class identifier. Searches use the local caches.

```powershell
python -m citizensolver sync --revision latest
```

The running app checks the public source at most every six hours and refreshes dated market caches daily. **Check data updates** requests a check now. Downloads are staged; schema/identity checks, required fields, coverage, exact replay and applicable known reference cases must pass before atomic activation. Rejected candidates retain the previous version. New game series, channel switches, downgrades and lost supported identities are held. Each app session keeps calculations tied to the snapshot on which they began.

Source commit, content-derived snapshot revision, LIVE/PTU channel, source observation date, download time, model version and validation coverage are separate. Public raw sequence records are joined by exact class and UUID; a revised importer never changes the meaning of an older snapshot ID. The current public source remains older than the calibrated local extraction and is never relabeled as that build. The current model 7 / contract 4 local audit covers 281 ships: 270 supported stock fits, zero mismatches and nine applicable reference cases. All fitted shields contribute HP; active generators alone contribute regeneration and operating costs. The 54 export/Erkul shield-total disagreements remain recorded. See [the first review follow-up](verification/review-followup-2026-11-12.md) and [the second review response](verification/review2-fixes-2026-11-13.md). This is software coverage, not gameplay validation.

`sync --revision latest` uses the same activation contract. Local extraction uses it too. Keep separate data folders for LIVE/PTU. See [the update contract](docs/data-sources.md#modeldata-update-contract). Public source availability or exporter licensing does not establish redistribution rights.

Raw game data and imagery are not included in this Git repository. See [data and attribution notes](docs/data-sources.md), including the remaining checks before public hosting.

## Verification

```powershell
python -m unittest discover -s tests -q --durations 10
python -m compileall -q citizensolver tests
node --check citizensolver/static/app.js
node tests/test_priorities.js
node tests/test_library.js
node tests/test_ship_ui.js
node tests/test_share_links.js
node tests/test_editor_state.js
node tests/test_ranking.js
node --check citizensolver/static/editor.js
node --check citizensolver/static/saved.js
```

Tests use synthetic catalogues in temporary directories. They need no network, saved game data, browser, account or credentials. [Verification notes](verification/README.md) distinguish code checks from uncompleted in-game validation.

Optional browser journeys: `node tests/test_browser.js` with Playwright and Chromium available (or `PLAYWRIGHT_CHROMIUM_EXECUTABLE` set). They start a temporary synthetic server and cover saving, editing, comparison, keyboard access and a 390px mobile viewport. No live game or resale service is used.
