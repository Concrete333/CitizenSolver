# How CitizenSolver should assess a ship and its parts

12 December 2026 · [Main audit and reproduction](recommendation-audit-2026-12-12.md) · 4.10.3 LIVE data · verification experiments only

**The unit of comparison should be a ship as the player will fly it for a particular job.** A hull is a useful starting inventory of capabilities. A score for its best combat fit and a score for its quietest fit need not describe anything a player can take out of the hangar. The same principle applies to a crew member who cannot use two stations at once, or a bay that must hold two craft together.

Keep the existing component evaluator, crew evidence, price records and matchup calculations. Change which question each answers and the order in which it is asked. The most useful first release would let a buyer compare stock with one feasible improvement on the same job and explain exactly what the extra credits buy. No new universal score is needed.

## The smallest decision process

1. **Describe the job.** Record the activities, who is actually aboard, whether the same ship must also work alone, and any hard limits. Distinguish activities performed on the same trip from jobs between which the player can return to port. A combat-capable hauler and a hauler that can be refitted for combat are different purchases.
2. **Rule out known impossibilities cheaply.** Check acquisition route, hull price, pilot access, available stations and concurrent staffing, relevant modules, actual craft/load combinations, and required cargo grid. Use the bare hull price as a lower bound only if buying it. A known contradiction fails. A missing or conflicting fact gets a reason and an unverified result. Report how many satisfy everything before showing alternatives that miss a condition.
3. **Evaluate one installed configuration at a time.** Carry the exact hull variant, module, mounts, item IDs by port, occupants and power settings into Finder, the editor, saved comparison and the named target. Keep these values with the result. The crew can move and power can change between phases when feasible. An equipment change needs an explicit refit. Check all required phases, including the ordinary state after Stealth. Check an occasional solo requirement independently with the same equipment.
4. **Price what has to change.** Start with what the player actually owns, or stock for a new hull. Count each missing item by quantity, include required carried craft or modules, show seller evidence and quote age, and preserve unknowns. Keep pledge references, in-game credits, rentals and already-owned items separate. Offer a total spending limit only within one currency. Keep current hull and parts limits intelligible. A hull budget by itself makes no promise about upgrade cost.
5. **Compare outcomes in the player's units.** Apply explicit minimums before ranking. If the user names a priority, order feasible results by that measure, then by the lower verified cost and a stable ID. When priorities conflict, show the cheapest fit meeting the job, the strongest on the stated priority and one useful alternative. Omit duplicates. Drop a choice only when another is at least as good on *every requested measure* and better on one, with comparable evidence. Missing measurements cannot establish that relationship.
6. **Explain the decision.** Show the job, the limiting fact, the cost relative to keeping stock, and the smallest change of assumption that would favor the runner-up. If the inputs don't justify ranking, show the trade-off as a choice. An ordinal rank is fine as a display aid. It should never change the value of an existing ship when another hull enters the list.

A guided user can still skip every optional detail. Start with stock and familiar activity labels. Offer a follow-up only if the current shortlist would change or if a hard requirement cannot otherwise be checked. Advanced users can keep explicitly chosen weights. Those weights should compare already feasible choices and be labeled as personal preferences.

## One worked mission

**Illustrative request.** Solo, 5M aUEC for hull and parts together, approach quietly and engage a stock Gladius on the same outing. To test sensitivity I tried S2 passive-contact ceilings of 2.0 and 2.1 km. I chose these values to test a preference. They offer no safety guarantee. The existing game data cannot resolve a real detection boundary to 100 m.

[Mission replay](audit_mission.py) starts from all 77 hulls that currently qualify for both jobs. This deliberately inherits Finder's exclusions, including C02. For each priced hull in budget it tries the recommended quiet equipment and stock if different. It recomputes quiet and full-flight armed states with identical swaps, prices the basket, then sends qualifying armed configurations through the actual saved-build comparison for two ranges and two assumed hit shares.

