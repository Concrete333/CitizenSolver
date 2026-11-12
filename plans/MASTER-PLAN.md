# CitizenSolver work

## Implemented initial version

- Pinned public-data importer, checksums and atomic snapshot activation.
- Per-port compatibility, exact build replay and provenance.
- Experimental SCM damage, endurance, power/cooling, signatures and rated flight model.
- Bounded mixed-component search, explicit constraints and multi-ship comparison.
- CLI and local JSON API; synthetic offline regression tests.
- Browser workbench and double-click Windows launcher, with progress and JSON downloads.
- Shared 100% priorities, pips/slider views, editable PvE/PvP/cargo presets and single-stat goals.
- Ship-only USD/aUEC ceilings, recorded in-game listings, crew and inferred maximum hangar-class filters, with explicit unknown/exclusion reporting.
- UEX purchase/daily-rental and FleetYards pledge/dock market cache, exact/reviewed identity matching, provenance and UI refresh. Optional unknown-purchase-price inclusion with explicit unverified budgets.
- Visible minimum gun reach and per-weapon-group damage/range/pellet breakdown, including scattergun assumptions.
- Local-client import with build provenance and raw sequence timing; same-build Meteor damage/signature calibration against erkul.
- Best-compatible / shop-listed equipment modes, exact-UUID UEX NPC reports and in-UI refresh with patch/date provenance. Ship stock is eligible for acquisition; automatic scattergun searches require the close-range opt-in.
- After-selection stealth and handling explanations: EM/IR plus effective per-axis cross-section, own radar ratings, turning, forward acceleration and braking. Explicit target-independent ranking proxies; no detection-distance claim.
- Optional selected-build component editor, per-port locks and optimization of unlocked equipment. Automatic power profiles remain separate from equipment locks.

## Review follow-up — 11 November 2026

See the [product and technical review](../verification/product-review-2026-11-11.md) for reproductions, source references and proposed sequencing. Application changes were not made during that review; the implementation below follows it.

- Completed: exact-identity display-name fallback, separate required-field validation and per-ship unsupported results. Offline individual/fleet regressions cover the reported failure.
- Completed: optional unsupported stock baseline, compatible supported initialization and preserved explicit seeds/locks. Reasons for unavailable stock comparisons reach the workbench.
- Completed: guided activity/budget/minimum-cargo entry, optional technical refinement, explained distinct shortlists, rated-capacity separation, full-flight-power operating assumption and visible model limitations.
- Completed: browser named save/reopen, exact equipment/pips and settings, duplication, applied-state undo/reset, export/import, side-by-side inspection and explicit recalculated copies with differences. Changed-part quantities, dated sellers and incomplete totals are shown separately from ship cost.
- Completed: public candidate discovery, staged exact raw-sequence joins, content-derived immutable snapshots, shared model/data validation, rollback preservation, cached automatic maintenance and visible version/coverage status. Fresh-start testing imports 145 sequence records and supports 264/273 stock fits; it preserves the public build's actual label and does not downgrade the newer local extraction.
- Completed supported first comparison: one to four saved loadouts under common duration/hit assumptions, typed damage potential, separate distortion, ammunition and timelines. Target shield facts are displayed; shield response, armor/critical parts, destruction time and detection remain unsupported.
- Verification and remaining accuracy limits: [implementation evidence](../verification/improvements-2026-11-11.md). Synthetic regressions and same-build manual references do not establish in-game combat accuracy.

## Outside review — 12 November 2026

Follow [the full outside review](review-2026-11-12.md), starting with A1 (pilot ownership), A2 (active shields) and A6 (export-total validation). The pre-fix working tree is committed as `49f58f4`. Reproduce each issue on the real 4.10.2-LIVE.12913470 snapshot before changing it, then add a portable offline regression and record the acceptance evidence.

Historical first pass (`2751914`): A1 ancestry/control separation, A2 export-compatible active shields, and A6 fleet activation checks were implemented in model 5. See [changes, reproductions and acceptance evidence](../verification/review-fixes-2026-11-12.md). All 273 gun port sets match the ancestry rule; all 262 modelable stock ships match exported shield HP, power and gun inventory. Remaining reference disagreements are explicit: Erkul counts spare shield HP, and C-788 sequence timing differs. Do not call those gameplay-verified.

Reviewer follow-up completed in model 6 / contract 3: **all fitted shields contribute HP, following Erkul; only active generators contribute regeneration and operating costs. The review's “match ShieldHp” acceptance target was wrong.** Redeemer now has 63,360 HP; export `ShieldHp` remains 21,120 and is retained as active-subset evidence. The active snapshot was re-imported with the new manifest validation and unchanged source hashes.

