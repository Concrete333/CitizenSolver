# Calculation model: scm-estimate-10

This model is an explicit engineering approximation. Selected Meteor fits were calibrated against erkul on the same 4.10.2-LIVE.12913470 build; see the [comparison](../verification/meteor-erkul-12913470.md). This does not establish accuracy across ships or in the live game. The optimizer can only be as accurate as this model and its source snapshot.

## Scope

SCM mode, stationary, undamaged ship, fixed firing, primary gun mode, solo pilot. All projectiles and scattergun pellets are assumed to hit, within their rated range. Quantum drive and non-pilot turret weapons are not operated. Life support, radar, flight controller, active shields and coolers remain powered. Missiles and other unmodeled equipment remain stock. Missile damage is not added to gun DPS. Empty hardpoints and alternative mount topology are not searched automatically. After selection, verified editable single-gun pilot gimbals can be removed/reinstalled; both the exported ship port and mount socket must permit the fitted gun. Direct guns use the parent port bounds and tags, with no assumed size bonus. Multi-gun turrets, locked/remote mounts, fitted attachments and missing compatibility evidence are excluded. Guns, locks and exact power survive the move; optimization retains that configuration. Aiming modes, accuracy and fire-rate modifiers remain unverified and are not applied. See [C4/C5 evidence](../verification/share-mounts-2026-11-13.md).

Gun ownership follows the fitted hardpoint ancestry and the reviewed seat controls. By default, an `IsPilotSlaveable: false` ancestor reserves its guns for a gunner. Verified per-ship controller assignments also cover turrets the pilot fires when their gunner seat is empty. The export uses `true` for bridge control, which does not prove firing from the pilot seat. Exact `RemoteTurrets` mount identities separate unverified pilot-controllable turrets from pilot scoring, power and optimization. The same-build manual Erkul reference confirms the Redeemer front remote turret as pilot-fired; its rear turret remains separate. Other remote turrets remain stock with their export nominal burst total displayed separately. See [the fleet review evidence](../verification/review-fixes-2026-11-12.md). Unknown essential component records prevent analysis and produce a reason per ship. Unsupported stock gun modes make the stock comparison unavailable; supported compatible replacements can still seed optimization, including locked supplied fits. Missing display names fall back to exact component identities. Required power, cooling, shield and weapon fields are validated separately; missing signature/range evidence stays unknown.

## Damage

The primary mode's typed alpha damage already includes the extractor's projectile multipliers. Hull alpha sums physical, energy and thermal damage. Distortion is tracked separately and never counted as hull DPS. These raw metrics do not model defenses. The separate reference metrics below apply healthy-armor gating; shield absorption, armor wear, fuses, range falloff and component destruction remain unsupported.

`burst_dps = hull_alpha * rounds_per_minute / 60`

Looping and automatically repeated single-shot sequences use every entry's delay and repetition count: `effective_rpm = 60 * total_shots / total_sequence_seconds`. RPM delays become `60 / delay` seconds. The inner action's rate is not the sequence's rate. For example, the Echion's three intervals (800, 450, 450 RPM) yield 526.829 RPM. A sequence of one entry fires at the action's own `RoundsPerMinute`, as the game shows: the Ares Ion's SF7E 55 a minute (its entry says 100), the C-788 50, the Vanduul WRATH 50. Local imports retain those previously omitted raw entries. Missing timing, mixed projectile/damage sequences and unsupported action types are rejected.

Energy weapons use the exported `Capacitor.MaxAmmoLoad`, `MaxRegenPerSec`, cooldown and ammo-per-shot. The shared power fraction is `min(1, allocated_weapon_pips / total_rated_gun_power)` including ballistic guns. Capacity rounds half up after scaling by this fraction; recharge scales by the same fraction. Recovery time is cooldown plus the scaled, rounded load divided by scaled recharge. Burst damage stays unchanged by capacitor power; the firing/recovery duty cycle changes.

`cycle_dps = shots_in_cycle * hull_alpha / (firing_seconds + recovery_seconds)`

The heat model uses threshold temperature divided by heat per shot, falling back to exported shots-to-overheat if those inputs are absent. The shot that crosses the threshold counts: cycle damage uses the ceiling of that ratio, while firing time uses the continuous threshold time. This reproduces erkul's Leonids display of 17 shots over 14.7 seconds, followed by 6.5 seconds recovery; it is a cycle approximation, not discrete shot scheduling. If heat is the limiting cycle, energy recharge and heat recovery are assumed to happen concurrently after firing stops; recovery is the longer duration. Continuous cooling while firing, intentional trigger pacing, spin-up and synchronization between gun groups are not simulated. Charged, burst and beam primary modes are excluded rather than assigned a fabricated firing cycle.