- **41** hulls have a positive recorded price within budget. Seven suggested outfits take the total over budget, including an Inferno at 4,725,000 plus 764,000. One more, the 350r, cannot resume the tested armed state on that equipment. That leaves **33** feasible, affordable selections. The experiment also retains 39 distinct stock alternatives, for **72 configurations** on 41 hulls.
- **Six** configurations clear the 2.0 km screen. **Nineteen** clear 2.1 km. Only these 19 needed the more expensive target replays for either screen. The 53 others could be skipped because of an explicit constraint. A top-three cut on reference damage would have no such guarantee.
- The table compares modeled time until the **target** reaches the named hull threshold. All values below use the same equipment across both states. S2 is the quiet prediction. The armed reference is 120-second DPS against healthy medium armor with shields down. Named times include fresh defenses and projectile travel at 500 m. The same directional ordering for these four holds at 1,000 m when timings are available.

| Configuration | Hull + parts, aUEC | Quiet S2 | Armed reference DPS | Gladius at 100% hits | Gladius at 35% hits |
|---|---:|---:|---:|---:|---:|
| Talon, standard | 3,260,250 + 0 | 1,226 m | 240 | 17.3 s | No finish in 120 s |
| Cutlass Black, quiet parts | 2,010,960 + 418,600 | 1,643 m | 285 | 3.0 s | 10.5 s |
| Sabre, quiet parts | 4,273,290 + 206,800 | 1,678 m | 569 | 4.8 s | 24.6 s |
| Meteor, quiet parts | 4,309,200 + 407,700 | 2,093 m | 2,032 | 1.7 s | 4.1 s |

**What the player should see.** Under 2.0 km, Sabre has the highest medium reference damage. The Cutlass Black ties its two siblings for fastest outgoing Gladius estimate, costs the least of those three, and saves **2,050,530 aUEC** versus Sabre. Its own stock quiet estimate is 3,742 m. The purchase gets it inside the requested contact limit while leaving its medium DPS unchanged. Its incoming timing is **unknown** because a projectile exactly meets the armor threshold. Recommending it as the duel winner would overstate the evidence.

At 2.1 km Meteor enters and has the fastest outgoing estimate. It clears the screen by less than 7 m in the calculation. Treat it as marginal pending observation. Talon offers the shortest contact distance of these four with no changes. On Sabre at 500 m, the two directions switch order from 4.8 versus 5.3 seconds to 24.6 versus 22.5 as the common hit share falls. That sensitivity belongs beside the result.

These are conditional results among two configurations per hull at most. Some alternative fittings could meet the requirement for less. The experiment does not model power transition delays, detection during activation, target evasion, ordnance, approach geometry or pilot time on target. A stock selection already matching the suggested equipment is counted once. See [source and measurement limits](gameplay-evidence-2026-12-12.md).

## What the same approach does outside combat

**Solo fighting and hauling, 5M aUEC, standard parts.** Today's screen has 46 distinct entries. Nine have both activity ratings. If the player needs at least 64 SCU, three remain. These are necessary numerical checks. Actual box mix, route and loading still need confirmation.

| Candidate | Purchase, aUEC | SCU | Nominal claim | Fitted shield HP | Medium DPS |
|---|---:|---:|---:|---:|---:|
| Freelancer | 2,962,580 | 66 | 13.0 min | 30,000 | 855 |
| C1 Spirit | 3,118,500 | 64 | 6.75 min | 10,560 | 855 |
| Freelancer MAX | 4,039,880 | 120 | 16.5 min | 30,000 | 611 |

**The base Freelancer** is the least expensive of those three. **C1** is the only one meeting a ten-minute claim limit. **MAX** is the only one meeting 100 SCU. The latter two examples are separate requests. If both limits are hard, return zero full matches and identify which limit each misses. All three outcomes follow from stated needs. Selection order contributes nothing.

