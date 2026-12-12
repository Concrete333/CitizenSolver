# Equipment recommendation audit · 12 December 2026

CitizenSolver priced exact shield quantities and retained owned parts under a zero budget. Two defects can change a purchase decision. A saved starting fit can bypass a checked flight-power requirement, and the ready-made Cutlass Black fit costs 120,000 aUEC for shield strength a fresh search finds for 29,992 aUEC. Other findings affect how a player interprets a stealth percentage, an empty search or a parts bill.

## Scope and replay

Run from the repository with Python and Node already installed.

    python -B verification/audit_equipment.py data

The installed catalogue was **4.10.3-LIVE.13165946**, revision **a405006add7689986886fe85e70b96b812eee112**, model **scm-estimate-11**, with equipment quotes downloaded **10 December 2026 at 22:54 UTC**. The ready-made generation was **92f4c50c7e6c0c2e4593608a56aa31762658a702edac22ebc531d209ed201969**. The audit ran 175 workbench requests with 35,244 candidate evaluations, yielding 152 builds across 144 requests. Six cases exercised the browser ranking and hydration of installed ready-made candidates in Node. The replay also exercised the actual optional-upgrade card and shopping-list renderers.

The catalogue loaded 332 ship records. Cases cover all 14 optimizer objectives in stock mode on eight ships, the three availability modes, seven custom weight splits, one to three people for fitted gun damage, 1 to 3,600 second search durations, exact locks and starting fits, and budget boundaries. Hard limits tested include shields, damage, pitch, yaw, reach, projectile speed, EM and IR. The equipment replay reads installed data and prices directly. The quote substitutions were in memory. Its assertions record observed behavior for auditing and need review when a defect is fixed. Live seller inventory, fitting in-game and measured performance need independent verification. [Repeatable audit](audit_equipment.py)

### From controls to results

