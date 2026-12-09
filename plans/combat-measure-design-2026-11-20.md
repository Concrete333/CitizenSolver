# Ranking fighting ships by the fight

Design brief for CitizenSolver · 20 November 2026 · trial run on the 4.10.2 files (4.10.2-LIVE.12913470)

This brief reviews the plan to build a time-to-kill measure, sets out the measure I would build and reports a trial of it on the real ship data. What players report is in [research-combat-use-2026-11-20.md](research-combat-use-2026-11-20.md) [R1]. Every number here comes from [verification/combat_measure_trial.py](../verification/combat_measure_trial.py). Run it from the repository root to get them again; `--sweep` gives section 7.

## The short version

- **Today's fighting order runs against players' experience.** Take two ships that players rate differently in duels, from firsthand reports. Today's score puts them in the players' order 27 times in 100. The measure below does it 92 times in 100.
- **The planned time-to-kill measure has the right core.** Keep time to destroy, shots that land, armor thresholds, duels and speed. Change five things (section 1). The biggest: the faster ship chooses the distance, and a duel is won, lost or has no result.
- **The measure asks four questions of every pair of ships.** Can it hurt the other? Can it hit it? Who picks the distance? Who lasts longer? The Ares Ion shows why all four matter. On paper it out-guns 93 fighters in 100. It is faster than none of them, and it wins none of its duels. Its only wins, 29 against the other 150 ships, are over ships slower than itself.
- **AI fights are contracts.** The game's own bounty ladder says what a player meets: one target and its escorts. The measure times the whole contract and checks that the ship survives it.
- **Four of the five test ships come out as players describe them.** Ion: last against players, middle against small AI ships, top third against big ones. M80: top five in all three fights. Corsair: first and sixth against AI, bottom quarter in duels. Perseus: nothing alone, third of 165 with one friend. The Gladius is the miss. It is good in duels, as players say, but it lands in the middle band against AI ships of both sizes, where players call it good against small ones and poor against big ones.
- **Three faults turned up on the way** (section 4). The engine fires the Ion's gun at 100 shots a minute; the game fires it at 55. Six ships that players rate for fighting cannot appear under Fighting. And by this measure 44 of the 68 fighting ships cannot finish a big AI contract on the guns they come with, though 41 of them can on guns from a shop.
- **Hold the seconds.** The order holds when the assumptions change. The seconds do not. Show bands and reasons until a few in-game timings pin the seconds down.

## 1. The plan under review

Keep from the plan: time to destroy from shields, armor and hull; the armor threshold for each shot; a share of shots that land, from travel time, the target's movement and size; duels worked out both ways; speed deciding the distance; the best guns sold in shops; the pilot's guns alone and turrets with friends; hand-kept corrections; working it out when the stock index is built; setting numbers before looking at verdicts.

Change five things:

| | The plan | Change to | Why |
|---|---|---|---|
| 1 | Order duels by the ratio of the two kill times, averaged over the targets. | Share of duels won. The faster ship picks the distance. A kill that would take over ten minutes counts as no kill. | On a ratio, a ship that cannot be killed and cannot kill scores half. In the trial that put the Corsair 78th of 151 in duels and agreed with players 77 times in 100. Counting wins puts the Corsair 116th and agrees 92 times in 100. |
| 2 | Fixed guns need the ship to turn. Swivel mounts and turrets follow the target. | A ship that is out-turned gets no shots from any gun the pilot aims. A turret with a gunner still fires. | A swivel mount covers 15 degrees. A fighter that out-turns you sits behind you. This rule is what sinks the Corsair and the Constellation in duels. |
| 3 | No shield recharge while hits keep landing. | Shields refill between hits, each by its own delay from the files. | The Ion's trouble is that hits do not keep landing. At 800 m it lands 8 shots in 100 on a dodging Gladius: at best one hit every 14 seconds, against a shield that starts to refill after 6. |
| 4 | Against AI, time to destroy one target. | Time to finish a contract: the target and its escorts, with the ship surviving and its ammunition lasting. | Players name numbers and armor as the danger from AI [R1], so the escorts and the ship's own survival belong in the time. |
| 5 | Reasons carry seconds: "It brings down an M80 in about 20 seconds." | Bands and reasons from the four questions. Seconds later. | The seconds double or halve with rules the files do not settle (section 3). |

