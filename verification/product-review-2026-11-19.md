# CitizenSolver usability audit

19 November 2026 · Local revision `89a879c` · Game snapshot `4.10.2-LIVE.12913470`

**The local workbench already gives a player a reason to come back: they can change a real component, see what it does, undo it, keep two builds and test them under the same conditions. The first recommendation is the weaker part.** A player can ask for an all-rounder and see only a $300 pledge-reference ship. They can ask for mining upgrades and be quoted for two guns. They can also carry an invisible purchase budget into a ship they already own. I would address those cases before inviting beginners to rely on the tool.

## A first visit with the current catalogue

All eight activities returned stock ship cards with the budget left open. These were the actual results from the guided interface on both the local workbench and the static preview.

| What the player chose | What came back | What the player still needs to know |
|---|---|---|
| Fight | Ares Ion and Inferno, both 4,725,000 aUEC | Why either suits their kind of fighting, and what they give up for a cheaper fighter. Forty-five stock fits were ranked. |
| Haul | Hull C and C2 Hercules | What makes each usable for the hauling they have in mind. Cargo grid size alone cannot establish ease of loading, solo operation or profit. |
| Mine | Golem, Prospector and MOLE | What mining equipment comes with each. A zero cargo-grid figure beside a mining ship needs context. |
| Salvage | Five ships, starting with Salvation and Fortune | Which verified equipment or role makes the cheaper ship a suitable starting point. The list is in purchase-price order. |
| Explore | Five ships, starting with the C8X Pisces Expedition and Cutter | Why these two suit different trips. The underlying expedition and pathfinder roles are a starting point for that explanation. |
| Rescue | Five ships, including the C8R Pisces Rescue, Cutlass Red and Argo SRV | Whether “rescue” means treating a patient or recovering a ship. The source descriptions distinguish medical beds from the SRV’s towing equipment. |
| Race | Five ships, led by the M50 Interceptor | Rated straight-line speed determines the order. The card leads with cargo and shields ahead of speed. |
| A bit of everything | Constellation Mk V Centaurus alone, from 12 ranked ships | The catalogue records a $300 pledge reference and no in-game purchase for it. A beginner also needs an attainable in-game alternative. |

The activity-first question works well. Someone can get through it without knowing weapon names, power pips or armor mechanics. Retain the optional budget and technical filters, the distinction between rated capacity and required crew, and the clear separation of stock ships from later modifications. [Guided form](../citizensolver/static/index.html) · [Activity definitions](../citizensolver/workbench.py) · [Stock cards](../citizensolver/static/ship-ui.js)

## Fix these first

### 1. Keep the player’s intent intact when they change views

With a 500,000 aUEC purchase ceiling, I switched from **Find a ship** to **Improve my ship** and selected the Meteor. The budget disappeared from the form but still excluded the ship. The empty state suggested widening a budget I could no longer see. Clearing the ceiling in discovery restored five fits. Going the other way produced a different failure. After exploring a Hull A upgrade, **Find a ship** cleared my discovery budget and displayed five upgrade cards beneath “Ships with stock equipment.”

I also selected **Explore**, opened Advanced workbench, clicked its **Cargo hauling** preset and returned to Find a ship. Explore was still the pressed tile, but Show ships returned the Hull C and C2. Keep the guided activity, filters and last shortlist together. Apply purchase ceilings only while choosing a hull. Returning from upgrades should restore the exact shortlist and selected ship. Any result left visible should identify the search that produced it. [View transitions and request construction](../citizensolver/static/app.js) · [Ranking filters](../citizensolver/static/ranking.js)

### 2. Make the shortlist answer a buying decision

At a 2 million aUEC budget, **A bit of everything** ranked seven ships and showed just the 1,436,400 aUEC Nomad. The 603,288 Cutter and 610,470 Mustang Alpha met the budget. Their scores fell outside the 10% band. At the smallest preset, 500,000 aUEC, **all eight activities showed zero ships**. In Race, the 449,820 aUEC P-72 Archimedes was excluded because it needs a carrier. The fastest eligible independent racer was the 1,424,430 aUEC M50. During implementation, checking every qualifying price identified the Mustang Gamma at 1,178,100 aUEC as the lowest-cost independent option.