Finite engagement damage counts complete cycles plus the partial final firing window and caps ballistic shots at ammunition capacity. Sustained DPS can differ from finite-duration DPS, especially in a short engagement. Ballistic `ammo_trigger_seconds` reports active trigger time to empty, excluding cooling pauses. The Harbinger’s Jericho XL pods use their 60-rounds-per-minute primary action and 18 rounds per pod.

Duels and bounties use each gun’s average firing cadence. Every fired round spends ammunition, including a miss. A gun stops contributing when its magazine is empty, while other guns keep firing. An escorts-first bounty carries each remaining magazine to the next opponent, and lining up spends no rounds. Saved-build outgoing timelines apply the same round cap with explicit firing and cooling windows. The duel and bounty estimates use the exported rocket detonation damage. Blast falloff and armor penetration in game remain unmeasured.

Weapons are cycled independently. The importer does not expose all ship-level capacitor assignment curves/buffs, so this is not a shared-capacitor scheduler. This is a material limitation for energy-heavy builds, and is included in every report's assumptions.

## Healthy-armor reference damage (A3)

Firepower uses the **equal arithmetic average** of small, medium and large reference hull damage. All three finite-duration DPS values appear on result cards and selected builds. Raw alpha, burst, repeating and finite-duration DPS remain unchanged for calibration and common-condition potential comparisons.

At catalogue load, `combat.reference_targets` chooses one actual reviewed base player ship per exported size band: 1–2, 3–4, 5–6. Within each band it minimizes the summed distance from median physical/energy deflection, normalized by each median (minimum denominator 1); exact class ID breaks ties. Unknown identities and variants are excluded from this reference cohort. Bands, selection policy and equal weighting are product choices, not game rules. The reference IDs, thresholds, multipliers and cohort sizes are saved in every result and the validation manifest. A missing reference remains unknown.

The benchmark assumes shields down, full armor and ordinary hull impacts, with every projectile landing. For a single structural damage track, compare `Ammunition.ImpactDamage` per pellet against that track's `Armor.Deflection`. Below the threshold contributes zero. Above it contributes the gun's full typed alpha times `Armor.DamageMultipliers`; the threshold is a gate, not subtracted damage. The unchanged firing/ammunition cycle then scales the effective alpha. `ResistanceMultipliers` concerns armor durability and is not substituted for hull multipliers. No armor depletion or threshold decay is simulated.

CIG's 4.7 notes establish projectile gating; Erkul's same-build penetration UI explicitly uses per-pellet alpha and distinguishes hull damage reduction from armor self resistance. This is a limited calculator-aligned estimate, not gameplay certification. Mixed structural tracks, explosive projectiles, unknown pellet counts, disagreement between impact × pellets and firing alpha, and exact threshold equality remain unknown. Firepower-weighted searches exclude unknown estimates. Distortion remains separate from structural damage. See [research and verification](../verification/armor-weapons-2026-11-12.md).

`reference_duration_dps` is the average of the three reference duration DPS values. Custom firepower, PvE/PvP, balanced scoring, damage retention, minimum DPS and Pareto comparisons use it. The explicit alpha/burst/repeating goals use the corresponding reference averages. A high raw DPS cannot substitute for an unknown reference value.

## Spread and ordnance (A4/A5)

Spread units, full versus half angle and pellet distribution remain unverified. No hit-rate curve or arbitrary numerical scattergun penalty is applied. Automatic equipment searches exclude scatterguns unless `allow_scatterguns` is enabled under Refine for a close-range, all-pellets-hit assumption. Explicit equipment locks are honored; manual evaluation and saved replay remain possible. An unlocked stock scattergun is replaced if possible; stock-only searches with scatterguns need the opt-in. This meets the default recommendation criterion, but the requested numerical dispersion model remains open.

Stock missiles, torpedoes and bombs have separate per-type counts, one-round salvo/drop damage and total carried payload. No simultaneous launch limit is assumed. Unknown/cluster single-round effects remain unknown. The exporter misleadingly names the total carried ordnance damage `TotalMissiles`; it includes bombs. Fleet validation independently sums installed ordnance and compares both counts and carried damage to the export. Ordnance never contributes to gun DPS, the firepower score or pilot-gun combat eligibility.

## Power and cooling