Four smaller points:

- **The field.** The plan duels each ship against the fighters the research rates good. Use every fighter instead, and let a win over a strong fighter count for more. No hand list, it updates itself each patch, and the verdicts stay clean as a test.
- **The Ion against small AI ships.** The plan expects it near the bottom. The research file rates it fair there, and the trial puts it 39th of 75.
- **Fix first.** Add the engine's firing rate to the plan's list (section 4). It changes damage numbers the tool already shows, so it waits for Conrad's yes (section 6).
- **Who qualifies.** The plan qualifies any ship the measure can rate. That brings fuel tankers into the bounty list. Qualify a ship by its fighting role, or by a good or fair verdict from players for that fight.

## 2. The measure

### Four questions for each pair of ships

| Question | What decides it | From the game files | Assumed |
|---|---|---|---|
| **Can it hurt it?** | Each shot against the armor threshold for its kind. A weaker shot does nothing while the armor stands [R3]. A laser stops at the shield until the shield is down. A full shield takes 45% of a bullet, less as it weakens [R6], and the rest goes through. Armor cuts what reaches the hull while it has strength left [R4], and wears down as it does. | Damage a shot, shots a minute, heat and recharge; armor thresholds, cuts and wear; shield strength and the 45%; the strength of the parts whose loss destroys the ship. | The threshold is tested on what is left of a shot after the shield's share, as Erkul does. It holds in full until the armor is gone. Hull is the largest vital part. |
| **Can it hit it?** | The shot's travel time, against how far the target can move sideways in that time and how big it is. Close in, the target can swing round faster than the attacker turns. Then guns the pilot aims get nothing. | Shot speed and reach; ship length, width and height; thrust; turning rates; how far each mount swivels; the radar's aim-assist reach [R7]. | A ship fills half its box. A player dodges with all his sideways thrust. A fixed gun adds a small hand-aim error. |
| **Who picks the distance?** | The ship with the higher boost speed. Each ship wants the distance where its lead is greatest. | Boost speed. | A 10% lead gives full choice. Equal speed splits it. |
| **Who lasts longer?** | Each side's time to destroy the other at that distance, with the shield refilling whenever hits stop for longer than its delay. | Shield refill rate and delay. | Hits arrive at random. |

### One duel between players

Both pilots fly equally well. Work out both kill times at nine distances from 100 m to 3 km. The faster ship picks. A ship wins when it destroys the other first. A kill that would take over ten minutes counts as none. When neither can kill, the duel has no result.

### One AI contract

The contract text in the game files gives the ladder [R5]:

| Risk | The game's words | In the trial |
|---|---|---|
| Very low | Single seater craft, minimal support | The middle light fighter and one more. |
| Low | Single seater craft, average support | The middle medium fighter and two light fighters. |
| Moderate | Small multicrew craft, average support | Not used yet. |
| High | Large multicrew craft, average support | The middle size 4 fighting ship and two medium fighters. |
| Very high | Large multicrew craft, heavy support | The same ship and four medium fighters. |
| Extreme | Sub-capital class vessel, heavy support | The middle size 5 fighting ship and four medium fighters. |

"Middle" means middle by shields plus hull, so a rule picks the ships: Aurora MR, F7C Hornet Mk II, Redeemer and Perseus on this build. "Small AI ships" is the first two rows. "Big AI ships" is the last three.

AI pilots fly straight and do not dodge [R1]. Small ones pass you, so guns the pilot aims lose the time it takes to turn back. AI crews sit in every turret and land half of what a player would. The ship lines up on each target for ten seconds, kills the target first or the escorts first, whichever is quicker, and the time stretches when the ship would be destroyed before it finishes. A gun that runs dry counts for the share of the fight its ammunition lasts.

