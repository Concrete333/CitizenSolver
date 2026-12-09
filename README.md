# CitizenSolver

An independent, local Star Citizen loadout optimizer, intended to power a free tool on **concrete-foundry.com**. This repository contains the browser workbench, calculation/search engine, optional command-line interface and local JSON API.

**Version 0.1 is experimental.** It finds promising builds under an explicit approximation of SCM combat. It is not an in-game validated simulator, an erkul clone, or a guarantee of the best possible loadout. Read [the model and its limits](docs/model.md) before treating a recommendation as a purchase decision. The [same-build Meteor comparison](verification/meteor-erkul-12913470.md) documents the corrected damage/signature model and its current validation scope.

## Start on Windows

With Python 3.11 or newer installed, double-click **Open CitizenSolver.vbs** (or **CitizenSolver.cmd** with no arguments). It prepares the local catalogue, starts a hidden local server and opens **http://127.0.0.1:8765**. No commands are needed to use the workbench. Reopening the launcher reuses the running server. The server remains available after closing a browser tab and ends when Windows restarts; startup errors are in `data/server.log`.

1. **Find a ship** asks how you play: who plays with you (and, with friends, whether the ship should still work alone), how long a session lasts, one or two activities (with fighting, what you want to fight), one ship for everything or the best tool for one job, and what comes along. Every question can be skipped. The budget is optional.
2. The answers decide which ships qualify and in what order; the rules are in [the model](docs/model.md#find-a-ship-from-a-players-session). Fighting ships are ordered by the fight measure (how they do against other players, small AI ships or big AI ships), a bit of everything uses weighted preferences, hauling favors cargo, racing uses rated top speed, and the other activities list the ships built for the job first, then by price. Facts the game data does not hold (what fits inside, how cargo goes in, hangar size, what a ship gives up, which ships players weigh against each other, how players rate it in a fight, and corrections to the game files) come from the hand-kept `citizensolver/ship_facts.json`, each with its sources and date. A fact that is not recorded is left out.
3. The shortlist shows the best fit, the other choice and a cheaper start. Each card gives four to six plain sentences of reasons and seven facts: what works alone, seats for friends, the wait for a lost ship, medical bed, what fits inside, hangar size and cargo. The rest that fit sit under one button, and **Compare** puts up to three side by side. With an in-game budget, each card shows the credits left after the ship's price. Ships without a fitted quantum drive need a carrier and can still be picked by exact name in **Improve my ship**. Each workspace keeps its own settings and results.
4. Choose a ship to open its standard parts. In **Improve my ship**, choose what to improve and find upgrades. For a single goal the search shows the cheapest parts that reach the best result, and an optional costlier build that adds extras. Mining tools and ore pods stay as they are. Shop prices exclude the ship.
5. In a build, change parts or set power by hand and press **Use these parts**. **Find the best for the rest** uses the current goal and limits and keeps the parts ticked **Keep**. **Compare** puts builds side by side. The **Advanced** view has detailed filters and custom weights. Every screen uses plain words and leaves out a number it does not have.
6. Save, rename, remove, duplicate, share or download builds in your browser. Reopening a build restores its search settings. Tick saved builds and set a fight length and a share of hits for the **Fight test**, which reports damage by type and shots left over time. Select a stock ship and two ranges to compare the saved fit with its factory fit under the same crew and duel assumptions.

The browser ranks a finite candidate bank keyed by snapshot, model, reviewed roster, recipes, conditions and the set of components with sellers. Ship/component prices and report dates update an index overlay without another equipment solve. Shop candidates are checked against current sellers, including while a replacement bank is being prepared. The latest complete bank on the same snapshot/model remains available until publication; a different snapshot/model is never mixed with it. Only the current and previous generations are retained after successful preparation. Downloads store repeated metric values once per ship and restore the exact numbers before scoring. The finite bank includes low-EM, longer-reach combat and stealth-heavy recipes; it cannot guarantee every winner of a fresh constrained search.

Stock search uses a separate, lightweight catalogue. It works while the equipment bank is being prepared and loads detailed equipment only when a ship is opened. Saved upgrade candidates use 120 seconds, full flight-controller power, stock mounts and no scatterguns. **Prepare saved builds** resumes unfinished preparation. **Custom local search** handles other conditions, locked equipment and deeper exploration. A finite bank can miss fits a fresh constrained search finds. The local server compresses responses and supports cache revalidation.

### Local calculation preview

For a repeatable session with the installed snapshot and cached prices, run:

```powershell
python -m citizensolver serve --preview --port 8765
```

Open **http://127.0.0.1:8765** to go from stock discovery to changing equipment and pips, evaluating the fit, and comparing saved experiments in the same page. The preview skips automatic background downloads and bank preparation. Use the project launcher to set up catalogue data on a fresh installation. The preview listens on loopback and has no authentication.

This is the supported calculation-enabled delivery shape for local use. The browser and exact Python engine share an origin, with the engine evaluating equipment, pips and common firing conditions against one snapshot. A self-contained browser calculator would require packaging a Python runtime and model data for the browser or maintaining a second implementation. Either route would need to pass the same exact replay and calculation checks. A public calculation service would also need production request controls, distribution rights and hosting approval.

### Local static preview

```powershell
python -m citizensolver precompute --site builds/static-preview
python -m http.server 8766 --bind 127.0.0.1 --directory builds/static-preview
```

Open `http://127.0.0.1:8766`. This standalone export includes the stock catalogue, exact build files and cached upgrade metrics. The advanced workbench can filter recorded candidates by shield HP, weapon reach, reference DPS, projectile speed, pitch/yaw and estimated emissions. Inspect, compare, save, import, export and share recorded builds in the browser. To edit the selected fit, use **Use this fit in the calculation preview** after starting the local preview. The link carries the exact equipment and pips to the same snapshot and model. If you use another port, paste the share link into the preview’s Saved builds panel. Browser saves are separate per origin, so use JSON export and import to move library copies between the two previews.

Share links use the preview's address. A loopback address such as 127.0.0.1 points to the device opening it. For another installation, paste the link into Saved builds on a matching CitizenSolver preview or transfer the exported JSON. The export command writes local files. Public data-serving rights and production cache policy remain open.

Preparation pauses between ships after `--time-limit` seconds (default 1800); rerunning resumes completed ship files. Cache generations live under ignored `data/precomputed/`, and previews under ignored `builds/`. To refresh a preview after changing app code, rerun the same command: it reuses the completed catalogue and recopies the assets.

The gimbal/fixed switch is hidden: all 319 verified mount swaps in the current snapshot preserve gun size and calculated numbers. Exact mount replay and the validated local API remain available for existing builds. No aiming-mode accuracy or fire-rate effect is invented.

Saved builds retain exact mounts, equipment (including unchanged stock), pips, source/model versions, preferences, constraints, locks and test conditions. An archived result opens without recalculation. **Update to new game data** explicitly evaluates the exact equipment/pips on the current snapshot, preserves the original and shows differences. Changed topology or incompatible parts require a new manual build; they are never silently substituted.

Ship cards show UEX purchase prices and daily rentals, with where to buy. FleetYards supplies pledge references, dock classes and a labeled purchase-price fallback. Rentals are informational and do not satisfy a purchase budget. Missing purchase prices are counted in exclusions; the optional **Include ships with no known price** control admits otherwise eligible ships with a note that the price isn't known. It does not bypass the acquisition-route check or known price ceilings.

### Optional command line

No runtime dependencies or installation are required. In PowerShell:

```powershell
cd C:\Users\cwbec\CitizenSolver
python -m citizensolver sync
python -m citizensolver evaluate RSI_Meteor
python -m citizensolver optimize RSI_Meteor --goal balanced --out builds/meteor.json
```

`CitizenSolver.cmd` with arguments forwards to `python -m citizensolver`. Downloads and project-local builds are git-ignored. Browser exports go to your browser's download folder. A fresh installation checks for a public LIVE candidate and falls back to the pinned `4.10.3-LIVE.13165946` export if discovery or activation fails. Weapon sequence and turret records come from the same commit as the catalogue. Every calculation captures one immutable snapshot.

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

The running app checks the public source at most every six hours and refreshes dated market caches daily. **Check for new game data** requests a check now. Downloads are staged; schema/identity checks, required fields, coverage, exact replay and applicable known reference cases must pass before atomic activation. Rejected candidates retain the previous version. New game series, channel switches, downgrades and lost supported identities are held. Each app session keeps calculations tied to the snapshot on which they began.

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
node tests/test_session.js
node --check citizensolver/static/editor.js
node --check citizensolver/static/saved.js
```

Tests use synthetic catalogues in temporary directories. They need no network, saved game data, browser, account or credentials. [Verification notes](verification/README.md) distinguish code checks from uncompleted in-game validation.

Optional browser journeys: `node tests/test_browser.js` with Playwright and Chromium available (or `PLAYWRIGHT_CHROMIUM_EXECUTABLE` set). They start a temporary synthetic server and cover the five questions, saving, editing, comparison, keyboard access and a 390px mobile viewport. No live game or resale service is used.
