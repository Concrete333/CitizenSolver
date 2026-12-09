# Fit-for-purpose review: the runs and the working

20 November 2026. Supporting detail for `fit-for-purpose-review-2026-11-20.md`. The players and the frozen answer key are in `fit-for-purpose-key-2026-11-20.md`.

## How the blind runs were done

- The key was frozen at 19:23 UTC, before any Find a ship run.
- A fresh helper agent ran the tool. It had not seen the code, the research files or the key. It was given each player's own words, the app's address and rules for recording what it saw. It answered a question only when the player's words settled it and left the rest blank.
- Desktop window, 1440 by 900. Real clicks on the answer buttons. 17 runs for 15 players: player 1 twice (question 4 answered, then skipped) and player 13 twice (two readings of "what do you want to spend it doing").
- I then ran the same answers through the tool's own `ranking.js` and `session.js` against the stock index the server builds. All 17 runs gave the same ships in the same order as the helper recorded, so the card text below comes from that replay. I checked it word for word against the helper's record for player 3.
- Scoring: match when the first card is in the key, close when another card on the first screen is, miss otherwise. "Place" counts the cards and then the list behind "Show more".

Result: 7 match, 1 close, 7 miss.

## What the tool answered

### Player 1

Answers: On my own · About an hour · A bit of everything · One ship for everything · $75 pledge.

7 ships fit. Result: **match**. Key ships: Avenger Titan not listed; Aurora Mk II place 4; Cutter on a card.

- **Best fit: Cutter** ($45 pledge). You play alone for about an hour and want to do a bit of everything in one ship. You fly it and fire both of its guns yourself. This ship is small enough to land almost anywhere, so your hour goes on playing. It fights, carries 4 SCU and holds a small ground vehicle. For more cargo room and stronger guns, look at the Syulen.
- **The other choice: Syulen** ($70 pledge). You play alone for about an hour and want to do a bit of everything in one ship. You fly it and fire all three of its guns yourself. It fits a small hangar and a lost one is back in 3 minutes, so your hour goes on playing. It fights and carries 6 SCU. For a cheaper start, look at the Cutter, which costs $45.
- **A cheaper start: Mustang Alpha** ($30 pledge). You play alone for about an hour and want to do a bit of everything in one ship. You fly it and fire both of its guns yourself. This ship is small enough to land almost anywhere, so your hour goes on playing. It fights and carries 4 SCU. For more cargo room and stronger guns, look at the Syulen.

### Player 1, question 4 skipped

Answers: On my own · About an hour · A bit of everything · $75 pledge.

7 ships fit. Result: **match**. Key ships: Avenger Titan not listed; Aurora Mk II on a card; Cutter place 7.

- **Best fit: Aurora Mk II** ($45 pledge). You play alone for about an hour and want to do a bit of everything. You fly it and fire all four of its guns yourself. This ship is small enough to land almost anywhere, so your hour goes on playing. It fights and carries 2 SCU. For more cargo room and stronger guns, look at the Syulen.
- **The other choice: Syulen** ($70 pledge). You play alone for about an hour and want to do a bit of everything. You fly it and fire all three of its guns yourself. It fits a small hangar and a lost one is back in 3 minutes, so your hour goes on playing. It fights and carries 6 SCU. For a cheaper start, look at the Aurora Mk II, which costs $45.
- **A cheaper start: Mustang Alpha** ($30 pledge). You play alone for about an hour and want to do a bit of everything. You fly it and fire both of its guns yourself. This ship is small enough to land almost anywhere, so your hour goes on playing. It fights and carries 4 SCU. For more cargo room and stronger guns, look at the Syulen.

### Player 2

Answers: On my own · Two or three hours · Fighting other ships · Other players · The best tool for one job · Up to 5 million aUEC.

27 ships fit. Result: **match**. Key ships: Gladius place 7; Arrow place 8; Buccaneer on a card.

- **Best fit: Buccaneer** (1,580,040 aUEC). You play alone for two or three hours and want to fight other players. Common in competitive flights: very fast with five guns, and it comes apart when hit. Its shots land more often than theirs. It brings down an F7C Hornet Mk II in about 5 seconds of continuous hits, even when the pilot dodges. You fly it and fire all five of its guns yourself. For a cheaper start, look at the Aurora Mk II, which costs 904,932 aUEC.
- **A cheaper start: Aurora Mk II** (904,932 aUEC). You play alone for two or three hours and want to fight other players. Useful in a fight, with broader compromises than the dedicated fighters. Few fighters can turn inside it, but nine fighters in ten are faster than it, so they pick the distance. It brings down an F7C Hornet Mk II in about 15 seconds of continuous hits, or a minute or two when the pilot dodges a little, but a pilot who dodges hard is rarely hit. Fit ballistic cannons first: they win far more duels than its stock guns. For stronger guns, look at the Buccaneer.

