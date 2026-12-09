# Buccaneer solo PvP loadout compared with Oshida’s LIVE data

21 November 2026. CitizenSolver selected two S1 Buzzsaws, two S3 Shredders, the stock S4 Revenant and one S1 Rhada. The four gun swaps account for 14 additional wins over stock against the same 54 opponents. The shield adds one more. Oshida’s LIVE figures agree with the weapon, armor and shield inputs behind those swaps.

## Builds and comparison method

| Source | Build | Use in this comparison |
|---|---|---|
| Active CitizenSolver catalogue | `4.10.2-LIVE.12913470` | The only build used to search, price and score complete fits. Model `scm-estimate-8`. |
| Inactive local catalogue | `4.10.3-LIVE.13165946` | Intermediate cross-check of the same game item and vehicle classes. |
| Oshida’s LIVE columns | `4.10.3-LIVE.13220821` | Independent check of the listed physical, energy and distortion damage, armor HP and thresholds, and shield generator values. |

The search used one pilot, full flight power, the five standard pilot gun ports, local shop listings from 20 November and the pinned opposing fits and weights. The workbench evaluated 18 candidate fits. Every row below passed the normal fit and power checks. Prices are the incremental cost from stock. A win means the model gives the Buccaneer a duel ratio above one. The weighted score gives more weight to wins against strong opponents. [Fit replay and pinned inputs](verify_recommendations.py) · [Fight scoring](../citizensolver/fight_loadouts.py)

## Which changes earn their price

| Complete fit | Shield | Parts (aUEC) | Simulated wins | Weighted score |
|---|---|---:|---:|---:|
| Stock guns | WEB | 0 | 31/54 | 0.348966498 |
| Two Deadbolt I, two M5A, one Deadbolt IV | Rhada | 315,935 | 28/54 | 0.299064687 |
| Two Buzzsaws, two Shredders, stock Revenant | WEB | 86,390 | 45/54 | 0.765982890 |
| Two Buzzsaws, two Shredders, stock Revenant | Rhada | 101,390 | 46/54 | 0.783917877 |

With the repeaters fixed, only the Anvil F7A Hornet Mk II changed result when the Rhada replaced the WEB. To isolate the cause, two additional runs varied one shield input at a time in memory. A duel ratio of 1.00000 is a tie.

| Shield inputs in the same repeater fit | HP | Regen (HP/s) | Wins | F7A Hornet Mk II duel ratio |
|---|---:|---:|---:|---:|
| WEB | 2,160 | 410 | 45/54 | 1.00000 |
| Rhada HP only | 3,000 | 410 | 45/54 | 1.00000 |
| Rhada regen only | 2,160 | 570 | 46/54 | 1.00575 |
| Rhada | 3,000 | 570 | 46/54 | 1.02683 |

The 160 HP/s increase was sufficient for the extra win. The larger reserve increased the modeled margin once the higher regen was present. This is a close result in one modeled duel. Keeping the WEB captures most of the upgrade for 15,000 aUEC less.

## What the three sources agree on

For these eight exact gun types, the active and staged primary firing modes, ammunition impact records and Oshida’s LIVE alpha all agree. Each fires one projectile per shot. The table shows damage per shot per gun. The other two reported damage channels are zero for each weapon. The RPM column comes from the active solver.

| Gun | Size | Used in | Damage per shot, all three sources | Active RPM |
|---|---:|---|---:|---:|
| YellowJacket GT-210 Gatling | 1 | Stock ×2 | 7.56 physical | 1,600 |
| CF-337 Panther Repeater | 3 | Stock ×2 | 43.65 energy | 750 |
| Revenant Gatling | 4 | Stock and repeater fits ×1 | 63.3 physical | 1,200 |
| SW16BR1 Buzzsaw | 1 | Repeater fits ×2 | 18 physical | 900 |
| SW16BR3 Shredder | 3 | Repeater fits ×2 | 45 physical | 750 |
| Deadbolt I | 1 | Cannon fit ×2 | 120 physical | 100 |
| M5A | 3 | Cannon fit ×2 | 410.184 energy | 100 |
| Deadbolt IV | 4 | Cannon fit ×1 | 610 physical | 100 |

The CF-337 and Shredder have similar alpha and fire at the same nominal rate, but deal different types of damage. The fight model lets ballistic rounds partly penetrate shields and tests the remaining damage per pellet against the target’s armor threshold. Energy rounds hit the shield until it drops. For example, a full shield absorbing 45% leaves 24.75 of the Shredder’s 45 physical damage. That clears the F7A Hornet Mk II’s physical threshold of 24. The Buzzsaw’s 9.9 at the same absorption falls below it. The comparison also accounts for projectile speed, hit probability, firing duty and power. [Weapon reference](../plans/research-weapon-alpha-live-4.10.3-13220821.json) · [Duel model](../citizensolver/fight.py)

