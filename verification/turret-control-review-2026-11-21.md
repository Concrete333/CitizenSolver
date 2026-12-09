# Turret control review, 21 November 2026

The editor, the ship finder and the upgrade search use the fitted guns and each verified turret’s seat assignments. A pilot can fire a shared turret with the gunner seat empty. When a gunner takes it, the same guns use the turret’s aiming arc. The model assigns a friend to a gunner-only turret first when that brings otherwise idle guns into the fight.

## Stock gun counts

Each entry counts guns controlled by the pilot and guns controlled by gunners. The last column exercises the underlying seat calculation. The finder and upgrade ratings currently model up to two gunners. The counts were checked against the exact ports powered in the loadout editor and the combat calculation.

| Ship | Pilot alone | One gunner | Two gunners | Three gunners |
|---|---:|---:|---:|---:|
| Super Hornet Mk I and Mk II | 6 + 0 | 4 + 2 | 4 + 2 | 4 + 2 |
| Super Hornet Mk I Heartseeker, fixed center mount | 5 + 0 | 5 + 0 | 5 + 0 | 5 + 0 |
| Scorpius | 4 + 0 | 4 + 4 | 4 + 4 | 4 + 4 |
| Hurricane | 2 + 0 | 2 + 4 | 2 + 4 | 2 + 4 |
| Paladin | 4 + 0 | 4 + 4 | 2 + 6 | 0 + 8 |
| Galaxy, including cargo and medical | 6 + 0 | 4 + 2 | 2 + 4 | 0 + 6 |

On the active 4.10.2-LIVE.12913470 build, the Paladin pilot has four size 4 side guns. The first gunner operates the four size 5 guns. A second gunner can aim one of the paired side turrets. The Redeemer pilot also retains its forward remote pair when that seat is empty. [Paladin controller assignments](../data/game-12913470/Data/Libs/Foundry/Records/entities/spaceships/anvl_paladin.xml) · [Redeemer controls](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/AEGS_Redeemer.xml)

On staged 4.10.3-LIVE.13165946, the Galaxy pilot controller has priority 5 for the front, left and right pairs of size 5 guns. Each gunner has priority 50 for their pair. All three Galaxy configurations passed an isolated calculation. The active catalogue stays on 4.10.2. The 4.10.3 candidate loses six previously supported ship identities and has no reviewed roster for this build. Findings come from the installed vehicle records and calculated loadouts. [Galaxy controller assignments](../data/game-13165946/Data/Scripts/Entities/Vehicles/Implementations/Xml/rsi_galaxy.xml) · [Ship facts with sources](../citizensolver/ship_facts.json)

The active catalogue passed its nine reference cases and its export inventory checks. For the Corsair, the eight-gun Erkul reading includes the rear pair. It reproduces at 7,830.54 burst DPS. The six forward guns used for the solo recommendation produce 7,174.44.

## Gunner DPS audit

Local HTTP checks on 21 November used the active 4.10.2-LIVE.12913470 catalogue, model 9, stock parts, full flight power and a 120-second comparison. Each row holds equipment fixed and changes occupied stations. Burst DPS is the short firing rate. Sustained DPS includes the modeled firing and recovery cycle. Both describe potential output before range, aiming and the opponent’s defenses.

| Ship | Guns firing, solo → one gunner | Burst DPS, solo → one gunner | Sustained DPS, solo → one gunner |
|---|---:|---:|---:|
| Hurricane | 2 → 6 | 1,635.75 → 3,818.25 | 828.93 → 1,944.34 |
| Corsair, friend in a side turret | 6 → 8 | 7,174.44 → 7,830.54 | 3,925.84 → 4,005.95 |
| Cutlass Black | 4 → 6 | 2,797.92 → 3,889.17 | 1,823.20 → 2,353.87 |
| Scorpius | 4 → 8 | 2,182.50 → 4,365.00 | 1,115.42 → 1,917.59 |
| Super Hornet Mk II, gunner takes top turret | 6 → 6 | 4,714.50 → 4,714.50 | 2,842.07 → 2,842.07 |
| Paladin, gunner in the four-gun turret | 4 → 8 | 3,271.50 → 8,181.00 | 1,657.85 → 4,136.98 |
| Hammerhead GS | 0 → 4 | 0 → 3,271.50 | 0 → 1,657.85 |

The Hurricane’s gunner station carries four size 3 repeaters. They add 2,182.50 burst DPS to the two size 4 nose guns. A second friend adds zero. The Cutlass Black also has a manned turret. The Scorpius uses a remote turret assigned to its gunner seat. By comparison, the Super Hornet hands the top pair to the rear seat. Its stock duel result goes from 18 to 20 wins with the same six guns. [Hurricane turret](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/ANVL_Hurricane.xml) · [Cutlass Black turret](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/DRAK_Cutlass_Black.xml) · [Scorpius gunner controls](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/RSI_Scorpius.xml) · [Super Hornet rear-seat evidence](recommendation-followups-2026-11-21.md)

