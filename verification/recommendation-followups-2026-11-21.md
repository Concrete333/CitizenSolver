# Recommendation follow-up, 21 November 2026

The 17 recorded requests produced the same cards and reasons from cold stock, the prepared bank and the static export. Of the 15 primary cases, 12 have a first-card match and three have a key ship elsewhere on the first screen. Player 3 improved from a miss to a close. The other 16 recorded shortlists retained their card order.

## Crew and exploration

| Check | Before | After |
|---|---|---|
| One friend, crew outings only, player combat | Gladiator first | Scorpius first |
| Player 3, one friend, also useful alone, big AI bounties, 10m aUEC | Andromeda, Corsair, Gladiator | Andromeda, Cutlass Black, Gladiator |
| One friend, crew outings only, whole evening exploring, up to $350 | Mustang Beta, C8 Pisces | Constellation Mk IV Aquila, Corsair, Reliant Sen |

Solo pilot verdicts adjust only solo grades and only break ties for a solo request. Crewed combat ranks use the fight with the available gunners. Player 3 still gets the stronger big-bounty lead, with the Cutlass Black now visible as the alternative.

A group exploring for the evening needs a travel seat and a sleeping berth per person. The finder counts escape-pod bunks once and excludes loose bedding and bunks from the seating count. Among qualifying exploration ships it favors stock quantum range. The $315 Aquila seats five and has two recorded bunks, the $250 Corsair seats four and has four bunks, and the $85 Reliant Sen has three travel seats and two bunks. The budget, eligibility rules and overnight requirements also apply to the cheaper card.

## Cards and loadouts

Cards now give concrete outcomes, the guns a player can fit, and which jobs friends can take. A missing fact or price drops out. The fight model writes the named-target time once, and the finder and exporter pass the sentence through. Large-bounty cards omit the recurring escort sentence. The model still accounts for the escorts during the fight.

| Buccaneer with one pilot, full flight power | Parts aUEC | Wins | Weighted score |
|---|---:|---:|---:|
| Stock guns and WEB | 0 | 31/54 | 0.348966498 |
| Previous cannons and Rhada | 315,935 | 28/54 | 0.299064687 |
| Repeaters and WEB | 86,390 | 45/54 | 0.765982890 |
| Repeaters and Rhada | 101,390 | 46/54 | 0.783917877 |

The upgrade card reports 46 of 54 duels, up from 31 with standard parts. The live search and static replay agreed on equipment, pips, scores and prices for both the Buccaneer and the four-person Hammerhead. [Oshida LIVE comparison](oshida-buccaneer-live-comparison-2026-11-21.md)

## Super Hornet rear seat