### Player 3

Answers: One friend · Useful alone: Yes · Fighting other ships · Big AI ships · Up to 10 million aUEC.

45 ships fit. Result: **miss**. Key ships: Scorpius place 7; Hurricane place 5; Cutlass Black place 12.

- **Best fit: Constellation Mk IV Andromeda** (9,652,610 aUEC). You play with a friend and want to take on big AI ships together. A pick for high-risk bounties on your own, against larger targets. Its guns bring targets down faster than nine ships in ten, but the heaviest escorts bring it down before it finishes. Fit ballistic cannons first: its stock guns can't get through the armor. Your friend gets a job: you fly and they take a gun turret. For a cheaper start, look at the Corsair, which costs 6,224,400 aUEC.
- **The other choice: Corsair** (6,224,400 aUEC). You play with a friend and want to take on big AI ships together. Its six cannons get through the heaviest armor. Its guns bring targets down faster than nine ships in ten, but the heaviest escorts bring it down before it finishes. It brings down a Redeemer in about 30 seconds of continuous hits. Your friend gets a job: you fly and they take a gun turret. For a smaller ship that comes back sooner, look at the Constellation Mk IV Andromeda.
- **A cheaper start: Cutlass Blue** (3,519,180 aUEC). You play with a friend and want to take on big AI ships together. Its guns bring targets down faster than most ships, but the heaviest escorts bring it down before it finishes. Fit ballistic cannons first: its stock guns can't get through the armor. Your friend gets a job: you fly and they take a gun turret. For a cheaper start, look at the Cutlass Black, which costs 2,010,960 aUEC.

### Player 4

Answers: On my own · About an hour · Moving cargo · Up to 5 million aUEC.

14 ships fit. Result: **close**. Key ships: C1 Spirit place 5; Freelancer MAX on a card; Hull A place 6.

- **Best fit: RAFT** (3,366,560 aUEC). You play alone for about an hour and want to move cargo. It fits a small hangar and a lost one is back in 14 minutes, so your hour goes on the run. It carries 192 SCU. A built-in tractor beam does the loading. The pilot has no guns; its weapons need a crew. For nights alone, look at the Freelancer MAX: its pilot fires four of its guns.
- **The other choice: Freelancer MAX** (4,039,880 aUEC). You play alone for about an hour and want to move cargo. It fits a small hangar and a lost one is back in 16 minutes, so your hour goes on the run. It carries 120 SCU. For more cargo room, look at the RAFT.
- **A cheaper start: Mustang Alpha** (610,470 aUEC). You play alone for about an hour and want to move cargo. This ship is small enough to land almost anywhere, so your hour goes on the run. It carries 4 SCU. For more cargo room and stronger guns, look at the Freelancer MAX.

### Player 5

Answers: On my own · Two or three hours · Mining · Up to 5 million aUEC.

2 ships fit. Result: **match**. Key ships: Prospector on a card; Golem on a card.

- **Best fit: Prospector** (2,783,020 aUEC). You play alone for two or three hours and want to mine. You mine from the pilot seat. Many rocks are too big for its laser to crack. For a cheaper start, look at the Golem, which costs 1,005,480 aUEC.
- **A cheaper start: Golem** (1,005,480 aUEC). You play alone for two or three hours and want to mine. You mine from the pilot seat. Many rocks are too big for its laser to crack. Players also weigh it against the Prospector.

### Player 6

Answers: A regular group of three or more · Useful alone: No · Fighting other ships · Big AI ships · Any budget.

52 ships fit. Result: **miss**. Key ships: Perseus not listed; Redeemer place 7; Hammerhead not listed.

- **Best fit: Constellation Mk IV Andromeda** (9,652,610 aUEC). You play with a regular group and want to take on big AI ships together. A pick for high-risk bounties on your own, against larger targets. Its guns bring targets down faster than nine ships in ten, but the heaviest escorts bring it down before it finishes. Fit ballistic cannons first: its stock guns can't get through the armor. Everyone gets a job: one of you flies and the others take the gun turrets. For a cheaper start, look at the Corsair, which costs 6,224,400 aUEC.
- **The other choice: Corsair** (6,224,400 aUEC). You play with a regular group and want to take on big AI ships together. Its six cannons get through the heaviest armor. Its guns bring targets down faster than nine ships in ten, but the heaviest escorts bring it down before it finishes. It brings down a Redeemer in about 30 seconds of continuous hits. Everyone gets a job: one of you flies and the others take the gun turrets. For a smaller ship that comes back sooner, look at the Constellation Mk IV Andromeda.
- **A cheaper start: Avenger Stalker** (1,508,220 aUEC). You play with a regular group and want to take on big AI ships together. Its guns get through big ships' armor, but the escorts' fire brings it down before it finishes. It brings down a Redeemer in a few minutes of continuous hits. Fit ballistic cannons first: they finish the job far faster than its stock guns. Your friends get no seat with a job, so they ride along. For seats your friends can work and stronger guns, look at the Constellation Mk IV Andromeda.

