# CitizenSolver 4.10.3 migration

The isolated upgrade started from local `4.10.2-LIVE.12913470`, snapshot `1fc283c48f620d2e43974cb99b0dfb6ac68ddb28`. Upgrade, fresh discovery and the pinned fallback all selected `4.10.3-LIVE.13165946`, snapshot `67ba5ef30b0a2fca4293af2b8d236df9be7371a2`. The public export was observed at 13:55:39 UTC on 8 December 2026. [Pinned source commit](https://github.com/StarCitizenWiki/scunpacked-data/commit/1ee423cdec5c9667d1ce9b4f2481cdeb3e9c5dd0)

## Coverage

| Check | 4.10.2.12913470 | 4.10.3.13165946 |
|---|---:|---:|
| Listed spaceships | 281 | 282 |
| Modelable and feasible stock fits | 271 | 272 |
| Component records | 5,597 | 5,737 |
| Armor reference bands available | 3 | 3 |
| Stock fits with unknown reference damage | 4 | 8 |
| Raw firing sequence joins | 145 | 148 |
| Supplemental turret motion records | 0 | 76 |
| Same-build manual reference cases passed | 9 of 9 | 0 applicable |

Both columns were evaluated with the migration code. The archived 4.10.2 manifest recorded 270 supported fits and three unknown reference results with its older model. The three target bands resolve to Aegis Avenger Stalker, Argo MOLE and Drake Ironclad Assault. The outgoing build's four unknown results are Mustang Delta and Origin 300i, 315p and 325a. The target adds the four held Idris-P records. Their export summary gives zero controllable guns and their loadout gives eight size-4 gatlings. Combat recommendations exclude those four, and their raw export disagreement remains visible in validation. No unexplained increase in export mismatches remained.

## Ship and acquisition decisions

- Carried forward 275 reviewed class-and-UUID identities. The six removed ship classes were Hammerhead, Hammerhead Showdown, Constellation Andromeda, Aquila, Phoenix Emerald and Taurus Military. The four matching canonical `_GS` hulls keep their own records. All six removals were recognized, with zero unreviewed losses of supported ships.
- Reviewed the Liberator, Marauder, Hyūn, Galaxy and its Cargo and Medical module configurations, and the boarded Shattered Blade Caterpillar. The Galaxy configurations have distinct exact labels and no independent seller listings. The boarded Caterpillar is a mission ship and is hidden from discovery.
- The Liberator's upper remote turret counts for solo play. The two lower-turret guns stay out of solo estimates pending cockpit confirmation. The Galaxy's six guns use the same reviewed shared controls across the three module exports. The Redeemer retains its forward-only reviewed pilot turret. The Centaurus and Polaris use each selected export's own armor thresholds.
- Nine exact Hornet records retain their reviewed pilot-operated nose guns. The new exporter places these canards under remote mounts with a false bridge-slaving flag. Same-build mount breakdowns also support the Arrow's gimbal and the single-seat F7A Mk II's center turret. The verifier reports 159 other unchanged gun paths across 59 inherited player and variant records that the model reclassified from pilot to crew or remote. Examples include the F8C, Terrapin, Asgard, Freelancer and Mercury Star Runner. Their cockpit ownership needs confirmation before trusting the affected solo or crew estimates. [Super Hornet mounts](https://api.star-citizen.wiki/vehicles/anvl-hornet-f7cm-mk2?version=4.10.3-LIVE.13165946) · [Arrow mounts](https://api.star-citizen.wiki/vehicles/anvl-arrow?version=4.10.3-LIVE.13165946) · [F7A Mk II mounts](https://api.star-citizen.wiki/vehicles/anvl-hornet-f7a-mk2?version=4.10.3-LIVE.13165946)
- Refreshed FleetYards and UEX in the isolated target folder. The snapshot had purchase listings for 148 class IDs and rental listings for 40. Meteor matched reviewed UEX ID 263 at 4,309,200 aUEC. Buccaneer matched exact game UUID and UEX ID 34 at 1,580,040 aUEC. Inferno matched reviewed ID 17 using the updated exact name at 4,725,000 aUEC. The Zeus CL Collector edition did not inherit the base ship's quote.

## Guided flow, replay and rollback

On migration commit `ded8405`, the guided request was a solo session against small AI ships with a 5,000,000 aUEC ceiling and a recorded in-game listing. Before fight ratings were prepared, the old Finder found 28 eligible ships and selected Ares Inferno, Avenger Warlock and Aurora Mk II. The Inferno's 95 equipment ports, power allocation, reference damage and metrics replayed exactly over the local API.

With Finder revision `8dc77de` integrated, combat showed preparation in the fresh installation. Solo hauling under the same ceiling qualified 14 ships. The RAFT (3,366,560 aUEC), C1 Spirit (3,118,500) and Freelancer (2,962,580) made the shortlist. The RAFT's 106-port fit replayed exactly over the local API. After preparing 114 stock fight ratings, the solo PvP scenario returned Buccaneer and Aurora Mk II. The migrated catalogue passed the current recommendation check in both states. Ship prices were refreshed on 9 December and component listings came from the 23 November cache. The combined check exercised stock recommendations. Build-bank and static-export parity for this catalogue require a complete bank.

An empty candidate export was rejected with the original active manifest and exact Meteor replay intact. A separate channel check used the observed `5.0.0-PTU.13340069` label with controlled discovery metadata. It held that candidate before downloading data and refused to write a LIVE export into the PTU folder. Restoring the verified previous manifest and copied price cache returned the temporary installation to the original Meteor fit. The newer archived snapshot remained readable.

## Installed LIVE build 13220821

The installed manifest records `sc-alpha-4.10.0`, build ID `80cee23f-e14a-4ecd-8ed8-3b32b208fcd0` and manifest SHA-256 `8892a1fdce254ca29c5127c90e071f3a4193dd0e4ad5ba8f63bdaacab5e69846`. The RSI Launcher logged the completed delta update for that same LIVE installation at 11:53:34 local time on 1 December as `4.10.3-live.13220821`. This check covers build identification. The isolated upgrade and replay used the public 13165946 catalogue. [RSI 4.10 LIVE Hotfix Central](https://robertsspaceindustries.com/spectrum/community/SC/forum/190048/thread/star-citizen-alpha-4-10-live-hotfix-central)

## Reproduce

From the migration worktree, run `python verification/verify_patch_migration.py 'C:/Users/cwbec/CitizenSolver/data'`. The verifier reads the seed and creates separate temporary data folders. The optional `--source-cache` accepts cached original HTTP responses for the pinned commit. Market refresh requests read the live sources. No game exports or price cache files are tracked.

The local offline checks passed 151 Python tests, all seven Node test scripts from CI, JavaScript syntax checks and Python compilation.
