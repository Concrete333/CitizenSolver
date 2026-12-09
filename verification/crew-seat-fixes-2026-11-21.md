# Crew seats and Harbinger rocket pods

21 November 2026 · CitizenSolver model 10 · 4.10.2-LIVE.12913470

## What changes with a gunner

The table uses stock equipment, full flight power and the active LIVE catalogue. The three firing columns give combined burst DPS. Friends take available weapon seats. A passenger adds no gun damage.

| Ship | Pilot alone | One friend available | Two friends available | Weapon jobs for friends |
|---|---:|---:|---:|---:|
| Corsair | 7,174.44 | 7,830.54 | 8,486.64 | 3 |
| 400i | 1,635.75 | 2,727.00 | 3,818.25 | 2 |
| C2 Hercules | 3,072.60 | 5,123.52 | 5,123.52 | 1 |
| Vanguard Harbinger | 3,203.33 | 3,503.33 | 3,503.33 | 1 |

**Corsair.** The pilot fires six forward guns when the copilot seat is empty. With stock guns the first and second friends take the independent side turrets. The copilot has higher control priority over the two chin guns and also controls the tail. Fitting two Hurston S2 scatterguns in the tail exercises that handoff. With one friend assigned there, four pilot guns and the two tail guns deliver **6,443.52 burst DPS**. Previously the same fit left the chin pair firing under the pilot and showed 8,494.44. Flying that exact fit alone restores the chin pair and gives 7,174.44. The model allows one aiming direction per copilot seat. Whether the Corsair can fire the chin guns while the copilot aims the tail remains an open cockpit check. [Corsair vehicle record](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/DRAK_Corsair.xml)

**400i.** The right copilot operates the upper turret and the left copilot operates the lower turret. Each pair of stock repeaters adds 1,091.25 burst DPS. The finder now counts both weapon jobs when friends want to operate guns. [400i vehicle record](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/ORIG_400i.xml)

**C2 Hercules.** The bottom and rear turrets share the same copilot seat. The stock calculation selects the bottom cannons. Asking for a second gunner leaves the same weapons and DPS. The earlier two-gunner figure of 6,759.27 included both pairs. The upgrade search can move the copilot to the other turret when its fitted weapons change. [Hercules vehicle record](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/CRUS_Starlifter.xml)

**Vanguard Harbinger.** The turret carries two Jericho XL pods. Each fires 60 rockets per minute, holds 18 rounds and delivers 150 potential physical damage per detonation. With a gunner the pair adds **300 burst DPS for 18 seconds**. At 10 seconds the pods have dealt up to 3,000 damage and have eight rounds left apiece. At both 18 and 120 seconds the total is 5,400, or 45 extra DPS averaged over 120 seconds. The fight calculation stops their damage when the ammunition is spent and carries the remaining rounds between bounty targets. The damage figures assume hits. Blast falloff and in-game armor penetration were not measured. [Jericho XL firing action and magazine](../data/game-12913470/Data/Libs/Foundry/Records/entities/scitem/ships/weapons/rocket_pods/rpod_s3_fski_9x_s3.xml) · [Rocket detonation damage](../data/game-12913470/Data/Libs/Foundry/Records/ammoparams/vehicle/apar_special_ballistic_02_ammo_rockets.xml)

## Recorded ship recommendations

The first-screen ships and their order matched the prior replay. All 17 scenarios produced identical cards and reasons across the cold, ready-made and local static paths.

| Recorded run | First-screen ships in order |
|---|---|
| 1 | Cutter, Syulen, Mustang Alpha |
| 1, question 4 skipped | Aurora Mk II, Syulen, Mustang Alpha |
| 2 | Buccaneer, Aurora Mk II |
| 3 | Constellation Mk IV Andromeda, Cutlass Black, Gladiator |
| 4 | RAFT, Freelancer MAX, Freelancer |
| 5 | Prospector, Golem |
| 6 | Perseus, Polaris, Corsair |
| 7 | Fortune, Vulture, Salvation |
| 8 | M80, Corsair, Talon |
| 9 | Zeus Mk II ES, Cutter |
| 10 | Asgard, Corsair, Cutter |
| 11 | C8R Pisces Rescue, Cutlass Red |
| 12 | M50 Interceptor, 350r, Mustang Gamma |
| 13 | Constellation Mk IV Taurus, Freelancer MAX, Cutter |
| 13, other reading | Constellation Mk IV Taurus, Cutlass Black |
| 14 | Hull C, Ironclad, Hermes |
| 15 | MOLE |

The three close cases still place the keyed ship second. Run 3 puts the Cutlass Black behind the Andromeda, run 4 puts the Freelancer MAX behind the RAFT and run 8 puts the Corsair behind the M80. In the separate four-person big-bounty check, the Corsair takes the third slot after the Perseus and Polaris, previously held by the Redeemer.

## Buccaneer comparison

| Fit | Parts, aUEC | Wins in 54 duels |
|---|---:|---:|
| Stock | 0 | 31 |
| Earlier cannons and Rhada | 315,935 | 28 |
| Four repeater replacements and WEB | 86,390 | 45 |
| Four repeater replacements and Rhada | 101,390 | 46 |
| Recommended three repeater replacements and Rhada | 94,265 | 46 |

The Buccaneer recommendation and all five win counts held. The Mustang Delta also uses rocket pods. Its two changed matchups against the Sabre Raven and Firebird shifted the opponent weights used by the diagnostic duel scores. The Gladius still spends 72,140 aUEC on the same two repeaters and improves from 22 to 26 wins. Its previous 27th win was the Mustang Delta. With the equipment fixed, removing only the Delta’s rockets restored that win. The Scorpius still improves from 42 to 47 wins with two aboard and from 30 to 36 alone for 144,280 aUEC.

## Verification

145 Python tests, seven JavaScript test sets, syntax checks, desktop and 390px browser journeys, and the 17-scenario replay passed. Recalculating all **165** saved combat results for these four ships reproduced the occupied ports, exact power allocations, gun output and combat scores. The prepared bank contains **281 ships**. After its idle check CitizenSolver restarted once, hidden, as PID 47220. Local HTTP checks confirmed the active build, the finder’s weapon jobs, all twelve crew configurations above, the Corsair tail handoff and the Harbinger’s remaining ammunition. [Test results](crew-seat-fixes-tests-2026-11-21.log) · [Recorded replay](crew-seat-fixes-replay-2026-11-21.log) · [Saved build checks](crew-seat-fixes-builds-2026-11-21.log) · [Live readback](crew-seat-fixes-live-2026-11-21.log)

For a fresh blind check, keep equipment fixed and add friends one at a time on the 400i and C2. The 400i should gain firepower twice and the C2 once. On the Harbinger, compare the same pods over 10, 18 and 120 seconds. In a Corsair cockpit, the remaining question is whether the chin guns can fire while the copilot aims the tail.
