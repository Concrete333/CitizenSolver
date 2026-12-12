# CitizenSolver recommendation and combat audit

12 December 2026 · reviewed at `844981d`

## Executive summary

**My recommendation is to assess one installed loadout, staffed by the actual crew, through each phase of the player's job.** First establish that it works and can be acquired. Then compare what it does, what it costs and how sensitive the answer is to the scenario. [The proposed decision process and four experiments](decision-model-2026-12-12.md) show how to do this with existing calculations. In one test just 33 of 41 affordable hulls retained an affordable, full-flight armed state on the suggested quiet equipment. In a narrow shield test, 15 engine calls recovered the same HP and price as 2,448 broader search calls on five ships.

**Use CitizenSolver to shortlist hulls and compare explicit fits. I would verify the purchase, crew plan and intended target before spending.** The default experience can hide a working carrier, recommend a one-seat racer for four, or sell a combat improvement that loses the player's particular matchup in the app's own model. The strongest results came from narrow asks such as pilot mining, budgeted general use and a known two-seat combat setup.

1. **Restore reviewed facts first.** The installed re-export changes two armor names. Under identical price inputs, supported multiple-craft search combinations fall from **31 to zero**. The screen blames the absence of documented loads. This explains missing carriers and some crew inconsistencies.
2. **Make the user's constraints binding.** Reversing activity order changes 77 combined winners in 972 comparisons. Three suggested haulers under a $300 pledge cap have no current sale flag. With full flight checked, the owner flow recommends a Titan using **1 of 4** flight pips. A four-player combat lead admits only two friends get jobs.
3. **Keep comparisons on the selected configuration.** Changing a Freelancer from duo to solo leaves six guns in Compare and four on its card. Even identical stock parts can acquire different firing stations in named matchups.
4. **Describe what an improvement buys.** At one reference target a 120,230 aUEC Firebird upgrade beats stock. Against a stock Gladius at 500 m, its modeled outgoing time rises from **3.4 to 6.0 seconds**. The target reaches the Firebird's modeled threshold in **4.6 seconds** either way. The two results can coexist. The missing decision is which target the player expects.

This is an audit of the unmodified application. Proposed changes below are unimplemented. No game session, storefront availability check or in-game timing trial was performed. The evidence separates a wrong answer under the app's own rules from a debatable ranking and from a hypothesis about LIVE play.

