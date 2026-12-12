# Local API

Run `python -m citizensolver serve --preview --port 8765` to use the calculation-enabled website with the installed snapshot and cached reports. Omit `--preview` or use the desktop launcher for automatic background maintenance. The server listens on `127.0.0.1`, serves the site and calculation API on the same origin, and runs one custom optimization or requested refresh at a time. It has no authentication and is for local use. The standalone static export serves recorded results.

## Reads

- `GET /api/health`: model version and full snapshot provenance.
- `GET /api/ships`: ship id, name, role, crew, size and build-specific `review_status`. The picker puts reviewed player records before variants and unreviewed records; exact IDs remain distinct.
- `GET /api/ships?role=Medium%20Fighter`: exact role filter.
- `GET /api/options`: goals, roles, ship list, hangar labels, data provenance and cached price/fit records. Mining ships include fitted equipment evidence in `role_facts`. Numeric game `size` in `/api/ships` is **not** a hangar size.
- `GET /options.json`: the same options, used by the browser and written as a file in static exports. `local_api: false` identifies a static preview; editing, recalculation and custom searches require the local API.
- `GET /stock.json` supplies exact stock candidate IDs, crew keys, `ship.profile` facts, `discovery_exclusion` for identity review, legacy acquisition exclusions and `stock_quiet` with power and contact estimates or a reason. Join ship IDs to `/options.json` market entries. The normal local server reuses `data/precomputed/stock.json.gz` across restarts and reapplies acquisition information from the current market. The cache key includes the snapshot, model, ownership review, ship facts, artwork, activities and transport format. A stale or unreadable file triggers a fresh calculation. The calculation preview keeps its stock cache in memory only. Static quiet rows reference exact build files. When available, `ship.profile.crate_scu` maps a crate size to estimated usable SCU in uniform stacks. `answers.load` and `answers.crate` specify the minimum total SCU and the size of each crate. The first page needs no upgrade bank.
- `POST /api/quiet-fit` takes `ship`, `revision` and `model_version` and runs the optional quiet equipment search for one hull. A result contains the swaps, power and ranges or a reason. The editor verifies the fit via `/api/evaluate` in Stealth mode. An exported site reads the precomputed `/stealth.json` and the selected file on demand.
- `GET /api/stock-detail?ship=RSI_Meteor&generation=<stock-generation>`: the calculated stock fits and baseline for one exact ship. The browser requests it only on opening details or selecting that stock fit. In a static export the same details come from an existing per-ship file.
- `GET /precomputed/<generation>/ranking.json`: compact download of candidate metrics, modes, exact build IDs, ship/filter metadata, source/model versions and generation conditions. The `metric-palettes-v1` encoding stores repeated metric values once per ship; `BuildRanking.decode` restores exact numbers and nulls before scoring. No rounding or precision reduction is applied. The expanded `index.json` remains available for local verification. Only complete generations are advertised in `options.precomputed`; mismatched sources are rejected by the browser.
- `GET /precomputed/<generation>/<ship-digest>.json`: exact loadouts, power, calculations and stock comparison for one ship. These reads do not acquire the custom-search lock. File paths accept only generated digests.

`python -m citizensolver precompute [--site builds/static-preview]` prepares/resumes all per-ship files, then atomically writes the index. The generation hash covers snapshot, model, reviewed roster, component availability, search recipes, conditions and priority scales. Price-only and report-metadata changes use an index overlay without solving or rewriting per-ship files. A changed set of listed components creates a new generation. When input history and port compatibility establish that a hull is unaffected, preparation can reuse its prior builds. Stock profiles and the best few fits from nineteen search recipes in shop/best modes form the bank; equipment/pip duplicates are merged. The recipes include combat under an 8,000 EM ceiling, combat with 2,500 m minimum gun reach, and 20% firepower / 80% stealth. They improve coverage of those requests; arbitrary constraint combinations can still need a fresh local search. The browser scores available candidates. A finite bank can miss combinations from a fresh search.

