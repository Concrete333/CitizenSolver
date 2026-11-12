# Reviewer follow-up: shields, ship list and alternatives

Implemented after reviewed commit `2751914`, on the real **4.10.2-LIVE.12913470** extraction. Model **scm-estimate-6**, validation contract **3**. The owner chose to remove “Players available” and retain the optional rated-capacity filter.

## Reproductions before changes

- Redeemer: 21,120 HP from two active generators. Six fitted FullStops total 63,360 HP, matching the manual same-build Erkul reference in the earlier report. Four spares should add HP without operating.
- Real guided cargo-only search: Hull C, then P-52 Merlin with **0 SCU**, selected for price.
- Real guided pilot combat search (65% firepower, 25% shields, 10% handling, shop equipment, full flight power, quick): Centaurus, Prowler and Idris-P. Prowler's score was **18.6% below the best**, and signature was not weighted. Idris-P had a historical pledge price but no recorded current acquisition route.
- The existing 273-entry list admitted the review's mission/non-player copies and unresolved variants. Its name-pattern filter also silently omitted eight spaceship records.

Local ignored evidence: `review-followup-before-2026-11-12.json`. These reproductions used the existing model before code changes, not substituted synthetic totals.

## Changes and acceptance

**Shields.** All fitted generators add HP. Only the active generators contribute recharge, power, cooling and signatures. Activation order and pool limit remain data-driven. Spares remain stock; changing the active pair or optimizing spare replacements is not implemented. The UI and model assumptions state the rule; archived builds retain their original calculation and are not relabeled with the new rule.

Validation now checks two distinct quantities: modeled fitted HP against the independent sum of fitted component health, and the active subset against exported `ShieldHp`. The manifest separately lists source-total disagreements. Power and pilot/controllable gun inventories remain activation checks; newly growing validation failures still reject activation and preserve the active pointer.

Redeemer now has **63,360 HP**, two active generators and four spares. Compared with the pre-change real result, **every other metric, the power allocation/bounds and cooling are identical**. Offline regressions cover a different spare with extreme HP, power, coolant and emissions; active limits 0/1/2/3/unlimited; active replacement HP; rejection of incorrect fitted totals; and preservation of rejected candidate manifests.

**B1.** `citizensolver/ship_roster.json` records exact IDs and evidence for this build: 172 player identities, 77 variants, 10 hidden copies and 22 unresolved identities. Explicit family mappings compare exported hull facts, slot sizes and supported fitted-component physics; runtime selection does not infer a family or permission from a name suffix. Unknowns stay unknown. The old ship-name exclusion regex is removed. All 281 `IsSpaceship` records can be inspected/evaluated; the recommendation filter applies separately.

Find a ship requires both a reviewed player/variant identity and an exact acquisition record: an in-game listing with a positive price, or an on-sale pledge with a positive price. A historical pledge price is insufficient. Hidden copies stay excluded even if a market identity exists. Variants never inherit their base's price or acquisition route. Same-stat variants are omitted by default; Refine can include them. Improve my ship keeps exact owned/archived choices available.

The current FleetYards cache (downloaded **2026-11-11 14:16:25 UTC**) yields **140** eligible identities: 139 recorded in-game purchases and one recorded pledge sale. There are 109 without a qualifying route, 22 unresolved identities and 10 hidden copies. These are dated records, not a live stock guarantee; the unresolved and missing-route lists are shown in exclusions. Other game builds require their own identity review before Find a ship can recommend them.

Redeemer's `hardpoint_turret_remote_front` pilot-control annotation and same-build Erkul evidence now live in this reviewed list. `engine.py` contains no Redeemer class/port exception. A regression verifies annotation use and prevents carrying the real-build permission to another build.

**B2/B3.** “Players available” is removed from the entry form, new requests, validation and card explanations. Rated capacity remains informational with an optional maximum filter under Refine. Existing preference archives containing the removed field still load.

Alternatives must be within **10% of the best preference score** and improve a weighted/selected metric or the compared ship price by more than 10%. The displayed trade lists percentage and absolute changes against the best result. This proximity rule handles negative scores too. Identical outcomes at different prices remain comparable. Lists can contain fewer than three results; no distant filler is added. Hauling requires positive known cargo capacity; pilot combat requires positive nominal pilot damage even with custom weights. The cargo preset also updates the activity selector, keeping that eligibility rule consistent with the visible choice.

