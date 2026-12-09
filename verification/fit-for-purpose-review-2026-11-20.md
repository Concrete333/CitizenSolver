# CitizenSolver: is it fit for purpose?

20 November 2026. Reviewed as a player at `http://127.0.0.1:8765`. Game data 4.10.2; live is 4.10.3 and today's update was held back. Review only: no code changed.

## Verdict

**Not yet.** A new player would trust it and act on it. For about half of the players I tested, the first pick was not a ship that players or current guides would point them to.

It earns the trust. Lists appear at once and the reasons read like a friend talking. The cargo, price, speed and claim-time figures I spot-checked on nine ships agreed with the Star Citizen Wiki. Choosing a ship, improving it and saving the build worked on a desktop and on a phone.

It looks just as sure of itself when it is off:

- Four friends who want a job each against big AI ships got the single-seat Avenger Stalker as their third card. The Perseus and Hammerhead are in no fighting list.
- A solo player after the big AI bounties got the M80 and the line "its stock guns can't get through the armor". The Corsair, 6th of 71 in the tool's own fight measure, sat 47th of 52.
- A lone wanderer who ticked "A ground vehicle" was told two ships fit.

Right today: a first ship, a solo fighter against players, mining, salvage, rescue and racing. Wrong today: fighting AI ships, crews that fight or haul, and anything with a ground vehicle. I would keep the second set away from players until fixes 1 to 3 are in.

## Score: 7 match, 1 close, 7 miss

Fifteen players written from real posts. I froze the key before any run: 30 sources, none in `ship_facts.json`. A fresh helper that had seen neither the code, my research nor the key answered as each player. Its answers, put through the tool's own ranking code, gave the same ships in the same order.

| # | Player | Key | Tool's picks: best · other · cheaper | Result |
|---|---|---|---|---|
| 1 | New, alone, $75, an hour, a bit of everything | Avenger Titan, Aurora Mk II, Cutter | Cutter · Syulen · Mustang Alpha | Match |
| 2 | Fights other players alone, 5 million aUEC | Gladius, Arrow, Buccaneer | Buccaneer · Aurora Mk II | Match |
| 3 | Two friends, AI bounties up to big targets, must work alone, 10 million | Scorpius, Hurricane, Cutlass Black | Constellation Andromeda · Corsair · Cutlass Blue | Miss |
| 4 | Hauls alone for an hour, 5 million | C1 Spirit, Freelancer MAX, Hull A | RAFT · Freelancer MAX · Mustang Alpha | Close |
| 5 | First mining ship, alone, 5 million | Prospector, Golem | Prospector · Golem | Match |
| 6 | Four friends, big AI ships, a job each | Perseus, Redeemer, Hammerhead | Constellation Andromeda · Corsair · Avenger Stalker | Miss |
| 7 | Salvages alone, 5 million | Vulture, Salvation, Fortune | Fortune · Vulture · Salvation | Match |
| 8 | Alone, big AI bounties all evening | Corsair, Constellation Taurus, Constellation Andromeda | M80 · Guardian MX · Avenger Stalker | Miss |
| 9 | Wanders alone, lives aboard, small ground vehicle | Zeus Mk II ES, 400i, Constellation Aquila | Corsair · Cutter (2 ships fit) | Miss |
| 10 | Two friends, ground missions, ground vehicle, loot room | Asgard, Cutlass Black, Valkyrie | Starlancer TAC · Constellation Mk V Centaurus · Corsair | Miss |
| 11 | Rescue, alone, an hour | Cutlass Red, C8R Pisces Rescue, Terrapin Medic | C8R Pisces Rescue · Cutlass Red | Match |
| 12 | Racing, alone | M50, Razor, Sabre Peregrine | M50 · 350r · Mustang Gamma | Match |
| 13 | Alone, one ship for cargo, bounties and bunkers, ground vehicle, 10 million | Constellation Taurus, Cutlass Black, Shiv | Clipper · Cutter (2 ships fit) | Miss |
| 14 | Three friends hauling big loads | C2 Hercules, Hull C, Caterpillar | Ironclad · Starlancer MAX · Constellation Andromeda | Miss |
| 15 | Three friends mining all evening | MOLE | MOLE · Prospector · Golem | Match |