| Defensive input | Active solver | Staged 4.10.3 | Oshida LIVE |
|---|---:|---:|---:|
| Buccaneer armor HP | 2,160 | 2,160 | 2,160 |
| Armor threshold, physical / energy | 9 / 8 | 9 / 8 | 9 / 8 |
| WEB HP / HP per second | 2,160 / 410 | 2,160 / 410 | 2,160 / 410 |
| 5SA Rhada HP / HP per second | 3,000 / 570 | 3,000 / 570 | 3,000 / 570 |
| Either shield, damaged / downed delay (s) | 5 / 10 | 5 / 10 | 5 / 10 |
| Either shield, physical absorption min / max | 0% / 45% | 0% / 45% | 0% / 45% |

The Buccaneer has one active generator in these fits. Its own 9/8 thresholds govern incoming fire. Outgoing hits face each opposing ship’s defenses. All 54 opponents’ effective armor HP and both thresholds matched Oshida, including any local threshold corrections. The stock shield component records across this field also agreed on size, health, regen, both delays and both absorption limits. In the duel model, the damaged delay controls regen between hits. Both generators also have a separate 25% maximum physical resistance in the catalogue. Oshida does not give that field. [Armor reference](../plans/research-ship-armor-live-4.10.3-13220821.json) · [Shield reference](../plans/research-shields-live-4.10.3-13220821.json)

## Apparent discrepancies on weapons the Buccaneer can encounter or fit

All 42 distinct stock or shop-listed gun classes compatible with the five standard mounts matched Oshida’s three damage channels on the ammunition-impact record in both catalogues. All 15 compatible stock or shop-listed shield generators matched Oshida across the seven shield fields in both catalogues.

- Four scatterguns have multiple pellets per trigger. The Predator has 105 physical damage per pellet and eight pellets, giving 840 per trigger. The duel model applies the armor threshold per pellet. Substituting 105 as the trigger total would divide its modeled damage by eight. The default shop search excludes scatterguns.
- Four distortion weapons separate impact from detonation. The S1 Suckerpunch records 0.00009 distortion on impact and 81 distortion in the primary mode. The XJ1 records 0.0001 energy on impact and 25.7 distortion in the mode. The PvP measure scores destruction and does not simulate a distortion disable. None of the four replayed Buccaneer fits uses these weapons.
- Two opponent gun classes share the **WRATH** display name. Oshida gives 970 energy. The Glaive and Scythe use the 970 class, while the Stinger mounts a Gen2 class at 972 in both local catalogues. A sensitivity run set only the Stinger class to 970 and repeated the workbench search and the four fit comparisons. The same fit won and all four win counts and weighted scores were identical. Oshida’s label cannot establish which class was measured.

## Where the build mismatch does matter

These examples illustrate why a single sheet row should not overwrite a game record. The ships and the STRIKER weapon below are outside the Buccaneer’s 54 opposing fits.

| Input | Active fight input | Staged export and Oshida LIVE | Implication |
|---|---|---|---|
| Aegis Idris-P armor, HP and physical / energy thresholds | 87,516 and 554 / 485 | 72,930 and 528 / 462 | The active model gives this target more armor and can block shots that would clear the later thresholds. |
| RSI Constellation Mk V Centaurus armor | 25,740 HP and 390 / 330 | 30,740 HP and 390 / 330 | The active fight model already corrects the export’s 531 / 380 thresholds. Armor HP still differs by 5,000. |
| RSI Polaris armor | 48,960 HP and 525 / 460 | 48,960 HP and 525 / 460 | The active fight model already corrects the export’s 495 / 418 thresholds. |
| Vanduul Mauler STRIKER repeater | 64 energy per projectile in active export | 250 energy | A substantial difference for a fight using this gun. |
| Polaris S4 shield | Glacis, 648,000 HP and 47,520 HP/s | Deterrent, same values | The exact Polaris component class keeps its stats across both exports. The active catalogue also calls the 890 Jump’s separate 360,000-HP shield Glacis. |

For a catalogue-wide check, names were matched after normalizing case, quotation marks and whitespace. The counts below are distinct Oshida labels. “Mixed” means multiple export records share a label and differ in values or available fields. An unmatched label requires more identity evidence. This count compares raw exports. The ship examples above also trace the effective fight inputs.

| Oshida labels | Build compared | Agree | Differ | Mixed | No name match |
|---|---|---:|---:|---:|---:|
| 144 weapon labels, impact damage | Active | 124 | 1 | 10 | 9 |
| Same weapons | Staged | 128 | 0 | 10 | 6 |
| 251 armor labels | Active | 234 | 2 | 5 | 10 |
| Same armor | Staged | 240 | 0 | 5 | 6 |
| 64 distinct shield labels | Active | 62 | 0 | 1 | 1 |
| Same shields | Staged | 64 | 0 | 0 | 0 |

An exact 13220821 game export and measured duel outcomes were unavailable here. Oshida’s LIVE sheets cover a subset of the inputs and do not supply firing sequences, projectile speed, flight or power behavior, shot accuracy or TTK measurements. The agreement supports the current Buccaneer pick on the compared values. The 46/54 result belongs to the active build’s modeled opponents. [Source sheets and provenance](../docs/data-sources.md#oshidas-weapon-damage-comparison) · [Original 17-run recommendation replay](recommendation-fixes-2026-11-20.md)