Keep the highest-scoring match and explain its practical advantage in one sentence. When the data supports it, also show a materially cheaper eligible choice with its trade-off, or give access to the other matches. Report how many qualified and how many are displayed. If nothing qualifies, name the binding constraint and offer one specific change. A carrier-dependent option can be explained separately while preserving the independent-travel requirement.

Respect the chosen currency throughout. **Fight → USD reference budget $100** returned the Warlock, Stalker and L-21 Wolf. All three stock cards showed only aUEC. The catalogue’s dollar references were $85, $60 and $100, and it had no recorded pledge sale for the Warlock. Put the matching currency and acquisition evidence on the card. For an unlimited budget, distinguish an in-game purchase, rental and pledge reference at a glance. [Shortlist and market filtering](../citizensolver/static/ranking.js) · [Card prices](../citizensolver/static/ship-ui.js) · [Price details and empty state](../citizensolver/static/app.js)

### 3. Make each upgrade answer “what am I buying?”

**Mine → Drake Golem → Choose ship & see upgrades** silently selected shield capacity as the goal. The first card emphasized mean gun damage and quoted 37,500 aUEC for three changed ports. I replayed three fits in the current calculator with the same firing duration, full flight power and recorded seller prices. All three were feasible.

| Drake Golem fit | Shield HP | Mean reference gun DPS | Changed parts |
|---|---:|---:|---:|
| Stock | 2,160 | 49.5 | 0 aUEC |
| Change only the shield | 3,000 | 49.5 | 15,000 aUEC |
| First recommended fit | 3,000 | 163.4 | 37,500 aUEC |

The extra 22,500 bought two Deadbolt I cannons. A miner who wants more protection can spend 60% less for the same shield result. Every one of the five recommended Golem fits reached 3,000 shield HP. None offered the shield-only change. For a hauling example, the first Hull A upgrade advertised a jump from 49.5 to 163.4 gun DPS. The cargo grid stayed at 64 SCU.

After the player picks the hull, ask what they want to improve or offer a named, clearly explained default. Show stock as an editable starting point. Surface the lowest verified parts cost found for the chosen benefit and identify what the more expensive alternative adds. Keep mining and salvage performance unscored until there is evidence to model it. In the meantime the catalogue already identifies the Golem’s Pitman mining laser and ore pods, useful facts for a player choosing their first miner. [Upgrade handoff](../citizensolver/static/app.js) · [Score tie-breaking](../citizensolver/static/ranking.js) · [Parts pricing](../citizensolver/equipment.py)

### 4. Let people change one thing and trust the comparison

The local editor successfully changed a Golem’s Surveyor-Lite radar to a shop-listed Tige, applied it, undid it and restored the original. A named fit could be saved, opened from a share link, duplicated, compared and recalculated as a separate copy. Several interactions undermine that otherwise useful loop.

| Reproduced behavior | Consequence and requested behavior |
|---|---|
| Change visible priorities after opening a build, then **Optimize unlocked equipment** | The request uses the original weights and limits. A fresh top-level search drops the locks on selection. Let the player optimize for their newly chosen goal while keeping their locked components. |
| Compare two Meteor fits with the same gear and different power allocation | The second fit silently disappears. The two fits had the same 2,690.3 mean DPS but **943.1 versus 280.9 shield HP/s**. Distinguish exact gear, power and firing conditions, label the columns and show the metric that changed. |
| Compare saved builds with no editor open | The hint promises 120 seconds and all hits. A checked build saved at 60 seconds and 35% hits supplied those values instead. Show the effective conditions beside Compare and let the user set them there. |
| Lock a drafted cannon before applying it, then share or undo | Sharing pins the previously installed laser. Undo after Apply restores the laser with the new lock still active. Track drafts separately from the applied state and restore gear and locks together. |
| Swap four Meteor laser cannons to Mantis guns and use exact pips | The UI still permits four weapon pips, while the new fit permits one. Show the revised bounds or identify the failing subsystem and its allowed range. |

[Selected-build actions](../citizensolver/static/editor.js) · [Card comparison](../citizensolver/static/app.js) · [Saved comparisons](../citizensolver/static/saved.js)

### 5. Deliver the experimentation loop on the version players receive

The static preview can discover, filter, compare recorded values, save and reopen a catalogue build link. On the same Golem fit the local editor had eight component selectors. The static preview had none. It still displayed editable firing-test fields, but its saved comparison could only display existing values. Some constraints the browser ranker already supports, including minimum weapon reach and minimum shield HP, are also hidden there.