`POST /api/precompute` with `{}` starts a local preparation job, using the existing jobs/progress API. Automatic maintenance and successful requested data/market updates also prepare the matching generation. Preparation has a 30-minute bound between ships; completed ship files survive interruption and a later preparation resumes them. The last complete bank for the same snapshot/model stays usable during preparation. Successful publication retains the current and previous complete generations; older generations are pruned. Saved browser builds remain intact.

Market records may include an exact FleetYards `image_url` and `image_source`. Missing pictures stay null; pictures do not establish acquisition or gameplay identity. The browser loads these public images directly with no referrer. Image loading is permitted only from the FleetYards API and its verified `storage.fltyrd.net` redirect destination; script and other content policies remain unchanged.

## Custom local searches

`POST /api/search` returns HTTP 202 with a job `id`. Read `GET /api/jobs/<id>` until `status` is `complete` (with `result`) or `error` (with `error`). Progress contains completed/total ships and the current ship name. The latest four jobs are kept in memory; restarting loses them.

```json
{
  "scope": "class",
  "role": "Medium Fighter",
  "goal": "custom",
  "max_usd": 300,
  "max_auec": 5000000,
  "ship_size": "small",
  "include_unknown_prices": false,
  "require_ingame": true,
  "hangar": "Small",
  "search": {
    "weights": {"handling": 75, "firepower": 20, "shields": 5},
    "duration": 120, "beam": 3, "passes": 1, "limit": 5
  }
}
```

Use `scope: "ship"` and `ship: "RSI_Meteor"` for a single hull. `max_crew` caps rated capacity and `min_cargo` sets a hard minimum grid SCU. `guided: true` returns a prefix of up to five per-objective results ordered by score and stable class ID. Direct requests retain their role, acquisition and objective scope. `role_first: true` selects a single activity with `search.equipment_mode: "stock"`. The full multi-activity Finder runs in the browser. `SessionPicks.rank(index, request, answers)` builds ordered lists once. `SessionPicks.present(report, filters, rankBy)` reuses them. Combine `results` and `remaining` for the complete visible order. `hidden_by_filters` and `skipped` distinguish price and availability filters from job exclusions. `ship_size` filters `small` (S1–2), `medium` (S3–4) or `large` (S5–6). Null or omission includes all sizes. `hangar` is the maximum inferred dock class.

For a one-ship equipment goal, `upgrade: true` evaluates isolated component changes alongside the bounded search. The report identifies the lowest complete reported parts cost found at the best objective score, plus a costlier alternative when it has other gains. It uses the same score formulas and returns the usual exact equipment and power results. The guided browser applies ship prices only to completed rankings. Parts limits apply in the owner view. The API still accepts explicit limits in one-ship requests.

Direct API purchase budgets are inclusive and conjunctive. Missing prices exclude by default, even in single-ship mode. `include_unknown_prices: true` admits otherwise eligible ships with missing budget-currency prices, but never bypasses known ceilings, B1 acquisition routes or `require_ingame` (a purchase listing). Results include `budget_unknown` currency labels and report-level `price_coverage` counts for budget-price exclusions and returned unverified-budget results, alongside detailed exclusions and market provenance. `market.rental_auec_per_day` and `rental_locations` are informational daily rental quotes, separate from purchase `auec` and `locations`.

Custom weights total 100; omitted dimensions have zero weight. Keys: `firepower`, `shields`, `stealth`, `handling`, `speed`, `hull`, `armor`, `cargo`. A positive priority with an unknown stat excludes that build. `goal: "cargo"` is a separate stock cargo-grid comparison, not an equipment optimization; it rejects combat constraints instead of ignoring them.

