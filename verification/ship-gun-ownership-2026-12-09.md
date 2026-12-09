# 4.10.3 gun ownership review

The review accounts for all 159 migrated gun paths across 59 exact ship records on `4.10.3-LIVE.13165946`. Each record lists the ship UUID, exact fitted ancestry, affected ports, bridge-slaving flag, operating-station links, decision and sources. The verifier checks that the 159 fitted ancestries occur in both the historical control and the reviewed export. [Per-ship evidence](../citizensolver/gun_ownership.json) · [Pinned export](https://github.com/StarCitizenWiki/scunpacked-data/tree/1ee423cdec5c9667d1ce9b4f2481cdeb3e9c5dd0)

The exporter derives `IsPilotSlaveable` from controller tags across bridge seats. Where available, this review uses the exact `OperatingStations` seat link and the installed weapon path to distinguish the pilot from a gunner. Missing links leave the decision open unless same-build evidence establishes who can fire the weapon. A shared component or a sibling's cockpit by itself is insufficient. [Exporter bridge-control logic](https://github.com/octfx/ScDataDumper/blob/b1b7ee34794d0d0486d5bd8165efedd021d486c3/src/Services/Vehicle/TurretControlMapper.php#L639-L669)

Each decision is bound to its exact ship UUID and a fingerprint of the fitted mount, seat links, slaving and component controls. Port IDs resolve to the installed ancestry before comparison. Descriptions and record order can change without losing the review. Changed evidence leaves a named hold until reviewed. A later LIVE candidate can use a matching, unambiguous station link to keep the F8C and Freelancer pilot guns. Positive assignments that still depend on earlier footage or an unverified handoff stay on hold, including the base Starfarer and Shiv. The earlier 4.10.2 catalogue keeps its historical model.

| Exact records grouped by family | Records | Pilot paths | Gunner paths | Unresolved paths | Basis |
|---|---:|---:|---:|---:|---|
| Javelin | 1 | 0 | 0 | 8 | The two tail mounts need remote control and lack a bound station. |
| Tiburon | 1 | 0 | 4 | 0 | Four cannons link to distinct gunner seats. |
| Asgard and Military Collector | 2 | 4 | 0 | 0 | The two nose guns complete the six documented forward pilot guns. The other seat links to the bottom turret. |
| F7A Mk I and F7C Wildfire | 2 | 3 | 0 | 0 | Each exact center mount links to its pilot seat. |
| Five F8C records | 5 | 10 | 0 | 0 | Each affected turret links to the sole pilot seat despite its false slaving flag. |
| Terrapin and two Medic records | 3 | 4 | 0 | 2 | Medic records have one weapon operator and no remote-camera mode. The base ship has a separate helm and scanner arrangement with unclear nose control. |
| Valkyrie and Best in Show | 2 | 0 | 0 | 8 | The nose and wings have no verified seat link. Earlier fallback and takeover reports leave the reviewed build open. |
| Four Mustang records | 4 | 8 | 0 | 0 | All four nose mounts explicitly link to the pilot. |
| A1 Spirit and two C1 records | 3 | 6 | 2 | 0 | The documented pilot nose guns match the exact fitted mounts. The A1 rear turret links to the copilot. |
| Mercury Star Runner | 1 | 2 | 0 | 0 | The front turret links to the pilot. |
| Three Prowler records | 3 | 0 | 0 | 6 | Evidence establishes remote access and leaves forward fire from the helm unresolved. |
| Shiv | 1 | 4 | 0 | 0 | Same-release reports establish forward pilot fire. The exact copilot route takes over the same mount. |
| Freelancer, DUR, MAX and MIS | 4 | 16 | 0 | 0 | Both side mounts explicitly link to the pilot on every record. The aft gunner retains a separate seat. |
| Hull A, Hull B and Hull C | 3 | 4 | 6 | 0 | Hull A and C nose mounts link to the pilot. Hull B's gun turret and Hull C's upper pair are crew-operated. Hull C's pair share one seat. |
| Reliant Kore | 1 | 0 | 0 | 2 | The left Toshima mount has no verified station assignment. |
| Starfarer, Gemini and Teach | 3 | 4 | 0 | 8 | Release-window cockpit footage confirms the base Starfarer's four side guns. It does not establish the other records' controls. |
| Starlancer MAX and TAC with Collector editions | 4 | 16 | 0 | 0 | Every exact side mount links to the pilot. |
| Starlite | 1 | 0 | 0 | 2 | A single cockpit seat and remote-camera access do not establish forward fire while flying. |
| Origin 85X | 1 | 0 | 0 | 2 | The belly turret has a bridge flag and no verified seat link. |
| Nine Apollo records | 9 | 0 | 0 | 18 | Two helm seats, a bridge flag and no weapon-turret station link. Earlier reports disagree on the handoff. |
| Hermes | 1 | 0 | 0 | 2 | The reviewed remote gun station is unknown. The linked tractor station does not establish gun control. |
| Zeus CL and ES with Collector editions | 4 | 0 | 8 | 0 | Every bottom mount links to the separate gunner seat. |
| **Total** | **59** | **81** | **20** | **58** | **22 ship records retain a combat hold.** |

The same-build mounting tables show the exact F8C, Freelancer and Hull C station links. The base Starfarer decision also uses cockpit footage published November 13. [F8C mounts](https://api.star-citizen.wiki/vehicles/anvl-lightning-f8c?version=4.10.3-LIVE.13165946) · [Freelancer mounts](https://api.star-citizen.wiki/vehicles/misc-freelancer?version=4.10.3-LIVE.13165946) · [Hull C mounts](https://api.star-citizen.wiki/vehicles/misc-hull-c?version=4.10.3-LIVE.13165946) · [Starfarer cockpit footage](https://www.youtube.com/watch?v=SXgUx4V2W58&t=296s)

## Player-facing checks

- The named matchup showed eight active F8C guns for the solo pilot and four active Freelancer guns solo. Adding the Freelancer's aft gunner raised its total to six.
- The Hull C showed two guns solo and four with a copilot. Adding a third person still showed four. Neither version assigned both upper turrets at once.
- The Finder withheld Hermes combat with a reason and still showed its 288 SCU. The named matchup displayed the same hold for an owned Hermes and for a stock Hermes target. Solo hauling under 5 million aUEC returned the RAFT, Freelancer MAX and Freelancer.
- All four Idris-P holds remained in validation. The named matchup displayed the existing ownership-disagreement reason for the stock Idris-P. The Liberator still modeled just its two upper remote guns for solo play.

## Preparation and reproduction

The 4.10.3 prepared bank changes from `e4f4a2adecc7b504a7c35f627dae2b631b249334b16ce75c842f13a4f6a4339b` to `72c5345013ebad211bd8f4d5c3c902795e73fa66dae5f6f0734fe32a80c677e8` with the reviewed price and equipment inputs. The server declined the prior bank and fight measure in a private copy. Preparing again is required for this review's ranked and static outputs. The historical 4.10.2 bank key and exact replay stayed the same. The review leaves the catalogue archive and stored saved-fit records in place. Recalculating a reviewed 4.10.3 fit applies the corrected ownership.

Run `python -B verification/verify_gun_ownership.py <reviewed-4.10.3-data> <historical-4.10.2-data>`. Add `--delta-receipt <original-migration-receipt>` to compare each class and mount against the original migration delta. The script creates a private 4.10.3 copy and uses the local HTTP endpoints and browser ranking code.

Run `python -B verification/verify_finder_updates.py <reviewed-4.10.3-data>` for the normal updater regression. It uses simulated candidates for the same-build description edit, a changed F8C station and the later LIVE series. The pinned release and historical bank keys are checked independently of those candidates.