For the planned website, decide how a visitor will change equipment, redistribute power, see the recalculated result and compare it to stock in that same session. These are the actions that make returning worthwhile. In the meantime, expose the supported browser filters and make each remaining capability clear at the point of use. [Static capability controls](../citizensolver/static/app.js) · [Editor](../citizensolver/static/editor.js) · [Existing static scope](../README.md)

## First load, recovery and repeat visits

- **First launch.** Local startup can open the finder before its first set of saved builds is ready. Show ships is enabled and then directs a beginner to “Refine”, a label missing from the guided page. The actual local fallback is three controls deep. A previous cold preparation took 23 minutes 13 seconds. Give a new user a working stock search immediately, or put preparation progress and the working fallback beside Show ships. [Launcher](../citizensolver/launcher.py) · [Search startup](../citizensolver/static/app.js) · [Earlier cold measurement](precompute-browser-2026-11-13.md)
- **First mobile result.** Before images, page assets or options, the current Fight shortlist requires 8.35 MB of ranking and ship files, about 1.64 MB with the local server’s gzip setting. Race requires 13.18 MB, about 1.98 MB compressed. The app waits for every shortlisted ship’s file before displaying any card. A failed detail fetch can therefore cost the player the whole shortlist. Deliver stock facts first and load complete equipment details when opened. The displayed ranking milliseconds exclude download and decoding. [Fetch path](../citizensolver/static/app.js) · [Transport measurements and prior work](catalogue-coverage-2026-11-13.md)
- **Keyboard and phone navigation.** Activity selection already has native buttons and a pressed state. On a narrow screen the whole form precedes the results. Submitting updates the cards without bringing the result heading into focus. Choose, Compare and Saved builds scroll without moving keyboard focus to the destination. Bring the new heading or status into view and give it focus when the user explicitly navigates there. Verify the return trip on a phone and with a screen reader. [Page structure](../citizensolver/static/index.html) · [Navigation handlers](../citizensolver/static/app.js) · [Earlier 390 px checks](README.md)
- **Returning to saved work.** Save named copy, Duplicate and Recalculate preserve originals. There is no per-build delete or rename. A real Carrack save occupied about 119 KB as UTF-8 JSON. A simulated 5 MiB store counting UTF-16 bytes filled after 21 copies, with the 22nd rejected. Actual browser limits vary. Add a way to rename and remove an individual experiment while preserving the others. An invalid share URL also sends its error to the hidden library panel on the default screen. Show that error where the link opened. [Library storage](../citizensolver/static/library.js) · [Library actions and share handling](../citizensolver/static/saved.js)

## The player walkthrough I would use for acceptance

| Give a new player this task | Observable success |
|---|---|
| “You have 2 million in-game credits. Pick something versatile and keep money for equipment.” | They find an achievable choice and a cheaper alternative, explain the difference in their own words and point to the price in their currency. |
| “You are new to mining. Pick a ship and decide whether its first upgrade is worth buying.” | They identify its mining equipment, distinguish a shield upgrade from a mining improvement, and can see exactly what the extra spend buys. |
| “You already own a Meteor. Try a quieter fit but keep a particular gun, then compare it with your original.” | The earlier ship budget never blocks them. The gun stays locked, the new priorities take effect, and both fits appear with their relevant differences. |
| “On your phone, return to yesterday’s build, try another setup and share the one you prefer.” | They reach results, save and reopen both versions, inspect the comparison conditions and remove the experiment they no longer want. |

These tasks can be run with first-time players without explaining the interface first. Watch where they hesitate and ask them to explain their choice afterward. That is the remaining evidence needed for whether people understand the recommendations and would return.

## Verification scope

On 19 November I exercised the actual interface scripts against the full local catalogue and the static build files in a DOM harness. I used the local API for component application, exact replay, common-condition comparison and recalculation. Targeted checks also exercised the ranking, save/share, priorities, component state and comparison logic. Six JavaScript suites and six focused Python comparison tests passed. The repo’s [prior verification](README.md) records Chromium and 390 px walkthroughs and [10,277 exact build replays](catalogue-coverage-2026-11-13.md).

A live Navigator stock refresh was running during this audit. The new walkthroughs ran outside Chrome. Phone layout, screen-reader behavior and network latency on a physical device still need direct observation. The prices above are the stored reports for this snapshot. Player appeal and in-game combat outcomes require separate evidence.