`POST /api/market/refresh` with `{}` starts a job that fetches public FleetYards model pages plus UEX vehicles, purchase and rental reports, joins exact/reviewed identities against the active catalogue and atomically replaces `data/market.json`. UEX purchases take precedence; FleetYards retains pledge/dock references and a labeled purchase fallback. `POST /api/equipment/refresh` similarly loads UEX NPC component listings into `data/equipment-market.json`. Failed downloads leave the old cache intact. `POST /api/updates/refresh` also starts a job, staging and validating public candidates before activation. Automatic maintenance uses these same caches; saved builds are stored in the browser, not the server.

Search settings accept `equipment_mode: "best"` (default) or `"shop"`. The additional `stock` mode permits only fitted components (the UI uses it until seller reports arrive). `full_flight_power: true` reserves maximum flight-controller pips before other allocations. Shop mode requires a downloaded component cache and permits stock equipment plus exact-UUID NPC-listed upgrades. `seed_swaps` supplies the starting fit; `locks` maps ports to components that the search must retain. Both use exact ids and are validated for compatibility. They apply only to one selected ship, never to a class search. Component locks do not lock power allocation. Unlisted locked upgrades are rejected in shop mode.

`GET /api/components?ship=RSI_Meteor` returns modeled ports, stock ids, compatible choices, seller reports, exact ship, revision and model version. It also returns verified removable single-gun `mounts`. An optional URL-encoded JSON `mounts` query selects the configured topology. Editor requests carry `revision` and `model_version`. A mismatch returns 400 before evaluation or search. Evaluations and workbench results include `stealth`, `maneuverability`, per-component `purchase` evidence and `equipment_source`.

## Evaluate

`POST /api/evaluate`, `Content-Type: application/json`:

```json
{"ship":"RSI_Meteor","profile":"damage","duration":120,"swaps":{}}
```

`ship` is a class id or unambiguous name. `swaps` maps exact exported port ids to component class ids; obtain them through `/api/components`. Unknown, fixed and incompatible swaps are rejected. Manual evaluation checks physical feasibility, not the original search's budget, range or priority constraints; the UI states that distinction.

Optional `full_flight_power: true` reserves maximum flight-controller power for automatic allocation. Optional `pips` supplies a complete mapping of powered port ids and `weapons` to integers and takes precedence over automatic allocation. Copy `power.allocation` from an evaluated result and adjust within `power.bounds`. Bounds errors return 400 with the relevant subsystem’s current range. Over-budget and undercooled allocations return `feasible: false` with violations.

## Optimize

`POST /api/optimize`:

```json
{
  "ship":"RSI_Meteor",
  "search":{
    "goal":"stealth",
    "duration":120,
    "damage_floor":0.9,
    "min_range":2000,
    "min_shield":4000,
    "beam":6,
    "passes":2,
    "limit":5,
    "max_evaluations":15000
  }
}
```

Other constraints: `min_dps` (finite-duration hull DPS), `min_pitch`, `min_yaw`, `min_velocity`, `max_em`, `max_ir`. JSON fields use snake_case; CLI flags use hyphens. Known metrics are numerical, unrounded internally; unknown metrics are null. API responses are JSON.

Errors: 400 invalid input, 403 disallowed Origin, 404 unknown route, 409 search busy, 415 wrong media type. Body limit: 64 KiB. The local API does not enable cross-origin access.

## Python usage

```python
from citizensolver.catalogue import Catalogue
from citizensolver.optimizer import Search, optimize, compare

data = Catalogue()
meteor = optimize(data, data.ship("RSI_Meteor"), Search(goal="stealth"))
fighters = compare(data, role="Medium Fighter", request=Search(goal="pve"))
```

The CLI can write these complete reports with `--out builds/name.json`. A report includes the request, stock baseline, ranked results, search disclosure, full assumptions and source revision. Each build includes exact swaps/pips, per-gun stats, fleet-comparable metrics and feasibility violations.

## Saved builds and common-condition comparison

The browser's schema-1 envelope stores `id`, `name`, `saved_at`, the complete `result`, original `request`, exact equipment `locks` and post-selection `scenario`. Results include all installed equipment identities, exact pips, immutable snapshot and model versions. It is a shared JSON format independent of the local storage adapter; JSON export/import provides portable backups.

