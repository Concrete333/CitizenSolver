# CitizenSolver

An independent, local Star Citizen loadout optimizer, intended to power a free tool on **concrete-foundry.com**. This repository contains the browser workbench, calculation/search engine, optional command-line interface and local JSON API.

**Version 0.1 is experimental.** It finds promising builds under an explicit approximation of SCM combat. It is not an in-game validated simulator, an erkul clone, or a guarantee of the best possible loadout. Read [the model and its limits](docs/model.md) before treating a recommendation as a purchase decision. The [same-build Meteor comparison](verification/meteor-erkul-12913470.md) documents the corrected damage/signature model and its current validation scope.

## Start on Windows

With Python 3.11 or newer installed, double-click **Open CitizenSolver.vbs** (or **CitizenSolver.cmd** with no arguments). It prepares the local catalogue, starts a hidden local server and opens **http://127.0.0.1:8765**. No commands are needed to use the workbench. Reopening the launcher reuses the running server. The server remains available after closing a browser tab and ends when Windows restarts; startup errors are in `data/server.log`.

1. Start with **Find a ship** or **Improve my ship**, then choose pilot combat, cargo capacity or general use. The exact-ship picker shows name, role, price and a FleetYards picture when available; search by name, role or exact ID. Duplicate records remain separate, with their full IDs behind **Exact game record**. Enter an optional ship purchase budget and minimum cargo. Rated crew capacity is separate from required crew and solo practicality, which remain unknown.
2. Recorded NPC sellers plus stock is the default equipment mode. Before shop reports arrive it searches stock only. **Unrestricted theorycrafting** remains available. Prices are dated reports, not live stock guarantees.
3. Open refinement only when needed: editable priorities, optional ship-size, rated-capacity and hangar filters, minimum gun reach, power assumptions and search depth. Ship sizes are Small (S1–2), Medium (S3–4) and Large (S5–6); results stay in one ranked list with unchanged score scales. Full flight-controller pips are required by default; the model still does not predict power-dependent handling.
4. Read the shortlist: one reason specific to each ship, three headline stats, the three armor-reference damage values and purchase price. Shared assumptions appear once above the list. Expand each card for equipment, missile figures, all stats, stock comparisons and dated price reports. Scores are preferences, not proven combat performance.
5. Choose a fit to change equipment, locks and exact pips. **Save named copy** stores the complete result in the library below the recommendations. Reopen, duplicate for experiments, undo or reset to the opened build. Use **Share link** on an applied or saved build; the recipient opens it in their own local CitizenSolver with matching data and model, or pastes it into **Open a build share link**. Nothing is uploaded. Export/import JSON for backups or archived results. Browser storage can be cleared by the browser; it is not cloud storage.
6. Select saved builds for side-by-side inspection and a common-conditions firing test. Duration and assumed hit fraction live after selection. Typed damage, distortion, ammunition and timelines are supported; shield response, armor/critical-part interaction, destruction times and detection distances remain unverified.

The default **Rank saved builds · browser** uses a catalogue prepared once for the current snapshot, model and source reports. It preserves the score curves and ranks a finite set of feasible fits; arbitrary weights or tighter constraints can have better solutions outside that set. Saved candidates use 120 seconds, full flight-controller power, stock mounts and no scatterguns. **Prepare saved builds** resumes unfinished preparation. **Custom local search** under Refine retains the original search for different conditions, locked equipment and deeper exploration. Updates prepare a new catalogue; unfinished catalogues are never advertised as ready.

### Local static preview

```powershell
python -m citizensolver precompute --site builds/static-preview
python -m http.server 8766 --bind 127.0.0.1 --directory builds/static-preview
```

Open `http://127.0.0.1:8766`. These files rank/filter in the browser and fetch only the selected ships' full build details. No solver API is required. Inspecting, saving, JSON transfer and sharing an exact catalogue build work here. Equipment editing, common-conditions tests, recalculation and links to edited builds require the local workbench. The command writes local files only; **nothing is deployed**. Public data-serving rights remain unresolved.

Preparation pauses between ships after `--time-limit` seconds (default 1800); rerunning resumes completed ship files. Cache generations live under ignored `data/precomputed/`, and previews under ignored `builds/`. To refresh a preview after changing app code, rerun the same command: it reuses the completed catalogue and recopies the assets.

Under **Change equipment, locks & power**, **Gimbal / fixed mounts** offers only removable single-gun pilot mounts verified by this snapshot. Apply equipment drafts first, then apply mounts: fitted guns, locks and exact pips move together. Locked and unverified mounts remain fitted. Removing a gimbal gives no assumed size bonus; aiming-mode accuracy and fire-rate effects remain unverified. Optimization retains the chosen mount configuration.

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

Use class ids when display names are ambiguous. The source contains collector editions and variants with the same display names; the comparison retains their identities. Temporary/test/display variants are excluded from the default ship list. Inclusion does not prove current player availability.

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

Source commit, content-derived snapshot revision, LIVE/PTU channel, source observation date, download time, model version and validation coverage are separate. Public raw sequence records are joined by exact class and UUID; a revised importer never changes the meaning of an older snapshot ID. The current public source remains older than the calibrated local extraction and is never relabeled as that build. The earlier fresh-start check imported the missing timing and supported 264/273 stock fits. Model 5's local 12913470 audit supports 262/273: two formerly omitted guns now correctly expose unsupported stock modes. The fleet gun, shield and power audit and manual reference disagreements are recorded in [the review follow-up](verification/review-fixes-2026-11-12.md). This is software coverage, not gameplay validation.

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