### The field, friends and guns

- **Against players** a ship's rating is its share of duels won against every fighter, with a win over a strong fighter counting for more.
- **Friends** man the turrets, hardest-hitting turret first, one friend each.
- **Guns.** For each fight the ship takes its best fit from guns sold in shops: one kind of gun per fit, the best of that kind on every mount. The winning fit doubles as advice: what to fit against what.

## 3. What the trial showed

**Agreement with players.** When players rate one ship above another, how often does the order agree?

| Fight | Verdicts | This measure | Today's score |
|---|---|---|---|
| Other players, every ship with pilot guns | firsthand, 29 ships | 92% | 27% |
| Other players, every ship with pilot guns | all, 44 ships | 83% | 37% |
| Other players, fighters only | firsthand, 22 ships | 89% | 33% |
| Small AI ships | all, 17 ships | 78% | 60% |
| Big AI ships | all, 20 ships | 92% | 76% |

A simple formula in the research brief, with four numbers picked after seeing the verdicts, scores 85% on the 16 ships it ranked. This measure scores 88% on the same 16.

**The five test ships.** Place among the ships a player would be shown.

| Ship | Other players | Small AI ships | Big AI ships |
|---|---|---|---|
| Ares Ion | 68 of 68 | 39 of 75 | 16 of 71 |
| M80 | 4 of 68 | 3 of 75 | 4 of 71 |
| Gladius | 17 of 68 | 47 of 75 | 46 of 71 |
| Corsair | 116 of 151 ships with pilot guns | 1 of 75 | 6 of 71 |
| Perseus | no guns for the pilot | no guns for the pilot | 3 of 165 with one friend, 1 with two |

**Why, in the four questions.** Against the field of fighters, 54 or 55 opponents:

| Ship | Faster than | Out-turned up close by | Out-guns on paper | Its shots land at 500 m | Theirs land on it | Duels won | Lost |
|---|---|---|---|---|---|---|---|
| Ares Ion | 0% | 54% | 93% | 39% | 83% | 0 | 42 |
| M80 | 76% | 69% | 93% | 56% | 52% | 44 | 9 |
| Gladius | 74% | 0% | 39% | 68% | 55% | 25 | 14 |
| Corsair | 4% | 98% | 100% | 32% | 95% | 1 | 19 |

**The Ion's sweet spot.** Against all 150 other ships a pilot can fight alone, the Ion wins 29 duels, loses 93 and gets no result in 28. Every ship it beats is slower than it is: haulers, miners, tankers, medical ships and a few gunships caught without a crew, such as the Paladin and the Tiburon. The fastest of them boosts to 380 m/s against the Ion's 385. So the niche Conrad described is real and small: 29 ships in 150, none of them a fighter.

**Top of each list.**

- Other players: 325a, Buccaneer, Sabre Raven EX, M80, Avenger Warlock, Scorpius, Scorpius Antares, 125a, Meteor, Avenger Stalker. Best fits are ballistic Gatlings and repeaters, as players report [R1].
- Small AI ships: Corsair, Tiburon, M80, Guardian MX, Constellation Andromeda and Taurus, Stinger, Meteor. The spread is small: 49 of the 75 ships finish in under 16 seconds, and the quickest takes 12.
- Big AI ships: Tiburon, Idris-P, Constellation Mk V, M80, Constellation Andromeda, Corsair and the three Guardians. Best fits are ballistic cannons.

**With friends in the turrets.** Against big AI ships the Perseus goes from nothing to 22 seconds with one friend and 16 with two. The Hammerhead goes to 60 and 32. Against players a turret ship still wins almost nothing: fighters stay out of reach, as players report [R1]. The Scorpius is the exception: 62% of duels alone, 81% with a gunner.