**Read with** [equipment findings E01–E08](equipment-audit-2026-12-12.md), [combat findings C01–C06](combat-audit-2026-12-12.md) and the [patch-specific gameplay evidence and measurement plan](gameplay-evidence-2026-12-12.md). Those appendices form part of this report and contain exact inputs, outcomes, implementation references and remedies. [Reproduction commands](#reproduce-the-audit) and the [roadmap](#prioritized-roadmap) are below.

### Version and evidence boundary

- The [active export](https://github.com/StarCitizenWiki/scunpacked-data/commit/997c6a2e221c432ab8dfd43cbbca640b4e2e8494) represents **4.10.3-LIVE.13165946**, local snapshot `a405006add7689986886fe85e70b96b812eee112`. The saved validation manifest records model 10, 282 ship records in its validation set, 272 supported and feasible at stock and 5,737 component records. The running [engine](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/engine.py#L11) and HTTP responses use **scm-estimate-11**. Fresh runs used the installed 10 December ship market (16:54 UTC) and equipment quotes (22:54 UTC). A download date does not date each offer.
- On 12 December the [RSI deployment record](https://status.robertsspaceindustries.com/issues/2026-11-12_live-deployment/index.html) and [development hub](https://robertsspaceindustries.com/en/development) support 4.10.3 LIVE and 5.0 PTU. The [current tracker](https://pprgaming.com/star-citizen/current-patch/) and [local launcher record](patch-migration-2026-12-09.md#installed-live-build-13220821) identify the later LIVE **client** hotfix `13220821`. The catalogue matches the reported server baseline. I found no basis to blame the recommendation failures on that client hotfix. Earlier same-build Meteor/erkul agreement covers selected 4.10.2 calculations only.
- A **Critical** finding compromises a whole advertised use case. **High** can change the buying or fit decision, violate a hard selection or invalidate a direct comparison. **Medium** can materially mislead in a narrower context. **Low** affects explanation or maintenance with little direct effect on the result. Monetary values here are cached game credits or pledge references. No live checkout is implied.

## Coverage and controls

| Check | Result |
|---|---|
| Installed data | 332 raw hull records, 282 Finder index entries, 145 with an independent drive and no default acquisition/roster exclusion, before any activity-specific test. |
| Finder matrix | **5,501 calls**, 606 empty including the expected prompt and impossible combinations. 274,954 returned row appearances and 13,424 shortlist cards. These are repeated observations over a deterministic stress set. |
| Activity, crew and focus | All 92 legal activity sets from zero, one or two of nine jobs with Stealth independently on/off. Crossed with 12 crew profiles and three focus answers, including skips. 3,312 base calls and 972 reversed combined requests. Crew includes solo, duo, skipped/yes/no solo follow-up, riders, implicit group, explicit 3, 4, 8 and extreme 30. |
| Other interactions | 644 solo all-rounder cap cases (500k, 2M, 5M, 10M aUEC and $45, $100, $300), 381 carry cases (all 127 nonempty subsets × carry only, mining + salvage, combat + stealth), 92 duo buyer-filter cases and 100 floor checks including 20 uncapped controls. The in-game-only filter was injected at the ranker and separately checked in Advanced. It is absent in guided Finder. |
| Boundary and control results | All 80 zero, minimum minus one, exact minimum and minimum plus one tests across ten activities and two currencies met the numerical budget and empty-result suggestion checks. No strict cap leak, duplicate ship, invalid carry membership or over-three shortlist in the matrix. Blank form prompts. Negative cap rejected by the ranker. Against the reviewed export, the carry check also exercised positive multi-craft matches. |
| Browser | Chromium 158, real local HTTP preview, disposable storage, off-origin requests blocked. **18 distinct Finder scenarios** checked against the client ranker, four at 390 × 844. Also checked prompt, budget recovery, repeat Compare, opening quiet mode, Freelancer upgrade, saved Firebird versus Gladius, two Advanced presets, three price-filter states and Titan power. Zero uncaught page errors. Agreement on titles checks integration only. |
| Equipment | **175** fresh/local workbench requests, 35,244 candidate evaluations, 152 builds across 144 nonempty requests. All 14 optimizer goals in stock mode on eight hulls, shop and unrestricted changes, seven custom splits, limits, locks and declared ownership. Six additional ready-made JS ranking/hydration requests. |
| Combat | **144** named calls covering 288 distance rows, 12 outgoing timeline controls, three power comparisons, 684 station selections, 1,540 legacy pairs checked in both orders and 40 contract diagnostics. Includes a mirror, no-hit and reach controls. Separately re-evaluated all 77 solo combat + Stealth matches with the quiet parts still installed. |
| Decision checks | 972 order reversals, thresholds for trade and travel, 77 armed replays, 72 affordable mission configurations with 38 saved-build target comparisons, 706 isolated shield combinations and 1,260 additional requested named target rows. Counts overlap where the same experiment feeds two analyses. |
| Existing suite | **195 Python tests and seven non-browser Node suites passed** at the reviewed revision. The new strict audit deliberately returns nonzero on the documented buyer-facing failures. A passing historical or synthetic test cannot validate those decisions. |

The design exhausts the small answer spaces above and crosses the higher-cost controls in targeted slices. It does not take a Cartesian product of every price, load, crew count, build, distance and focus. Controlled comparisons use the same code and recorded prices. No incidence rate here estimates the share of real players affected.

## How an answer gets to the screen

1. [Form and request](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/finder.js#L6) → [normalization](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L43) → [submit](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/app.js#L269). A budget or any preference starts the guided route. Blank activity usually means general use. Carry alone broadens the search beyond generalists. The form preserves click order.
2. [Server stock projection](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/precompute.py#L287) merges [roster and acquisition](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/ship_roster.py#L92), [export-derived and hand-kept facts](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/ship_facts.py#L326) and [activity definitions](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/workbench.py#L35). [Ranking](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/ranking.js#L153) applies roles/qualifiers, reviews, combat holds, quantum drive, market limits and fit eligibility. Fighting uses crew-specific stock damage. Hauling uses 65/15/15/5 cargo/shields/speed/handling, general uses 40/20/20/20, racing uses speed. Other jobs use catalogue facts. Stealth adds a [separate quiet search](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/stealth_finder.py#L21).
3. [Session assembly](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L170) filters each list, unions ships, tries industrial craft and assigns category ranks. [Ordinary picks](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L303) and [Stealth picks](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L271) then diverge. [Reasons](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L502), [cards](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/ship-ui.js#L449), [status and exclusions](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/finder.js#L301) and [comparison state](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/comparison.js#L12) can each lose information.
4. [Choose this ship](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/finder.js#L380) passes to the editor. Quiet equipment takes precedence when present. Ordinary guided combat opens a stock fit. Improve your ship searches one hull. Advanced presets use custom utility weights. [Saved comparisons](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/saved.js#L185) call the outgoing timeline and optionally the named matchup. Legacy duel and bounty results are separate. See the two technical appendices for every branch and its test cases.

## Player tests defined before running the new scenarios

I set the criteria before inspecting the new results. Each row starts in Find a ship with everything else skipped, no carry requirement and no budget cap unless stated. “Working” is the default **Everyone wants a job**. A named comparator is a challenge to explain its position.

| Case | Answers, in click order | What would convince this player |
|---|---|---|
| New | Alone, general, everything, 2M aUEC | Known affordable independent runabout, some loot room, accessible controls and short claim. Compare Titan or Cutter. |
| Bounty | Alone, combat, 5M aUEC | Pilot-operated output with survivability, ammunition endurance and a way home. Show what a medium-target score misses. |
| Duo | Friend, working, combat, 5M aUEC | Both participate at once. Show what the second player actually adds, including any shared guns. |
| Mining | Alone, mining, one job | Prefer direct pilot mining (Prospector as a check). Separate seat swapping and vehicle mining from flying and mining at once. |
| Salvage | Friend, working, solo yes, salvage | Practical solo loop plus a specific useful second task. Distinguish the Vulture and Reclaimer workflows. |
| Trade | Alone, hauling, 5M aUEC | Grid space and a feasible way to load it, with a cheaper manageable option. Capacity alone cannot establish profit. |
| Explore | Alone, exploration, one job | Range, a place to sleep and room for supplies should matter. A cheaper specialist needs a reason to outrank a more independent one. |
| Carry | No activity, small vehicle + snub | Two distinct craft in one documented load. Independent fits alone do not establish co-loading. |
| PvP | Alone, combat, one job | Surface handling and engagement envelope for a small moving opponent. Compare Gladius and Arrow. Do not promise a duel winner. |
| Quiet | Alone, combat + stealth, everything | Quiet approach and a viable armed state on the same hull. Identify required purchases and whether the two states share parts. |
| Group | Four aboard, working, solo yes, combat | Three useful assignments plus pilot capability when alone. Explicitly mark any capacity or scoring shortfall. |

Across cases I expect a strict budget to reject unknown and over-cap prices, a single constrained load to satisfy all requested carry categories, an explicit group size to matter and an unordered set of activities to give the same combined winner. Specialists can deliberately cover only part of a request if labelled. Skipping every control should produce a prompt. These criteria distinguish software contracts from gameplay judgments.

## Player verdicts

The numbers in parentheses count every qualifying row in that request, including partial matches. The order below is the visible shortlist. “Solo combat” means a pilot is firing on the chosen reference. It leaves real tracking and mission success unmeasured.

| Case | Actual shortlist | Buyer assessment |
|---|---|---|
| New (19) | Nomad, Avenger Titan, C8X | Plausible. The 1,436,400 aUEC Nomad offers 24 SCU and three pilot guns. The 1,290,370 Titan has 8 SCU. A Cutter at 603,288 offers an interior, bed and quick claim. No forgiveness or skill test supports the ordering. |
| Bounty (41) | Ares Inferno, Meteor, C8X | Conditional. The first two give high pilot damage against medium armor. The C8X is last of 41 on that measure. Mission class and rearm cadence could change the order. |
| Duo (10) | Freelancer, Freelancer MIS, Cutlass Black | Useful first pick. The standard Freelancer rises from 102,546 to 128,820 modeled damage as the gunner joins, then to 175,584 with the suggested purchase. The MIS ties the 2,962,580 base ship at 4,713,190 aUEC. The cheaper Cutlass Black is a more informative alternative. |
| Mining (4) | Prospector, Golem | Good pilot-tool distinction on the first two. The 1,005,480 Golem is a credible lower-cost option against the 2,783,020 Prospector. Rock, head and refinery constraints stay open. |
| Salvage (5) | MOTH, Reclaimer | Good crew potential. Weak solo assurance. The Vulture and Fortune are below the fold. Somebody willing to move boxes may make a different choice from a pilot who wants to keep flying. |
| Trade (14) | RAFT, Freelancer MAX, Freelancer | Good for available grid and loading. The 192-SCU RAFT at 3,366,560 has a tractor. The 66-SCU Freelancer saves 403,980, but the app itself flags awkward loading. |
| Explore (19) | C8X, Mustang Beta | Weak for living aboard. One lacks a bed and the other has zero cargo grid. The Cutter Rambler, 315p, Freelancer DUR and Zeus ES illustrate other viable compromises. |
| Carry (0) | No confirmed carriers | Rejected. Four qualifying carriers in the reviewed control disappear after the name-only update. |
| PvP (77) | Vanguard Hoplite, Inferno, C8X | Poor evidence for a duel. The dropship leads the medium benchmark. Standard Gladius and Arrow occupy positions 59 and 60 in the underlying damage order, tied at 284.63 DPS. Neither position estimates PvP success. |
| Quiet (144) | Hoplite, Talon, Meteor | 77 rated for both, 67 partial. Talon keeps standard parts. The other two show armed figures from equipment different from what opens. |
| Group (33) | Redeemer, A2, Cutlass Steel | The lead explicitly leaves one of three friends without a job. It lists two pilot guns and counts two gunners. The A2 offers more station evidence, but the score still caps at two gunners. |

The uncapped, solo, single-activity sweep with focus skipped returned the following. The last column counts otherwise qualifying rows missing a positive aUEC purchase price. An unpriced hull may have a recorded pledge route.

| Activity | First | Qualified | No aUEC price |
|---|---|---:|---:|
| Fight | Vanguard Hoplite | 77 | 3 |
| Ground | C8R Pisces Rescue | 69 | 3 |
| Hauling | Hull C | 27 | 1 |
| Mining | Prospector | 4 | 1 |
| Salvage | Fortune | 5 | 0 |
| Exploration | C8X Pisces Expedition | 19 | 0 |
| Racing | M50 Interceptor | 6 | 0 |
| General | C2 Hercules | 52 | 2 |
| Rescue | C8R Pisces Rescue | 6 | 0 |
| Stealth | Prowler | 144 | 6 |

With **One ship for everything** and solo selected across the 92 canonical sets, 21 ships took first place. C2 won 11, Hoplite and Prospector eight each. C2's leads include hauling with racing, rescue and salvage. The recurring winners reflect fallback and first-activity bias. Their performance across all those jobs remains untested. The [gameplay appendix](gameplay-evidence-2026-12-12.md#practical-ship-selection-checks) covers industrial capacities, ship roles, crew and loading evidence behind these judgments.

## Finder findings

Use **Start again** between cases. The 23 scripted case names match [the executable inputs](audit_finder.js). Each quoted status or card below is either a browser observation or the output of the production renderer. Examples drawn from a filtered list specify the filter.

### F1 · Critical · A cosmetic re-export removes all combined loads

**Reproduce.** Find a ship → leave activities blank → small ground vehicle + small snub craft. Repeat with large ground vehicle + larger fighter/utility ship, then solo mining + salvage, everything, no carry restriction. Run the paired control in [audit_finder.py](audit_finder.py) against the installed and archived 4.10.3 exports.

**Expected and observed.** A name-only edit should leave fit evidence unchanged. The first two searches give zero. The earlier reviewed control qualifies Starlancer TAC, Asgard, Ironclad Assault and Liberator for the first, and Liberator for the second. Mining + salvage drops from two shared carriers (Liberator and Galaxy) to none. The current index has zero joint loads versus 14 on eligible control hulls, from 15 records in [ship_facts.json](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/ship_facts.json#L831). Supported multi-type answer sets fall from **31 of 120 to 0 of 120**. Single-type counts in question order fall from **55/40/8/37/9/5/4** to **4/9/1/5/1/0/1**. Solo combat eligibility also falls from 80 to 77 and ground from 80 to 69. The control holds price inputs fixed. These figures measure how much evidence the product can use. Physical fit still requires confirmation.

**Cause and minimum fix.** [Source matching](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/catalogue.py#L82) returns no reviewed source. The [fact gate](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/ship_facts.py#L188) drops every version-bound row and some crew corrections. The new per-mount registry has separate checks. Comparing all three exported files shows only 600i and 890 Jump armor name substitutions, in five ship records and two equipment records. The [upstream commit and parent](https://github.com/StarCitizenWiki/scunpacked-data/commit/997c6a2e221c432ab8dfd43cbbca640b4e2e8494) corroborate the change. The [updater verification](verify_finder_updates.py#L363) deliberately withholds some facts after a text change. This is a reproducible coverage regression under a conservative policy. Approve the exact reviewed equivalent digest after checking the diff, warn on coverage loss and pin both positive and changed-control tests. Keep identity and station checks intact. Longer term, key carriage to the ship, bay/module and variant evidence it actually needs.

### F2 · High · The first click changes the winner and mislabels a specialist

**Reproduce.** Alone → fighting then moving cargo → everything → 5M aUEC. Start again and select cargo first. Repeat both with one job.

**Expected and observed.** Same set, same combined lead, with a specialist taken from its own list. Both orders include 46 hulls and nine shared matches. The lead changes from Freelancer (combat #9, hauling #3) to Freelancer MAX (#16, #2). Under one job, combat first labels Freelancer **Best for moving cargo** while its own rank says #3 of 14. Cargo first gives the #1 RAFT. In the reversal sweep 77 of 432 non-Stealth comparisons changed leads, 70 with shared coverage. No combined Stealth lead changed in the other 540.

**Cause and minimum fix.** [key](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L111) branches on the first merged activity and uses the best position across lists. [usualPicks](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L303) reuses that ordering when picking many specialists. Select each specialist directly from its own qualified list. Compare shared matches symmetrically with an explicit tie break. Preserve user order only for presentation. F15 explains why copying percentile scoring alone is insufficient.

### F3 · High · The pledge budget accepts every displayed ship off sale

**Reproduce.** Alone → moving cargo → custom → US dollars → 300. Leave focus blank.

**Expected and observed.** A “Pay with” choice should identify ships purchasable by that route, or clearly mark a historical reference. Hull B ($280), Starlancer MAX ($250) and Hermes ($220) all have `pledge_on_sale=false`. The cards calculate money left. Fifteen of the 23 qualifying hulls do have a positive sale flag, including Taurus ($200) and Freelancer MAX ($150). Across 286 nonempty USD matrix calls, 164 had at least one expressly off-sale card. These are recorded sale flags. They cannot establish current RSI inventory.

**Cause and minimum fix.** [Acquisition](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/ship_roster.py#L92) allows either route. The [currency filter](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/ranking.js#L89) then checks price alone. [money](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/ship-ui.js#L410) adds “on sale now” on positive records without warning on negative ones. Default a pledge purchase to reported sales or separate reference-only options, date-stamp the evidence and omit “leaves” for those options.

### F4 · High · Asking for working crew can admit fewer seats than allowing riders

**Reproduce.** Choose a group of four, useful alone yes, everyone wants a job, racing. Change to mining, then switch only to some can ride along. Separately try friend + hauling + 2M, and the Group case above.

**Expected and observed.** Four people aboard should exclude confirmed single-seaters. Relaxing a job requirement should preserve a verified working group. The first result is the M50 with one seat and one rated crew. Mining leads with MOLE, three laser jobs plus pilot. Allow riders and **all four** mining options disappear because MOLE exports two seats despite four rated crew and three operator jobs. The duo hauling shortlist gives Hull A, Nomad and Golem OX, each explicitly seating only one. The Group lead discloses the missing job yet remains Best fit. In 574 matrix calls both recorded seat and crew figures were below the explicit group size on the lead. These cases need review because the fields can undercount real stations. See [CIG's MOLE controls](https://robertsspaceindustries.com/en/comm-link/engineering/17403-Q-A-ARGO-MOLE) and [crew role distinctions](https://robertsspaceindustries.com/en/comm-link/engineering/16172-The-Shipyard-Ship-Technical-Information).

**Cause and minimum fix.** [passes](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L99) checks seats selectively, requires only one combat gunner or a loading feature and often uses jobs as rank bonuses. Passengers also reset combat to pilot-only, even where some friends could work. Separate verified places aboard, simultaneous useful stations and staffed stations included in the model. Enforce positive contradictions, flag conflicting data, and move shortfalls to partial results. Never infer minimum operating crew from the rated maximum.

### F5 · Medium · A pillow and mattress count as bunks

**Reproduce.** Alone → wandering and living aboard + Stealth → everything. Read Terrapin's reason and inspect its exported `Seating.Beds`.

**Expected and observed.** One bed assembly should count once. The lead says three bunks. It has one `Bed_Single_Terrapin_ANVL`, one `Bed_Mattress_Template` and one `Bed_Pillow_Template`. Six raw records contain at least one such accessory, including variants. Only the Terrapin case was confirmed on screen.

**Cause and minimum fix.** [profile](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/ship_facts.py#L367) removes bedding from the seats branch but sums every nonmedical bed row. Exclude known accessories and count unique usable bed places. Add the single-bed case alongside the [existing travel test](../tests/test_ship_facts.py#L223).

### F6 · High · The same card employs a gunner and says they only ride

**Reproduce.** One friend → everyone wants a job → fighting, no budget. Expand remaining ships and read C2 Hercules and 400i.

**Expected and observed.** An occupied station should give the friend a job in the explanation. Both rendered cards count four guns with one gunner and state “Your friends ride along.” The current profile records zero weapon jobs for each.

**Cause and minimum fix.** [crew_model](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/fitted_combat.py#L14) uses operating-station links. [doing](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L416) uses separately derived profile jobs, affected by F1. Generate combat statements from the selected stations. Show verified additional capacity separately. Keep unknowns explicit.

### F7 · High · Compare preserves a stale crew configuration

**Reproduce.** Run Duo, compare the base Freelancer, switch to On my own without clearing comparisons, expand the remaining ships and press Compare on the base Freelancer again.

**Expected and observed.** Update the selected hull or label both versions. Chromium retained **six** guns in Compare while the refreshed card showed **four** and 102,546 damage. The original duo card showed 128,820.

**Cause and minimum fix.** [compareResult](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/comparison.js#L12) ignores an existing ship ID. For a hull comparison replace its row on re-add and label the crew and state used. A deliberate build comparison can already preserve separate configurations.

### F8 · High · A combined recommendation joins results from different parts

**Reproduce.** Alone → fighting + Stealth → everything → leave prices open. Read the Hoplite, Talon and Meteor. Expand the list, choose Guardian MX and switch Stealth off. The script also sends each of the 77 shared hulls' *quiet swaps* unchanged to the normal evaluation endpoint for 120 seconds with the damage profile and full flight.

**Expected and observed.** A buyer expecting to approach quietly and then fight needs to see the result on the parts they will install. The card distinguishes power states but also changes equipment between calculations. Hoplite combines 317,774 modeled armed damage and 21,120 shield HP with about 1.9 km S2 passive contact in quiet mode. The opened Cirrus, HeatSink and Obscura parts cost 418,600 aUEC. Restoring normal power on those parts gives 18,040 HP. Talon needs no purchase. Meteor's 407,700 aUEC fit changes armed shield HP from 6,336 to 5,412 and medium DPS from 2,146 to 2,032. Blade falls from 600 to 289 DPS.

Of 77 replays, 74 were feasible. Of those, 70 required purchases, 41 lost shield HP and nine lost DPS relative to the combat row. Three failed outright at the tested settings. The 350r requires 14 power against 13, Guardian MX 18 against 17, and Guardian lacks cooling. The MX browser flow reports “These parts need more power than the ship makes. Your power is unchanged.” This disproves the implied default transition. Alternative gear or manual splits might still work.

**Cause and minimum fix.** [Session merge](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L170) joins by hull ID. [Card](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/ship-ui.js#L449) and [handoff](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/finder.js#L113) can select different builds. The [editor](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/editor.js#L197) keeps installed parts. Replay the selected equipment in both states, show price and armed deltas, and label a failed transition as conditional. Keep a separate “requires refit” option where a return to port is acceptable. The [gameplay evidence](gameplay-evidence-2026-12-12.md#what-the-combat-model-needs-to-account-for) explains why passive contact distance alone cannot promise a successful approach.

### F9 · High · Zero complete matches are presented as 27 fits

**Reproduce.** Alone → moving cargo then wandering and living aboard → everything → 5M aUEC.

**Expected and observed.** Show the number satisfying both and give one useful fallback per activity. Chromium says “27 ships fit your answers. These fit best.” The split is 14 haulers and 13 explorers with **zero overlap**. Freelancer MAX, Cutlass Black and RAFT all cover only hauling. Individual cards do disclose the missing rank. The 3,151,100 aUEC Freelancer DUR has 36 SCU, four reported bunks and about 615 million km nominal range. It qualifies only for exploration. The player never specified a minimum freight load. In 1,290 matrix calls a lead for everything lacked some requested coverage. In 174 at least one activity present in the eligible set vanished from the cards altogether. These counts include legitimately impossible requests.

**Cause and minimum fix.** [Role tables](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/workbench.py#L35) disallow shared qualification here. [Session results](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L243) count the union and [status](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/finder.js#L301) describes it as fits. Ordinary noncombat, non-Stealth sessions also drop the skipped rows at merge. Report complete, partial and unknown counts separately. For zero complete matches show a specialist for each available activity. Use capabilities such as a compatible grid and usable bed to check explicit needs. Keep the design role as useful context.

### F10 · Medium · “Living aboard” can mean the cheapest dedicated explorer

**Reproduce.** Alone → wandering and living aboard → best tool for one job → no budget. Compare the same category with Stealth added.

**Expected and observed.** Short trips and extended independent use should be distinguishable. C8X leads at 515,970 aUEC with 4 SCU, no bunk and about 92 million km nominal range. [CIG describes short-duration use](https://robertsspaceindustries.com/en/comm-link/engineering/17377-Q-A-Anvil-Pisces). Mustang Beta comes second with a bed and zero cargo grid. Rambler at #4 has one bunk, 2 SCU and 289 million km. The #6 315p has 12 SCU and 155 million km. The cheaper 603,288 base Cutter is #17. When combined with Stealth the 16 dedicated explorers share exploration rank #1. This is a product preference about the role, with no endurance comparison between those 16.

**Cause and minimum fix.** [List and rank](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L251) use dedicated role and price for catalogue ordering, then only a role flag for category quality. [Reasons](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L416) can describe range and bunks without using them to select. Offer an optional overnight or minimum-range requirement. Keep nominal range independent of measured route time and working bed logout.

### F11 · Medium · A cheaper start can remove most of the requested performance

**Reproduce.** Select solo fighting and 5M aUEC. Then change fighting to moving cargo.

**Expected and observed.** A price alternative should explain what is given up. Inferno's modeled 120-second damage is about 314,013. The suggested C8X delivers about 9,850, or 3.1%, ranking 41 of 41. Consider also the Titan at 1,290,370 with 93,050, or Buccaneer at 1,580,040 with 109,527. For trade, the 66-SCU Freelancer costs 2,962,580. Golem OX at 1,149,120 and Hull A at 1,615,950 each have 64 SCU. Container fit and handling may differ. All 1,292 cheaper labels passed their actual 10% saving rule. In 554 another cheaper row covered at least those same activities, sometimes with different jobs or capacity. This is a choice-quality issue. The badge promises a saving. It makes no absolute minimum claim.

**Cause and minimum fix.** [Alternative rules](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L303) favor hauling volume, some matching tiers and then price. Keep the saving, but show the lost capability beside it. When a minimum requirement is known, give the cheapest option meeting it. Otherwise use one slot for a materially different trade-off.

### F12 · Medium · Unverified affordability becomes Best match

**Reproduce.** Advanced → class search → standard equipment → custom Cargo preset → 2M aUEC. Enable inclusion of ships with unknown prices, expand the lead, then enable in-game only.

**Expected and observed.** Inclusion is intentional. Affordability should remain explicitly unknown. Chromium goes from Hull A (38 eligible) to Liberator (44) to Hull A (38). Liberator shows a $600 pledge with no aUEC quote. “Nothing to buy” refers to equipment. Even expanded, the card does not flag the unverified ship budget.

**Cause and minimum fix.** The [server](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/workbench.py#L314) and [browser ranker](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/ranking.js#L275) carry `budget_unknown`. Render it beside the ship price and qualify the equipment message. Distinguish an unknown price from a known overrun and from no recorded in-game seller.

### F13 · Medium · Solo industrial use conflates three different workflows

**Reproduce.** Alone → mining → one job. Try salvage with a friend and useful alone yes. Compare MOLE, MOTH and Reclaimer in the remaining list or cards against the [written pilot requirement](../docs/model.md#L161).

**Expected and observed.** The written rule requires a pilot-operated tool. The actual [solo test](../tests/test_session.js#L126) also accepts seat switching. MOLE has three operator jobs but requires the pilot to leave the controls to operate a laser. The app correctly warns about movement on Reclaimer. The MOTH profile does not mark pilot salvage, while [CIG's MOTH Q&A](https://api.star-citizen.wiki/comm-links/21011) distinguishes pilot-controlled structural salvage from scraping at separate stations. Calling the entire activity solo-capable cannot convey which work the pilot can do while flying. See [industrial sources](gameplay-evidence-2026-12-12.md#practical-ship-selection-checks).

**Cause and minimum fix.** [Session checks](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L99) pool pilot access and a job elsewhere. Distinguish pilot operation, sequential seat changes and simultaneous crew. Show whether the result depends on deployed craft or moving boxes. Verify the MOTH per operation in the current build before changing its data.

### F14 · Low · Written and executable contracts have diverged

**Reproduce.** Compare the [README](../README.md#L11), [model heading](../docs/model.md#L1), [mixed ranking](../docs/model.md#L83) and [saved target section](../docs/model.md#L185) with a fresh Finder session, F2 and the Saved named-target journey.

**Expected and observed.** The README lists session length, which the current questionnaire omits. Model 10 is documented while model 11 executes. The documented percentile combination describes the Stealth branch. Ordinary activities use a different key. The outgoing-only timeline correctly limits its claim but the model document leaves readers without an equivalent account of the separate named result.

**Cause and minimum fix.** The branches evolved separately. Document their inputs and outputs together, specify which screens use each, and link one executable example per branch. Avoid restoring a session-length question unless the answer changes a choice.

### F15 · Medium · Adding a worse choice changes the combined winner

**Reproduce.** Alone → fighting + Stealth → everything → custom aUEC. Raise 4,535,999 to 4,536,000. See `decisions.sensitivity` in the Finder replay.

**Expected and observed.** The new L-22 Alpha Wolf costs more than both leaders, has less reference DPS and is detected farther away on the quiet S2 estimate. With those objectives unchanged, adding it should leave their relative order intact.

| Ship | Price | Medium DPS | S2 passive estimate | Combat / Stealth position |
|---|---:|---:|---:|---|
| Meteor | 4,309,200 | 2,146 | 2,093 m | 1 / 26 |
| Sabre | 4,273,290 | 569 | 1,678 m | 11 / 5 |
| L-22 Alpha Wolf | 4,536,000 | 478 | 2,345 m | 12 / 58 |

Meteor leads at the lower limit, Sabre at the higher. Neither incumbent's rank or measured input moves. The combat list grows from 33 to 34 and the quiet list from 69 to 70. F8 also applies to the two sets of parts here.

**Cause and minimum fix.** [Strength](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L251) is `(count − rank) / (count − 1)`. The sum changes just enough to reverse the order. Use fixed player requirements or an explicit priority in stable units. When both are reasonable choices show both and explain the trade-off between contact distance and damage. Keep within-list rank for display. Include this case in regression tests alongside F2.

### F16 · Medium · Broad activities reward an extreme specification without testing the job

**Reproduce.** Alone, no budget, leave focus blank. Try general, hauling, racing, ground and Rescue separately. Then use Advanced with standard equipment and compare the PvP and PvE presets.

**Expected and observed.** A useful lead should name the kind of session it serves. Solo general favors the 18.9M C2 with 696 SCU, a large hangar and a 32.7-minute nominal claim. Solo hauling favors the 4,608-SCU Hull C with a 45-minute claim. The [grid and route evidence](gameplay-evidence-2026-12-12.md#practical-ship-selection-checks) makes the latter a questionable default for local box missions. Racing leads with the M50 at a rated 1,575 m/s. No lap test, braking sequence or atmospheric condition is part of that order. Ground and Rescue both lead with C8R at 555,660. Its no-grid warning and 12-SCU Cutlass Red alternative are good examples of disclosing the trade-off.

Chromium's Advanced PvP preset leads with Gladius Valiant, L-21 Wolf and Blade. PvE leads with Corsair, Aquila and Inferno. Guided solo combat leads with Hoplite. A duel, a mission chain and a healthy-armor test have different objectives. The three leads alone prove no ship is overrated in practice.

**Cause and minimum fix.** [Default session priorities](https://github.com/Concrete333/CitizenSolver/blob/844981d92c763cec8656c968c717b38e03b1325d/citizensolver/static/session.js#L23) and [custom preset weights](../docs/model.md#L122) make useful facts stand in for broader missions. Show “largest compatible load”, “rated speed”, or the actual ranking basis when that is all the evidence supports. Offer conditional constraints below. Defer profit, race pace and duel claims until measured. This is a model and preference limitation.

## Overall judgment on equipment and fights

- **The configuration should be reproducible.** E01 and C01 show genuine differences even before discussing realism. Re-adding a hull, retaining a starting fit and generating a stock baseline need the same checks as a new choice. A Hurricane gaining a staffed turret is a positive control. A solo-rated Arrow gaining a named gunner is a warning.
- **Prices have meaning only with a baseline.** E03 and E08 distinguish a minimum recorded quote from confirmed current availability and the cheapest option present in a limited bank. A 29,992 aUEC Cutlass upgrade achieves the same HP as a 120,000 option. The latter adds 300 HP/s of modeled recharge. Preserve both choices. Show what the player already has, which parts they need, where the price comes from, and the largest adverse effect. [Equipment details](equipment-audit-2026-12-12.md).
- **A target changes the value of a part.** The Firebird reversal in C02 survives the buyer journey through Save and Compare. A Gladius upgrade can improve its first exchange but run out during a longer mission while stock keeps firing. In C04 an idealized crewed Perseus reaches a Gladius threshold in under a second. Only a real tracking and simultaneous-arc test could support that as a practical outcome. Keep “out of reach”, “no finish in the window” and “cannot calculate” separate. [Combat details](combat-audit-2026-12-12.md).
- **The routes answer different questions.** The outgoing timeline checks potential fire, the named path compares fixed-range threshold times, the old duel uses movement estimates, and the old contract path models escorts. C03 permits both orientations of two legacy pairs to win. C05 counts a contract despite the survival shortfall. These defects do not explain guided Finder's current ranking. Fix them before reusing legacy results as evidence.
- **The evidence supports some calculations more strongly than actual outcomes.** The reviewed-source gate and double-winner examples are reproducible software behavior. Prowler Utility crate size, MOTH roles and powered versus spare shields need targeted data checks. Missing atmosphere, tracking, repair, sortie and loading effects are model gaps. Price versus convenience is a preference. The recommended [gameplay trials](gameplay-evidence-2026-12-12.md#measurements-that-would-resolve-the-largest-uncertainties) would resolve specific open questions. No percentage in this audit estimates a player's win probability.

## Questions worth asking

Keep the first screen short. Use existing answers, owned equipment and explicit caps before asking for more. Offer at most the relevant next choice if it changes a candidate or an explanation.

| When it matters | Optional question | Decision it can change |
|---|---|---|
| Buying or upgrading | What do you already own, and does the limit cover the whole build? | Remove owned quantities, distinguish hull from all-in spend, avoid inaccessible parts and show rentals separately. Display claim, expedite and operating costs when known. |
| Multiple activities or Stealth | Must both jobs work on the same outing? | Require one installed loadout across power states, or allow separately priced refits. |
| Solo industry or multicrew | Can you leave the pilot seat, and how many people need simultaneous jobs? | Distinguish pilot tools, moving boxes, changing seats and concurrent stations. Reuse existing crew answers where sufficient. |
| Fighting | What do you expect to face, and is this one exchange or several before rearming? | Use a named opponent or describe target class, time on target, crew, ammunition and range sensitivity. Keep PvP and PvE assumptions visible. |
| Freight or carriers | What must travel together and where must it be loaded? | Check crate size, snapped grid, ground access, orbital restrictions, tractor, exact craft, modules and concurrent documented fits. |
| Independent travel or daily use | Do you need a bunk, a particular leg without refueling, or a short replacement time? | Separate an inexpensive shuttle from a ship suited to living aboard. Show access, bed evidence, loading effort, hangar and nominal claim before asking for another preference. |

An optional follow-up is justified by a decision reversal. The [worked examples](decision-model-2026-12-12.md) show when 64 SCU, a ten-minute claim or a particular opponent changes the answer. None is a proposed universal threshold. Avoid another general personality quiz, an invented difficulty score or an earnings estimate without a route and measured cycle time.

## Reproduce the audit

These checks reproduce the historical failures. Extract `844981d` separately and copy the current `verification/audit_*.py` and `verification/audit_*.js` scripts into its `verification` folder. Run from that extracted root with the original local data folder available as `data`. See the [current checks](README.md) for the corrected application. Use Python 3.13 and the existing modern Node runtime. The Finder driver uses a disposable loopback preview and the real production client. It copies the active export and cached inputs, uses no paid service and leaves the installed caches alone. The control comparison runs when the archived `67ba5ef30b0a2fca4293af2b8d236df9be7371a2` export and the audited active revision are present. Inspect `control` in the JSON before interpreting F1. The ready-made checks need the bank identified in the equipment appendix.

```powershell
python -B verification/audit_finder.py data | Set-Content -Encoding utf8 verification/finder-replay.json
python -B verification/audit_mission.py verification/finder-replay.json --data data
python -B verification/audit_equipment.py data
python -B verification/audit_combat.py --data data
python -B verification/audit_shield_choices.py data
python -B verification/audit_target_choice.py --data data
```

For the full browser pass use an existing Playwright installation with Chromium. Node must be able to resolve `playwright`. Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` if the browser is installed in a custom location.

```powershell
python -B verification/audit_finder.py data --browser --strict
```

[Preview driver](audit_finder.py) · [matrix and assertions](audit_finder.js) · [browser actions](audit_finder_browser.js) · [single-outing replay](audit_mission.py) · [equipment](audit_equipment.py) · [combat](audit_combat.py) · [shield search](audit_shield_choices.py) · [target sensitivity](audit_target_choice.py)

The Finder prints JSON to stdout and preview logs to stderr. Without strict mode it reports suspected buyer failures separately from hard integration and arithmetic assertions. With both flags at this snapshot it **exits 1 after emitting the full report**, with 11 failed expectations spanning F1–F8 and E01. They include two checks each for F2 and F4. Zero browser errors were observed. A traceback or missing report is a different failure. Equipment and combat scripts also contain assertions pinning observations for this audit. Review them as individual issues are corrected. Local JSON receipts are reproducible and ignored by Git.

For the unchanged offline suite I used `python -B -m unittest discover -s tests -q --durations 5` and each `tests/test_*.js` except `test_browser.js`. The new real-data Chromium replay supplied browser coverage separately. No production code, scoring, installed data, dependency or configuration changes were made.

## Prioritized roadmap

Effort is relative. Small changes stay in one pathway with a regression case. Medium work crosses routes or requires review of data. Large work needs repeatable gameplay observations. Impact describes the risk to a player's choice.

| Order | Phase and change | Impact | Effort | Acceptance check |
|---|---|---|---|---|
| 1 | Immediate · Review and restore the exact equivalent fact source, warn on coverage collapse (F1) | Critical | Small | Restore 31 supported combinations on the paired snapshot. A real changed geometry still fails closed. |
| 2 | Immediate · Enforce full flight on retained builds, refresh Compare, count real bunks and fix misleading crew text (E01, F5–F7) | High | Small per fix | Titan meets the checked power requirement, Freelancer reflects four solo guns, Terrapin shows one bed, occupied crew get consistent explanations. |
| 3 | Immediate · Distinguish off-sale, unknown, partial and complete results. Select specialists from their own lists (F2, F3, F9, F12, E03, E06) | High | Small to medium | No off-sale pledge described as purchasable, zero combined matches reported correctly, #3 cannot be Best for that job. |
| 4 | Immediate · Expose branch assumptions and stock power differences. Fix reciprocal legacy duels and survival wording before reuse (F14, C03, C05, C06) | Medium | Small per route | One outcome per reversed pair. No survival shortfall counted as completion. Users can identify the comparison basis. |
| 5 | Next · Verify crew, mounts and same-equipment phase changes across Finder, editor and comparison (F4, F8, F13, C01) | High | Medium | Reject confirmed single-seat group matches. Allowing riders preserves viable groups. Every armed and quiet joint match replays on the chosen hardware or states why it cannot. |
| 6 | Next · Retain lower-cost alternatives and explain deltas. Trial the restricted shield search behind parity checks (E02, E04, E05, E07, E08, F11) | High | Medium | Same best HP and price as exhaustive small controls under identical limits. Show recharge trade-offs and unknown sellers. Keep a fallback for coupled systems. |
| 7 | Next · Compare feasible jobs in explicit units. Add optional named targets and threshold filters where they change a choice (F2, F10, F15, F16, C02, C04) | High | Medium | Reversing equivalent answers and adding a strictly worse option preserve incumbent order. Reproduce the trade, travel and Gladius cases without hiding zero-medium specialists. |
| 8 | Longer term · Measure representative pairs, crew stations, transitions, loading and operating cycles on a pinned LIVE build | High, uncertain magnitude | Large | Publish reproducible observations, ranges, exclusions and held-out prediction errors. Expand scope only where evidence improves a real decision. |

**First product slice after approval.** Fix the broken fact coverage and hard requirements first. Then pilot the one-outing check on combat plus Stealth and the cheapest HP option on owned shields. Both address a demonstrated purchase problem, can be verified against the current engine, and leave broad combat recalibration for the gameplay evidence.
