# CitizenSolver refactor plan

12 December 2026 · Implemented locally · [Verification and open gameplay checks](../verification/refactor-2026-12-12.md) · [Master plan](MASTER-PLAN.md) · [Audit](../verification/recommendation-audit-2026-12-12.md) · [Experiments](../verification/decision-model-2026-12-12.md)

**Give the player an ordered list of ships that can do the job, explain why each is there, and open the exact configuration that earned its place.** Whether the player owns the ship, borrows it or saves up for it, its capabilities stay the same.

Replace the guided recommendation and shortlist logic end to end. Keep the catalogue, equipment calculations, exact build replay and existing local and static delivery. The first release should make ranking predictable without waiting for a new combat simulator, more questionnaire answers or a full rebuild of the equipment bank.

**Stages** · [Protect the facts](#1-lock-down-the-ranking-contract-and-restore-the-missing-facts--small) → [Replace the list builder](#2-replace-the-guided-list-builder--medium--first-player-visible-release) → [Unify configurations](#3-make-a-ship-mean-the-same-thing-on-every-screen--medium) → [Reduce search work](#4-spend-computation-where-it-can-change-the-recommendation--medium) → [Validate against play](#5-improve-the-evidence-and-remove-redundant-paths--ongoing) → [Release checks](#release-checks)

## What the player sees

1. **Choose the job and crew.** Keep the existing activities, occasional solo use, useful jobs for friends, and what must fit aboard. Only ask about a particular load, target or solo workflow when it changes suitability. Keep the blank-form prompt. Remove spending questions from the guided path.
2. **Read one ranked list.** Each row shows its rank, ship, equipment basis, decisive job measure and one consequential limitation. Show the first few immediately and continue in exactly the same order. Remove the reserved “other choice” and “cheaper start” slots. Keep Compare for up to three selections. A specialist search offers a ranked list per requested job, with the same qualifying ship allowed to lead both.
3. **Narrow the results if desired.** Put optional ship price and acquisition filters next to the list. Show recorded prices and availability in details. Remove money left, suggested budget increases and advice about reserving credits. A filter that hides everything offers **Clear filters** and explains what was hidden. A job with no complete match says so and shows clearly labeled near matches or unknowns separately.
4. **Inspect or improve one ship.** Open the exact rated setup. Show how each proposed part changes the intended result, what it gives up, and any purchase information in the existing equipment view. Keep the owner's explicit parts limit, locks and owned inventory there. Finder never plans an all-in purchase or chooses a ship because an upgrade is cheaper.

### The rule that catches the one-credit failure

For the same job, crew, equipment policy and data revision, **filtering the complete ordered list must produce exactly the same ships in exactly the same order as requesting that filter up front**. This applies to the whole list, including results beyond the first screen.

```text
assessed = assess(reviewed ships, job, crew, equipment policy)
ranked   = order(complete matches, job criteria)
visible  = filter(ranked, selected price and availability filters)
screen   = first page of visible, followed by the rest in order
```

A newly visible better ship can take first place. Existing ships keep their relative order, equipment, measured performance and reasons. Visible positions may renumber. A hull's seller, quoted price or currency has no effect on its suitability. The order of activity clicks has no effect either. A material change to the job, configured gear, crew or underlying game data can.

The [one-credit case](../verification/recommendation-audit-2026-12-12.md#f15--medium--adding-a-worse-choice-changes-the-combined-winner) becomes a permanent test. At 4,535,999 and 4,536,000 aUEC, the L-22 Alpha Wolf crosses the filter. Meteor and Sabre must stay in the same order. The test deliberately avoids hard-coding the winner. Choosing the quieter approach can favor Sabre. Prioritizing armed output can favor Meteor. The active sort must make the difference obvious.

A second regression covers the ordinary shortlist. Use four otherwise identical solo ships A through D with decreasing output of 2,000, 1,500, 1,000 and 300 DPS, priced at 1,000, 750, 600 and 400 aUEC. The current featured slots can show **A, B, D, C** and then **B, C, D** at a cap of 750. The correct orders are **A, B, C, D** and **B, C, D**. C and D must keep their places relative to each other even when A disappears.

## How to earn a rank

### Establish feasibility once

Let Python publish ship facts and measured configurations. Let the shared browser code apply the player’s requirements, rank and filter. Use one assessment for each exact hull and configuration. Carry its variant and module, installed parts by port, occupied stations, power states, game and model revisions, job measurements and reasons through every screen. Extend the current stock and saved-build records where a field is missing. Avoid copying equipment lists into every result row.

- **Meets the request.** Every must-have is supported by evidence. Four aboard and four simultaneous jobs are different checks. Verify the requested solo fallback independently. One documented load must cover all requested craft together. A working turret, a passenger seat and a bunk each count for their own purpose.
- **Partial or incompatible.** Name the missing capability. Never promote a single-seater for four people or a hauling-only ship as a full hauling and exploration match. An impossible hard requirement stays out of the ranked list. Offer partial results only with an explicit explanation of what the player would have to relax.
- **Unverified.** Missing or contradictory evidence gets a specific reason. A held turret affects the combat assessment. It need not hide known cargo capacity. Keep incomplete comparisons outside the numbered results for that measure. Never substitute zero for missing facts.
- **Acquisition is separate.** Preserve reviewed identity, variant, flyability and safety holds. Split the existing acquisition check from identity review. A missing quote alone cannot invalidate a reviewed, independently flyable ship. Preserve unreviewed and non-player exclusions. An explicit in-game purchase filter requires a recorded listing with a usable price. A pledge sale filter requires sale evidence. Unknown prices cannot satisfy a strict ceiling.

### Use the job's own measures

The following are proposed starting rules to check against the frozen player cases. Each comparison uses fixed facts about that candidate. No field uses the cheapest ship, maximum score, position or number of ships in the current results. A role label helps describe a ship. Direct evidence of a capability takes precedence over a role label.

| Goal | First useful ordering | Explain or verify separately |
|---|---|---|
| Hauling | Required crate, grid and destination compatibility, then usable load per trip. If a fixed load fits in one trip, prioritize evidenced loading access over unused SCU. | Tractor, external racks, manual work and route restrictions. Only compare cycle time or profit with adequate inputs. |
| Mining and salvage | Correct operation and staffed tools. For solo use prefer direct pilot operation, then feasible seat changes. For working crews compare simultaneous usable stations. | Distinguish ore pods, scraping, structural recovery, storage and box handling. Unknown throughput stays unknown. |
| Exploration | For living aboard, verified sleeping places for the intended crew, then usable travel range. A required leg or cargo minimum is binding. | Access, refueling and independence. Short-trip candidates remain visible for players who skip overnight use. |
| Ground and rescue | Check the requested capability such as a carried vehicle, crew deployment or treatment. Compare verified places or facilities relevant to that operation. | Distinguish onboard facilities from dependence on a carried craft. |
| Racing | Use the recorded speed measure with its flight mode until comparable course results exist. | Handling and braking are supporting facts. Avoid a fastest-lap claim. |
| General use | Prefer demonstrated everyday functions that the stated crew can operate, such as carrying a load, transporting a vehicle and pilot-controlled combat. Count each function once. | Show access, hangar and claim friction. Excess capacity in one job should not count as extra jobs. |
| Combat | Order by staffed output against a clearly named reference with the selected duration. If a target is explicitly selected and comparable results exist, use that same target for all contenders. | State range, assumed hits, burst, endurance and defenses. An unmodeled specialist or a zero on one reference can still be useful elsewhere. Never imply a duel win from outgoing damage. |
| Stealth | Compare passive contact estimates against the same receiver in a defined power state. Require feasible return to the requested operating state when another activity is selected. | Show the armed result on those exact parts. Missing cross-section and passive EM/IR evidence are distinct issues. |

### Combine goals without hiding a preference

- **One job.** Sort by the job's stated measures in order. Give equivalent results a shared rank. Use a stable hull ID for display within a tie, never a price, a manufacturer preference or an undocumented fraction of a second.
- **One ship for several jobs.** Require one configuration that satisfies every job. Use a visible **Rank by** switch between the selected jobs. Each position of the switch orders the same full matches on that job's own measures. Default to the first selected job in the form's fixed display order and make that choice visible. For example, “Ships that fight and haul · Ranked by combat output” can switch to “Ranked by cargo capacity”. Never infer importance from click order. Changing the sort should not require a new search. This deliberately avoids inventing an exchange rate between SCU, DPS and detection distance.
- **Best tool for each job.** Run each job's normal ordering independently. Keep common crew and carry constraints. Do not suppress a winner just because it appears on another list.

**Example using [three audited stock ships](../verification/decision-model-2026-12-12.md#what-the-same-approach-does-outside-combat).** Among Freelancer, C1 Spirit and Freelancer MAX, a solo request for at least 64 SCU with combat as the priority puts Freelancer and C1 level at about 855 medium-reference DPS, ahead of MAX at 611. Selecting maximum capacity puts MAX first at 120 SCU. Requiring 100 SCU leaves MAX alone. A price change cannot reverse the remaining pairs. These positions apply only to this three-ship example.

## Implementation sequence

Work in independently reviewable changes. Keep the current application usable throughout. Record the before and after for each stage against the same snapshot. The numbers in brackets refer to the [Finder](../verification/recommendation-audit-2026-12-12.md), [equipment](../verification/equipment-audit-2026-12-12.md) and [combat](../verification/combat-audit-2026-12-12.md) findings.

### 1. Lock down the ranking contract and restore the missing facts · Small

- Freeze the 12 December evidence, including the one-credit pair, all 972 activity reversals, stale Compare state, quiet-to-armed failures and the two carrier exports. Record full orders and reasons as well as the first screen. Separate historical reproductions from future pass conditions. Preserve the original audit as dated evidence.
- Review the exact cosmetic export difference and restore the verified equivalent facts. Add a warning when supported loads suddenly disappear. A real change to a bay, module or station still requires review of that evidence. Fix the Terrapin bed count. [Catalogue](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/catalogue.py#L82) · [Facts](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/ship_facts.py#L326) · [Update verification](../verification/verify_finder_updates.py) · F1, F5.
- Establish the timing and transfer baseline on the same machine for first list, repeat list, price filter, opening a ship, local quick upgrade and bank preparation. Separate cold startup from a warm browser.

**Done when** the failed behaviors have compact repeatable examples, the paired cosmetic control restores the 31 recorded simultaneous-load combinations on the pinned data, and the changed-geometry control still withholds unsupported facts. Use real ship names for regression examples and never as ranking exceptions.

### 2. Replace the guided list builder · Medium · First player-visible release

- Both local and static Finder enter [rankStock](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/finder.js#L76). Use one guided ordering function in [session.js](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L170). Reuse candidate evaluation from [ranking.js](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/ranking.js#L153). Request all relevant rows without ship prices or a shortlist limit. Remove the extra guided shortlist work when the caller consumes the full ordering. Never start from only the returned cards.
- Replace first-click precedence, best position across lists, catalogue price sorting, percentile blending, curated alternatives and recursive budget suggestions with the rules above. Assess candidates independently, sort once per requested ordering, filter the ordered rows, then split for display. Populate existing `results` and `remaining` from adjacent slices during migration.
- Make [stock generation](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/precompute.py#L287) and [roster checks](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/ship_roster.py#L92) emit the facts required to assess the reviewed roster before applying market visibility. Preserve actual evidence holds. Retain seller requirements for an explicitly shop-only **equipment** search. A missing seller for a part cannot affect a stock ship's standing.
- In [finder.js](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/finder.js), [ship-ui.js](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/ship-ui.js#L449) and [comparison.js](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/comparison.js#L12), render the same measurements and limitations that produced the order. Generate any cross-ship comparisons from the visible rows only. Re-adding a hull refreshes its crew and configuration. Preserve separately saved builds. Interpret an old guided ceiling only as a result filter. A ceiling alone is no longer an activity. Update onboarding, help, keyboard and mobile flows together.
- Keep ordinary desktop custom searches and Advanced controls separate. Where the [workbench](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/workbench.py#L314) or browser exposes a single-job guided route, require the same order on the same candidates or retire the redundant route after checking callers. Do not silently change a public API's scope.

**Done when** all price and order invariants below pass from both delivery modes. The list remains useful with no market quotes. A strict filter still hides unverified purchases. A failed crew, carry or same-equipment check cannot occupy a numbered place. Include the stock quiet-to-armed check from stage 3 in this release. Leave unverified combinations outside the numbered list. F2–F4, F6, F7, F9–F12, F14–F16.

### 3. Make a ship mean the same thing on every screen · Medium

- **Start with stock across the list.** For a quiet approach use the stock components in quiet mode. For combat plus Stealth, check the return to armed power on those same components. When both states cannot be established, explain why. Preserve the existing quiet upgrade as a separately labeled option after selection. Never blend an optimized quiet state with a different stock armed fit.
- Use one station assignment for [fitted combat](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/fitted_combat.py#L14), [named comparisons](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/named_fight.py#L202), cards and saved replay. Show staffed stations separately from capacity and state the modeled gunner limit. Distinguish pilot-operated tools from seat changes, simultaneous jobs and activities supplied by a carried craft.
- Enforce the same locks, flight-power and feasibility checks on retained and newly generated builds. Every change shows its effect against the actual starting fit at the same crew, duration, target and assumptions. If power is the reason for a difference, say so. Preserve old saves and create a separate migrated copy where needed.
- Only add a whole-list fitted mode once the same search policy and comparable results exist across eligible ships. Show missing coverage explicitly. A finite bank can identify the best result found among its candidates. It cannot establish an optimal build for every ship.

**Done when** Freelancer replays four pilot guns or six with a gunner throughout, matching stock Super Hornet columns share stations, full-flight Titan cannot retain one of four pips, and Guardian MX never gets a confirmed combination from a failed transition. F4, F6–F8, F13, E01, C01, C06.

### 4. Spend computation where it can change the recommendation · Medium

- Keep compact stock measurements and crew variants precomputed. Load equipment details on selection. Reuse an assessment for price-only edits. Refresh quotes independently of performance. A change to the set of sold parts invalidates only affected shop searches. Keep the existing revision, model, evidence and equipment identities accurate. Invalidate only affected records where safe.
- In [optimizer.py](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/optimizer.py#L154), start with the applied fit, evaluate changes relevant to the chosen goal, and extend into supporting systems when an interaction can improve the result or restore feasibility. Begin with the [shield-only experiment](../verification/audit_shield_choices.py). Its safe upper bound cut 2,448 general engine calls to 15 on five ships for the same HP and price. This is a narrow result. Check larger and power-constrained cases and retain the broader path for coupled goals.
- Preserve distinct useful alternatives in [precomputation](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/precompute.py#L366). Show the gain and loss against the same baseline. At 10,000 HP, a Cutlass Black owner can reasonably prefer 1,900 or 2,200 HP/s of recharge depending on the extra cost. Explain quote age, missing sellers, duplicate component names and any damage floor. Test feasible neighboring power allocations before enlarging the general search.
- Keep the small, medium and large combat estimates available for browsing. A zero against medium armor is a measured result on that reference. It cannot disqualify a ship from every kind of combat. Compute optional named matchups on demand. When a named target drives a whole ranking, compare every eligible contender under the same conditions or clearly restrict the claim to the ships actually compared. A reference top-three cut can discard the best ship against that target. Avoid preparing every possible opponent pairing.

**Done when** the isolated shield search matches the exhaustive small controls, a broader method remains available where the shortcut is unsafe, and cold stock results work while upgrades are being prepared. Measure latency, memory, transfer, preparation time and missed useful fits. A reduction in engine calls alone is insufficient. E02–E08, C02, C04.

### 5. Improve the evidence and remove redundant paths · Ongoing

Use the [gameplay evidence](../verification/gameplay-evidence-2026-12-12.md) to choose cases where the recommendation actually changes. Start with the Firebird upgrade against Gladius, contact during a quiet-to-armed transition, a fixed 64-SCU trip and a solo versus staffed industrial job. Record patch, exact setup, crew, task, conditions and uncertainty. Prefer matched published or measured evidence. Leave unsupported outcomes unknown. Avoid introducing a pilot-skill simulation.

Keep the named calculation, outgoing timeline and historical duel/contract ratings clearly separated. Correct the two-winner and survival-count defects if those legacy routes remain supported. Otherwise retire them after checking the CLI, API, saved records and tests. Keep them out of Finder. Remove superseded pickers and duplicate explanations as soon as their replacements pass. Update [model documentation](../docs/model.md), [API](../docs/api.md) and [README](../README.md) alongside each user-visible change. C03–C05, F14, F16.

## Release checks

| Check | Required result |
|---|---|
| Price independence | For every tested cap, compare the complete ordered IDs and fit identities against the uncapped list filtered afterward. Test zero, exact price, one below and one above, missing quotes, a sale withdrawal, currency switches, and all quotes removed. Restore the filter and recover the original order. A price-only change triggers **zero** fit evaluations. |
| Consistency | Reverse activities across all 972 cases. Require the same order and match classifications, including the same default sort for each combination. Shuffle catalogue input and add a worse candidate. Incumbent order and equivalent ties survive. No reserved slots for lower prices. |
| Completeness | A four-person racer cannot be a single-seater. Allowing passengers cannot remove a valid crew. All required craft share one verified load. Keep zero complete matches distinct from zero displayed matches. Test blank, carry-only and previously saved price-only sessions. |
| Configuration | Compare exact hull, module, ports, pips, crew and outcome through list, details, editor, save, reopen and named target. Explicitly test identical equipment with changed power, changed crew and unsupported targets. Preserve historical saves and holds. |
| Player usefulness | Freeze independent expected capabilities and acceptable alternatives before reading the new rankings. Compare top result, first three, missed valid ships and size of the leading tie group against the baseline. Inspect every unexplained regression. A list dominated by ties needs a better job measure before release. |
| Delivery and speed | Compare the same stock rows across cold local, prepared local and static export. Check desktop, keyboard and 390 px journeys. Record median and 95th percentile under the same conditions. Aim for the project's earlier warm targets of roughly 100 ms for the list and 1 s for a quick upgrade. Test more than 50 matches, expand and filter the list, then verify Choose and Compare still use the correct row. Record new baselines before treating targets as commitments. No fleet solve or full bank download on the first screen. |

Extend [session tests](../tests/test_session.js), [ranking tests](../tests/test_ranking.js), [browser checks](../tests/test_browser.js), [local/static replay](../verification/verify_fitted_finder.py) and the [audit matrix](../verification/audit_finder.js). Replace assertions that explicitly demand retired cheaper-card, budget-recovery or percentile behavior with the stronger ordered-list checks. Keep unrelated coverage. Run the offline Python and JavaScript suites and the real-data journeys after each affected change. Use disposable data copies. Compare old and new results before switching the guided entry point, and keep each stage independently reversible.

**Original first implementation task.** Start with the one-credit and four-ship ordering regressions, the paired carrier control, and the complete-list/visible-list separation. Demonstrate one real cargo search and one combat plus Stealth search locally and statically before extending the new ordering across the other activities. No deployment or production migration is part of this plan.