**What each part adds.** Agreement on duels between fighters, firsthand verdicts:

| | Agreement | Ion's place of 55 | M80's place |
|---|---|---|---|
| The whole measure | 89% | 55 | 4 |
| Without shield refill | 88% | 54 | 5 |
| Without out-turning | 71% | 55 | 1 |
| Without choice of distance | 60% | 35 | 26 |
| Without dodging | 36% | 10 | 3 |

**What does not move it.** I changed 27 assumptions one at a time (section 7). Duel agreement stayed between 76% and 95%, small AI between 72% and 87%, big AI between 86% and 90%. Against players the Ion stayed last in 26 of the 27 and third from last in the other, and the M80 stayed in the top eight.

**Where it disagrees with players.**

- **The Hornets sit mid-table.** The F7A Mk II is 28th of 68. Players call it one of the best duel ships. By the measure, faster fighters dictate to it.
- **The four fastest light ships sit near the top:** 325a first, Avenger Warlock fifth, 125a eighth, Avenger Stalker tenth. No firsthand report vouches for them, and one tier list calls the 125a poor.
- **The Gladius sits in the middle band against AI ships of both sizes.** Players call it good against small ones and poor against big ones. Against small ones they pick it because it is cheap and nimble, and price is a separate step in Find a ship. Against big ones it is 46th of 71, near the bottom of the middle band, and takes more than twenty times as long as the M80.
- **Against big AI ships the bands run kind.** Ten of the 21 rated ships land in a different band from the players', and nine of those ten land one band higher. The Ion and the Inferno are among them: top third here, fair to players.

**Read the agreement with care.** I tuned no number in section 7 to the verdicts. I did change rules after seeing first results: forward guns get nothing when out-turned, a pilot's own turret counts as a swivel mount, duels count wins with a ten-minute limit, each AI ship takes ten seconds to line up on, and small AI ships means the two lowest rungs. About 30 ships carry firsthand verdicts. So read 92% as "far better than today", and take the sweep as the firmer evidence.

**Why not seconds.** The trial's Corsair finishes the three big contracts in 18, 18 and 170 seconds. Count every hull part and the last becomes 544. Let AI pilots aim as well as players and it becomes 340. Test the armor threshold before the shield's share and the Ares Inferno goes from unable to finish that contract to finishing it in 259 seconds. The order barely moves in any of these cases. The seconds do.

## 4. Faults found in the engine and the data

- **The engine fires some guns at the wrong rate.** A firing sequence with one entry fires at the action's own rate. The engine reads the entry's delay. The two differ on 13 gun records. Four are on ships the tool rates: the Ion's SF7E, the C-788 and the two Vanduul WRATH cannons. All three kinds fire at the action's rate where I could check: Erkul shows the SF7E at 55 shots a minute and the C-788 at 50 [R2], and the wiki shows the WRATH at 50 [R8]. The engine has 100, 40 and 150. So the tool shows the Ion's gun with 82% more burst damage than it has and half as much again kept up. It shows the WRATH on the Stinger, Glaive and Scythe at three times its burst damage, and the C-788 a fifth low. Fixing it alone does not fix today's order: the Ion only drops from second to third.
- **Six ships players rate for fighting cannot appear under Fighting.** Their game roles are not fighting roles: Corsair, Constellation Taurus, Avenger Titan, Asgard, Retaliator, Mustang Alpha.
- **Stock guns hide what a ship can do.** On stock guns 44 of the 68 fighting ships finish none of the three big contracts. On guns from shops 41 of those finish at least one. The M80 and the Constellation Andromeda are among them.
- **Total hull strength misleads.** A ship is destroyed when a vital part goes. The files list those parts. The Talon has 24,930 points in all and 2,000 in its vital part.
- **Sideways thrust in the files is rough.** The thruster totals give the Khartu-al 25 metres a second squared of sideways push and the L-21 Wolf 209. The measure works nearly as well with turning rates in their place (85% against 89%).
- **Manned turret swing speeds are in the export's items folder,** missing from ship-items.json. The trial reads them there.
- **Two ships' stock guns cannot be modelled:** San'tok.yāi and Defender. The trial rates them on shop guns.
- **The Redeemer's shields.** The engine counts all six generators, 63,360 points. Players call its shields thin [R1].
- The trial applies the research's corrections: M80 size, Polaris and Constellation Mk V thresholds, and who fires what on the Constellation Mk V, Corsair and Paladin.

