# Second review follow-up — 13 November 2026

The [outside review](../plans/review-2026-11-13.md) was committed and linked first, in `dfae99a`. The owner then approved role-first, stock-first discovery, with upgrades after choosing a ship. No deployment was performed.

All real-data checks used `4.10.2-LIVE.12913470`, snapshot `1fc283c48f620d2e43974cb99b0dfb6ac68ddb28`, model `scm-estimate-7`, validation contract 4. Source snapshots and downloaded price reports were not refreshed. The preview servers disabled automatic updates and were stopped after verification.

## Reproductions

`python verification/review2_verify.py --before` loads the reviewed `dcac122` ranking/picker scripts and the original 7,009-build bank. It reproduced:

- Default combat: Centaurus and Aquila. Centaurus showed 4,985.3 reference DPS versus 924.8 stock, with 1,345,660 aUEC of parts.
- 500,000 aUEC combat: P-72 and P-52. Eight reviewed, route-bearing ships had no fitted quantum drive.
- 5 million aUEC combat: Ion alone. The full top 15 matched the reviewed large-hull ordering.
- A partial `cutlass` query put the unreviewed PYAM records ahead of the real Black.

Before editing the cache, changing only either report's `downloaded_at` made the ready descriptor false. The real component report was stale under the server's 24-hour rule. The before receipt is `review2-before-2026-11-13.json`; detailed old-code reproductions are in `review2-reproduced-2026-11-13.json` (ignored local evidence).

## Changes

**Cache and prices.** Physical generations now depend on the snapshot, model, reviewed roster, recipe set, conditions and available component identities. Prices, sellers' quoted amounts and download timestamps update an index overlay. Hydration and exact static replay apply current component prices instead of trusting old shopping totals in ship files. Changed parts must still have a current seller in shop mode, including on a fallback bank.

The latest complete bank on the **same snapshot and model** stays usable while another is prepared. Browser index caches include the price-overlay version; immutable ship details can remain cached. Completed publication prunes managed generation directories to current plus previous, in both the data folder and static preview. Interrupted work remains resumable until a complete publication permits cleanup. A new snapshot/model still needs its own bank; old-version calculations are never relabeled as current.

**Guided discovery.** Eight activities map to explicit exported role labels. Optional budget bands/custom amount, size and maximum rated capacity follow. Capacity remains informational; “Players available” is not restored. Discovery uses stock equipment. Combat, general-use and hauling retain their existing priority formulas and weights; racing uses the existing rated-speed objective. Mining, salvage, exploration and rescue list known facts by purchase price, with no invented activity-performance score. Mining cards explicitly distinguish cargo grid SCU from ore capacity.

Discovery excludes ships without a fitted quantum drive with a carrier-dependency reason. Exact-ship browsing remains available. Shortlists retain qualifying trade-offs, then fill up to five with unique near-best runners-up inside the existing 10% score window. This still produces fewer than three when evidence or constraints leave fewer close matches.

**Cards and follow-through.** Stock cards show exact-record pictures where available, price, rated capacity, plain role descriptions and known figures. Selecting a ship opens upgrades; upgrade cards visibly show stock damage, fitted damage, changed-port count and parts cost. A Compare button adds ships/builds directly to a table. Component editing, saves, share links and firing scenarios remain available after selection. Initial target questions, destruction times and detection distances were not added.

Expert controls, weights and saved-library import/share fields are outside the guided view. The ineffective gimbal/fixed switch is hidden; validated APIs and exact mount replay remain. Picker priority now applies across display names, with reviewed player records that have acquisition evidence first. Exclusions use qualified picker labels.

**Saved builds and transport.** Added stealth, balanced, the existing hauling preset and a 2,500-metre reach recipe. The bank now has 8,494 fits. Index entries carry specific no-pilot-gun reasons. Static views hide unsupported condition controls and restore supported defaults; failed file loads produce useful errors instead of JSON syntax errors.