`POST /api/compare` accepts `builds` (one to four exact build specs), `scenario: {"duration": 120, "hit_fraction": 1}`, and an optional `target` build spec. A spec contains `ship`, the complete `equipment` port-to-class map, `pips`, `profile`, `duration`, `revision`, `model_version`, and optional `mounts`, `fight_ports` and `combat`. All versions must match the active core and game data. The response reports outgoing damage by type and rounds remaining over time. A saved `target` supplies nominal shield facts. The timeline's `destruction_seconds` and `disabled_seconds` fields are null.

For an exact ship from the active catalogue, send `stock_target` with its ship ID and optionally `ranges_m` with two distinct values from `options.json`'s `fight_ranges_m`. The default is 500 and 1,000 metres. A request can have one kind of target. The additional `named_matchup` compares each saved fit with its factory fit and the same crew, against the stock target with a solo pilot. The saved ship and its baseline each use up to two gunners. It estimates each direction independently from full defenses at fixed range using the requested hit fraction. The result reports the staffed stations, weapon power and any crew or power differences between saved and factory fits. The time limit is the shorter of the requested duration and 600 seconds. The timeline's editable hit share still applies to outgoing damage. Within a calculated range row, a null time means the estimate did not finish within the limit. A build or range with `status: "missing_inputs"` includes a reason why the estimate is unavailable.

`POST /api/replay` accepts an exact spec and requires matching revision/model, exact ship id, complete equipment topology and exact pips. It recomputes the build without trusting shared totals or optimizing anything.

`POST /api/recalculate` accepts one exact spec and explicitly permits an old revision/model. It checks the complete current topology, exact component compatibility, power and cooling. It never substitutes changed stock or incompatible equipment. The browser saves the response as a new copy, with its original parent/version and numerical/equipment differences; the original stays readable. Ordinary evaluation and search still reject mismatched versions when supplied.

Exact replay and comparison require the saved `gun_ownership` fingerprint for each ship with a gun-ownership review. Current options provide the fingerprint per ship. When it differs from the saved value, recalculation uses current controls and the saved crew to assign active guns. The copied fit still has to support the saved equipment, mounts and power.

`/api/compare` and `/api/recalculate` allow up to 1 MiB for multiple large equipment maps; other endpoints retain the 64 KiB bound. The UI stores no private game/resale credentials. `GET /api/options` additionally reports current model version, update status and software/reference coverage. Failed candidates do not replace the active catalogue.

## Verified mount changes and share links

`mounts` maps an eligible parent port to `"fixed"`; omitting it retains/reinstalls the original gimbal. Example for this snapshot: `{"loadout.12":"fixed"}` on `AEGS_Gladius`. Only choices returned by `/api/components` are supported. Pass the mapping at top level to `/api/evaluate`, or inside `search` for a selected-ship optimization. The search retains it; it does not optimize mounts.

`POST /api/mounts` accepts `{"build": <exact spec>, "mounts": <new mapping>}`. It checks the current build, moves each applied gun between its exact verified sockets, and retains exact pips. It returns `result`, `components` for the new topology, and `port_map` for moving editor locks. An incompatible gun or unverified mount returns 400 without substitutions. Replaying, comparing, recalculating, browser saves and CLI `evaluate --build` retain `mounts`.

The share URL fragment is `#build=v1.<base64url(gzip(UTF-8 JSON))>`. Its schema-1 payload contains `name`, `build` (exact spec), `request`, `locks` and `scenario`. It excludes calculated metrics and dataset records. The browser checks schema/size, then calls `/api/replay` locally. The decoded payload and encoded fragment are bounded at 64 KiB; larger builds use JSON export. URL opening does not save to the library, change the active snapshot, or fetch the pasted link's host. Current Chrome supports the browser-native compression API used here. Stale links require matching data/model; archived computed results remain transferable via JSON.