### Player 7

Answers: On my own · Two or three hours · Salvaging wrecks · Up to 5 million aUEC.

3 ships fit. Result: **match**. Key ships: Vulture on a card; Salvation on a card; Fortune on a card.

- **Best fit: Fortune** (1,795,500 aUEC). You play alone for two or three hours and want to salvage wrecks. You salvage from the pilot seat. It moves its own boxes to outside racks while you stay seated. It has one beam, so it works slower than a Vulture. For faster salvage, look at the Vulture.
- **The other choice: Vulture** (2,513,700 aUEC). You play alone for two or three hours and want to salvage wrecks. You salvage from the pilot seat. You leave the seat to stack the boxes. For staying in your seat while the boxes move themselves, look at the Fortune.
- **A cheaper start: Salvation** (1,185,030 aUEC). You play alone for two or three hours and want to salvage wrecks. You salvage from the pilot seat. It turns scrap into crates and moves them to its hold while you stay seated. For faster salvage, look at the Vulture.

### Player 8

Answers: On my own · A whole evening · Fighting other ships · Big AI ships · The best tool for one job · Any budget.

52 ships fit. Result: **miss**. Key ships: Corsair place 47; Constellation Mk IV Taurus not listed; Constellation Mk IV Andromeda place 46.

- **Best fit: M80** (7,938,000 aUEC). You play alone for a whole evening and want to take on big AI ships. Its four gun mounts take cannons that get through the heaviest armor. Its guns bring targets down faster than nine ships in ten, but the heaviest escorts bring it down before it finishes. Fit ballistic cannons first: its stock guns can't get through the armor. You fly it and fire all four of its guns yourself. For a cheaper start, look at the Guardian MX, which costs 7,038,360 aUEC.
- **The other choice: Guardian MX** (7,038,360 aUEC). You play alone for a whole evening and want to take on big AI ships. Its four size 4 mounts take cannons that hurt the largest ships. Its guns bring targets down faster than three ships in four, but the heaviest escorts bring it down before it finishes. Fit ballistic cannons first: its stock guns can't get through the armor. You fly it and fire all four of its guns yourself. For stronger guns, look at the Meteor.
- **A cheaper start: Avenger Stalker** (1,508,220 aUEC). You play alone for a whole evening and want to take on big AI ships. Its guns get through big ships' armor, but the escorts' fire brings it down before it finishes. It brings down a Redeemer in a few minutes of continuous hits. Fit ballistic cannons first: they finish the job far faster than its stock guns. You fly it and fire all three of its guns yourself. For a cheaper start, look at the Aurora Mk II, which costs 904,932 aUEC.

### Player 9

Answers: On my own · A whole evening · Wandering and living aboard · A ground vehicle · Any budget.

2 ships fit. Result: **miss**. Key ships: Zeus Mk II ES not listed; 400i not listed; Constellation Mk IV Aquila not listed.

- **Best fit: Corsair** (6,224,400 aUEC). You play alone for a whole evening and want to wander and live aboard. An Ursa Medivac medical rover fits inside. It carries 72 SCU of supplies and finds. Alone, it struggles to bring its guns onto small, fast ships. It needs a large hangar, and a lost one takes 17 minutes to come back. For a smaller ship that comes back sooner, look at the Cutter.
- **A cheaper start: Cutter** (603,288 aUEC). You play alone for a whole evening and want to wander and live aboard. A small ground vehicle fits inside. It carries 4 SCU of supplies and finds. For more cargo room and stronger guns, look at the Corsair.

### Player 10

Answers: One friend · Useful alone: No · Two or three hours · Missions on the ground · A ground vehicle · Any budget.

8 ships fit. Result: **miss**. Key ships: Asgard place 6; Cutlass Black not listed; Valkyrie not listed.

