# CitizenSolver implementation verification — 11 November 2026

Implemented the [review follow-up](product-review-2026-11-11.md) in priority order. The existing master-plan edits and review document were preserved. No public deployment, live game action, resale operation or in-game measurement was performed. The current local server was left running on model 3; restarting CitizenSolver loads model 4 and the updated UI.

## Delivered behavior

- Missing component labels fall back to exact class identities. Required power, cooling, shield and weapon fields are validated independently; missing signature or reach evidence remains unknown. Unsupported ships are excluded individually without swallowing programming errors.
- Unsupported stock weapons no longer prevent supported compatible replacement searches. Supplied seeds and locks are respected; unavailable stock comparisons carry a reason. A single supported alternative remains searchable even when every other choice is unsupported.
- Guided Find a ship / Improve my ship entry asks for activity, available players, optional currency budget and minimum cargo. Detailed weights, capacity/hangar/range limits and search controls remain in refinement. Full flight-controller power is reserved by default. Target conditions appear only after selection.
- Shortlists explain preference contributions, principal compromises, acquisition evidence and unknowns, with stock comparisons where available. Exact variants remain selectable; identical outcomes are collapsed. Rated crew capacity is not interpreted as required crew. Shield regeneration is displayed beside capacity; all-hit scattergun and unmodeled flight/survivability/crewed-combat limits are explicit.
- Named browser saves retain exact equipment including unchanged stock, pips, snapshot/model versions, preferences, constraints, locks, test conditions and original calculations. Reopen, duplicate, applied-build undo/reset and JSON import/export work. Archived results remain readable; recalculation creates a separate copy and differences. Incompatible equipment/topology is rejected without substitutions.
- Changed-part shopping lists group exact components and quantities, report unit/subtotals and all cached seller locations/patches/dates, and distinguish incomplete totals from zero. Recorded sellers/stock and unrestricted theorycrafting remain available.
- Automatic data discovery stages standard and raw sequence records, joins by exact class and UUID, checks the shared activation contract, and atomically replaces only validated snapshots. Content-derived snapshot identity is separate from Git source revision. The previous manifest/snapshots survive rejection. LIVE/PTU, observation/download times, model version and coverage stay distinct. Cached maintenance does not block cached searches.
- Saved loadouts can be compared under a common duration and assumed hit fraction, with physical/energy/thermal potential, separate distortion, 31 timeline samples and ammunition remaining. Target shield capacity and nominal regeneration are facts only. Disable/destroy times are null; no summed-HP/raw-DPS shortcut is used.

## Portable offline checks

Windows Python 3.13:

```
python -m unittest discover -s tests -q --durations 20
63 tests passed in 1.514 seconds
```

Slowest tests: HTTP/editor integration **0.611 s**; browser-assets/background-search HTTP integration **0.524 s**; activation identity/field/regression checks **0.027 s**; saved CLI replay **0.027 s**; channel/series/downgrade checks **0.025 s**. Full timings are retained in ignored `improvement-offline-2026-11-11.log` beside this report.

`python -m compileall -q citizensolver tests` passed. `node --check` passed for every browser JavaScript file. The priority-budget check retained exactly 100% through **808 sequential edits**. The new library checks passed save/reopen, independent duplication, version separation, difference reporting, import and storage-quota failure.

Fixtures are synthetic and self-contained. They cover the two confirmed search regressions, absent physics/signatures, compatibility/locks, unsupported sequence and charged weapons, mixed energy/ballistic power, low/high power, heat recovery, finite ammunition, multiple generators, separate distortion, crew/cargo requirements, shopping quantities/incomplete totals, and the update failure/replay contract. They do not read the developer catalogue.

## Browser journeys

`tests/test_browser.js` used installed Playwright with Chromium headless shell 1254, against a temporary synthetic server. Passed guided search, initial progressive disclosure, exact named save/reopen, preference persistence, duplicate/edit/undo/reset, common-condition comparison, recalculated copies retaining the original, archived JSON import/reopen, keyboard navigation and a **390 × 844** mobile viewport with no document overflow. No application page errors occurred. The temporary server and browser closed after the test.

Evidence beside this report (ignored): `improvement-browser-2026-11-11.log`, `improvement-desktop-2026-11-11.jpg`, `improvement-mobile-2026-11-11.jpg`. Browser tests are optional developer checks; the regular offline suite needs no browser installation. Navigator had no unfinished refresh/sync runs before browser verification.

## Fresh installation and read-only catalogue evidence

An isolated `data/fresh-start-verification-2026-11-11` installation discovered public source commit `1340c8303709904165e2da0fa7060bce0624260b`, still labeled **4.10.2-LIVE.12881860**. It imported **145 exact raw sequence records**, passed activation, and modeled **264 / 273** stock ships. The resulting enriched snapshot is `abd7ea3b4a48b9e1905b4fe9cd80f028d2e54468`. The cold check completed in **23.09 seconds**. It did not replace or relabel the active local 12913470 extraction.

The existing **4.10.2-LIVE.12913470** snapshot was read only: **264 / 273** stock fits evaluate, **260** are feasible, and **9** return explicit unsupported reasons. The review's nine missing-name crashes are fixed; stricter physics validation also excludes the three MOLE variants whose fake radar lacks required power evidence. The remaining unsupported weapon mechanics are not fabricated.

Both historical same-build Meteor reference fits still match recorded alpha/burst/sustained damage within **0.02** absolute tolerance. This is agreement with the recorded manual reference, not a new game measurement.

Representative bounded searches (one pass, beam 3, at most 3,000 evaluations, full flight power) all returned a feasible result:

| Ship | Goal | Evaluations | Stock comparison |
| --- | --- | ---: | --- |
| Zeus ES | Pilot damage | 945 | Available |
| Polaris | Shield regeneration | 3 | Available; no verified pilot guns for a pilot-damage objective |
| Defender | Pilot damage, locked `AMRS_AAgun_CC_S3` replacements | 1,029 | Unsupported Singe primary mode, explained |
| San’tok.yāi | Pilot damage, same locked replacements | 660 | Unsupported mixed sequence, explained |
| Meteor | Pilot damage | 906 | Available |

Locks were retained in both replacement searches. Detailed local evidence: ignored `improvement-catalogue-2026-11-11.json` beside this report. These diagnostics are separate from portable regression fixtures.

## Remaining accuracy and distribution limits

All-hit scattergun ranking, preset preference weights, capacitor sharing, transient heat/signatures, power-dependent flight and large-ship generator behavior still need representative in-game measurement. Pilot-only scores cannot establish fully crewed combat performance. Required crew, solo practicality, hauling profitability and live purchase availability remain unknown or outside the model.

Weapon-versus-defense response needs verified shield faces, absorption/resistance/delays, armor interaction, penetration, critical parts and explicit disabled/destroyed criteria before displaying outcome times. Motion/aspect/environment and detection distance remain unsupported. The current shared-condition comparison reports supported damage potential and defense facts only.

The tested automatic contract currently accepts the 4.10 series and rejects coverage regressions/new series pending model work. It does not certify gameplay mechanics. Public dataset/imagery serving rights remain unresolved; exporter licensing alone is insufficient. Runtime packaging, URL sharing, production hosting and broader activity models remain on the [existing master plan](../plans/MASTER-PLAN.md). Browser saves are local storage, with JSON export/import for backup.
