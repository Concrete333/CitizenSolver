# Section D: precomputed builds and browser ranking

Implemented locally on 13 November 2026. Nothing deployed.

Snapshot: `4.10.2-LIVE.12913470`, revision `1fc283c48f620d2e43974cb99b0dfb6ac68ddb28`.
Calculation model remains `scm-estimate-7`, validation contract 4. Engine, optimizer,
Python scoring and shortlist formulas are unchanged. Firepower still averages the
small, medium and large healthy-armor reference damage equally. Initial search
questions are unchanged; no time-to-kill or detection distances were added.

## Reproduction before editing

The real default guided combat request (65% firepower, 25% shields, 10% handling;
shop-listed equipment; full flight power; quick search) took **14.505 seconds**.
The stock cargo comparison took **0.104 seconds**. The custom-search endpoint's
single lock rejects a second concurrent search with HTTP 409.

Evidence: ignored `precompute-before-2026-11-13.json` and `.log`. The review's
architecture finding was correct. Its approximate 30-second timing was not
reproduced exactly on this machine; no substantive finding in D proved wrong.

## Changes

- `precompute.py` prepares stock profiles and up to three fits from each of twelve
  existing search recipes, separately for shop-listed and unrestricted equipment.
  It merges identical equipment/pip combinations. Conditions are 120 seconds,
  full flight power, stock mounts, and no automatic scatterguns.
- Each generation includes the snapshot/model, reviewed roster, ship/component
  reports, recipes, conditions and priority scales in its identity. Individual
  ship files survive interruption. The index is written atomically only when all
  ship records are complete. Source changes require a matching new generation.
- `ranking.js` applies the existing scores, hard constraints, acquisition rules,
  unknown-price handling, size/capacity filters and near-best shortlist in the
  browser. Full equipment details are fetched only for selected ships. Unknowns
  remain unknown, and exclusions remain visible.
- The default UI ranks saved builds. Custom local search and the existing editor
  retain different firing conditions, locks, mount edits and deeper exploration.
  Unsupported conditions are rejected explicitly rather than silently ignored.
- The local server prepares/resumes generations during maintenance and requested
  updates, with an explicit preparation button. Static reads never acquire the
  custom-search lock. Existing API origin/embedding restrictions are unchanged.
- `python -m citizensolver precompute --site builds/static-preview` writes a
  complete local static preview. Inspection, browser saves, JSON transfer and
  exact catalogue share links work without a solver API. Edited fits, common-
  conditions tests and explicit recalculation still require the local workbench.

A finite bank preserves the scoring formulas, **not every winner that a fresh
search could discover under arbitrary weights and constraints**. The UI says
this, including when no saved candidate meets a filter. No global optimum is
claimed. Stat-identical ties may retain a different equivalent equipment choice.

## Acceptance on the real snapshot

Generation: `8b58bd8724c6f7c31ece1ac08588f860ea7d6ca5aaed9ee685f310593a158595`.

| Check | Result |
| --- | --- |
| Ship records prepared | 281 |
| Ships with feasible saved fits | 273 |
| Distinct saved fits replayed | 7,009; identical metrics, exact equipment and full power records |
| Python/browser comparisons | 51 real scenarios; same selected fits, scores, priority contributions, metrics, nondominance, exclusion identities and price-coverage counts |
| Node ranking time, excluding file parsing/rendering | Median 1.91 ms; maximum 17.27 ms |
| Browser default fleet ranking, excluding downloads/rendering | 7.8 ms first ranking; 6 ms repeat |
| Initial preparation | 1,393.49 s (23 min 13 s) |
| Completed-cache reuse and static re-export | 0.434 s |
| Raw index / full detail files | 10.20 MB / 216.48 MB; details loaded per selected ship |

The default combat shortlist retains Centaurus (`0.7658824305118135`) and Aquila
(`0.7184400628870828`) with the original scores. The cargo shortlist retains
Hull C at 4,608 SCU. These are measured comparisons, not a general guarantee that
precomputation and a fresh search always select the same build.

Eight records have no feasible saved equipment fit and retain their reasons:
MOLE, MOLE BTALA and MOLE Teach (fake-radar power fields); Mustang Delta
(rocket-pod power fields); Idris M, Javelin, Tiburon and Scythe (unsupported firing
mode or missing firing-rate data). This does not invent support for those modes.
The reviewed acquisition roster still controls default recommendations.

`verification/verify_precomputed.py` repeats the real offline replay and invokes
the portable Node parity harness against the Python scoring/workbench rules.
Raw receipts are ignored `precompute-verified-2026-11-13.json` and `.log`;
preparation and warm-cache timings are in the corresponding `precompute-build`
and `precompute-warm` logs.

Chrome verification used a plain loopback static file server, with no CitizenSolver
API running on that port. Default ranking, small-size/5-million-aUEC filtering,
selection, rejected 60-second conditions with previous results retained, and a
shared Meteor build opened in another tab all passed. The HTTP log contains only
static GETs, no `/api/` requests or POSTs. No browser error logs were reported.
Screenshot: ignored `precompute-browser-2026-11-13.jpg`. The temporary server was
stopped after verification.

Portable offline checks: **107 Python tests passed (3.642 s)**, plus all six Node
checks (`priorities`, `library`, `ship_ui`, `share_links`, `editor_state`,
`ranking`). New coverage includes cache reuse/invalidation, exact fit replay,
interrupted-generation resumption, static export, traversal rejection, static
reads during a busy custom search, Python/browser parity, invalid constraints,
stale or altered detail rejection, and exact static share replay. Compilation
and `git diff --check` passed. No in-game measurement is claimed.

## Still open

Public data-serving/imagery rights, attribution requirements, production hosting,
cache/compression configuration and embedding policy remain deployment work.
No deployment was requested or performed. The static catalogue is deliberately
finite; broader recipe coverage can be assessed later using actual missed fits.
The previously documented gameplay uncertainties remain unchanged. Edited-fit
calculation stays local; moving the whole simulation/editor into the browser is
outside this ranking change.

## Qualification from the 13 November outside review

The historical 51-scenario parity result compared JavaScript with a test copy of final Python candidate selection. It did not directly call the optimizer's selection block. The initial report-keyed cache also withdrew the previous complete bank immediately on refresh, and its generic no-fit message did not identify every no-pilot-gun case. See [the second review](../plans/review-2026-11-13.md) and [the follow-up implementation](review2-fixes-2026-11-13.md) for corrections and new verification. These qualifications supersede broader claims in this historical report.