- **Best fit: Starlancer TAC** (13,381,200 aUEC). You play with a friend for two or three hours and want to fight on the ground together. Your friend gets a job: you fly and they take a gun turret. Two medical beds are built in, so the squad wakes up on board and keeps the cargo space free. Your ground vehicle fits in its garage and a small fighter fits in its hangar. It is slow, most of all when leaving a planet. For loot room and stronger guns, look at the Constellation Mk V Centaurus.
- **The other choice: Constellation Mk V Centaurus** ($300 pledge, no in-game price). You play with a friend for two or three hours and want to fight on the ground together. Your friend gets a job: you fly and they take a gun turret. An Ursa Medivac medical rover fits on its cargo lift, so you wake up near the mission. Two Ursa rovers fit on its cargo lift and up to four Pitbull fighters fit inside. It has no medical bed, so a medical rover takes cargo floor. For a seat your friend can work and a medical bed aboard, look at the Starlancer TAC.
- **A cheaper start: Corsair** (6,224,400 aUEC). You play with a friend for two or three hours and want to fight on the ground together. Your friend gets a job: you fly and they take a gun turret. An Ursa Medivac medical rover fits in the hold, so you wake up near the mission. It carries 72 SCU, room for the loot. It needs a large hangar, and a lost one takes 17 minutes to come back. For a seat your friend can work and loot room, look at the Asgard.

### Player 11

Answers: On my own · About an hour · Rescue · Any budget.

6 ships fit. Result: **match**. Key ships: Cutlass Red on a card; C8R Pisces Rescue on a card; Terrapin Medic place 4.

- **Best fit: C8R Pisces Rescue** (555,660 aUEC). You play alone for about an hour and want to rescue other players. This ship is small enough to land almost anywhere, so your hour goes on the rescue. It has a medical bed. If you die within 50 km, you wake up on board, twice per refill. It has no cargo space and light guns, so it gets you there and back and leaves the loot behind. For more cargo room and stronger guns, look at the Cutlass Red.
- **The other choice: Cutlass Red** (2,714,800 aUEC). You play alone for about an hour and want to rescue other players. It fits a small hangar and a lost one is back in 15 minutes, so your hour goes on the rescue. It has two medical beds. If you die within 50 km, you wake up on board, twice per refill. It carries 12 SCU, room for the loot. For a cheaper start, look at the C8R Pisces Rescue, which costs 555,660 aUEC.

### Player 12

Answers: On my own · About an hour · Racing · The best tool for one job · Any budget.

6 ships fit. Result: **match**. Key ships: M50 Interceptor on a card; Razor place 5; Sabre Peregrine place 6.

- **Best fit: M50 Interceptor** (1,424,430 aUEC). You play alone for about an hour and want to race. This ship is small enough to land almost anywhere, so your hour goes on the race. Its top speed is 1,575 m/s. For stronger guns, look at the 350r.
- **The other choice: 350r** (3,748,500 aUEC). You play alone for about an hour and want to race. This ship is small enough to land almost anywhere, so your hour goes on the race. Its top speed is 1,500 m/s. For a cheaper start, look at the M50 Interceptor, which costs 1,424,430 aUEC.
- **A cheaper start: Mustang Gamma** (1,178,100 aUEC). You play alone for about an hour and want to race. This ship is small enough to land almost anywhere, so your hour goes on the race. Its top speed is 1,230 m/s. For stronger guns, look at the M50 Interceptor.

### Player 13

Answers: On my own · Two or three hours · A bit of everything · One ship for everything · A ground vehicle · Up to 10 million aUEC.

2 ships fit. Result: **miss**. Key ships: Constellation Mk IV Taurus not listed; Cutlass Black not listed; Shiv not listed.

- **Best fit: Clipper** (3,619,730 aUEC). You play alone for two or three hours and want to do a bit of everything in one ship. You fly it and fire all four of its guns yourself. A Pulse hoverbike fits inside. It fights, carries 12 SCU and holds a Pulse hoverbike. It is slow and fragile. For a cheaper start, look at the Cutter, which costs 603,288 aUEC.
- **A cheaper start: Cutter** (603,288 aUEC). You play alone for two or three hours and want to do a bit of everything in one ship. You fly it and fire both of its guns yourself. A small ground vehicle fits inside. It fights, carries 4 SCU and holds a small ground vehicle. For more cargo room and stronger guns, look at the Clipper.

### Player 13, other reading

Answers: On my own · Two or three hours · Moving cargo · Fighting other ships · One ship for everything · A ground vehicle · Up to 10 million aUEC.

4 ships fit. Result: **match**. Key ships: Constellation Mk IV Taurus on a card; Cutlass Black not listed; Shiv not listed.

- **Best fit: Constellation Mk IV Taurus** (7,641,650 aUEC). You play alone for two or three hours and want to move cargo and to fight other ships in one ship. An Ursa rover fits inside. It carries 174 SCU. Cargo can be reached from four sides. It fights, carries 174 SCU and holds an Ursa rover. For a cheaper start, look at the Avenger Titan Renegade, which costs 1,759,590 aUEC.
- **The other choice: Avenger Titan Renegade** (1,759,590 aUEC). You play alone for two or three hours and want to move cargo and to fight other ships in one ship. A small ground vehicle fits inside. It carries 8 SCU. It fights, carries 8 SCU and holds a small ground vehicle. For stronger guns, look at the Avenger Titan.
- **A cheaper start: Avenger Titan** (1,290,370 aUEC). You play alone for two or three hours and want to move cargo and to fight other ships in one ship. A small ground vehicle fits inside. It carries 8 SCU. It fights, carries 8 SCU and holds a small ground vehicle.

