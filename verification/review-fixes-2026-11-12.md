# Outside review: first implementation pass, 12 November 2026

> Follow-up: the reviewer/owner corrected the shield HP target after this pass. Model 6 follows Erkul: all fitted generators add HP; only active ones operate. This historical report describes model 5. See [the correction and B1/B3 verification](review-followup-2026-11-12.md).

This pass implements A1, A2 and A6 from [the outside review](../plans/review-2026-11-12.md). The full review is not complete. [MASTER-PLAN](../plans/MASTER-PLAN.md) records the remaining order and the owner's decisions.

## Baseline and reproducibility

- Read the outside review in full before editing. Committed the existing tree first as `49f58f4`, then linked the review from MASTER-PLAN.
- Real local snapshot: **4.10.2-LIVE.12913470**, revision `1fc283c48f620d2e43974cb99b0dfb6ac68ddb28`, 273 listed ships and 5,597 components.
- Exporter: `octfx/ScDataDumper`, pinned revision `120a728639bdd1b06525a0f8574cb0e91d0fbf8d`. Read the local exporter implementation as well as the actual export.
- The read-only pre-change probe is `verification/review-before-2026-11-12.json` (ignored local evidence). It records each ship's old gun ports, ancestry-derived ports, fitted shields, pool limit, export totals, calculated totals and failures. Replayed `49f58f4`'s engine/validation in isolated Python modules against the same snapshot: validation accepted 264 stock fits, 260 feasible, and two Meteor references despite the 55 shield discrepancies. It had no export-total audit.
- Post-change audit: `verification/review-after-2026-11-12.json` (ignored local evidence). The snapshot itself was not modified or relabelled. Model version is now `scm-estimate-5`; saved older calculations remain archived.

## A1: guns and their controlling mounts

Reproduced the nonexistent `Weaponry.Turrets` lookup and erroneous class-name matching. Guns now inherit every ancestor's control restriction: a `false` ancestor blocks its entire subtree even if a child says `true`. No class-name match is used to decide gun ownership.

The review's proposed ancestry rule changes the export-defined controllable set on **42 ships**, rather than its approximate 49. It is insufficient by itself for pilot-seat scoring: Scorpius's remote turret is marked `true`, so that rule alone would retain all eight guns.

`IsPilotSlaveable` means **bridge-controllable** in the exporter. The real export also has top-level `RemoteTurrets` with exact mount identities. These unverified turrets are shown separately as pilot-controllable turrets, with export nominal burst totals; they remain stock and are excluded from pilot scoring, power and optimization. No assertion is made that the pilot can fire them. This includes the unverified capital-ship cases in the review.