## 5. What the player sees

- **The question.** "What do you want to fight?" with "Other players", "Small AI ships", "Big AI ships" and "A bit of everything". Players meet AI ships as bounties, so "Bounties on small ships" and "Bounties on big ships" may read better.
- **Three bands for each fight:** thirds of the ships shown for it. On this build the bands match players' good, fair or poor for 50 of 82 verdicts, and one is two bands out (the 125a). For small AI ships the bottom band still does the job: the slowest ship shown finishes in 45 seconds.
- **Order.** Keep the existing steps. Where they tie, order by band, then by place. "A bit of everything" uses the average of a ship's three places. For small AI ships the measure separates little, so price and session length do most of the work there.
- **A reason from the four questions:** the ship's strongest answer and its weakest. Where players have given a verdict, their reason comes first. Three in the voice of the page:

> **Ares Ion, against other players.** Every fighter is faster than it, so they choose a distance where its one gun can't reach them. On paper it out-guns nine fighters in ten.

> **M80, against other players.** It is faster than three fighters in four, so it picks the distance. Its four big guns land from there.

> **Gladius, against big AI ships.** Its guns are too small for heavy armor, so a big ship takes it many times longer than it takes an M80.

- **What to fit.** When the stock guns land a band lower than the best fit, say so: "Fit ballistic cannons first. Its stock guns can't get through this armor."
- **No seconds, and nothing about how the measure works.**

The same numbers open two things Erkul does not have. One is a look-up: name the ship that keeps beating you and see what beats it. The other is a list of ships the measure rates above their reputation, which makes good reading for the sales site once someone has flown them.

## 6. Choices for Conrad

1. **The engine's firing rate.** Fixing it changes damage the tool already shows. The Ion's burst damage falls 45% and what it keeps up falls a third. The C-788's rises by about a fifth, on the Redeemer and on any build that fits it. The WRATH's falls by half to two thirds on the Stinger, Glaive and Scythe. I would fix it. Until you say yes, the measure uses the right rates and the rest of the tool stays as it is.
2. **Seconds on the page.** I would leave them off. Three timed kills in Arena Commander would pin them down if you want them later.
3. **How much say players get.** My pick: where players who have flown a ship rate it a band above or below the measure, move it one band their way, and put players' picks first inside a band. That lifts the Hornets and keeps an unproven 325a from leading. The other way is the measure alone. Verdicts expire when a patch changes the guns.
4. **Who is on the fighting list.** Fighting roles plus ships players rate good or fair for that fight (my pick), or any ship the measure rates well.
5. **Missiles, torpedoes and bombs.** The measure leaves them out. Until they are added, a bomber takes the players' band for big AI ships wherever they have given one.

## 7. Every assumption, and what happened when it changed

Agreement is shown as duels between fighters, small AI, big AI. As written: 89%, 78%, 88%. These count every ship players rate, so the last two sit a little under section 3, which keeps to ships that also carry today's score. The last row tests a player's report that the server rounds firing rates down [R9].