### Player 14

Answers: A regular group of three or more · Useful alone: No · Moving cargo · Any budget.

27 ships fit. Result: **miss**. Key ships: C2 Hercules Starlifter place 13; Hull C place 12; Caterpillar not listed.

- **Best fit: Ironclad** (41,773,300 aUEC). You play with a regular group and want to move cargo. Everyone gets a job: one of you flies and the others take the gun turrets. It carries 2,200 SCU. A built-in tractor beam does the loading. Its huge hold is slow to fill and to sell. For nights alone, look at the Starlancer MAX: its pilot fires four of its guns.
- **The other choice: Starlancer MAX** (8,379,000 aUEC). You play with a regular group and want to move cargo. Everyone gets a job: one of you flies and the others take the gun turrets. It carries 224 SCU. For a cheaper start, look at the Zeus Mk II CL, which costs 6,463,800 aUEC.
- **A cheaper start: Constellation Mk IV Andromeda** (9,652,610 aUEC). You play with a regular group and want to move cargo. Everyone gets a job: one of you flies and the others take the gun turrets. It carries 96 SCU. For a cheaper start, look at the Cutlass Black, which costs 2,010,960 aUEC.

### Player 15

Answers: A regular group of three or more · A whole evening · Mining · Any budget.

3 ships fit. Result: **match**. Key ships: MOLE on a card.

- **Best fit: MOLE** (8,483,740 aUEC). You play with a regular group for a whole evening and want to mine. Everyone gets a job: one of you flies and the others take the mining lasers. A lost one is back in 14 minutes. For nights alone, look at the Prospector: you mine from the pilot seat.
- **The other choice: Prospector** (2,783,020 aUEC). You play with a regular group for a whole evening and want to mine. Many rocks are too big for its laser to crack. Your friends get no seat with a job, so they ride along. For a cheaper start, look at the Golem, which costs 1,005,480 aUEC.
- **A cheaper start: Golem** (1,005,480 aUEC). You play with a regular group for a whole evening and want to mine. Many rocks are too big for its laser to crack. Your friends get no seat with a job, so they ride along. Players also weigh it against the Prospector.

## Why the misses happened

Read from `static/session.js`, `precompute.py` and `ship_facts.py`, and checked by re-running the players with one answer changed.