"Close" counts the other cards on the first screen, not the list behind "Show more".

Five of the seven misses come from three rules in how the list is filtered and ordered; fixes 1 to 3 name them. Players 3 and 8 are closer calls: the fight measure itself prefers the Constellation and the M80.

Three results swing on one answer. Players 6 and 8 both become close if they answer question 4 the other way: for player 8 the Corsair moves from 47th to 2nd. Player 13 becomes a match by ticking "Moving cargo" and "Fighting other ships" in place of "A bit of everything".

What the tool can't know: players 9 to 12 turn on looks, cabin and what friends fly. Player 3's friend "wants a gun" and player 14's friends want to load, and the form has no place for either. My key for player 8 rests on few current posts.

### Are the reasons true?

Mostly. These did not hold up, or read wrong to the player in front of them:

- **Hangar sizes run one step small for about 35 ships.** The tool reads FleetYards' dock class "small" as "small hangar". The wiki gives small hangars to size 1 and 2 ships, so "It fits a small hangar" is wrong for the RAFT, Freelancer MAX, MOLE and Cutlass Red.
- **"Everyone gets a job"** appears on two-turret ships for a group of four.
- **"For nights alone, look at…"** is said to players who are always alone. "A pick for high-risk bounties on your own" is said to a pair and to a group.
- **"A cheaper start"** names one ship in the sentence and another on the card (players 1, 3, 6, 8, 12), or a ship that isn't shown (3, 8, 14).
- **The RAFT and Vulture cards contradict themselves.** RAFT: "its weapons need a crew" beside "No seat with a job for a friend".
- **Some reasons miss the job.** Rescue cards talk about your own death and about loot. Racing cards point to "stronger guns". Both mining cards say "Cargo: No cargo space".
- **All nine big-AI cards** say the escorts bring the ship down before it finishes. I found nothing published that tests it, and a warning on every card helps nobody choose.

## Kill times

The "continuous hits" seconds are in line with the few published standing tests. The "when the pilot dodges" seconds are far from what players report.

| Published | Their figure | Tool's own sums |
|---|---|---|
| Gladius on Gladius with Shredders, then CF-337 repeaters (Spectrum, 4.8 test build, May 2026) | 4.5 s, 9 s | 3.6 s, 11.7 s |
| Gladius on Gladius, the design mark a player quotes (Spectrum, Sep 2026) | about 4 s | 6.8 s on stock guns |
| F7C or Talon with two AD4Bs on Arrow, Gladius, Talon (Spectrum, tech preview 3, Sep 2026) | 2.6, 3.5, 3.1 s | 2.0, 2.4, 2.0 s |
| Gladius with CF-337s on Guardian MX, F8C, Gladiator, Hurricane (Spectrum, 5.0 test build, Nov 2026) | 35, 35, 17, 17 s | 39, 33, 24, 26 s |
| Two Gladiuses in a real duel (Spectrum, Sep 2026); fighter against fighter in practice (Spectrum, Aug 2026) | about 3 minutes; 2 to 4 minutes | Gladius card: "about 10 seconds … even when the pilot dodges" |

All ten standing figures sit within a factor of two of the published one, six within a third. None of the tests is from the live patch, so read that as "in the right range" and no more. The dodging times are more than ten times shorter than real duels, and a new player will read them as how long a fight lasts.

The upgrade advice fails the tool's own test. I took the Buccaneer into Improve my ship and chose "Fighting players". It sold me five cannons and a shield for 315,935 aUEC. By the fight measure the Buccaneer wins 31 of 54 duels on the guns it comes with, 28 with those cannons, and 45 with ballistic repeaters.