B1/B3 are implemented. The exact-build reviewed roster replaces ship-name exclusions, records player/variant/hidden/unresolved identities, and holds the Redeemer front-mount permission with its reference. Find a ship requires an exact recorded acquisition route (139 in-game listings plus one pledge sale on the current cache); a historical price alone is insufficient. Same-stat variants are optional, and missing identities/routes remain explicit exclusions. All 281 spaceship records are now audited: 270 supported and feasible, zero validation mismatches, 54 recorded shield-total source disagreements and nine reference cases passed. The extra eight records were previously omitted by a name pattern; they remain unresolved for recommendations. Alternatives must be within 10% of the best score and improve a selected metric or price, with numerical trades. Hauling requires positive cargo; pilot combat requires positive damage. See [follow-up changes and verification](../verification/review-followup-2026-11-12.md).

Owner decisions (12 November): A3 firepower ranking will use the equal average across small, medium and large reference targets, with all three shown. B2: remove “Players available”; keep rated capacity informational with the optional maximum-capacity filter. Implemented, including the saved request and card text. B5 stays one ranked list with an optional size filter, now implemented without changing score scales. In-game tests are unavailable: use web evidence for A3/A4. CIG confirms projectile thresholds; Erkul explicitly uses per-pellet alpha. A4 spread units/full versus half angle and the actual spread distribution remain unverified; publish no guessed hit-rate curve.

A3/A5 and the A4 default-search correction are implemented in model 7 / contract 4. See [research, real reproductions, verification and remaining unknowns](../verification/armor-weapons-2026-11-12.md). Firepower uses the equal mean of three data-selected healthy-armor references. All three appear on cards; missiles/torpedoes/bombs have separate one-round and carried-payload figures. Scatterguns require the optional close-range assumption for automatic replacements. A4 numeric dispersion remains open: no verified angle convention/distribution was found, so no hit-rate curve is published. The reviewed acquisition roster needs a new review on other builds, and unresolved special editions need route evidence. A3 covers pure impact damage with shields down; explosive/mixed damage, equality boundaries, weak points, shields and armor wear remain unresolved. A5 multi-missile launch limits/control permissions and cluster effects remain unresolved. D waits until the numbers are trusted. No target questions in the first step, no time-to-kill and no detection distances.

B4/B5 are implemented; see [real reproductions, source corrections and acceptance evidence](../verification/prices-size-2026-11-12.md). The refreshed real cache has 139 purchase prices and 38 daily rentals, versus 139 and zero. UEX's exact/reviewed identities provide in-game quotes; FleetYards retains pledge/dock references and a labeled purchase fallback. Unknown purchase prices have an exclusion count and optional inclusion with an unverified-budget warning, while B1 acquisition routes and known ceilings remain enforced. The review's token-registration requirement was wrong for these public read endpoints. UEX still has no purchase reports for the cited Aurora Mk I/Hornet Mk I/Super Hornet gaps. Ship-size filtering is optional (S1–2 / S3–4 / S5–6), with one descending-score list and unchanged scales. Large-hull score tuning remains open, rather than being implicitly solved by grouping. Eight new regressions bring the offline suite to 92 passing tests. Next in review order: C; D remains deferred.

## Next

1. Extend the [same-build Meteor calibration](../verification/meteor-erkul-12913470.md) to other stock and changed fits, then compare against measured game behavior. The sequence, low-power capacitor, weapon/plant EM and coolant discrepancies are resolved for the two tested Meteor builds. Ship capacitor buffs/pools, flight curves, transient heat and component modifiers still need broader validation.
2. Extend the implemented **post-selection comparison** (owner, 11 November) to verified weapon-versus-defense response, then verified reference-target damage in both directions. Do not add time-to-kill or detection distances. Never add target conditions to the initial ship-selection workflow. First validate hit/dispersion, armor/penetration, shield recovery, destruction criteria and the receiver/signature model. Keep distortion separate from hull damage. The current reach filter is a capability constraint, not a target simulation.
3. Validate transient stealth states and flight/pip/boost curves against game measurements. Current ratings and signature proxies are explicit estimates. Extend shop freshness evidence and eventually owned-inventory substitution; do not require an inventory setup to get the first recommendation. Crafted-quality data remains unknown.
4. Add natural-language requests translated into visible, editable goals and constraints. Never let generated text supply uncomputed stats.
5. Refine the existing UI and deploy the free tool on concrete-foundry.com. Confirm data-serving rights and attribution first; use a production service adapter, not the local development server.
6. Validate hangar/spawn fit, especially deployed cargo ships; expand exact market matches and distinguish current purchase availability from the implemented dated component costs. Keep unknown distinct from unavailable.
7. Tune priority curves with player feedback; implement mining/salvage/hauling loop objectives only when their actual inputs are available. Add loading access, container sizes, fuel, travel time and operating costs rather than treating cargo SCU as profit or ore capacity.

The initial engine can already search all imported ships supported by its model, but validation begins with the Meteor and medium fighters. Unsupported ships/components remain explicitly reported.

Remaining distribution work includes public serving rights, production hosting, runtime packaging and link-based sharing. Browser saves and JSON transfer are implemented. Complete live acquisition economics, required crew/solo practicality and in-game validation remain open. Public deployment is outside this task.
