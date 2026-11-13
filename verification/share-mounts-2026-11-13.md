# C4/C5: build links and verified mount changes

Starting commit: `6ddf242`. Verified against local `4.10.2-LIVE.12913470`, snapshot `1fc283c48f620d2e43974cb99b0dfb6ac68ddb28`. Calculation model `scm-estimate-7`, scoring curves and validation contract 4 remain unchanged. This adds an optional mount configuration and transfer format; existing fits calculate identically.

## Reproduced before editing

The selected-build and library actions provided JSON export but no share link. A real Gladius result occupied 54,892 JSON characters, including repeated provenance/calculations; its exact equipment map occupied 3,775. Sharing the entire result would unnecessarily put that data in a URL.

The real Gladius `loadout.12` is an editable `Mount_Gimbal_S3` on a parent port accepting `WeaponGun.Gun` and `Turret.GunTurret`, both size 3. Its fitted gun and the mount item's `Ports` record also specify size 3. Passing a gun swap at that parent failed with `Swaps for this subsystem are not modeled: loadout.12`. The engine and component editor assumed stock mount topology.

The untouched real stock results and rejection are saved locally in `share-mount-before-2026-11-13.json` (ignored).

## Changes and compatibility limits

- **Share link** on an applied or saved build creates a compressed, versioned URL fragment containing exact ship/equipment/mount identities, pips, calculation conditions, preferences, locks and comparison settings. No service stores it. Opening the URL or pasting it into **Open a build share link** replays the exact specification locally, without trusting sender-supplied metrics or running optimization. Saving remains explicit. Invalid, oversized, incompatible and stale-version links fail without replacing the open build. Clipboard failure leaves a selectable link. JSON remains the archive/backup format.
- Links require a running local CitizenSolver with matching snapshot and model. On a different port, use the paste-link field; it decodes the fragment without fetching the supplied host. The browser-native gzip format and payload limits are documented in `docs/api.md`. Chrome generated and reopened a roughly 1,974-character changed Gladius link.
- The optional mount editor supports removal and reinstallation of the **original single-gun pilot gimbal** only. Eligibility requires an explicitly editable parent and gun, a matching editable socket in the mount item, compatible size/type/tags in both records, and no fitted attachments that removal would discard. Crew-controlled/remote ancestry remains excluded, including the existing reviewed Redeemer exception. Missing or contradictory evidence gives no option. Adding arbitrary mounts to stock fixed guns, multi-gun turret exchanges and empty hardpoints remain unsupported.
- Fixed guns move to the actual parent port; gimbaled guns return to their original child port. The exact applied gun, locks and pips move together. A gun that cannot fit the destination is rejected rather than replaced. Mount choices survive manual changes, optimization, undo/reset, save/reopen, sharing, recalculated copies, comparison and CLI replay. Component-option caching distinguishes the two topologies.
- Saving/sharing now reads the visible comparison-condition inputs, including an edit not yet committed by blur. Browser verification caught the earlier event-dependent loss of those settings; an offline editor regression covers it.

**The review's larger-fixed-gun assumption was wrong as a general rule for this snapshot.** The verified Gladius wing and Cutlass Black wing choices are size 3 both ways; size 4 is rejected. Meteor mounts are locked and remain fitted. The Gladius nose and Cutlass body mounts are editable, but their stock gun records contain fitted barrel/firing/power/ventilation subcomponents; this implementation excludes those topologies rather than dropping or guessing how to relocate them. Across the fleet, sizes come from individual parent/socket bounds, never a “gimbal minus one” formula. A portable fixture also checks the case where an explicit larger parent bound permits a larger fixed gun, then refuses to reinstall a smaller gimbal around that gun.

Web research located the [historical CIG 3.23 patch page](https://robertsspaceindustries.com/en/comm-link/Patch-Notes/19915-Star-Citizen-Alpha-3230), but its primary content was not readable through the research tool. No current compatibility or numerical modifier was inferred from community summaries. The implemented compatibility evidence is the pinned local export's ship ports and component socket records. Aiming-mode accuracy, tracking and fire-rate modifiers remain unverified and are not modeled. Removing a mount alone receives no score bonus or penalty. This is export verification, not an in-game test.

## Verification

All **319 eligible mounts on 114 real ships** were changed to fixed together and then restored. Every case retained identical metrics and exact power; restoring reproduced the entire original equipment map. There were no unsupported or failed cases among those 114 ships. Gladius and Cutlass each expose two choices; Meteor exposes none. Evidence: `share-mount-after-2026-11-13.json` and `share-mount-fleet-2026-11-13.json` (ignored).

The three pre-edit stock results retain identical metrics, equipment, power and reference damage. The previous cargo and Meteor searches were repeated with their recorded requests and caches: all six results retain the same ship order, scores, metrics, equipment, swaps, power and armor references. Meteor scores remain `0.5272493623596419`, `0.5168695322255701`, `0.5168695322255701`; cargo remains 4,608 / 696 / 576 SCU. Evidence: `share-mount-scores-2026-11-13.json`.

The normal fleet validator still supports **270/281**, all feasible, with zero export mismatches, the same 54 documented shield-HP source disagreements and nine reference cases passed. Data/model versions did not change, so no snapshot re-import was necessary.

Chrome, using an isolated server and the real catalogue/caches, verified a shop-listed Gladius search, locked M5A moving to the fixed parent, unchanged exact pips and 747.7 mean reference DPS, share generation/copy, paste opening and direct URL opening in a second tab. The reopened build retained its mount, gun lock and 60-second / 0.5-hit comparison settings. Save, restore-gimbal, undo and reset paths were exercised. A deliberately stale snapshot link was refused while the selected build remained intact. No browser console errors/warnings were captured. Screenshots: `share-mount-browser-2026-11-13.jpg` and `share-mount-controls-2026-11-13.jpg` (ignored). The isolated server was stopped afterward.

Offline checks: **102 Python tests passed in 2.532 seconds**. Eight new tests cover topology round trips, exact pips, size/tag/control/editability exclusions, missing socket data, fitted attachments, stale/invalid replay, comparison/recalculation, preserved optimization scores/locks, CLI export replay and HTTP endpoints. New Node tests cover Unicode link round trips, preferences/settings/mounts/locks, malformed/truncated/oversized input, and editor save/undo state. Existing priority, library and presentation tests pass; Python compilation, JavaScript syntax and `git diff --check` pass. None of these tests needs network access, downloaded game data or a browser.

## Still open

Arbitrary mount additions and multi-gun turret replacements need separately verified topology and compatibility. Aiming-mode effects, existing armor/spread/missile uncertainties and public hosting/distribution work remain open. Links are a local-app transfer feature, not a hosted build page. No scoring changes, first-step target questions, time-to-kill or detection distances were introduced.