**Corsair seat choice.** With stock guns the model assigns the first friend to the left turret and the next to the right. Each adds two size 2 repeaters and 656.10 burst DPS. The two-gunner result is 8,486.64. Both results assume the copilot seat is empty. The copilot’s weapon controller has higher priority over the two chin guns and also controls the tail turret. Switching only the rear pair to size 2 Hurston scatterguns made the solver select the tail for one friend. It still assigned both chin guns (2,050.92 burst DPS) to the pilot. The records support the handoff. Whether the copilot can fire the chin pair while aiming the tail needs a cockpit firing test. The solver’s combined 8,494.44 burst DPS for that fit is unconfirmed. [Corsair controllers and hardpoint tags](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/DRAK_Corsair.xml) · [Recorded player observations](../plans/research-combat-use-2026-11-20.md)

**Other seat and damage discrepancies.**

- The 400i’s right copilot controls the top turret and its left copilot controls the bottom turret. Improve my ship counts 1,091.25 extra burst DPS for each occupied turret. The finder profile lists zero weapon jobs, which can exclude the ship when a friend wants a combat job. [400i seat controls](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/ORIG_400i.xml) · [Finder qualification](../citizensolver/static/session.js)
- The C2 has one copilot seat. Both its rear and bottom turret are tagged for that seat. With two gunners requested, the model assigns them to separate people and returns 6,759.27 burst DPS. Seat count and controller tags do not establish that both pairs can engage together. [Hercules controllers](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/CRUS_Starlifter.xml)
- The Vanguard Harbinger has a gunner seat for two stock rocket pods. Their primary firing sequence fails the timing check. The live combat result stays at 3,203.33 burst DPS with or without the gunner and gives the pods no damage credit. [Firing data checks](../citizensolver/engine.py) · [Combat weapon admission](../citizensolver/fight.py)
- Automatic point-defense guns contribute zero to the pilot or friend’s modeled fire. The ship profile nevertheless includes them in its count of guns needing crew. For the Perseus this includes six automatic guns. [Profile gun counts](../citizensolver/ship_facts.py)

**Fleet check.** The combat reader returned 249 ship records including variants. Comparing zero, one and two gunners produced 738 evaluable stock configurations across 246 records. In all 738, the fight and the loadout calculation used the same weapon ports once each, and the sum of their weapon burst DPS matched the displayed total. Three MOLE records failed stock evaluation on missing radar power data. Six other records had at least one pilot gun port absent from the combat weapon set. The 738 matches establish arithmetic for admitted guns. They do not establish every seat assignment or firing mode. Thirty-two records use the remote-mount fallback for at least one gun, and 26 records show different weapon-job and combat-station counts. Some of those differences involve rocket pods or several turrets tied to one console. [Gun assignment](../citizensolver/ship_facts.py) · [Turret selection](../citizensolver/fight.py) · [Occupied gun power and crewed fight evaluation](../citizensolver/fight_loadouts.py)

## Recorded scenarios

All 17 first screens kept their previous ships and order. The cold, ready-made and local static versions also agreed on the card reasons.

| Run | First-screen cards in order |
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

The three close cases still have a keyed ship second. In run 3 it is the Cutlass Black behind the Andromeda. In run 4 it is the Freelancer MAX behind the RAFT. The cheaper Freelancer carries 66 SCU. In run 8 it is the Corsair behind the M80. In a separate four-person big-bounty check, Perseus and Polaris still lead and Redeemer took the third spot previously held by Starlancer TAC.

## Upgrade comparison

| Buccaneer fit | Parts, aUEC | Wins in 54 duels |
|---|---:|---:|
| Stock | 0 | 31 |
| Earlier cannons and Rhada | 315,935 | 28 |
| Four repeater replacements and WEB | 86,390 | 45 |
| Four repeater replacements and Rhada | 101,390 | 46 |
| Selected three repeater replacements and Rhada | 94,265 | 46 |

Scorpius keeps its 144,280 aUEC fit. Two aboard go from 42 to 47 wins and the same fit alone goes from 30 to 36. The Gladius goes from 22 to 27 for 72,140 aUEC. The Hammerhead still finishes its Redeemer bounty in about 20 seconds with its upgraded parts. The standard guns run out of time.

## Verification

All 141 Python tests, seven JavaScript suites, syntax checks, desktop and 390px browser journeys, and all 17 recorded runs passed on Windows. The cache test now checks a same-sized replacement with the same timestamp. All 281 ready-made ship records completed before the single hidden restart. Local HTTP readback confirmed the new model, the complete bank, and the stock Paladin, Super Hornet Mk II and Scorpius gun counts. [Test timings](turret-control-tests-2026-11-21.log) · [Recorded replay](turret-control-replay-2026-11-21.log)

For a fresh blind check, choose one stock fighter with a shared turret and one with a gunner-only turret before opening their results. Keep the equipment fixed and vary only the gunner. On the shared turret, check that the total stays constant while control changes. On the gunner-only turret, check that its weapons enter the fight only when crewed. Repeat with the Paladin and two gunners to test the handoff when a dedicated turret is already occupied.
