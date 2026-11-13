# Constrained builds and catalogue downloads — 13 November 2026

The remaining constrained-search cases from the [second-review follow-up](review2-fixes-2026-11-13.md) now match or beat a fresh quick search. The ranking download is smaller despite the larger candidate bank. No scoring formula, model version, physical calculation or initial question changed. Nothing was deployed.

All checks used the existing **4.10.2-LIVE.12913470** snapshot, revision `1fc283c48f620d2e43974cb99b0dfb6ac68ddb28`, model `scm-estimate-7`, validation contract 4. No game data or price reports were refreshed. Temporary verification servers had automatic updates disabled or served static files only, and were stopped afterward.

## Reproduction and coverage

Before changing the recipes, `verify_catalogue_coverage.py --before` compared the previous 8,494-build bank with twelve fresh searches: Gladius, Cutlass Black, Freelancer MAX and C1, each with 2,500 m minimum gun reach, 8,000 maximum EM, or 20% firepower / 80% stealth. Fresh searches used the same quick-search limits: beam 3, one pass, 3,000 evaluations, shop-listed equipment and full flight power. Two saved searches were empty and five had lower scores than the fresh result; the remaining five matched or exceeded it. Thus the review's remaining coverage findings were reproduced, not overturned.

Three recipes were added for every ship in both shop and unrestricted modes: the existing 65% firepower / 25% shields / 10% handling objective with the EM ceiling, that objective with the reach requirement, and the 20/80 firepower/stealth mix. Preparation chooses the compatible previous bank with the most completed recipes and solves only the missing recipes, plus stock profiles. Earlier exact builds are retained.

| Previously deficient case | Previous saved score | New saved score | Fresh quick score |
| --- | ---: | ---: | ---: |
| Gladius, EM ≤ 8,000 | 0.282806351 | 0.311238160 | 0.311238160 |
| Cutlass Black, reach ≥ 2,500 m | 0.333163164 | 0.353512001 | 0.353512001 |
| Cutlass Black, 20/80 firepower/stealth | 0.476364511 | 0.481048260 | 0.481048260 |
| Freelancer MAX, EM ≤ 8,000 | No fit | 0.415272854 | 0.415272854 |
| Freelancer MAX, 20/80 firepower/stealth | 0.401291789 | 0.412809551 | 0.412809551 |
| C1, EM ≤ 8,000 | No fit | 0.369302776 | 0.303928944 |
| C1, 20/80 firepower/stealth | 0.348366864 | 0.349451867 | 0.349451867 |

The table rounds for readability only. Full-precision comparisons are in the local receipts. MAX's selected low-EM fit is **6,450.534090909091 EM** and C1's is **5,266.1375 EM**. All twelve cases now meet or exceed the fresh quick result. The C1 improvement beyond the quick result comes from considering the combined recipe bank; neither bounded search establishes a global optimum.

Preparation took **948.205 seconds** (15 min 48 s). The new generation is `c64ec8365a8778517c96a7810c77dcfc2e56d7c8f05353c5fa7533b904a68917`, with **10,277 builds**, up by **1,783**. All **8,494** earlier builds retain identical metrics, equipment, power, swaps and mounts. The previous complete bank remained ready on the same snapshot/model while preparation ran. Current and previous generations remain in both the data folder and local static preview.

## Download format

The browser now requests `ranking.json`. Repeated metric names and identical values are stored once per ship, with candidate rows referring to exact numeric values. `BuildRanking.decode` reconstructs the expanded index before the existing ranking code runs. Nulls, zeros, precision, candidate order, deduplication keys and all other metadata are preserved. The expanded `index.json` stays available for local inspection. Price-only updates refresh both index forms without solving or rewriting ship details.

| Ranking payload | Before, 8,494 builds | After, 10,277 builds |
| --- | ---: | ---: |
| Uncompressed browser download | 14,963,641 bytes | 7,275,272 bytes |
| Gzip at the local server's level 5 | 2,009,377 bytes | 1,596,347 bytes |

This is **51.4% less uncompressed** and **20.6% less with gzip**, including the additional builds. The new expanded verification index would be 17,642,101 bytes; the compact representation is 58.8% smaller than that. Real local HTTP requests confirmed gzip delivery, ETag and 304 revalidation. The old gzip size differs by one byte from the prior report because its overlay version changed when compact-file support was added; source reports and prices did not change.

This reduces the ranking download, not total disk use. Per-ship detail files grew to 319,705,869 bytes as builds were added; the browser fetches them only for ships it opens or displays.

## Verification

- **114 offline Python tests**, all **six JavaScript suites**, compilation/syntax and diff checks passed. The new synthetic regression reproduces an empty low-EM bank when hull cross-section masks EM differences, then verifies constrained coverage and incremental reuse. Transport regressions cover exact precision, null versus zero, heterogeneous older records, bad encodings, HTTP caching and Python/browser parity through decoding.
- All **10,277 builds replayed exactly** through the engine, including equipment, metrics and power.
- **224 Python/browser comparisons** passed: 52 existing scenarios plus 160 guided role/budget/size combinations and the twelve constrained cases. The decoded real index also deep-equals the expanded index.
- All **160 guided stock-search results and scores** are identical to the previous bank. The formulas and equal small/medium/large firepower weighting are unchanged; better upgraded fits can rank differently because more candidates are available.
- The existing synthetic browser journey passed saving, editing, comparison, keyboard use and 390 px layout with the new download format.
- A separate Chromium walk-through used the real static preview: combat, mining and hauling results, both low-EM requests through the browser ranking path, and 390 px layout. It fetched `ranking.json` once, fetched no expanded index and made **zero API requests**, with no application page errors or horizontal overflow. External images were blocked so this remained an offline check.

Repeatable commands:

```powershell
python -m unittest discover -s tests -q
python verification/verify_catalogue_coverage.py --before
python verification/verify_catalogue_coverage.py
python verification/verify_precomputed.py --receipt catalogue-replay-2026-11-13.json
node verification/verify_catalogue_browser.js
```

The before command explicitly uses the retained previous generation, not the new bank. The browser command needs the existing Playwright/Chromium installation as described in the README. Ignored local evidence: `catalogue-coverage-before-2026-11-13.json`, `catalogue-coverage-verified-2026-11-13.json`, `catalogue-replay-2026-11-13.json`, `catalogue-transport-2026-11-13.json`, `catalogue-browser-2026-11-13.json`, and desktop/mobile `catalogue-*-2026-11-13.jpg` screenshots.

## Still open

The bank remains finite. These checks close the twelve reproduced comparisons, not every possible combination of EM/IR, shields, reach, velocity, priorities and other requirements. Custom local searches remain available; no global optimum is promised. The unchanged 10% shortlist rule can still produce fewer than three ships. Physical-input preparation still takes minutes. Further payload splitting, public serving rights, hosting and production caching remain open. All previously documented gameplay uncertainties remain unverified; no mechanics were guessed, no initial target questions were added, and no time-to-kill or detection distances were introduced.