Manual [Erkul calculator](https://erkul.games/calculator) checks on the same build established the following. These were visible UI readings, not an imported Erkul backend. Redeemer's front remote turret was explicitly labelled PILOT; its rear remote turret was not. That one positive control reference is scoped to this exact build in the model.

| Stock ship | Pilot guns now | Model pilot burst DPS | Erkul pilot burst DPS | Separate unverified remote guns |
| --- | ---: | ---: | ---: | ---: |
| Mercury Star Runner | 2 | 1,091.25 | 1,091 | 0 |
| Cutlass Black | 4 | 2,797.92 | 2,798 | 0 |
| 400i | 2 | 1,635.75 | 1,636 | 4 |
| Redeemer | 4 | 2,667.28 | 2,992 | 2 |
| Scorpius | 4 | 2,182.50 | 2,183 | 4 |
| Corsair | 8 | 7,830.54 | 7,831 | 0 |
| Avenger Titan (mixed ballistic/energy) | 3 | 2,359.50 | 2,360 | 0 |

Redeemer's pilot alpha agrees to UI precision: 2,770. Its C-788 sequence has a raw delay of **40 RPM**, whereas its exported primary-mode summary and Erkul use **50 RPM**. The model retains raw sequence timing, consistent with the review's instruction not to equate calibrated sequence DPS to summary `PilotDps`. This discrepancy is not a gun-count error or missing explosive damage. An interim chat explanation incorrectly blamed explosion damage; inspection of the ammunition/mode records disproved that, and it was corrected.

**Review correction:** the 400i was not undercounted at 1,636 pilot DPS. Erkul separates that from 2,183 remote DPS. Its combined 3,818 export `PilotDps` is not the pilot-seat figure. Several alleged large-ship undercounts have the same unverified-control issue; they must not be merged into solo scoring without evidence.

Acceptance: all **273** modeled gun-port sets, including explicitly separate controllable turrets, match loadout ancestry. The independently exported gun-class multiplicities also match for all **262 supported stock fits**. Pilot scoring sets change on 16 ships after separating unverified remotes. The six named Erkul cases have matching pilot gun ownership; Redeemer's numerical sequence discrepancy remains explicit. Ship capacitor buffs and sustained damage across the fleet are not newly validated by these burst checks.

## A2: active shields

Reproduced **55 shield-HP mismatches**, including Redeemer 63,360 versus exported 21,120. Every listed ship in this snapshot has `PowerPools.Shield.Size = 2`.

Verified the meaning in the pinned exporter's `VehicleDefinition::getShieldPoolMaxCount` and `ResourceAggregator`: the limit is a simultaneous active-item count, and the first installed shields in traversal order contribute to the exported aggregate. Applying that source rule reproduces `ShieldHp` across all 273 raw ship records. The implementation reads the limit rather than hardcoding two; zero, finite limits, and the exporter's missing/negative unlimited convention are handled.

Only those active generators contribute HP, regeneration, power, coolant demand, EM and IR. Spares remain fitted in exact saved equipment. The result and selected-build views list active and spare generators by name and port, so mixed-generator assumptions are visible. Spares are not offered as powered optimization variables.

Acceptance: supported stock shield HP matches the export on **262/262 ships**. All 262 are feasible under default automatic allocation, versus 260/264 before the corrections. Eleven unsupported stock fits retain concrete field/mode reasons, including two newly exposed modes that were previously hidden behind omitted pilot guns (Tiburon and Mauler).

With the additional **full flight power** constraint, 12 stock fits still fail explicitly: Nomad Teach, three Caterpillar variants, Prowler Utility Collector Industrial, Reliant Sen, Guardian QI Collector Industrial and 890 Jump lack sufficient allocated power; four 600i variants lack modeled cooling. These are stated constraint failures, not silent successes or an assertion about actual in-game flight.

**Unresolved source disagreement:** Erkul shows Redeemer at **63,360 HP**, with two generators regenerating and four marked as contributing pool HP only. Thus the review's inference that spare generators contribute no HP is not established gameplay fact. This pass follows the user's explicit export-total acceptance criterion (21,120), and exposes the disagreement in the UI/model documentation. A matching export is not independent proof of the shield mechanic.

## A6: activation contract

Contract 2 retains schema, coverage, replay and source-version checks and adds:

- Gun-port ancestry checks on every constructible ship, including unsupported weapon modes.
- Independent exported gun-class multiplicities, `ShieldHp` and `Power.GenerationSegments` comparisons on supported stock fits. No summary-DPS comparison for sequence weapons.
- Per-ship/per-field mismatch records and explicit infeasible/unsupported reasons.
- Rejection when any mismatch category grows; fresh installs require zero. A recorded contract-2 baseline is retained rather than overwritten by recomputing an already regressed model.
- Rejected manifests retained under staging for both public and local imports, while the active pointer remains unchanged.
- Nine applicable same-build manual-reference cases: the previous two Meteor fits, six stock pilot-count/burst cases, and Redeemer pilot-count/alpha/active-shield checks. Redeemer's burst and spare-HP disagreements are recorded rather than asserted as passing totals.

Final real-snapshot validation: **273 gun-set checks; 262 shield/power/inventory checks; zero mismatches; nine applicable reference cases pass their stated checks**. Unsupported weapons remain unsupported. The Tiburon/Mauler beam guns have no comparable positive-DPS entry in the export aggregate, so their port ownership is audited but their unsupported damage is not certified by that aggregate.

## Owner decisions and web research

- **A3:** equal average across small, medium and large reference targets will feed firepower ranking; show all three values. Recorded, not implemented in this pass.
- **B2:** capacity stays informational with an optional filter. The existing maximum-rated-capacity filter already implements that choice. A real-snapshot cargo query with one available player considered 273 ships and returned capacities up to 28; setting the optional maximum to two left 191 eligible ships and no result over two. No automatic cutoff was added.
- **B5:** one ranked list, with an optional ship-size filter. Recorded; size filter still to implement.
- In-game testing is unavailable. The owner requested web research instead; no game session is requested from the owner.

The official [CIG Alpha 4.7 notes](https://robertsspaceindustries.com/en/comm-link/Patch-Notes/21070-Star-Citizen-Alpha-47), Ships & Vehicles accordion, dated 25 March 2026, describe projectile damage gating by healthy armor, lower thresholds after damage, and weak subparts. Erkul's same-build Penetration check explicitly uses per-pellet alpha after shield mitigation, comparing separate damage tracks. This supports the proposed A3 per-projectile interpretation; a calculator's interpretation is not an in-game measurement.

No reliable primary evidence found in this pass establishes whether exported `Spread` is a full cone or half-angle, or the actual probability distribution of shots. **A4 is not verified or implemented.** The review itself acknowledged that its spread interpretation had not been measured. No numeric hit-rate curve, arbitrary scattergun penalty, time-to-kill or detection distance has been added.

The originally requested checks, now requirements for published evidence rather than tasks for the owner, are: for A3, a shield-down healthy-armor shot where individual pellets are below threshold but the complete volley exceeds it, compared with single projectiles on either side of the threshold; for A4, a measured impact footprint at known range, including its full width/height and distribution. Shield pool HP and C-788 timing also need stronger evidence before claiming gameplay agreement.

## Offline verification

Portable synthetic regressions cover inherited blocked control with identical gun classes, separately reported remotes, a different fixed gun class, mixed spare shields with extreme operating costs/emissions, source limits other than two, export mismatches despite successful exact replay, saved mismatch baselines, and failed activation retaining the active manifest.

- `python -m unittest discover -s tests -q --durations 20`: **69 passed, 1.480 seconds**. Slowest: HTTP interface 0.547 s, background workbench HTTP 0.514 s; next 0.031 s. Full timings: ignored `verification/review-offline-2026-11-12.log`.
- Touched Python files compile; changed application JavaScript passes `node --check`.
- `node tests/test_priorities.js`: 808 redistributions preserve 100%.
- `node tests/test_library.js`: save/reopen, duplication, version separation, differences, import and quota handling pass.
- Synthetic Chromium journeys pass guided search, selection, visible active-shield explanation, exact saves/reopen, duplicate, apply/undo/reset, comparison, recalculated copy, archived import, keyboard navigation and 390px mobile layout with no page errors. The temporary test copy used dated screenshot names; its initial immediate assertion raced selection loading, then was changed to wait for the selected-build element. Application code did not require a correction. Evidence: ignored `review-browser-2026-11-12.log`, `review-desktop-2026-11-12.jpg`, `review-mobile-2026-11-12.jpg`.
- Confirmed no unfinished Navigator refresh/sync before full tests and browser verification. No Navigator, payment or publication action was run.

Still open: B1 acquisition/variant roster and B3 shortlist quality come next, followed by A3/A4/A5, B4/B5 and C. All-hit scattergun bias, missing price coverage, absent missile stats and scale saturation are not fixed by this pass. Public distribution and D remain deferred until numerical accuracy and data-serving rights are established.