Each powered subsystem has integer pip bounds from the resource network. Each gun shares a weapon-group allocation limited by the ship's exported weapon pool. The optimized profiles keep at least one weapon pip and each essential subsystem's minimum.

For multiple plants the current model follows the community extractor's formula:

`available = sum(round_half_up(plant_generation / plant_count)) + (plant_count - 1) * sum(plant_size)`

Cooler output is exported coolant generation times its allocated-power fraction and exported power-range modifier. Estimated heat load is consumed power plus proportional coolant demand from shields, radar and life support, including their power-range modifiers. Weapon consumption is capped at actual fractional gun demand; unused capacity in the last integer weapon pip does not produce heat. Insufficient power or cooling makes a candidate infeasible. This is not a physical thermal simulation, damage network or relay simulation.

Three deterministic allocation policies are searched:

- **damage:** start at subsystem minima, then fill weapons, shields, flight and radar in that order; add cooler pips as needed.
- **balanced:** the same process with shields before weapons.
- **stealth:** remain at subsystem minima, adding cooler pips only as needed.

These policies do not enumerate every legal pip allocation. The evaluate API also accepts an exact allocation, checked against the bounds and total power/cooling constraints.

The owner-only `stealth_mode` profile supports a separate offline setting of zero pips. `power.bounds` gives the online range. Exact allocations supply every key and use either zero or an integer in that range. Automatic mode keeps the engine and fitted radar at minimum, powers one eligible shield generator at minimum, and puts weapons and life support offline. It finds the fewest cooler pips that keep modeled demand strictly below capacity, or reports the cooling or power limit. It preserves the installed parts, mounts and selected gun stations.

Offline guns stay in the fit and leave the active firing list. Comparisons retain their recorded finite ammunition without spending rounds. Offline scanners contribute neither an operating radar nor targeting assist. Exact replay preserves all zeroes through the recorded profile. Upgrade searches require ordinary power before using a Stealth mode fit as their starting point.

## Signatures

Power-plant EM scales with consumed power relative to total available power. Consumption excludes unused capacity in the last integer weapon pip. Consumer EM scales with allocation and exported power-range modifiers. All gun EM, including ballistics, scales with `allocated_weapon_pips / ceil(total_rated_gun_power)`, capped at one. This signature fraction uses whole pips, while capacitor capacity/recharge uses fractional rated demand. Armor EM multipliers are applied. Cross-section is exported per axis and shown separately.

In all profiles, an online cooler contributes nominal IR scaled by its powered fraction and power-range modifier. Other online components retain their exported nominal IR. Offline components contribute zero. The summed IR is scaled by cooling utilization and the armor IR multiplier. The public IceBox record gives 32 coolant and 3,330 nominal IR. One of two pips uses the 0.85 modifier, yielding 13.6 coolant and 1,415.25 IR before utilization and armor. The Prowler fit on public 13165946 reproduces the displayed IR in the 13220821 Erkul capture. The Bracer's 34 coolant at two of three pips and the 0.85 modifier give 19.27 coolant on the Titan. [IceBox record](https://api.star-citizen.wiki/items/icebox) · [Bracer record, 13165946](https://api.star-citizen.wiki/items/bracer?version=4.10.3-LIVE.13165946)

This cooler correction advances the model to `scm-estimate-11`. Older saved results keep their recorded figures. An exact replay of those results needs the original model; the current model can explicitly recalculate a copy. Preparing a bank for the current model refreshes the affected signatures and rankings.