**Living aboard.** Given a recorded bunk, 2 SCU and 100 million km nominal range, 12 of 19 explorers pass the numerical screen. Base Cutter is cheapest at 603,288 aUEC with 4 SCU and 136 million km. Spending 100,548 more on the Rambler buys about 289 million km and leaves 2 SCU. Confirm actual bed use and route before treating these as guaranteed. These examples use the [Finder decision checks](audit_finder.js) and the [known bed-data issue](recommendation-audit-2026-12-12.md#f5--medium--a-pillow-and-mattress-count-as-bunks).

**Where aggregate capacity misleads.** A 4,608-SCU Hull C and a 64-SCU C1 can be solving different transport problems. First check whether a given load can be picked up, snapped, transported and unloaded at the destination. For a repeat route, compare delivered SCU divided by the full elapsed cycle, including setup, loading, transit, unloading and return. For profitability, use net proceeds after purchase, fuel, fees, repairs and any evidenced losses per cycle. Display the unpriced inputs when data runs out. For industry, substitute usable ore or recovered material, crew time and processing. For a short evening, compare completed cycles within the time available, with claim delay shown separately as a loss scenario. [Cargo, salvage, travel and mining evidence](gameplay-evidence-2026-12-12.md#practical-ship-selection-checks).

## How to do less work without concealing a better answer

**Use the simplest search that can answer the request.** Score stock once. Try isolated changes to the subsystem that constrains the job. Only expand into other systems when they could improve a named objective or unblock power, cooling, port, or other constraints. A power plant has value when it enables a useful operating state. A bigger nominal rating alone earns no benefit. Keep the existing broader search available for coupled changes and be honest about its limits.

### Experiment 1 · Search shields before searching the whole ship

For the narrow goal “highest shield HP, then lowest complete quote”, fix non-shield equipment to stock. List priced compatible socket combinations, including keep-stock. Sort by a safe HP upper bound and then price. Try the same three full-flight power profiles with the existing engine. Stop only when every remaining plan's bound and cost are already worse than the best feasible pair. Preserve ties for the declared tie-breaker. This saves expensive evaluations even though it still constructs the cheap list.

| Hull | Socket plans | Fresh general search calls | Restricted calls | Selected HP | Parts, aUEC |
|---|---:|---:|---:|---:|---:|
| Titan | 225 | 672 | 3 | 6,000 | 30,000 |
| Cutlass Black | 15 | 420 | 3 | 10,000 | 29,992 |
| Freelancer | 225 | 500 | 3 | 30,000 | 0 |
| RAFT | 225 | 383 | 3 | 27,200 | 59,984 |
| Arrow | 16 | 473 | 3 | 3,168 | 0 |
| **Total** | **706** | **2,448** | **15** | | |

[Shield benchmark](audit_shield_choices.py) matched the fresh optimizer's HP and total price on **five of five** hulls. Exhaustively checking 706 × 3 = 2,118 calls within the restricted search confirmed the same summarized purchases, HP, recharge, signature, price and reference damage. The 15 calls represent **99.4% fewer engine evaluations** than the broader fresh search on this sample. The comparison counts general-search baselines and replays, excludes enumeration, sorting and the exhaustive verification pass, and makes no claim about page speed or total solver speed. The broad search can also produce other alternatives.

The Titan's best HP changes from 4,320 to 5,160 to 6,000 as the parts budget reaches 15,000 and 30,000 aUEC. A single “best build” cached without those cheaper steps loses valid answers. The Cutlass Black adds a different lesson. Both the 29,992 Chimalli and the ready-made 120,000 Lorica reach 10,000 HP, but the latter also takes modeled recharge from 1,900 to 2,200 HP/s. Keep the two trade-offs visible. The extra 90,008 buys **300 HP/s of modeled recharge**. [Equipment E04 and E08](equipment-audit-2026-12-12.md) explain the purchase consequences.

**Limits.** The bound is valid for this objective and these shield inputs. It does not optimize time under fire, recharge, quiet approach, or combinations that require a different plant or cooler. Recheck the bound when shield accounting changes. If a cheap calculation cannot rule a candidate out safely, evaluate it or label the search partial. Test a sample of larger and power-constrained ships against exhaustive small cases before enabling any shortcut.

### Experiment 2 · Separate a fast comparison from a named target

[Target benchmark](audit_target_choice.py) starts with 75 base combat-role hulls, holds two for review, and keeps the 63 armed, feasible solo stock builds with all three references. It deliberately includes zero medium scores. It runs ten batches covering five targets, two hit shares and two ranges for 1,260 requested build/condition rows. It asks whether higher reference DPS predicts the shorter **outgoing** named time. This measures consistency between two calculations. Both can disagree with gameplay.

| Named target at 500 m | Hits assumed | Finished of 63 | Orderable pairs | Medium agreement | Size-matched agreement |
|---|---:|---:|---:|---:|---:|
| Gladius | 100% | 59 | 1,731 | 84.3% | **90.3%** small |
| Gladius | 35% | 52 | 1,723 | 82.8% | **92.3%** small |
| Retaliator | 100% | 14 | 734 | 83.7% | 83.7% medium |
| Hammerhead | 100% | 3 | 174 | **96.0%** | 90.2% large |
| Ironclad Assault | 100% | 2 | 117 | **99.1%** | 98.3% large |
| MOLE | Either | Unavailable | 0 | — | — |

Across all conditions 9,309 pairs were orderable. A finish beats a known non-finish within 120 seconds. Two non-finishes, equal times rounded to tenths and unavailable timings are excluded. Reference ties count as non-agreements. A large percentage can reflect distinguishing a handful of finishers from many non-finishers. Neither large target had a finisher at 35% hits. The MOLE is usable as an armor record but the named simulation lacks a radar power maximum for `RADR_S02_Fake`.

At 500 m with full hits, eight zero-medium builds reach the Gladius threshold. The small reference correctly promotes Cutlass Black over Stalker in this case and incorrectly promotes Stalker over Redeemer. **Keep the three existing estimates for browsing.** Let a selected opponent trigger the named result for qualifying builds. Where the exact calculation is too expensive, check latency and how often a cheaper shortlist loses good options before limiting the set. Never discard an otherwise armed specialist solely on a zero score against a different target.

### Experiment 3 · Test ranking stability before tuning weights

In 972 activity reversals the production lead changed 77 times. A diagnostic using the existing category strengths in a fixed order, the weakest category and then ship ID yielded **zero reversals among 443 requests with shared coverage**. The remaining 529 had no shared hull in either direction. Abstaining in those cases is part of the decision. This test establishes order independence only. The [one-credit counterexample](recommendation-audit-2026-12-12.md#f15--medium--adding-a-worse-choice-changes-the-combined-winner) and 16 tied exploration leaders are reasons to prefer explicit objectives over adopting that blend across the site.

### Keep the computation small

- Reuse stable facts by catalogue revision and reviewed station evidence. Reuse a fit evaluation only for matching model, variant, ports, installed parts, staffed stations, power state, duration and any other evaluated inputs. Keep the price and ownership calculation separate. If the set of purchasable items changes, rerun candidate selection.
- Reuse named results only for matching attacker, target, defenses, range, duration and hit assumptions. Compute them for requested targets on demand. A full all-ships-by-all-fits matchup table would spend most of its effort on unasked questions.
- Share one evaluator and the same candidate-selection contract between the precomputed bank and local search. Cache the useful cost and performance choices. If the bank lacks the requested option, say which constraint it could not evaluate.
- Keep an exact path on small cases as a check. Track engine calls, elapsed time, peak memory, first-result latency, missed feasible fits and missed best outcomes separately. Require hard-limit and same-fit parity first. A lower call count is useful only if the answer remains valid.

## What would make this credible in play

Start with paired observations where the choice actually reverses. Record build, equipment, stations, state changes, environment and operator, then repeat with pilots swapped. Include failed attempts and cases that do not finish. Use several repetitions per condition, show spread, and reserve different hulls or runs for checking any change. Keep the model conditional when the gap is smaller than the observed variation.

1. **Approach and engage.** Repeat the four-build scenario with the same receiving radar and aspect. Record first contact, power-up time, first effective hit, time on target, ammunition and disengagement. Test the Cutlass threshold ambiguity independently. Compare the same pilots in space and atmosphere.
2. **Return for a second job.** Time loading, transit, unloading and turnaround for a fixed 64-SCU contract in the three candidate freighters. Track box sizes and failures. Time solo and duo work separately in mining or salvage. Determine whether the proposed trade-offs actually change completed sessions.
3. **Spend on an upgrade.** Verify price and acquisition, equipped HP, recharge delay and recovery following equivalent damage for both Cutlass choices. Test active versus spare generators on a separate hull before treating nominal HP as survival time.

Only promote a proxy if it predicts held-out decisions better than the simpler baseline and still preserves constraints. Record unresolved cases as unknown. The [gameplay evidence and trial plan](gameplay-evidence-2026-12-12.md#measurements-that-would-resolve-the-largest-uncertainties) separates current patch records, design intent, earlier calculator checks and observed demonstrations.