- **Find a ship** sends guided answers to the stock ranker. The Stealth activity uses a separate quiet fit with potentially purchased parts. The ship budget covers the hull. The quiet fit uses passive EM/IR, guns off, engines and radar online, a powered shield, and cooling below 100%. The player can open a result to inspect its receiver distances and equipment. [Finder request and rank route](../citizensolver/static/finder.js#L46) · [Quiet-fit calculation](../citizensolver/stealth_finder.py#L7)
- **Improve your ship** sends one hull, the goal, parts mode, fit limits, search depth and optional parts budget. It starts from stock unless the player declares a starting fit. “Find the best for the rest” also submits locks and proposed swaps. “Use these parts” evaluates an exact fit under a chosen allocation or explicit pips. A manual fit can be feasible while failing the separate search limits. [Workbench submit](../citizensolver/static/app.js#L270) · [Editor submit](../citizensolver/static/editor.js#L325) · [API dispatch](../citizensolver/server.py#L155)
- **Advanced search** ranks a ship or class by an objective or custom mix. Class filtering applies role, size, seats, price ceilings, hangar and market availability before comparing fits. These price ceilings cover the hull. The owner view controls the parts ceiling. Cargo, hull and armor priorities usually do not affect equipment choice for a fixed hull. [Controls](../citizensolver/static/index.html#L58) · [Workbench filters](../citizensolver/workbench.py#L162) · [Objective definitions](../docs/model.md#objective-meanings)
- The local optimizer tests compatible parts across three policies, filters feasibility, requirements and parts cost, then ranks eligible fits. Parts prices are the lowest usable NPC quotes tied to the exact item UUID. Owned quantities offset the shopping list. A cap excludes unpriced purchases and accepts a fully priced basket at the exact ceiling. Hosted search reranks saved candidates and hands off budgets, declared fits and live edits to the desktop. [Optimizer](../citizensolver/optimizer.py#L154) · [Quote and shopping logic](../citizensolver/equipment.py#L71) · [Hosted handoff](../citizensolver/static/app.js#L309)

The Titan shield budget boundary is worth preserving. Recorded quotes leave 4,320 HP at 14,999 aUEC, buy one shield for 5,160 HP at 15,000, and buy two for 6,000 HP at 30,000. Starting with one fitted and locked Rhada, the second shield costs exactly one quoted unit. A zero budget excludes an unpriced locked Gladius blade. E03 shows how the Titan result changes when the quotes are restricted to the catalogue patch.

## Findings

### E01 · High · Confirmed implementation bug · A retained fit violates full flight power

- **Reproduce.** On desktop, open the Avenger Titan's standard parts. Under **Change parts**, set power by hand. Leave the other power settings and set the flight controller to 1 pip, apply, and choose **I have these parts fitted**. Select **Hardest to spot**, **Standard parts only**, a 0 parts budget, and **Keep full power for flying**. Select **Find upgrades**. The replay supplies the same ordinary 1-pip starting allocation.
- **Expected.** Every recommendation has four flight-controller pips. Keep the player's actual power settings in the comparison baseline.
- **Actual.** The 0 aUEC result retains 1 of 4 flight-controller pips. Its operating assumptions explicitly state that full flight-controller pips were required.
- **Cause and smallest change.** Explicit-pip evaluation checks power feasibility. The optimizer inserts that starting evaluation into the candidate pool without checking the additional full-flight requirement. Apply that eligibility predicate to the retained fit as well as generated candidates. [Power checks](../citizensolver/engine.py#L452) · [Starting candidate insertion](../citizensolver/optimizer.py#L342) · [Result assumptions](../citizensolver/workbench.py#L84)

### E02 · Medium · Mathematical model limitation · Three power policies miss a feasible Gladius fit

- **Reproduce.** Select Gladius, **Hardest to spot**, **Standard parts only**, **Keep full power for flying**, 0% damage retention, at least 340 damage per second and at most 11,100 power signature. Select **Find upgrades**. For the manual check, take the ordinary low-signature allocation with flight at 4 pips and change shared weapon power from 1 to 2 without changing other pips or parts.
- **Expected.** The manual fit qualifies under the model. An empty bounded search should explain which allocations it tested.
- **Actual.** None of the three automatic profiles qualifies. The same model accepts the two-pip build with **386.75** DPS, **11,026.16** EM, full flight and cooling headroom. The empty result says no modeled feasible build meets the limits and mentions scattergun policy even with standard guns.
- **Cause and smallest change.** The beam searches equipment with three fixed allocations. A deeper parts search uses those same profiles. Say which allocations were tried and point to manual power. In a follow-up, try adjacent weapon pip values on leading candidates when the request combines emissions and damage limits. [Three-policy search](../citizensolver/optimizer.py#L241) · [Allocator](../citizensolver/engine.py#L412) · [Search guarantees](../docs/model.md#search-guarantees)

### E03 · Medium · Quote coverage and budget explanation · Older prices qualify a Titan basket

- **Reproduce.** On the desktop Titan, select **Strongest shields**, **Parts sold in game**, full flight and a **30,000 aUEC** budget. Open the shopping details.
- **Expected.** The result identifies a basket that depends on earlier-patch quotes and indicates any matching-patch prices that would take it over budget.
- **Actual.** **6,000 HP** is quoted at **30,000 aUEC**. The quoted 15,000 Rhadas are from 4.10.0 at GrimHEX and 4.10.1 at HUR-L3. The 4.10.3 quote is **15,553** at ARC-L1, or **31,106 aUEC** for two. Keeping only 4.10.3 quotes in memory yields one Rhada for 15,553 and 5,160 HP. Of 1,385 cached offers, 796 have an earlier patch tag. Among 229 items, 53 lack a 4.10.3 quote. The expanded shopping panel shows the selected quote's patch and states that live stock is unknown.
- **Cause and smallest change.** Price selection takes the minimum across patch tags. Surface reliance on older quotes and the effect of available matching-patch prices beside the result total. [Minimum quote selection](../citizensolver/equipment.py#L75) · [Parts budget](../citizensolver/optimizer.py#L225) · [Shopping detail](../citizensolver/static/ship-ui.js#L98)

### E04 · Medium · Explanation and choice design · A shield alternative has materially worse recharge

- **Reproduce.** On the local Cutlass Black, choose **Strongest shields**, **Parts sold in game**, full flight and **Fresh search (quick)**. Leave the parts budget blank. Compare the two cards.
- **Expected.** The optional purchase should show its shield recharge and signature trade-offs alongside the additional cost and damage.
- **Actual.** The 29,992 aUEC shield-only fit and the 330,572 aUEC fit both have **10,000 HP**. With the extra guns, reference duration DPS rises **556.12 → 909.24**, recharge falls **1,900 → 1,076.67 HP/s**, and the signature proxy rises **11,549.71 → 12,476.75**. The card says “Same result, more parts” and highlights four M5As and the same shield strength. The same-score policy also hides smaller gains. The Titan's uncapped 30,000 aUEC shield result omits the 15,000 aUEC one-shield option surfaced by a tighter budget.
- **Cause and smallest change.** The highest-DPS tie is eligible as an optional package at the same primary score. The card shows added parts and cost without highlighting reduced stats. Name the primary metric in the badge and show the largest positive and negative deltas against the cheapest card. Give a materially cheaper improvement a place in the results when one was found. [Purchase selection](../citizensolver/optimizer.py#L384) · [Rendered copy](../citizensolver/static/ship-ui.js#L328)

### E05 · Medium · Product explanation · Stealth retention follows a moving damage reference

- **Reproduce.** On the desktop Eclipse with full flight, choose **Parts sold in game** and **Hardest to spot**. With no budget, try 0%, 50%, 90% and 100% damage retention. At 90%, add a 23,904 aUEC ceiling. Separately try **My priorities** with 100% stealth and then 99% stealth with 1% damage.
- **Expected.** The slider states which damage the percentage refers to, and shows the effect of the parts cap or a near-tie on spending.
- **Actual.** Stock gives **73.90 DPS**. At 0% or 50%, Scorpions cost **21,370 aUEC** and give **147.98 DPS** at **3,337.2** signature. At 90%, the searched reference is **235.30 DPS**. Two Greatswords cost **47,810 aUEC** and give **219.38 DPS** at **3,338.4** signature. At 100%, two Tarantulas cost **53,440 aUEC**. The 23,904 cap at the same 90% setting brings the Scorpions back because the candidate pool peak is lower. The custom shift from 100% stealth to 99% with 1% damage also changes Scorpions to Greatswords. The 1.2-unit signature difference is approximately 0.036% of the Scorpion signature.
- **Cause and smallest change.** Dedicated stealth retains a share of the highest finite-engagement damage found under active limits. Custom weights govern normalized utility. Show the searched DPS peak and resulting threshold next to the slider. Explain the custom shares in the result breakdown and show the cheaper near-tie. [Slider](../citizensolver/static/index.html#L88) · [Damage threshold](../citizensolver/optimizer.py#L346) · [Custom normalization](../citizensolver/optimizer.py#L111) · [Documented scoring](../docs/model.md#objective-meanings)

### E06 · Medium · Missing data and inaccurate exclusion copy · Syulen stealth depends on the metric

- **Reproduce.** View a Syulen with Finder's Stealth activity. Then select it in **Improve your ship** with **My priorities**, 100% stealth and **Parts sold in game**.
- **Expected.** The workbench explains which signature input is missing, and names the passive estimate that still exists.
- **Actual.** The quiet fit gives **1,861 / 2,093 / 2,210 m** against the three receivers. The ordinary stock fit is feasible and has known EM and IR. The hull has no exported cross-section. The custom workbench rejects the Syulen with a generic mention of “required reference damage.” The ready-made **Hardest to spot** result fails with generic text suggesting a local search.
- **Cause and smallest change.** Finder uses EM/IR passive detection. The workbench proxy also requires each silhouette axis. Give the specific missing-cross-section reason and show the separately labeled passive estimate where available. [Workbench signature inputs](../citizensolver/insights.py#L33) · [Passive calculation](../citizensolver/stealth_finder.py#L7) · [Exclusion logic](../citizensolver/optimizer.py#L354)

### E07 · Medium · Data provenance and choice design · Gladius handling recommends an unpriced namesake and guns

- **Reproduce.** On the local Gladius with full flight and a blank parts ceiling, choose **Turning and braking** and **Any part that fits**. Compare the shopping list with stock and with **Parts sold in game**.
- **Expected.** Identify which blade differs, show its acquisition status, and lead with the fewest changes for the same handling benefit.
- **Actual.** Handling utility increases from **0.412** to **0.462**. The proposed blade has the same displayed name as stock, **Gladius Standard Flight Blade**, but a different class, **Controller_Flight_AEGS_Gladius_MM_High_Agility** versus **Controller_Flight_AEGS_Gladius**. No seller or price is recorded for the proposed blade. The basket adds M5A guns, though evaluating the blade alone reaches **0.462**. The shop search keeps stock. Whether players can acquire the alternate blade remains unknown.
- **Cause and smallest change.** Broad compatibility can include different records with identical names. At an equal score with no complete quote, duration DPS decides the selected fit. Disambiguate duplicate component names, surface acquisition uncertainty in the card, and prefer the smaller change when equally good fits lack complete prices. [Compatibility](../citizensolver/catalogue.py#L265) · [Exact-score selection](../citizensolver/optimizer.py#L384)

### E08 · High · Confirmed cache selection defect · Ready-made shields cost more for the same HP

- **Reproduce.** With the bank above, select **Improve your ship**, Cutlass Black, **Strongest shields**, **Parts sold in game**, and no parts ceiling in hosted mode. Run the same inputs in a local fresh search. Repeat for the Titan. The replay reranks and hydrates the installed bank and tests the current shield handoff condition.
- **Expected.** Retain the lowest complete quoted price for a known isolated shield upgrade at the same primary benefit. The hosted label “Cheapest way to get this” should reflect the scope of the retained results.
- **Actual.** The bank gives Cutlass Black one **7MA 'Lorica'** at **120,000 aUEC** and **10,000 HP**. A fresh search gives one **5MA 'Chimalli'** at **29,992 aUEC** and **10,000 HP**, a **90,008 aUEC** difference. The cheapest Titan bank fit with **6,000 HP** costs **180,290 aUEC** and includes two M5As. The hosted app diverts that result to stock and prompts the user to continue on desktop. Local search has a two-shield fit for **30,000 aUEC** with the recorded quotes.
- **Cause and smallest change.** Ordinary bank recipes retain candidates from generic score searches. The local owner search also runs purchase-aware isolated changes and breaks primary score ties by cost. Retain the cheapest qualifying isolated shield fit at bank preparation and deduplicate by exact fit. Verify both hulls through browser ranking and hydration. [Bank retention](../citizensolver/precompute.py#L366) · [Local isolated changes](../citizensolver/optimizer.py#L286) · [Hosted handoff](../citizensolver/static/app.js#L324) · [Browser cost ranking](../citizensolver/static/ranking.js#L282)

The [isolated shield replay](decision-model-2026-12-12.md#experiment-1--search-shields-before-searching-the-whole-ship) clarifies what the extra money buys. At 10,000 HP the Lorica has 2,200 HP/s of modeled recharge versus 1,900 for the Chimalli. The defect concerns the missing cheaper route to the stated HP objective. Retain the faster-recharging choice with its delta.

## Improvements by priority

| Order | Change | Player impact | Effort |
| --- | --- | --- | --- |
| 1 | E01 enforce full flight on retained and generated candidates | Honors a checked hard requirement | Small |
| 2 | E08 retain minimum-cost isolated shield candidates in the bank | Prevents avoidable spending and improves hosted results | Medium |
| 3 | E03 show quote patch dependence, E05 show the retention denominator, E06 name missing inputs | Makes prices, trade-offs and exclusions interpretable | Small |
| 4 | E04 show deltas against the cheaper card and E07 distinguish component namesakes | Explains what each purchase does | Small to medium |
| 5 | E02 test neighboring power allocations under competing limits | Finds useful fits under tight constraints | Medium |

The workbench identifies fitted mining and salvage gear, and a separate editor panel compares quantum-drive attributes. Specialized industrial equipment, quantum travel and repeated-session economics are opportunities for focused verification. For the existing owner goals, a choice between a lower-cost improvement and the highest modeled benefit would materially change purchases in E04 and E05. The current results can offer both choices without another required question. [Modeled subsystems](../citizensolver/engine.py#L265) · [Industrial guide](../citizensolver/static/app.js#L171) · [Quantum panel](../citizensolver/static/editor.js#L70)