The owner’s Stealth panel estimates passive contact in quiet space as `max(EM × receiver EM sensitivity, IR × receiver IR sensitivity)` metres. It uses online Military Grade A receivers in S1, S2 and S3 from the same catalogue revision as the fit. On 4.10.3 the sensitivities to both channels are 0.80 for S1, 0.90 for S2 and 0.95 for S3. A size needs consistent data for both passive channels. Background interference, firing, boost and transient heat can change the actual distance. Cross-section enters detection on an active ping. [CIG radar changes](https://robertsspaceindustries.com/comm-link/Patch-Notes/21070-Star-Citizen-Alpha-47) · [Community range estimate](https://www.citadelsc.com/en/guides/emissions)

Finder's Stealth category ranks the unrounded mean of the three passive contact distances, lowest first. Each ship starts in automatic Stealth mode. The search tries stock equipment and compatible parts with a recorded positive NPC seller price, checking individual sockets and matching sets over two passes. It keeps the shortest ranges found with powered engines, radar, a shield, guns off and strictly positive cooling headroom. Ties in the fit search favor fewer changes. Ship budget filters cover the hull; the opened fit lists its parts basket.

For mixed recommendations, Finder ranks each activity within the ships that pass the player's filters. Ships covering more selected categories come first, then the mean of their within-category percentile scores with equal weight and the weakest category as a tiebreaker. Equal category scores share a rank. Armed combat uses the existing crew-specific fitted gun calculation. The shortlist also offers specialists and shows a missing rating explicitly. The rank and comparison cards use the same quiet fit that opens in the owner editor. Reproduce the catalogue ranking with `python verification/verify_stealth_finder.py --csv ranking.csv`.

The advanced workbench's signature score also considers silhouette. Effective cross-section is each exported X/Y/Z value multiplied once by the hull's CrossSection signal multiplier. The exporter leaves these raw axis values unmodified. For each axis the ranking uses `max(EM, IR, effective_CS_axis)`, then averages the three values. This is an explicit product proxy for comparing silhouettes and emissions, not a validated radar equation or an average over viewing angles. Missing any axis or IR excludes builds from stealth-weighted ranking. The UI avoids assigning front/side/top names to unvalidated axes.

The selected build shows its own radar's IR/EM/CS sensitivity separately. A stronger receiver does not make the ship stealthier. Aim-assist assignment ranges describe targeting assist. In a named matchup, Stealth mode estimates the online assignment range by interpolating the exported minimum and maximum using the allocated fraction. At two pips on a five-pip Prophet, 780–1,122 m gives 916.8 m, matching the Prowler capture's displayed 917 m. [Prophet record](https://api.star-citizen.wiki/items/prophet) · [Research and sources](data-sources.md#stealth-and-flight-research)

## Shields and flight

Shield HP sums **all fitted generators**, following the owner/reviewer correction and Erkul on 12 November (model 6). The first `PowerPools.Shield.Size` generators in export loadout order are active; a missing or negative limit is unlimited, matching the extractor. Zero means none. Spares remain fitted and saved, add HP, and contribute no regeneration, power, coolant demand or emissions. Spare replacements and active-pair selection are not optimized. The UI lists the active generators and spares, including exact ports for mixed fits. Regen is rated regen times allocation fraction and its power-range modifier. Exported `ShieldHp` counts active generators only and is therefore not the target for total fitted HP. Validation independently checks the fitted-component HP sum and the active subset against the export; their disagreement is recorded separately. Redeemer: 63,360 fitted HP, 21,120 exported active HP, two active generators and four spares. This follows Erkul, not an in-game measurement. Regen delays, damage interruptions and face allocation are not simulated.

Pitch, yaw, roll, boost rates and speed are source flight-blade ratings. Swapping an eligible blade changes those ratings. Pips do **not** modify the displayed rates in this version. There are both current/legacy-looking flight records in the source; resolving their exact in-game applicability is validation work. Hard handling limits apply to these ratings, not measured flight performance. The handling score now includes exported unboosted hull Main and Retro acceleration, in m/s². These remain fixed during equipment swaps; mass changes, atmosphere, jerk, thruster damage and boost endurance are not modeled. The aggregate Maneuver acceleration is not labeled lateral acceleration. Ideal 0-to-SCM and SCM-to-zero times assume immediate constant acceleration and are explanatory estimates only.

Let `T = (pitch/(pitch+60) + yaw/(yaw+60))/2`. Handling utility is `0.70*T + 0.20*retro/(retro+50) + 0.10*main/(main+100)`. These weights and scales are product choices, not game constants. Roll and boost rates are displayed separately. Missing required flight inputs excludes a handling-weighted candidate.

## Objective meanings

| Goal | Score |
| --- | --- |
| damage | Equal-mean reference cycle DPS, before ammunition depletion |
| burst | Equal-mean reference burst DPS |
| alpha | Equal-mean reference damage in one gun volley |
| stealth | Negative axis-average strongest signature |
| balanced | Finite-duration hull DPS / (1 + ranking signature / 10,000) |
| pve | 0.70 × duration DPS / 1,000 + 0.25 × shield HP / 10,000 + 0.05 × handling utility |
| pvp | 75% bounded handling utility, 20% duration DPS utility, 5% shield utility |
| shields / shield_regen | Total shield HP / modeled regeneration |
| handling | Bounded turning/braking/acceleration utility above |
| speed / scm_speed | Maximum / SCM speed rating |
| custom | Weighted sum of bounded stat utilities, described below |
| cargo (workbench) | Exported cargo-grid SCU; no equipment search |

These are explicit preference scores, not physical units. PvE gives handling less weight and uses equal-mean reference finite-duration DPS to include ammo endurance. It is not a universal definition of PvE quality. The same normalization is used across ships so the score does not change merely because the comparison group changes.

For stealth and balanced, `damage_floor` retains at least that fraction of the highest equal-mean reference finite-duration DPS among feasible candidates found that meet the hard constraints. Default 0.9. This is relative to this search, not a proven theoretical maximum. In cross-ship comparisons the floor applies separately to each ship.

`min_range` and `min_velocity` require every installed pilot gun to meet the threshold. They do not estimate hit probability. The browser exposes Minimum gun reach beside the goal and lists grouped gun DPS, nominal reach and pellets per shot. A multi-pellet fit explicitly warns that spread can reduce damage before the range limit. No distance-dependent damage curve or target-size/spread model is implied; a blank range constraint leaves short-range single-projectile guns eligible. Scatterguns require the separate close-range opt-in. Best-compatible mode includes potentially unobtainable collector and special items. Shop-listed mode restricts upgrades to exact-UUID NPC purchase reports while retaining ship stock; these reports can be stale and are not live inventory.

### Browser priority budget

The UI activity buttons set **custom** weights that the player can change; they do not call the older CLI `pve` scoring formula. Initial presets: PvE 65% firepower / 25% shields / 10% handling; PvP 75% handling / 20% firepower / 5% shields; damage + stealth 50% each; cargo 65% cargo / 15% shields / 15% speed / 5% handling.

For an increasing stat except handling, utility is `value / (value + scale)`. For stealth it is `scale / (scale + ranking_signature)`. Handling uses its combined utility directly. The preference score is `100 * sum(weight/100 * utility)`. Fixed scales allow comparisons without changing the meaning when candidates change. The following initial scales are design choices, not game constants:

| Priority | Stat | Half-score scale |
| --- | --- | --- |
| Firepower | Equal-mean reference finite-engagement pilot hull DPS | 1,500 DPS |
| Shielding | Shield HP | 10,000 HP |
| Stealth | Axis-average strongest EM/IR/CS signature | 10,000 |
| Maneuverability | Turning, braking and acceleration | Component scales above |
| Speed | Maximum rated speed | 1,000 m/s |
| Hull | Exported total part health | 20,000 HP |
| Armor | Exported armor health | 10,000 HP |
| Cargo | Exported cargo-grid capacity | 100 SCU |

Weights are nonnegative percentages totaling 100. UI redistribution is proportional across the other weights, using largest-remainder integer rounding. When all other weights were zero, the released share is divided evenly. Missing positively weighted stats exclude a candidate; zero cargo or zero damage is known zero, not missing. Ratings are bounded to stop a stat's raw unit magnitude from overwhelming another priority. They are not a win probability, guaranteed percentage improvement, or strict lexicographic ranking.

Hull part HP and armor HP are hull characteristics, **not effective hit points, damage-to-destruction or armor penetration simulation**. Cargo grids do not include ore bags. Their weights generally affect ship selection, not equipment selection on a fixed hull. Unarmed ships may qualify for noncombat goals. Stat-identical equipment alternatives are collapsed to one result so the returned cards show distinct modeled trade-offs.

## Search guarantees

The beam search first groups interchangeable slots, then allows independent slot choices. Each retained beam includes goal-ranked candidates plus damage and signature extremes. Every equipment candidate is evaluated with the three power policies. Results are deterministic for the same snapshot and settings, apart from timings.

This is a bounded heuristic. It may miss a better combination, and failure to find a feasible build is not proof that none exists. The report includes evaluation count, completed passes, evaluation-limit status, rejected component reasons and `globally_optimal: false`.

`nondominated_in_searched_candidates` compares equal-mean reference finite-duration hull damage, EM, IR and shield HP against the eligible candidates found. It does not certify the complete game's Pareto frontier.

## Before presenting the public tool as validated

Match exact game builds and verify several stock and changed fits against in-game measurements. Test each weapon family, mixed guns, power changes, flight blades, thermal recovery and signatures individually. erkul may be a manual reference with its displayed assumptions, but is not an automated data source. Keep measured evidence separate from source-derived calculations.

## Find a ship from a player's session

Find a ship asks who plays, what you want to do (one or two activities), whether you want an all-rounder or a specialist, what you want to carry, and your ship budget. Every answer can be skipped. The answers decide which ships qualify and their order. Facts the game data does not hold come from `citizensolver/ship_facts.json`, each with its sources and date.

- No activity counts as a bit of everything.
- Missions on the ground can use ships that deploy troops, provide medical support, or have usable space for vehicles or cargo.
- Each recommendation shows known vehicle and ship fits under **Fits aboard**. A single carry category requires a documented example. Several categories require separate craft that appear in the same documented load. The result highlights the specific craft that meet the selection. Leave the activity blank to search carriers across roles. Exploration recommendations show bunks and quantum range when available.
- Mining and salvage can be covered by the main ship's own tools or by deploying a documented onboard craft. The Finder uses a load that also covers the player's carry choices. A carrier can supply an activity craft even when the player leaves that craft's carry category open. When a second all-rounder is unavailable, the shortlist can show a specialist for one of the activities.
- On my own, or useful alone too: a mining or salvage ship needs its tool at the pilot seat, and a fighting ship needs guns the pilot fires.
- The ranking favors covering both chosen activities when looking for one ship. For a given activity it uses the relevant measures, such as fitted damage for combat, working seats for mining and salvage crews, medical beds for a group on the ground, and cargo for a hauling crew. The focus answer favors all-round capabilities or ships built for the job. The ship's place in its activity list breaks remaining ties.
- An activity's list is fitted gun damage for fighting (below), the score order for hauling, racing and a bit of everything; for the others, ships the game lists only for that job come before starter and mixed-role ships, then the lower price.
- Two activities and the best tool for one job: the shortlist leads with the best ship for each.
- The other choice: a ship players weigh against the lead, when one fits the answers; otherwise the first ship that fixes the lead's first weakness (no seat for a friend, needs a crew, no cargo space, light guns, slow to come back, price).
- A cheaper start: the cheapest other ship at 90% of the lead's price or less, from the lead's top tiers when one is there.
- Three ships show; the rest that fit sit under a button.

### Fighting ships

Find a ship compares the stock fitted guns on the selected stations. Improve your ship applies the same measure to feasible fits. Both order combat results by gun damage over 120 seconds against the build’s medium healthy-armor reference, with shield capacity shown separately. The timing uses the same firing, cooling, capacitor recovery and finite-ammunition calculations as the weapon model. It assumes all hits and shields down. Missiles, distortion and damage to other parts stay outside this comparison.

The pilot uses the verified pilot guns. A gunner uses one verified station. The comparison supports up to two gunners and fills gunner-only stations first. When one seat can operate more than one group, the stock guns’ reference damage breaks the tie. A handoff assigns the shared guns to one operator. Combat holds and missing damage inputs appear under exclusions. Price and seller filters still apply.

Prepared combat fits use the same duration, armor reference and crew rules. Previous fight-rating banks require rebuilding for this route. The saved-build calculator and named matchup retain their own controls and assumptions.

## Guided selection and saved comparisons

Advanced search offers an optional maximum rated-capacity filter; neither the source crew rating nor pilot-gun damage establishes required crew or solo practicality. Minimum cargo is a supported hard constraint. Stock comparisons can be absent with an explicit reason. Shortlists collapse identical modeled outcomes and seek materially different alternatives within 10% of the best score, improving a selected priority or recorded price by more than 10%, with numerical trades. They may contain fewer than three results.

Guided searches reserve full flight-controller pips before allocating the remaining power. Advanced users can disable this operating assumption. This does not supply a measured power/flight curve. Shield regeneration is displayed alongside capacity; a capacity-weighted preference still does not score recovery. All-hit scattergun damage remains nominal and is flagged beside recommendations. Hull and armor sums stay in advanced inspection.

Saved results are immutable historical calculations. Explicit copies can be recalculated only when exact equipment identity/topology, compatibility and pips still pass. The common-conditions comparison replays one to four current-version builds with the same duration and an editable 0–1 hit fraction. It reports physical/energy/thermal potential separately from distortion, plus 31 timeline samples and finite ammunition remaining. Hit assumptions scale damage, never ammunition expenditure. The underlying continuous firing/recovery model is unchanged.

A selected target supplies modeled fitted shield capacity and power-scaled nominal regeneration as facts. Incoming-damage response is **unsupported**: no shield depletion timeline, armor interaction, critical-part damage, disable/destroy time or detection distance is inferred. Distance, aspect, motion, target size, environment and custom firing windows are not introduced without verified mechanics. Mechanical regression coverage is synthetic; representative in-game measurements remain necessary.