| Assumption | As written | Tried | Agreement |
|---|---|---|---|
| How hard a player dodges | all his sideways thrust | half; half as much again | 76 / 78 / 88; 89 / 78 / 88 |
| Speed lead that gives full choice of distance | 10% | 5%; 20% | 87 / 78 / 88; 89 / 78 / 88 |
| Longest duel that counts | 10 minutes | 5; 20 | 91 / 78 / 88; 93 / 78 / 88 |
| Armor threshold tested | after the shield's share | before it | 89 / 77 / 88 |
| Hull that must be destroyed | largest vital part | all vital parts; every part | 91 / 82 / 88; 95 / 73 / 87 |
| Hand-aim error, fixed guns | 0.005 radians | none; double | 89 / 72 / 86; 88 / 87 / 86 |
| Share of its box a ship fills | 50% | 35%; 70% | 90 / 80 / 88; 91 / 78 / 88 |
| Sideways thrust | from the files | from turning rate; the same for all | 85 / 78 / 87; 77 / 78 / 86 |
| Firing rate of the one-entry guns (section 4) | the action's own | the engine's | 89 / 75 / 88, and the Ion rises from 34th to 17th of 153 against big AI |
| Widest angle a pilot aims his own turret | 30 degrees | 15; 60 | no change |
| AI lands, against a player | half | a quarter; the same | 89 / 73 / 90; 89 / 85 / 86 |
| Seconds a small AI ship stays in front | 10 | 5; 20 | 89 / 75 / 88; 89 / 80 / 88 |
| Seconds to line up on each AI ship | 10 | 0; 20 | 89 / 73 / 90; 89 / 85 / 88 |
| Escorts for average and heavy support | 2 and 4 | 1 and 2; 3 and 6 | no change |
| Firing rates | as listed | rounded down to 30 server ticks a second, every gun | 90 / 83 / 88 |

## Sources

| | Source | Used for |
|---|---|---|
| R1 | [What works in ship combat right now](research-combat-use-2026-11-20.md) and its facts file | Players' verdicts and reports, 4.10.3 |
| R2 | [Erkul, ship weapon data](https://erkul.games/data?cat=weapons), read 20 Nov 2026 on 4.10.3-LIVE.13165946 | Firing rates: SF7E 55, C-788 50, Shredder 750, Leonids 68 |
| R3 | [Alpha 4.7.0 notes](https://starcitizen.tools/Update:Star_Citizen_Alpha_4.7.0) (Star Citizen Wiki) | Armor blocks shots under a threshold; worn armor lets smaller shots through |
| R4 | [Alpha 4.10.0 notes](https://starcitizen.tools/Update:Star_Citizen_Alpha_4.10.0) (Star Citizen Wiki) | Armor cuts damage only while it has health left |
| R5 | Bounty contract text, datamined 4.10: [very low](https://starcitizen.tools/Wanted:_TargetName_(VLRT)_(Hurston_Dynamics)), [low](https://api.star-citizen.wiki/missions/verified-bounty-target-name-danger), [moderate](https://starcitizen.tools/Wanted:_TargetName_(MRT)_(Hurston_Dynamics)), [high](https://starcitizen.tools/Wanted:_TargetName_(HRT)_(Hurston_Dynamics)), [very high](https://starcitizen.tools/Wanted:_TargetName_(VHRT)_(Hurston_Dynamics)), [extreme](https://starcitizen.tools/Wanted:_TargetName_(ERT)_(Hurston_Dynamics)) | The six risk levels and what each sends |
| R6 | [Shields, Armour and TTK](https://theimpound.com/blogs/guides/star-citizen-combat-shields-armour-ttk-october-2026) (The Impound), 6 Oct 2026 | A shield's share of a bullet falls as the shield weakens |
| R7 | [Radar pages](https://starcitizen.tools/Delphi_RS-20) (Star Citizen Wiki) | Each radar has an aim-assist range |
| R8 | ['WRATH' Cannon](https://starcitizen.tools/%27WRATH%27_Cannon) (Star Citizen Wiki, 4.9.0 data) | Fire rate 50 a minute |
| R9 | [TTK feedback thread](https://robertsspaceindustries.com/spectrum/community/SC/forum/4/thread/ttk-feedback-energy-weapons-are-losing-20-fire-rat) (Spectrum, a player's post, 24 July 2026) | The report that the server rounds firing rates down to about 30 ticks a second |