## The new-player run

Six goals on a desktop window and a phone-sized one. Three ships went all the way through choosing, improving and saving: Cutter and Buccaneer on desktop, Prospector on the phone. I removed my test builds afterwards.

**Broken**

- Three of 23 page loads came up without the questions. The local server refused four script files and the page sat on "Loading ships…" with no error. A reload fixed it.
- Changing the budget does not refresh a list already on screen. I lowered 5 million to 2 million and still saw the RAFT at 3.4 million.
- After "Show my ships" the page jumps so the heading, your answers and the count sit behind the top bar.
- "Save" on an upgrade card saves nothing. It moves you to the name box and waits for a second "Save" without saying so.

**Wrong-looking**

- A blank form, or just "On my own", gives the Constellation Mk V Centaurus as Best fit: $300, pledge only, a crew ship, no picture.
- Answers survive a reload and there is no "start again". A third pick on "Pick one or two" silently drops the first.
- Compare shows two fighters as the same except for claim time, cargo and price.
- A build shows three "Damage per second" numbers (Cutter: 74, 222, 335). The headline is an average over small, medium and large targets, two of which the Cutter can't hurt.
- Improve my ship has nothing for mining or salvage. It opened my Prospector on "Fighting players", my last choice.

**Phone only:** "Show my ships" is two and a half screens down and each card is taller than the screen. After "Choose this ship" you land on the build, below "What do you want to improve?". "Saved builds" is cut off in the top bar.

**Jargon:** aUEC, pledge and SCU are never explained. Neither are the game's ship labels (Pathfinder, Interdiction), "stock guns", "size 4 mounts", "twice per refill", "Match: 0.42" or the yardstick ships (F7C Hornet Mk II, Redeemer).

**Slow:** nothing. Lists took about a tenth of a second and upgrade searches about a second.

## Five fixes that would matter most

1. **Order fighting lists by the fight measure.** Today "The best tool for one job" puts every ship the game files label as a combat ship ahead of the rest. Ships scored only on pilot guns (Perseus, Hammerhead, Polaris, Paladin) are dropped even for a crew. "A cheaper start" may come from a lower rating. Use the label only to split ships the measure rates level, let crew gunships in when friends come along, and keep "A cheaper start" to ships rated as well as the first pick.
2. **Stop sorting on gun seats first when friends come along.** Asked alone, player 14's question puts the Hull C first and the C2 5th. As a group it puts the Ironclad first and the C2 13th. Sort on the job, then on seats. Ask how many friends ("three or more" counts as two today) and say "Everyone gets a job" only when the seats cover them.
3. **Treat a missing fact as "not known".** "A ground vehicle" keeps only the 12 ships with a hand-written note, so the Cutlass Black, Nomad, Freelancer MAX and 400i vanish. "Missions on the ground" keeps ships with a medical bed or a rover note, so the Valkyrie and Cutlass Steel are in no list. "A bit of everything" keeps seven of the game's labels and shuts out the Avenger Titan, Constellation Taurus and Corsair. Fill in the notes. Until then, rank on them and say "not checked".
4. **Fix the seconds and the upgrade advice.** Keep "of continuous hits". Replace "when the pilot dodges" with words such as "hard to hit if it dodges". Make "Fighting players" and "Fighting AI ships" in Improve my ship use the fight measure.
5. **Make each card agree with itself and with the game.** Correct the hangar sizes. Show one "cheaper start", the same ship in the sentence and on the card. Drop "nights alone" for solo players. Then the two breakages: show an error when a script fails to load, and refresh the list when the budget changes.

## Where the detail is

- `verification/fit-for-purpose-key-2026-11-20.md`: the players, the key and its sources, frozen before any run.
- `verification/fit-for-purpose-runs-2026-11-20.md`: the answers given, every card with its full reason, where each key ship sat, the rules behind the misses, the kill-time sums and sources, and the full problem list.
