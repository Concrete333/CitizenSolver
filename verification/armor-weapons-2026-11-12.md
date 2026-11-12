# A3, A4 and A5 — research and verification

Implemented after `47fadb6`, against the real **4.10.2-LIVE.12913470** snapshot. Model **scm-estimate-7**, activation contract **4**. No in-game testing was possible. This is a limited reference estimate, not a claim that combat mechanics have been fully verified.

## Evidence and boundaries

- [CIG Alpha 4.7 patch notes](https://robertsspaceindustries.com/comm-link/Patch-Notes/21070-Star-Citizen-Alpha-47), Ships & Vehicles / Engineering Armor: healthy armor can block individual projectiles; damaged armor admits smaller projectiles; weak subparts differ. This establishes a gate, not a complete damage simulator.
- [Erkul calculator](https://erkul.games/calculator), manually inspected on **4.10.2-LIVE.12913470** on 12 November: its penetration explanation explicitly tests per-pellet alpha after shields against hull deflection. Its defense panel separately displays hull damage reduction and armor self resistance. We use that interpretation only for pure impact damage, shields down, full armor, ordinary hull hits. No private API was used. Exact threshold equality, mixed damage tracks and explosive damage were not established by this evidence and remain unknown.
- [SPViewer Gladius](https://www.spviewer.eu/performance?ship=aegs_gladius) was inspected, but its LIVE build was **4.10.2.12881860** and its armor modal showed unpopulated mitigation values. It did **not** provide an independent numerical confirmation.
- The pinned [ScDataDumper exporter](https://github.com/Octfx/ScDataDumper/tree/120a728639bdd1b06525a0f8574cb0e91d0fbf8d) was read locally. `WeaponMode.php` extracts projectile count; `Armor.php` extracts separate deflection and multipliers. `WeaponDpsAggregator.php` accumulates all installed ordnance, including bombs, and rounds its total damage to one decimal place. These are data meanings, not proof of game hit behavior.
- No reliable primary source found establishes the spread angle convention, full versus half angle, or pellet distribution. **No numerical spread/hit-rate curve was implemented.** Further published measurements or authoritative documentation must resolve these before one is added. The owner is not being asked for an in-game test.

## Reproduction and changes

Before editing, the real model-6 quick search, 120 seconds, full flight-controller power, custom firepower/shields/handling weights 65/25/10, returned three Dominance-3 guns for Gladius and four for Cutlass Black. Raw duration DPS was 2,665.287 and 3,554.405 respectively. No result missile field existed, despite exported carried damage of 12,160 and 39,200. Saved local reproduction: `armor-before-2026-11-12.json` (ignored).

A3 now computes separate small/medium/large healthy-hull damage and their **equal arithmetic average**. Custom firepower and combat ranking use that mean; explicit alpha, burst and repeating goals use the corresponding means. Damage retention, minimum damage, alternatives and Pareto comparisons use the reference metrics consistently. Raw metrics remain available and unchanged for calibration and common-condition potential comparisons. Cards, selected builds, CLI output and saved JSON expose the new figures. Cargo-only cards also show stock reference figures, or explicit unknowns when their stock fit cannot be modeled.

Each reference is an actual reviewed base player ship, selected at catalogue load nearest its size band's median physical/energy thresholds. Distance is the summed absolute deviation divided by each median (minimum denominator 1); exact class ID breaks ties. Size bands and reference selection are product assumptions. Current choices:

| Band | Actual reference | Eligible cohort | Physical / energy threshold | Physical / energy hull multiplier |
| --- | --- | ---: | ---: | ---: |
| Small, size 1–2 | Avenger Stalker | 97 | 11 / 9 | 0.80 / 0.65 |
| Medium, size 3–4 | MOLE | 47 | 45 / 40 | 0.70 / 0.50 |
| Large, size 5–6 | Ironclad Assault | 28 | 331 / 315 | 0.75 / 0.60 |

These are three specific references, not claims about every ship in a size category. Damage need not decrease monotonically with category: once a projectile passes both gates, the selected large hull's multiplier can admit more damage than the medium hull's.

The per-pellet impact must agree with firing-mode alpha divided by projectile count. Above deflection, apply the exported hull multiplier; below it, contribute zero. Do not subtract the threshold or use armor-health resistance as a hull multiplier. The existing ammunition/capacitor/heat cycle supplies the firing duration. Mixed tracks, explosions, ambiguous scaling, missing counts and equality boundaries remain unknown and are excluded when firepower is required. The 300i, 315p and 325a stock fits currently meet the medium reference threshold exactly, so their mean stays unknown; compatible replacements can still be searched.

A4's recommendation criterion is met through an explicit **close-range scattergun opt-in**, under Refine. Default searches exclude automatic scattergun choices, replacing unlocked stock scatterguns when possible. Stock-only scattergun fits need the opt-in. Manual evaluation, replay and explicit equipment locks remain supported. There is no invented distance, accuracy percentage or scattergun damage penalty. **The proposed geometric dispersion model remains open.**

Real snapshot results, same request as the reproduction:

| Ship / option | Pilot guns | Small DPS | Medium DPS | Large DPS | Equal mean DPS |
| --- | --- | ---: | ---: | ---: | ---: |
| Gladius, default | 3 × M5A | 833.186 | 640.912 | 769.095 | 747.731 |
| Gladius, close-range enabled | 3 × Predator | 2,016 | 1,764 | 0 | 1,260 |
| Cutlass Black, default | 4 × M5A | 1,110.915 | 854.550 | 1,025.460 | 996.975 |
| Cutlass Black, close-range enabled | 4 × Predator | 2,688 | 2,352 | 0 | 1,680 |

These are all-hit estimates, not measured hit rates. The raw numbers and full ordnance groups are in ignored `armor-after-2026-11-12.json`.

A5 now shows stock ordnance count, damage per **one-missile salvo / one-bomb drop**, and full carried payload separately. No simultaneous launch count is guessed. Cluster single-round effects and missing damage stay unknown. Gladius: four Ignite II at 1,440 each plus two Arrester III at 3,200, total 12,160. Cutlass: eight Tempest II at 1,700 plus eight Arrester III at 3,200, total 39,200. Ordnance never contributes to gun DPS or firepower ranking. Real Hammerhead GS and Retaliator stock-only combat searches returned no candidates, including a shields-only preference with the pilot-combat activity.

## Verification

- **84 portable offline tests pass.** Nine new tests cover data-selected references, deterministic selection, per-pellet gating before hull multipliers, equal-mean scoring, unknown/equality handling, default and opt-in scatterguns, stock replacement/explicit locks, separate missile and bomb figures, clusters/missing damage, and rounded-export comparisons. Existing replay, saved builds, acquisition, zero-gun combat exclusions and shortlist tests still pass.
- Application JavaScript syntax checks pass. The priority-budget test preserves 100% through 808 edits; saved-library tests pass.
- Browser on the real snapshot: default recorded-seller Gladius search shows 3 × M5A, all three figures and the 747.7 mean, plus the separate 12,160 payload. Selected-build details retain those figures. The Refine checkbox defaults off; enabling it returns 3 × Predator, mean 1,260 and large-reference damage zero. This verifies UI integration; it is not a gameplay measurement.
- Active snapshot re-imported, with unchanged revision `1fc283c48f620d2e43974cb99b0dfb6ac68ddb28` and unchanged ship/component hashes. Final manifest checked at **2026-11-12T13:05:03Z**: **281 ships audited; 270 supported and feasible; zero export mismatches; nine existing same-build reference cases pass**. 208 supported fits carry ordnance. All supported stock ordnance counts and payload totals match the export within its one-decimal precision. Three stock reference means are explicitly unknown at equality boundaries. The 54 shield source disagreements remain documented. Receipt: ignored `armor-validation-2026-11-12.json`.

## Review corrections and remaining work

The review was right about the all-hit scattergun bias, absent armor gate and missing ordnance display. Two details needed correction:

1. “Cannot hurt size 5 and up” was too broad. Dominance-3's **139.5 per pellet** exceeds the energy threshold on some size-5 hulls, including Railen (110), Apollo Medivac (116), Apollo Triage (110) and Hermes (110). It is blocked by the selected large reference (315) and Hammerhead (380). Ship size alone is not a damage threshold.
2. `TotalMissiles` is **total carried ordnance damage**, including bombs, not one simultaneous salvo. The app therefore states the one-round assumption and displays the inventory total separately. Full multi-missile salvo limits/control permissions remain unverified.

A3 remains limited to the stated healthy-hull estimate. Shield traversal, armor wear/decay, weak points, equality boundaries, explosive/mixed-track rules and ambiguous projectile scaling are unresolved. A4's numeric spread model is unresolved; its default-search criterion is addressed. A5 has no validated cluster or multi-launch simulation. Existing capacitor-buff, C-788 timing and pilot-remote uncertainties remain. No first-step target question, time-to-kill or detection distance was added. B4/B5, C and D remain in MASTER-PLAN; this pass does not claim to finish them.