A player who fired from the F7C-M Super Hornet Mk II rear seat reports control of the two top turret guns, with all guns available to a pilot flying alone. In the installed 4.10.2 LIVE files, the center hardpoint has the `remote_turret` tag. The copilot’s weapon controller has control priority 100 for both turrets and guns with that tag. The exact stock center turret carries two S3 guns. The player test predates this build. Verification here used the installed vehicle configuration and the published gameplay test. [Firsthand firing test](https://www.reddit.com/r/StarCitizenUniverse/comments/1injvkk/new_f7cm_superhornet_overview_and_comparison_to/) · [Installed ship controls](../data/game-12913470/Data/Scripts/Entities/Vehicles/Implementations/Xml/anvl_hornet_f7cm_mk2.xml) · [Recorded ship fact](../citizensolver/ship_facts.json)

The exact stock ship has six guns with either headcount. Alone, the pilot aims all six. With one friend on the turret, the friend independently aims the top two and the pilot aims the other four.

## The 17 recorded runs

Only the primary 15 count toward the verdict. Case numbers refer to the [frozen key](fit-for-purpose-key-2026-11-20.md) and the [previous replay](recommendation-fixes-2026-11-20.md).

| Player | Frozen key | Previous cards | New cards | Previous → new |
|---|---|---|---|---|
| 1 | Avenger Titan, Aurora Mk II, Cutter | Cutter · Syulen · Mustang Alpha | Cutter · Syulen · Mustang Alpha | Match → Match |
| 1, question 4 skipped | Avenger Titan, Aurora Mk II, Cutter | Aurora Mk II · Syulen · Mustang Alpha | Aurora Mk II · Syulen · Mustang Alpha | Match → Match |
| 2 | Gladius, Arrow, Buccaneer | Buccaneer · Aurora Mk II | Buccaneer · Aurora Mk II | Match → Match |
| 3 | Scorpius, Hurricane, Cutlass Black | Constellation Mk IV Andromeda · Corsair · Gladiator | Constellation Mk IV Andromeda · Cutlass Black · Gladiator | Miss → Close |
| 4 | C1 Spirit, Freelancer MAX, Hull A | RAFT · Freelancer MAX · Mustang Alpha | RAFT · Freelancer MAX · Mustang Alpha | Close → Close |
| 5 | Prospector, Golem | Prospector · Golem | Prospector · Golem | Match → Match |
| 6 | Perseus, Redeemer, Hammerhead | Perseus · Polaris · Corsair | Perseus · Polaris · Corsair | Match → Match |
| 7 | Vulture, Salvation, Fortune | Fortune · Vulture · Salvation | Fortune · Vulture · Salvation | Match → Match |
| 8 | Corsair, Constellation Taurus, Constellation Andromeda | M80 · Corsair · Talon | M80 · Corsair · Talon | Close → Close |
| 9 | Zeus Mk II ES, 400i, Constellation Aquila | Zeus Mk II ES · Cutter | Zeus Mk II ES · Cutter | Match → Match |
| 10 | Asgard, Cutlass Black, Valkyrie | Asgard · Corsair · Cutter | Asgard · Corsair · Cutter | Match → Match |
| 11 | Cutlass Red, C8R Pisces Rescue, Terrapin Medic | C8R Pisces Rescue · Cutlass Red | C8R Pisces Rescue · Cutlass Red | Match → Match |
| 12 | M50, Razor, Sabre Peregrine | M50 Interceptor · 350r · Mustang Gamma | M50 Interceptor · 350r · Mustang Gamma | Match → Match |
| 13 | Constellation Taurus, Cutlass Black, Shiv | Constellation Mk IV Taurus · Freelancer MAX · Cutter | Constellation Mk IV Taurus · Freelancer MAX · Cutter | Match → Match |
| 13, other reading | Constellation Taurus, Cutlass Black, Shiv | Constellation Mk IV Taurus · Cutlass Black | Constellation Mk IV Taurus · Cutlass Black | Match → Match |
| 14 | C2 Hercules, Hull C, Caterpillar | Hull C · Ironclad · Cutlass Black | Hull C · Ironclad · Cutlass Black | Match → Match |
| 15 | MOLE | MOLE | MOLE | Match → Match |

## Windows verification

The production replay used `4.10.2-LIVE.12913470`, model `scm-estimate-8`, the pinned 281-ship bank and the original 20 November market and parts prices. The updated fight table has 117 ships and key `b2c922d30937344e9a5c6657abc9cbbe1b17febd755f1c5aca75dad1f872e330`. The Buccaneer upgrade took 0.72 s on the first search and 0.24 s on repeat. Individual shortlist rankings took 0.1–5.2 ms in this replay. [Acceptance replay](verify_recommendations.py)

All 138 offline Python tests passed in 5.527 s. An earlier full run reported one failure. Its traceback was truncated, and the next two complete runs passed. The full timing log includes the ten slowest tests. Compilation of the package, tests and replay passed. All seven Node unit suites and the JavaScript syntax checks passed. [Windows test log](recommendation-followups-tests-2026-11-21.log)

The original CitizenSolver process had exited and its port was free. The normal hidden launcher started the replacement on port 8765 without opening a browser. The health endpoint reported the pinned build, and the served catalogue reproduced all three crew and exploration checks.

The desktop and 390px browser journeys passed in 5.959 s. The separate pinned browser replay passed in 9.779 s including the 17 runs and both live/static fit checks. The first 5m aUEC hauling search showed the RAFT in 106 ms. Dropping the budget to 2m removed it in 23 ms. The 603,288 aUEC suggestion returned the Cutter, and the upgrade and saved-build controls were accessible at 390px.
