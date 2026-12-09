# First-player trial

19 November 2026 · CitizenSolver local calculation preview · Game snapshot `4.10.2-LIVE.12913470`

A fresh GPT-6.2 Sol participant received the starting page and the four [player tasks](product-review-2026-11-19.md#the-player-walkthrough-i-would-use-for-acceptance). It had an empty Chromium profile and access to the rendered interface. It saw none of the source code, audit, expected answers or review history. For the return visit it closed and reopened the same browser profile at a 390 px touch viewport. Both copies of the Meteor remained in the library.

## What the participant could explain

| Task | Choice and reasoning | Where the interface got in the way |
|---|---|---|
| Buy a versatile ship with 2 million aUEC | Chose the Nomad at 1,436,400 aUEC for its 24 SCU of cargo and 6,480 shield HP. The Cutter held 4 SCU, had 2,160 shield HP and cost 603,288 aUEC. The participant could explain why either buyer might choose differently. | It subtracted the price to get its 563,600 aUEC reserve. “7 qualified · showing 2” gave it no route to the five omitted ships. It could quote SCU but could not explain what that capacity meant for hauling. |
| Buy a first mining ship and decide on its first upgrade | Chose the Drake Golem at 1,005,480 aUEC. It identified the Pitman Mining Laser and Drake Ore Pod, and chose to try stock before spending 15,000 aUEC to raise shields from 2,160 to 3,000 HP. | It looked in both the goal picker and equipment editor for a mining improvement. It could explain the protection benefit, but could not tell whether the tool knew anything about rocks or extraction yield. |
| Keep a Meteor gun and make the ship quieter | Locked the upper-left FL-33, optimized for lower signatures and verified the gun remained. In Saved builds it found the modeled signature fell from 12,853.49 to 9,027.83, with 1,848 fewer shield HP. It understood why emissions cannot establish a detection distance. | The first Compare fit table omitted the reason for the experiment. The tester had to save both builds and open a second comparison to find the signature. It could not reconcile the two different DPS figures. The ammunition row displayed an internal port path. |
| Try another setup on a phone-width return visit and share the preferred build | Duplicated the quiet fit, restored its stock Ecouter radar and saved 176,000 aUEC in changed parts while keeping the gun lock. It opened its preferred copy in a second tab using the share link and checked the name, radar and stats. | Port labels split into fragments including “rada/r” and “pow/er/plan/t”. The Lock control was squeezed against the right edge. The local link worked on the same machine. |

The reviewer reproduced the shortlist, budget, mining and comparison issues against a copy of the pre-change application. In Chromium the 390 px editor occupied exactly 390 px, yet “shield generator 1” wrapped across five lines. Testing page width alone had missed that problem. On the Meteor the direct table gave 2,218.4 versus 2,562.7 mean DPS, while the saved table gave 3,217.83 versus 4,694.68 engagement DPS. These were different measurements of the same two fits.

## Changes returned through review

- The first recommendation still shows the preferred match and the cheaper alternative. Players can reveal every other qualifying ship and return to that list after opening a fit. A purchase budget brings its currency and the funds left after the ship price to the front of the card. The shared cargo explanation gives a one-box example and explains why cargo-grid layout and mission requirements also matter.
- Selecting a mining hull identifies its exported equipment and explains which upgrades the tool can evaluate. A player can choose stock or buy protection knowing that mining yield and mining-tool changes are outside the calculation.
- The quick comparison and saved comparison now put raw gun DPS, mean reference gun DPS, EM, IR and overall signature side by side. The labels distinguish impact damage before defenses from damage against three armor references over the recorded duration. The common firing test identifies ammunition by weapon and mount.
- At phone width, the editor groups each port name with its equipment picker and lock. The share action explains what a local address opens and how to transfer a build to another device with a matching installation.

The reviewer compared 160 combinations of activity, price limit and ship size. All retained the same recommended ships, order and scores. In the 47 searches with additional eligible ships, 371 extra rows agreed between a static export and a fresh local catalogue without a precomputed bank. The four original player tasks used the installed data. The remaining figures describe this snapshot.


## Verification before the restart

The owner paused work for a PC restart. All application edits and the refreshed static export are on disk. The trial previews and waiting test runners were stopped.

- The revised screens passed a real Chromium walkthrough. The 2m shortlist expanded to seven, opened the Origin 100i and restored all seven on return. An empty-profile replay of the shared quiet Meteor opened on a different local preview. At 390 px, all 14 port labels occupied one line, the pickers measured 325 px wide and every lock target was 44 px high. The static export and a local server without an upgrade bank both passed the shortlist, price-currency and empty-search recovery checks.
- The participant reread the revised copy and could explain both DPS values, the modeled signature trade-off, mining limitations and manual transfer. They still questioned “stationary SCM” and whether an owner pays the displayed hull price. The reviewer also found the same Meteor showing a missing hull price in one column. The implementer clarified SCM, EM, IR, and parts versus hull cost. The final direct-render check showed 4,309,200 aUEC and a $260 pledge reference for the same hull in both columns.
- Windows passed 117 Python tests in 4.897 s and six JavaScript suites. The slowest Python tests covered HTTP health/evaluation (0.621 s), static routes (0.607 s) and share replay (0.546 s). Timings are retained in the local `first-player-trial-windows-2026-11-19.log`. All 10,277 fits exactly replayed and 52 reference-ranking scenarios passed.
- Two checks were outstanding at the pause: the synthetic Chromium regressions and the real-browser check of the final Meteor comparison and shared lock. The interim cross-profile browser check confirmed the saved build name. The first Navigator idle check preceded a refresh which overlapped part of the initial participant walkthrough. Subsequent Chromium verification waited for idle and checked for new work during execution.

## Final acceptance after the restart

Both remaining Chromium checks passed. The desktop and 390 px regression suite exercised discovery, saving and reopening, preferences, duplication, apply, undo, reset, comparison, recalculation, archived imports and keyboard navigation.

In the installed catalogue, both Meteor columns showed the same hull price of 4,309,200 aUEC and pledge reference of $260. The from-stock parts estimates were 0 and 542,135 aUEC. The screen explained electromagnetic and infrared emissions in regular combat flight mode with the ship at rest. The reviewer opened the shared quiet fit in an empty browser profile on a separate local preview, expanded the equipment editor and verified the upper-left class 2 port still had its lock checked and its FL-33 Cannon fitted. All 14 equipment labels fit on one line at 390 px. The saved local receipt is `first-player-trial-browser-2026-11-19.json`.

The original participant then read the complete final results and comparison text. They found the other five eligible ships, explained the Nomad’s 563,600 aUEC reserve and compared its 24 cargo units with the Cutter’s four. They distinguished extra protection on the Golem from unmodeled mining yield. On the Meteor they interpreted 542,135 aUEC as a from-stock parts estimate that could be lower if they already owned parts, and explained both DPS measures and the shield trade-off. They reported no remaining material confusion about the comparison. This was a readback following the original unaided trial. Direct observation with human players and physical-device testing remain open.