Offline regressions exercise exact identity/route requirements, historical prices, hidden copies, same-stat variants, no inherited prices, unreviewed IDs including legacy name patterns, Improve my ship, optional capacity, zero-cargo/zero-damage exclusion, score proximity, unweighted extremes, cheaper equivalent outcomes, and numerical trade text.

## Real-snapshot results and re-import

The same cargo-only search now returns **Hull C, 4,608 SCU**, without a zero-cargo alternative. The actual hauling priority mix returns Hull C and Caterpillar (**576 SCU**); Caterpillar is 9.7% below the best score and its much lower cargo capacity is explicitly shown.

The pilot-combat search returns Centaurus (**11,947 nominal engagement DPS**), Hull C (**5,332**) and Constellation Aquila (**5,177**). Alternatives are 8.2% and 9.6% below the best score and improve weighted shields/handling; no unweighted signature or regeneration extreme is selected. Every result has a recorded acquisition route and positive pilot damage. Combat quick search took about **16 seconds** on this PC. These remain all-hit model outputs, not combat recommendations validated in game.

Re-imported through `import_local` from `data/export-12913470`, the installed LIVE `build_manifest.id`, and `data/game-12913470/Data/Game2.dcb`, with ScDataDumper revision `120a728639bdd1b06525a0f8574cb0e91d0fbf8d`. The active and snapshot manifests now contain model 6, contract 3 and the full validation record (checked **2026-11-12 12:28:52 UTC**). Snapshot revision **`1fc283c48f620d2e43974cb99b0dfb6ac68ddb28`**, standardized file hashes and database hash are unchanged. The previous manifest is preserved.

- **281** gun-port inventories checked; **270** supported stock fits, all feasible at default allocation; 11 unsupported fits retain their reasons. Of the original 273 listed ships, 262 remain supported and feasible. The extra eight are audited export records, not newly recommended ships.
- **Zero** fitted-HP, active-subset HP, power or gun-inventory validation mismatches.
- **54** supported ships retain the documented fitted-versus-export shield-total disagreement.
- **Nine** applicable same-build Erkul reference cases passed, including Redeemer fitted HP.
- **75 offline Python tests passed** in 1.480 seconds. Priority-budget and build-library JavaScript checks passed; JavaScript syntax checks passed.
- Browser journey passed: guided search, optional capacity and variant request fields, exact save/reopen, preferences, duplicate, apply/undo/reset, comparison, recalculated copy, archived import, keyboard navigation and 390px mobile. Mobile screenshot inspected. The obsolete crew input is absent. Initial test-harness failures (an ambiguous locator and omitted synthetic market injection) were corrected; the final journey passes.

Ignored local evidence: `review-followup-after-2026-11-12.json`, `review-followup-offline-2026-11-12.log`, and `review-followup-{desktop,mobile}-2026-11-12.jpg`. Git tracks this report and the portable regressions, not game exports.

## What was wrong and what remains open

**The outside review's A2/A6 “stock shield HP must match ShieldHp” target was wrong.** Model 5 met that target but disagreed with Erkul on fitted HP. This pass follows the owner/reviewer correction, preserving the discrepancy rather than hiding it. The first-pass report also documents the earlier gun-count/control and C-788 interpretation corrections; it remains historical evidence.

B3 now meets its stated nonzero/proximity/weighted-trade criteria, but it does **not** cure the B5 scale problem: large ships and haulers can still score strongly in pilot combat, and the saturated cargo utility can put a much smaller hauler within 10% of the best score. The numerical trade makes that visible. B5 remains one ranked list with an optional size filter, per the owner; that filter and score-scale work are still pending.

Next: A3 equal-average firepower against small/medium/large reference targets; A4 verified spread/hit modeling; A5 separate missile salvo reporting; B4 richer acquisition prices; remaining B5 and C. No in-game tests are available. The existing web evidence and unresolved A3/A4 mechanics are recorded in the earlier report; do not invent spread units or penetration behavior. C-788 timing, ship capacitor buffs and unverified remote-control permissions remain open. No target questions were added to step one; no time-to-kill or detection distances were implemented. No live server was restarted and nothing was deployed.