The local server supports gzip, ETags and revalidation; immutable ship files can be cached. The final Python selection function is shared by the optimizer and the bank parity oracle. Score curves, physical calculations and model version did not change.

## Verification

| Check | Result |
| --- | --- |
| Offline Python suite | 112 passed; 16 affected tests also rerun after the final explanation fix |
| Browser-script suites | All six passed: priorities, library, ship UI, share links, editor state, ranking |
| Real exact replay | All 8,494 fits matched metrics, equipment and power |
| Existing real ranking scenarios | 52 browser/Python matches using the shared production selection function |
| Guided role/budget/size sweep | 160 browser/Python matches; stock equipment, valid roles, quantum drives, routes and known budgets checked |
| Sweep result counts | 94 nonempty searches; 29 returned one ship. This is a different grid from the review's 1,632 cases, so the percentages are not directly comparable |
| Real price-only refresh | 1.97 seconds with the optimizer patched to fail if called; same generation, ready throughout; original overlay restored afterward |
| Startup maintenance | Offline regression executes the actual stale-report maintenance sequence with mocked external reads; no optimizer call |
| Interrupted rebuild / changed seller set | Previous bank remains ready; removed seller cannot remain shop-eligible; current and previous generations retained |
| Additional preparation | 23 min 44 s; old candidates reused, 1,485 additional fits retained |
| Warm static re-export | Approximately one second with an already current index |
| Real transport | 14,963,641-byte index compressed to 2,009,376 bytes; `gzip`, ETag/revalidation headers checked |
| Retention | Two generations in data and two in the static preview |

Commands and local receipts:

```powershell
python -m unittest discover -s tests -q
python verification/verify_precomputed.py --receipt review2-replay-2026-11-13.json
python verification/review2_verify.py
python verification/review2_verify.py --fits
python -m citizensolver precompute --site builds/static-preview
```

The browser walkthrough used the real bank in the local app and a separate static-only HTTP server. It checked 500,000 and 5-million combat searches, direct Ion/Inferno comparison, upgrade costs, mining discovery, exact Cutlass picker selection, selected-build tools and hidden static condition controls. At 390 px there was no horizontal overflow. Static discovery and upgrades issued **zero API requests**; no browser console errors were observed. Screenshots are `review2-desktop-2026-11-13.jpg` and `review2-mobile-2026-11-13.jpg` (ignored local evidence).

## Limits still open

- The bank is finite. In 12 fresh-search comparisons across Gladius, Cutlass Black, Freelancer MAX and C1, all four old 2,500-metre no-fit gaps became feasible. Cutlass's saved reach fit still scored below the fresh quick search. The two old `EM <= 8,000` gaps (Freelancer MAX and C1) remain; several weighted-stealth requests also still benefit from a fresh solve. New recipes do not establish a global optimum.
- The unchanged closeness rule still permits short lists. Unfiltered combat returns the two Ares variants; hauling returns Hull C and C2; general use returns Centaurus. Mining returns three; salvage, exploration, rescue and racing return five. Forcing three to five in every case would require a different closeness rule or more evidence.
- Incremental preparation is still expensive when physical candidate inputs change. Price refreshes avoid that work; new availability, recipe, model or snapshot changes can require it.
- The index is still large and duplicates some report/validation information. Further slimming, production compression/caching, hosting, embedding policy and public data/imagery rights remain deployment work. Python's simple static test server does not supply production compression.
- Broader capacitor/power calibration, scattergun spread, mixed/explosive damage and remote-turret pilot control remain unverified. No new mechanics were guessed. The Windows launcher and live network refresh were not exercised; startup behavior was covered with controlled offline external-read replacements.

No finding in the second review was overturned by this follow-up. The earlier broad claims about fallback availability, universal no-fit reasons, picker order and direct optimizer parity were overstated; the historical reports and master plan now say so explicitly. The earlier shield-target correction remains unchanged.