| Rule in the tool | What it does | Seen in |
|---|---|---|
| With "The best tool for one job" ticked, a ship whose game label is a pure combat label sorts ahead of every other ship. The fight measure only orders ships inside each group. | Player 8: Corsair 47th and Andromeda 46th of 52. With question 4 skipped the Corsair is 2nd and the Andromeda 4th. With "One ship for everything" the Corsair is 1st. | 8 |
| A fighting ship needs a pilot gun the engine can score. Otherwise it is skipped with "No verified pilot guns with positive modeled damage", and Find a ship does not show skipped ships. | Perseus, Hammerhead, Polaris and Paladin are in no fighting list, whatever the crew. The fight measure itself rates the Perseus 3rd of 76 against big AI ships with one friend and 1st with two. | 6 |
| With friends, the first thing sorted on is how many friends get a gun, mining or salvage seat, capped at one for "One friend" and two for "A regular group of three or more". | Player 14: Ironclad 1st, Hull C 12th, C2 13th of 27. The same question asked alone: Hull C 1st, C2 5th. Loading is not a job the tool knows. | 6, 14 |
| "A ground vehicle" drops every ship without a `fits_inside` note of the vehicle kind. 12 ships have one: Avenger Titan, Avenger Titan Renegade, Asgard, C2 Hercules, Clipper, Corsair, Cutter, Starlancer TAC, Constellation Taurus, Constellation Mk V Centaurus, Perseus, Polaris. | Players 9 and 13: two ships fit. Without the vehicle answer player 9 has 19 ships and player 13 has 12. The [Star Citizen Wiki](https://starcitizen.tools/ROC) lists the Cutlass Black, Nomad, Freelancer MAX, Mercury Star Runner, 400i and Valkyrie as ROC carriers; none has a note. | 9, 10, 13 |
| "A bit of everything" admits seven game labels: Generalist, Modular, the three Starter labels, Light Freight / Medium Fighter, Medium Freight / Gun Ship. 13 ships qualify with no budget. | Avenger Titan (Light Freight), Constellation Taurus (Medium Freight), C1 Spirit (Light Freight) and Corsair (Expedition) never show. | 1, 13 |
| "Missions on the ground" admits ships with a medical bed or a medical-rover note. A ship enters the Find a ship index only through a listed label or such a note. | Cutlass Black is not in the ground list. Valkyrie, Cutlass Steel, Vanguard Hoplite and Prowler (label "Dropship") are in no list. 28 entries in the Improve my ship picker are missing from Find a ship. | 10 |
| For mining, salvage, wandering, rescue and ground missions the order is: built for the job first, then the lower price. | Fortune above Vulture. With no vehicle and question 4 skipped, a wanderer who plays whole evenings gets the C8X Pisces Expedition first. | 7, 9 |
| A blank form counts as "A bit of everything" and ranks by cargo, shields, speed and handling. | Blank form, or only "On my own": Constellation Mk V Centaurus first ($300, pledge only). | new-player run |

## Kill times: sources and sums

The tool shows seconds only on Find a ship cards for fighting ships. Improve my ship and the saved-build comparison show damage per second and damage over a set time, never a kill time.

The tool's sums below come from `fight.kill_time` on the 4.10.2 data, every shot landing, with the guns named. Nothing in `fight.py` is fitted to a published kill time.

| Published | Source | Their figure | Tool's sum | Ratio |
|---|---|---|---|---|
| Gladius on Gladius, three SW16BR3 "Shredder" repeaters | [Spectrum, 4.8 PTU feedback](https://robertsspaceindustries.com/spectrum/community/SC/forum/4/thread/4-8-ptu-feedback-ship-projectile-velocities-amp--1), about 14 May 2026 | 4.5 s | 3.6 s | 0.80 |
| Gladius on Gladius, three CF-337 repeaters | same | 9 s | 11.7 s | 1.30 |
| Gladius on Gladius, the design mark a player quotes | [Spectrum, "Fighter Combat Feedback: LIVE vs. TECH PREVIEW"](https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/fighter-combat-feedback-live-vs-tech-preview), about 19 Sep 2026 | about 4 s | 6.8 s on stock guns | 1.70 |
| F7C Mk II or Talon with two AD4B gatlings on an Arrow | [Spectrum, tech preview 3 notes](https://robertsspaceindustries.com/spectrum/community/SC/forum/190048/thread/ttk-tdd-balance-test-tech-preview-3), about 23 Sep 2026 | 2.6 s | 2.0 s | 0.77 |
| the same on a Gladius | same | 3.5 s | 2.4 s | 0.69 |
| the same on a Talon | same | 3.1 s | 2.0 s | 0.65 |
| Gladius with three CF-337s on a Guardian MX | [Spectrum, 5.0 PTU balancing update 5](https://robertsspaceindustries.com/spectrum/community/SC/forum/4/thread/5-0-ptu-feedback-ship-ttk-balancing-update-5), about 19 Nov 2026 | 35 s | 39.2 s | 1.12 |
| the same on an F8C Lightning | same | 35 s | 33.4 s | 0.95 |
| the same on a Gladiator | same | 17 s | 23.6 s | 1.39 |
| the same on a Hurricane | same | 17 s | 26.1 s | 1.54 |

Limits of this comparison:

- None of the four is a test on the live 4.10 patch. One is a 4.8 test build from before the 4.10.0 gun and armor change, two are test builds for later patches, and one is a design figure a player quotes.
- Three of the four threads, and the "3 minutes" thread below, are also in `ship_facts.json`'s source list. The tool takes players' verdicts from them. Its seconds come from the game files, so the comparison still tests something.
- The same 5.0 thread says an F8C, M80 or Guardian MX kills a Gladius in under 2.5 s. The tool's sums on stock guns are 3.8, 4.7 and 10.6 s, and 1.7, 1.1 and 1.2 s on the best shop guns. The post does not say which guns were fitted.
- A January 2026 video test of the Kruger Wolf ([StarZen summary](https://www.starzen.space/t/post-engineering-kuger-wolf-ttk-test-laser-vs-ballistics-star-citizen-science-fun-4k/34143)) is from before the armor change and does not compare: 35 s on a Zeus there, 62 s in the tool; 3 min 40 s on a Perseus there, never in the tool.

Real duels:

- [Spectrum, "The TTK thing is causing drama"](https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/the-ttk-thing-is-causing-drama-and-rightfully-so-b), about 9 Sep 2026: two Gladiuses take about 3 minutes to kill each other.
- [Spectrum, 4.9 feedback on the Basher](https://robertsspaceindustries.com/spectrum/community/SC/forum/4/thread/4-9-live-feedback-grey-s-market-basher), about 26 Aug 2026: fighter against fighter takes 2 to 4 minutes; a reply sets 30 seconds to a minute as the mark for a perfect duel.
- The Gladius card says: "It brings down an F7C Hornet Mk II in about 10 seconds of continuous hits, even when the pilot dodges." The tool's own duel sums for Gladius against Gladius are 7 to 11 s inside 500 m. In the model, shots that take a tenth of a second to arrive nearly all land on a ship that can only dodge sideways, so "dodging" changes nothing at close range. It allows little for aim, and nothing for time off target or for shields refilling between passes.

What the cards say for the ships the test players were shown:

| Ship | Sentence on the card |
|---|---|
| Buccaneer | "It brings down an F7C Hornet Mk II in about 5 seconds of continuous hits, even when the pilot dodges." |
| Gladius | "… in about 10 seconds of continuous hits, even when the pilot dodges." |
| Arrow | "… in about 20 seconds of continuous hits, even when the pilot dodges." |
| Aurora Mk II | "… in about 15 seconds of continuous hits, or a minute or two when the pilot dodges a little, but a pilot who dodges hard is rarely hit." |
| Corsair | "It brings down a Redeemer in about 30 seconds of continuous hits." |
| Avenger Stalker | "It brings down a Redeemer in a few minutes of continuous hits." |

### The upgrade check

Improve my ship, Buccaneer, "Fighting players", parts sold in game. The tool's answer: two Deadbolt I cannons, one Deadbolt IV cannon, two M5A cannons and a 5SA 'Rhada' shield, 315,935 aUEC, "Match: 0.42 with standard parts, 0.45 with these".

Duels against the other 54 fighters by `fight.duel`, the measure Find a ship sorts on:

| Buccaneer's guns | Won | Lost | No result |
|---|---|---|---|
| The guns it comes with | 31 | 8 | 15 |
| The "Fighting players" upgrade | 28 | 8 | 18 |
| Ballistic repeaters, the measure's best fit | 45 | 3 | 6 |

The upgraded shield changes none of the three rows by more than one duel.

## Facts spot-checked against the Star Citizen Wiki (4.10.3 pages)

| Ship | Tool | Wiki |
|---|---|---|
| RAFT | 192 SCU, back in 14 minutes, 3,366,560 aUEC, $190 | 192 SCU, 14 minutes, 3,366,560 to 3,543,750 aUEC, $190 |
| M50 | top speed 1,575 m/s, back in 6 minutes, 1,424,430 aUEC, $100 | 1,575 m/s, 6.075 minutes, about 1,461,915 aUEC, $100 |
| Ironclad | 2,200 SCU | 2,204 SCU |
| Corsair, Cutter, Clipper, Mustang Alpha, Starlancer MAX, Freelancer MAX | 72, 4, 12, 4, 224, 120 SCU | the same |

Hangar sizes. The wiki's [hangar table](https://starcitizen.tools/Hangar) gives a small hangar to size 1 and 2 ships, a medium hangar to sizes 3 and 4, a large one to size 5 and an extra-large one to size 6. Its [size table](https://starcitizen.tools/Ships) shows that hangar files call a size 3 ship "Small (S)" and a size 4 ship "Medium (M)". `market.py` maps FleetYards' dock class straight across, so the 35 ships with dock class "small" show "Needs a small hangar". By the wiki they need a medium one. The RAFT and MOLE are size 3 on their wiki pages.

## The new-player run in full

Desktop 1440 by 900, then the phone preset (375 by 812). The browser pane was hidden while I worked, so I timed nothing finer than a second.

Goals run: a cheap first ship (500,000 aUEC, then $75), fighting other players alone, bounties with a friend (small and big AI ships), cargo, mining, a ship for a group.

Taken all the way through:

1. Cutter, desktop. "Up to 500,000 aUEC" gave "No ship fits every answer. The cheapest ship that fits is the Cutter at 603,288 aUEC" and a "Raise my budget" button, which worked. Choose this ship, "Strongest shields", Find upgrades: two builds in about a second. "Shield strength: 2,160 with standard parts, 3,000 with these. Parts to buy: 1 · 15,000 aUEC", with the shops that sell the part. Use this build, name, Save: "Saved in this browser."
2. Buccaneer, desktop. Choose this ship, "Fighting players", Find upgrades: one build in about a second (see the upgrade check). Saved.
3. Prospector, phone. Choose this ship, "Strongest shields", Find upgrades: two builds in about a second, 30,000 aUEC of parts. Saved after the second "Save".

I also saved a stock Gladius to try the saved-build comparison. All four test builds were removed afterwards and the form was left blank.

Problems, in the order a player meets them:

- Page without questions. At 19:24:21, 19:24:49 and 19:59:49 UTC the page loaded but `session.js`, `app.js`, `editor.js` and `saved.js` were refused (`net::ERR_CONNECTION_REFUSED`). The page showed a budget box, "Ship size", "Most seats aboard" and "Loading ships…", and nothing else. 3 of 23 loads between 19:24 and 20:05. The server log shows no request for those files, so the refusal happened before the server saw them. I did not prove the cause. The server takes each connection on its own Python thread with a waiting line of five, the page asks for nine files as it loads, and it asks for `/options.json` again every 30 seconds.
- The questions. Clear and quick to answer. Nothing explains aUEC or pledge at the budget box. "Set an amount…" is the only way to a dollar budget.
- Answers survive a reload. There is no "start again". The helper had to un-click every answer between players.
- "Pick one or two". A third pick drops the first with no message. Switching "Fighting other ships" off and on brings back the old "What do you want to fight?" answer.
- Blank form. "13 ships fit your answers" and the Constellation Mk V Centaurus as Best fit.
- After "Show my ships". The page jumps so that "Your shortlist", the line of answers and the count sit behind the sticky top bar (on the phone: heading at 0 to 32 pixels, answers at 38 to 62, count at 72 to 96, bar 91 high). The line of answers never shows a "No".
- Budget change. With a list on screen, changing the budget box does nothing until an answer changes or the button is pressed again.
- The cards. Good to read. Reason, price, what is left of the budget, Choose this ship, Compare. With a dollar budget the "leaves … of your budget" line is missing and claim fees are still in aUEC. "$45 pledge · on sale now" can read as a discount.
- "Show 25 more ships that fit" opens 25 full cards and a page 16,000 pixels long.
- Compare. Rows: size, flying, its job alone, alone, with friends, lost ship, hangar, cargo, price. For two fighters only lost ship, cargo and price differ. The Compare button does not show that a ship has been added.
- Choose this ship. Switches to Improve my ship with the ship's standard parts open. On the phone you land on the build panel, 500 pixels below "What do you want to improve?" and "Find upgrades".
- The build panel. "Damage per second 74" at the top, "222" against a small ship, "335" and "656" in the guns table. The top figure is the average of the small, medium and large target figures (checked on five builds). The target examples are an Avenger Stalker, a MOLE and an Ironclad Assault, which differ from the yardsticks on the Find a ship cards.
- What to improve. Fourteen choices, all about damage, stealth, shields, speed, turning and cargo. Nothing for mining or salvage. The choice carries over from the last ship.
- Upgrade cards. Clear: what changes, what to buy, what it costs, where. "Match: 0.42 with standard parts, 0.45 with these" is not explained. "Save" on a card moves to the name box and saves nothing until "Save" is pressed there.
- Saved builds. A section at the bottom of a long page. "Remove" deletes at once with no undo. The comparison shows damage over 120 seconds and a second-by-second table.
- Ship picker. Some names carry leftovers: "Aegis Hammerhead · GS", "Anvil Carrack · standard", "RSI Constellation Mk IV Andromeda · GS".
- Game data. "Star Citizen 4.10.2", "Ready-made builds aren't prepared yet" and "Newer game data was found but held back, so yours stays as it is" sit inside the folded "Game data and prices" section. The ready-made builds reached 256 of 282 ships between 18:55 and 19:24 and stopped.
- Reasons that miss the job. Rescue cards say "If you die within 50 km, you wake up on board" and mention loot twice, and say nothing about picking people up. Racing cards say "For stronger guns, look at…". Both mining cards say "Cargo: No cargo space", which leaves a new miner asking where the ore goes. Hauling cards for a solo player count a 14 to 16 minute wait for a lost ship as a plus ("so your hour goes on the run").
- Small things. A pressed answer turns pale on tan while the pointer rests on it. Reasons repeat themselves ("A small ground vehicle fits inside. It fights, carries 4 SCU and holds a small ground vehicle."). The Constellation Mk V Centaurus card has no picture and no in-game price. Size tags and hangar sizes disagree ("Medium ship" beside "Needs a small hangar").

Phone only:

- No sideways scrolling and nothing overflows. Text is 14 to 17 pixels.
- "Show my ships" is 2,026 pixels down. A card is about 950 pixels tall.
- Answer and top-bar buttons are 36 pixels high; build buttons 38.
- The top bar scrolls sideways and cuts off "Saved builds".
- The empty shortlist says "Answer what you like on the left". On a phone the form is above.

Things players said that the form cannot take: brand new, he wants a gun, outgrown my starter, first mining ship, four of us, big loads, one flying and two loading, room for loot, no crew ship, sleeping aboard, escorts.

Words a new player won't know: aUEC, pledge, SCU, Pathfinder, Interdiction, Expedition, Gunship, Generalist, Interceptor, stock guns, ballistic cannons, size 4 mounts, escorts, tractor beam, "twice per refill", "turn inside it", "pick the distance", "continuous hits", power signature, heat signature, Match, and the yardsticks named without a reason (F7C Hornet Mk II, Redeemer, Ursa, Pulse, Pitbull, MOLE, Ironclad Assault).
