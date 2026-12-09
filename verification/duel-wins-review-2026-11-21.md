# CitizenSolver duel-win review, 21 November 2026

On 4.10.2 LIVE, Improve my ship chooses PvP fits by how many duels they win. With a gunner aboard and solo use required, it compares the same equipment in both configurations, powers the occupied guns for each flight, and gives both flights equal weight. A paid recommendation must improve at least one requested result and preserve the others. Equally successful fits favor the lowest known parts price.

| Ship and request | Previous offer | Current offer |
|---|---|---|
| Scorpius, two aboard and useful alone | 288,560 aUEC. With two aboard, 42 standard wins fell to 41. Alone, 30 rose to 36. | 144,280 aUEC. With two aboard, 42 → 47. Alone, 30 → 36. |
| Gladius, alone | 25 unlocked wins. Locking one standard gun could give 27. | 22 standard → 27 unlocked, for 72,140 aUEC. The three individual stock locks give 27, 27 and 24 wins. |
| Hammerhead, four aboard against big AI | The card said it finished faster. | Its standard guns cannot finish the Redeemer bounty. The recommended parts finish it in about 20 seconds. |

These are modeled outcomes. Every duel count above uses the same field of 54 opponents for that ship. The bounty time includes the chosen contract conditions. The model can establish failure to finish without identifying armor as the cause.

## Buccaneer

| Fit | Parts, aUEC | Duels won out of 54 |
|---|---:|---:|
| Standard guns and WEB shield | 0 | 31 |
| Earlier cannon fit and Rhada shield | 315,935 | 28 |
| Four repeater replacements and WEB | 86,390 | 45 |
| Four repeater replacements and Rhada | 101,390 | 46 |
| Three repeater replacements and Rhada, now selected | 94,265 | 46 |

Keeping one standard size-one gun saves 7,125 aUEC at the same 46 wins. The price and win counts use the pinned 4.10.2 catalogue. Oshida’s comparison covers a different LIVE build. [Oshida comparison and build IDs](oshida-buccaneer-live-comparison-2026-11-21.md)

## Recorded runs

Every card and its reason agreed across cold stock, the completed bank and the static export. All 17 shortlists retained their previous order. Of the 15 primary runs, 12 put a key ship first and three put it second. Both alternate readings put a key ship first.

| Run | Frozen key | Previous and current cards, in order | Result |
|---|---|---|---|
| 1 | Avenger Titan, Aurora Mk II, Cutter | Cutter · Syulen · Mustang Alpha | Match |
| 1, question 4 skipped | Avenger Titan, Aurora Mk II, Cutter | Aurora Mk II · Syulen · Mustang Alpha | Match |
| 2 | Gladius, Arrow, Buccaneer | Buccaneer · Aurora Mk II | Match |
| 3 | Scorpius, Hurricane, Cutlass Black | Constellation Mk IV Andromeda · Cutlass Black · Gladiator | Close |
| 4 | C1 Spirit, Freelancer MAX, Hull A | RAFT · Freelancer MAX · Mustang Alpha | Close |
| 5 | Prospector, Golem | Prospector · Golem | Match |
| 6 | Perseus, Redeemer, Hammerhead | Perseus · Polaris · Corsair | Match |
| 7 | Vulture, Salvation, Fortune | Fortune · Vulture · Salvation | Match |
| 8 | Corsair, Constellation Taurus, Constellation Andromeda | M80 · Corsair · Talon | Close |
| 9 | Zeus Mk II ES, 400i, Constellation Aquila | Zeus Mk II ES · Cutter | Match |
| 10 | Asgard, Cutlass Black, Valkyrie | Asgard · Corsair · Cutter | Match |
| 11 | Cutlass Red, C8R Pisces Rescue, Terrapin Medic | C8R Pisces Rescue · Cutlass Red | Match |
| 12 | M50, Razor, Sabre Peregrine | M50 Interceptor · 350r · Mustang Gamma | Match |
| 13 | Constellation Taurus, Cutlass Black, Shiv | Constellation Mk IV Taurus · Freelancer MAX · Cutter | Match |
| 13, other reading | Constellation Taurus, Cutlass Black, Shiv | Constellation Mk IV Taurus · Cutlass Black | Match |
| 14 | C2 Hercules, Hull C, Caterpillar | Hull C · Ironclad · Cutlass Black | Match |
| 15 | MOLE | MOLE | Match |

## Three close cases and fresh blind checks

- **3, crewed bounties and solo use.** Andromeda leads and the keyed Cutlass Black is second. Try an unlisted ship with a friend who sometimes stays home. Vary only the solo requirement and check both win counts against separate flights with that equipment.
- **4, short solo hauling.** RAFT leads and the keyed Freelancer MAX is second. Vary the budget and session length. Check that the cheaper card and any budget suggestion still qualify.
- **8, solo big bounties.** M80 leads and the keyed Corsair is second. Use a different ship whose standard guns cannot finish a named target. Verify the upgrade earns its claimed completion and time. Also try a ship whose stock guns already finish the fight.
- For a fresh solo fighter, record the unlocked result before locking each standard gun in turn. Check the parts list, total and duel count on the live card and after reopening the same fit. Pick the ships and expectations before seeing the shortlist.

## Verification

The local replay checked exact equipment, power allocation, price and outcome on the live and ready-made paths, then reopened the selected equipment for all four ships. Shortlist ranking took 0.1–5.5 ms per recorded request. During the first replay, the cold and repeat upgrade searches took 3.22/2.56 s for the Buccaneer, 5.15/4.24 s for the Scorpius, 0.50/0.49 s for the Gladius and 0.02/0.02 s for the Hammerhead. The two slower searches try mixed sets of guns. A separate Navigator calculation was running on this PC. [Full replay](duel-wins-replay-2026-11-21.log)

On Windows, all 140 Python tests passed in 5.788 seconds. Compilation, all seven Node suites and all JavaScript syntax checks passed. The desktop and 390px journeys passed in 5.633 seconds. The 17-run replay with mobile controls passed in 27.605 seconds. The first hauling shortlist appeared in 68 ms. The mobile upgrade cards showed both Scorpius results, the Gladius result and the Hammerhead's new bounty completion. [Full test log and slowest tests](duel-wins-tests-2026-11-21.log)

After all 281 ready-made builds completed and the service was idle, CitizenSolver restarted once, hidden. The replacement reported healthy and served the complete catalogue. Fresh HTTP searches returned the verified Scorpius, Gladius and Hammerhead results.
