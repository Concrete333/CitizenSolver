# What works in ship combat right now

Research brief for CitizenSolver · 20 November 2026 · Live game: Alpha 4.10.3. [S40]

Tags such as [S1] link to the original post. Sources S1 to S54 keep their numbers from the [19 November brief](research-ship-use-2026-11-19.md). New ones start at S55. The source list at the end gives each one's date, patch and how I read it.

The ship-by-ship facts behind this brief are in [research-combat-facts-2026-11-20.json](research-combat-facts-2026-11-20.json), keyed by the game's ship class names so they join to the catalogue.

**Which reports count.** Guns and armor last changed on 26 August 2026, in 4.10.0 [S55]. Shields were corrected on 9 October, in 4.10.2 [S56]. Torpedoes and two ships' armor changed on 12 November, in 4.10.3 [S40], [S57]. The last flight rework I found was in 4.8, in May [S107]. I count reports from 26 August on. An older source is marked "older" and sits beside a newer one or the game files [S50].

## The short version

- **The kind of gun decides what you can hurt.** Armor ignores any shot weaker than its threshold [S59], [S61]. Fast guns of fighter size hurt fighters and nothing larger. The main cannons of size 4 and up (Deadbolt, C-788, M-series) hurt every ship in the game [S50]. A player doing harder contracts now fits only cannons [S58], and ships with nothing above size 3 have fallen out of use against AI [S1].
- **Good pilots pick fast ships with size 4 and 5 gun mounts.** The M80 leads. The Meteor, F7A Hornet Mk II, Talon and Buccaneer are the other regular picks [S1], [S101]. Speed lets them choose the fight. The Gladius and Arrow still teach dogfighting; players call the Arrow a step behind [S1], [S60].
- **Bullets pass shields. Lasers do not.** A shield absorbs at most 45 percent of a ballistic hit, so more than half goes straight to the hull. A laser must burn the whole shield down first [S50], [S69]. Ballistic cannons and the AD4B Gatling dominate for that reason [S1], [S66].
- **The Ares Ion's gun does get through heavy armor. The ship still loses.** It has one gun, firing under one shot a second, on the fighter with the slowest boost in the game, so small ships step aside [S50], [S73]. Against a large ship one Ion needs minutes, because its laser has to clear the shield first. A Corsair or an M80 with cannons is as fast and can also fight the escorts [S50], [S58].
- **AI pilots fly straight at you.** They charge, pass and often ram, and they do not step out of the way of shots at range [S75], [S91], [S92]. Big slow guns that miss players land on AI [S66]. The danger from AI is numbers and armor [S34], [S90].
- **Turrets do little.** Fighters hold a distance where turret gunners miss [S76], [S84]. The Perseus is the exception: one gunner brings four huge cannons to life [S1], [S76]. Hammerhead and Polaris pilots fire nothing [S50].
- **For the tool.** Rank lone fighters on three things together: damage on small ships with the best guns that fit, the better of turning and speed, and size. Keep damage on large ships and staying power for the "large AI targets" use. Those two are what put the Ion on top today (section 6).

**Players' own words.** "Meta": the ships and guns good pilots agree on this patch. "Joust": two ships fly at each other, fire, pass and turn back. "Kite": stay just outside the other ship's reach while still hitting it. "Alpha": the damage of one shot. "Punch up": hurt a ship bigger than yours. "Whaling": hunting large ships. "Glass cannon": hits hard, dies fast. "HRT" and "ERT": high-risk and extreme-risk bounty contracts. "NPC": a ship or person flown by the computer.

## 1. Fighting players

| Use | Ships good pilots pick | Why | Sources |
|---|---|---|---|
| **One-on-one dogfights** | M80, F7A Hornet Mk II, Talon, Meteor, Buccaneer. Also named: Super Hornet Mk II, Guardian MX, Sabre Raven EX, L-21 Wolf. To learn on: Gladius, Arrow. | Size 4 or 5 gun mounts on a ship that out-runs or out-turns the other one. The M80 has speed, strong shields and four big guns. The Talon out-turns and sidesteps. One veteran says most players cannot beat a Hornet in a duel. | [S1], [S60], [S63], [S68], [S101] |
| **Group dogfights** | Packs of M80s and Meteors with ballistic cannons, plus one ship that stops the target jumping away. In organised fights: Talon, Buccaneer, M80. | Speed, so the pack arrives and leaves together, and everyone fires on one target. Slow heavy fighters cannot keep up. One observer sees almost no fair duels in the open game: packs wait at jump points for easy targets. | [S1], [S61], [S67] |

**How much each thing matters**

| Thing | Weight | What the sources show |
|---|---|---|
| Gun mounts of size 4 and 5 | Most | Every ship in the first row has them. The best fast gun, the AD4B, is size 4 and keeps up more than twice the damage of the best size 3 gun that can hurt a heavy fighter [S1], [S50]. |
| Speed and acceleration | High | Speed decides who starts the fight and who can leave it. The M80 "can choose engagements" [S1]. One player notes that the only two good heavy fighters are the fastest two [S68]. |
| Turning | High among light fighters, low elsewhere | Arrow, Talon and Gladius turn 60 to 66 degrees a second. The M80 turns at 34, slower than an Ares Ion at 36, and still leads [S1], [S50]. |
| Size | Medium | Small ships are harder to hit. Arrow 17 by 12 metres, Buccaneer 17 by 15, Talon 24 by 15. The Ion is 30 by 27 [S50]. Guides name a larger outline as the heavy fighters' weakness [S60]. |
| Shields and hull | Low for winning, high for surviving a mistake | The M80 pairs strong shields with a thin hull [S74]. The Meteor's thin shields are its known weakness [S72]. The Arrow's single shield leaves no margin [S65], [S70]. Bullets pass shields in part, so big shields protect less than their numbers say [S69]. |
| Fast guns or cannons | Both work on fighters | Fighter armor stops little. The fast gun in use is the ballistic AD4B. The cannons are Deadbolts [S1], [S66]. One trap: the Hornet's built-in nose gun does 52 a shot, and heavy-fighter armor stops anything under 54 [S50], [S71]. |
| Fixed or gimballed guns | Gimballed | Gimballed guns swivel to follow the target. Every ship in the first row mounts its guns that way. The Ares guns are fixed [S50]. Guides say fixed guns reward exact positioning [S61]. |

**Strong on paper, weak in a fight**

| Ship | On paper | In practice | Sources |
|---|---|---|---|
| Ares Ion | With stock guns the two Ares lead every fighter on damage per second, and their shields are joint top. | A player lists the Ares with the F8C, Scorpius and Vanguard as "junk" right now. One gun, 55 shots a minute, fixed forward, on the fighter with the slowest boost in the game. | [S50], [S73] |
| Ares Inferno | Same ship with a fast-firing gun. | Same verdict. Until August its gun could not hurt a Hammerhead at all. It now clears that armor by a hair: 540 a shot against 531. | [S50], [S55], [S73] |
| F8C Lightning | Eight guns and a strong hull. One October tier list still puts it at the top. | Players in November call it the weakest heavy fighter. Four of its guns are size 2, too small for anything armored. I side with the players: their posts are newer and firsthand. | [S60], [S67], [S68], [S73] |
| Vanguard | The highest staying power of any fighter. | Poor in duels, good in long fights against AI. | [S50], [S62], [S73] |
| Hammerhead | 24 guns. | The pilot fires none. Fighters stay out of the turrets' reach. Its stock guns do 65 a shot and cannot hurt a Corsair or a Constellation, whose armor stops 100 and 110. | [S50], [S76], [S84] |
| Redeemer, Paladin | Many turret guns. | The Redeemer's shields are thin. The Paladin is slow with thin armor, and owners cannot fill its seats. | [S76], [S81], [S82] |

## 2. Fighting AI ships

Bounties come in six risk levels, from very low to extreme [S102]. Mercenary and Vanduul contracts sit beside them.

| Use | Alone | With friends | What decides | Sources |
|---|---|---|---|---|
| **Small AI ships.** Low-risk bounties. | Gladius. Avenger Titan or Cutlass Black for players who also haul. | Hurricane or Scorpius with a gunner. | Any gun hurts a small ship, so handling and price decide. | [S62], [S65] |
| **Armored AI ships with escorts.** High-risk bounties, mercenary contracts. | Corsair, Constellation Andromeda, Vanguard, Guardian, Guardian MX, M80, F7A Hornet Mk II. | A crewed gunship or several fighters. | Cannons of size 4 and up, and shields that last through the escorts. One player wrote that even his heavy fighters could not finish high-risk targets, that he now fits only cannons, and that his Corsair has replaced his Vanguard, Guardian MX and Ares Ion on every contract. | [S1], [S34], [S58], [S60], [S62] |
| **Large AI ships.** | Corsair or Constellation. M80 or Meteor with cannons. | Perseus with one or two gunners. An Idris for the largest Vanduul contracts. | Armor-beating damage in bulk. Three players in an Idris cleared the big Vanduul contracts with the ship barely damaged. For the Vanduul Mauler, players name the Idris and Polaris as the fastest way. | [S1], [S87], [S88] |
| **Defend and escort contracts.** | Not enough reports. | Not enough reports. | 4.10.3 added Vanduul contracts fought in deep space [S40]. I found no ship-by-ship reports on defend or escort work. | [S40] |

**How AI pilots fly**

- They fly at you, pass and come round again. Since 4.10.2 they often ram [S91], [S92].
- They do not step aside at range. An owner writes that you cannot hit a target reliably at 2 km "unless it's an NPC" [S75]. A weapons guide lists the slow, hard-hitting Sledge as a gun for sniping AI and a bad choice against players [S66].
- In numbers they are dangerous. A pack of five or six AI heavy fighters "melt you in few seconds", and a simple bounty can send a dozen ships [S90].
- Before 4.10.3 some stood still for 20 to 50 seconds or never fired back. The patch fixed both and made Vanduul pilots more aggressive [S40], [S57].

**Does a big slow gun work against AI?** Yes, for landing shots. The Ion is still not what players take. A tier list rates it one step below the top for solo work against AI [S60], and the one owner I found has moved to a Corsair [S58].

## 3. Hitting small targets

What makes a shot land, from the reports and the game files:

- **Shots in the air.** More guns and more shots a minute give more chances. A miss with a slow gun costs a whole second of damage.
- **Shot speed.** Fast guns fire at 1,300 to 1,500 metres a second, cannons at 1,050 to 1,200 [S50]. At 2 km a cannon shot takes about 1.8 seconds, which a player uses to step aside [S75].
- **Guns that swivel.** Gimballed guns follow the target. Fixed guns need the whole ship pointed.
- **The ship's own turning and speed.** A slow ship cannot keep a fixed gun on a small target, and has less time on target. That is players' case against slow heavy fighters [S68].
- **Who holds the distance.** A fighter chooses its range. A turret gunner cannot. Players say the Redeemer and Hammerhead do not threaten fighters, which sit where the turrets miss [S76]. An older thread says the same [S96].

| Gun | Size | Shots a minute | Shot speed, m/s | Damage a shot |
|---|---|---|---|---|
| CF-337 Panther laser repeater | 3 | 750 | 1,480 | 44 |
| AD4B ballistic Gatling | 4 | 900 | 1,296 | 84 |
| Deadbolt IV ballistic cannon | 4 | 100 | 1,152 | 610 |
| Inferno's SF7B Gatling | 7 | 480 | 1,179 | 540 |
| Ion's SF7E laser cannon | 7 | 55 | 1,048 | 5,150 |
| Perseus's Medusa cannon | 8 | 50 | 1,016 | 5,400 |

All from the 4.10.2 game files [S50].

**Automatic turrets.** The small automatic guns on the Polaris, Perseus and Idris do 10 damage a shot [S50]. That is under the armor threshold of every Hornet, Sabre and heavy fighter. They are for shooting down missiles and torpedoes. A player recalls them shredding ships before armor thresholds arrived [S86].

## 4. Hurting large ships

A shot weaker than the armor's threshold does nothing while the armor is whole [S59], [S61]. Once the armor is worn away, smaller guns start to count [S55], [S59]. The thresholds below are from the game files [S50], with 4.10.3's changes [S57].

| Target | Armor stops shots under (ballistic / laser) | Guns that get through | Guns that do nothing |
|---|---|---|---|
| Fighters, Gladius to Vanguard | 5 to 54 / 4 to 43 | Almost everything of size 3 and up. | Size 1 and 2 repeaters, and the size 3 Gatling, against heavy fighters. |
| Medium ships: Corsair, Constellation Mk IV, Redeemer, Paladin | 95 to 139 / 88 to 116 | Deadbolt cannons, and M-series laser cannons from size 1. | Repeaters and Gatlings up to size 5, with two narrow exceptions. |
| Large ships: Caterpillar, Starfarer, Carrack, C2, 890 Jump, Starlancer TAC | 315 to 420 / 240 to 396 | Deadbolt, C-788 and M-series cannons from size 4. The size 3 M5A laser cannon. | Every repeater and Gatling a fighter can carry. |
| Heaviest: Hammerhead, Tiburon, Perseus, Reclaimer, Polaris, Idris | 495 to 554 / 380 to 485 | Deadbolt IV and V, C-788, M6A and M7A laser cannons. The built-in guns of the Ion, Inferno, Perseus and Tiburon. | Everything else. |

Damage a shot, by family [S50]. Laser repeaters: 17, 26, 44, 65, 98 from size 1 to 5. Ballistic Gatlings: 8, 13, 32, 84, 103. M-series laser cannons: 182, 273, 410, 615, 922. Deadbolt cannons: 120, 140, 225, 610, 950.

Players say the same in their own words. Repeaters "don't penetrate" a Starlancer TAC, so you switch to cannons [S75]. Ships with nothing above size 3 fall out of favor against AI because of "the armor walls of large ships" [S1]. In 4.10.3 the Polaris's thresholds rose to 525 and 460, and the Constellation Mk V's fell to 390 and 330 [S57].

**Why the Ion's big gun underperforms**

1. **It beats the armor easily.** 5,150 a shot against thresholds of 380 to 485. The armor rule is not what holds it back [S50].
2. **It is a laser.** A Hammerhead's shield holds 211,200 points and a Polaris's 648,000 [S50]. The Ion keeps up about 3,400 damage a second, so the shield alone takes one minute on a Hammerhead and three on a Polaris. Stop firing for a few seconds and the shield starts to refill. From empty it is full in 5 seconds on a Hammerhead and 14 on a Polaris. Armor then cuts laser damage by 40 to 50 percent, and ballistic damage by about a quarter [S50].
3. **Other ships now do this job.** Size 4 and 5 mounts take cannons that also beat heavy armor, and ballistic ones send more than half their damage through the shield from the first shot [S50], [S69]. The M80, Meteor, Hornet, Guardian MX and Corsair all carry them and can fight small ships too [S1].
4. **Alone it cannot handle the escorts.** Large AI targets come with fighters [S34]. The Ion turns at 36 degrees a second with one fixed gun [S50].

Time to destroy a target alone, by my arithmetic from the game files, with every shot landing and no escorts:

| Attacker | Hammerhead | Polaris |
|---|---|---|
| Gladius with the best size 3 guns | 4.4 min | 20 min |
| Ares Ion | 2 min | 8 min |
| M80 with ballistic cannons | 1.5 min | 7 min |
| Corsair, stock laser cannons | 1.6 min | 6.3 min |
| Corsair with ballistic cannons | 1.1 min | 5 min |
| Four Ares Ions | 30 s | 2 min |
| Perseus with its gunners | 20 s | 1.6 min |

RSI sells the Ion as a shield-stripper that opens the way for ballistic guns [S104]. Players asked for a buff to both Ares this month [S88]. An older thread makes the same point: they were meant to hunt in packs [S95].

**Missiles and torpedoes**

- Size 5 and 7 torpedoes now arm only after 700 metres [S40].
- Against players, torpedoes rarely land. Targets shake them off with countermeasures, automatic guns shoot them down, and the Polaris's are hard to lock, launch and guide at all [S86].
- Against AI, reports conflict. One player says torpedoes only work on AI because AI do not use countermeasures. Another in the same thread says AI do use them, at random [S86].
- Missiles on fighters are for opening a fight [S61]. A player complains that three size 2 missiles did not dent a light fighter's shield [S89].

**Several ships together**

- Damage adds up, and a shield under steady fire never refills. Four Ions do in 30 seconds what one does in two minutes.
- One armor-beating ship opens the target for everyone. A Hammerhead's armor has 25,740 points [S50]. A Perseus removes that in about five seconds, and after that every gun in the group counts [S55], [S59].
- Guides tell groups to fire on one target at a time [S61].

## 5. Alone or with friends

| Ship | Alone | With friends | Sources |
|---|---|---|---|
| Single-seat fighters | The pilot fires every gun. | Friends fly their own ships beside you. | [S50] |
| Scorpius | The pilot fires four of eight guns. The turret does not follow the pilot's aim. | A gunner doubles the firepower. | [S50], [S60], [S79] |
| Hurricane | Two of six guns. | A gunner more than doubles it. Two lists put it at the top of the two-seat fighters. | [S50], [S60], [S63] |
| Vanguard | Five of seven guns, including the big one. | A gunner adds two small guns. | [S50], [S65] |
| Corsair | All six main guns, while the co-pilot seat is empty. | A co-pilot takes two of them. The turret guns are size 2. | [S50], [S80] |
| Constellation Andromeda | Four size 5 guns and the missiles. | Two turrets with small guns. | [S50], [S62] |
| Redeemer | Two of ten guns, behind thin shields. | A full crew does well against light fighters. A defence leader sees "0 incentive" to put a person on its small turrets. | [S50], [S76], [S82] |
| Paladin | The four side guns. | A gunner for the four big ones. One owner cannot find gunners. | [S81], [S103] |
| Starlancer TAC | Four size 4 guns. | Seven people to man every gun and the fighter. Crewed and well handled, it beats a Constellation Mk V. | [S50], [S83], [S105] |
| Hammerhead | Nothing. | Six gunners. Fighters stay out of reach. | [S50], [S76], [S84] |
| Perseus | "Very weak solo." Not suited to chasing small ships. | One gunner gives about 80 percent of what two give. Players call it the best crew ship. | [S1], [S64], [S76], [S78] |
| Polaris | Nothing. | Its torpedoes are unreliable. Groups use it as the tough ship that draws fire. | [S1], [S50], [S86] |
| Idris | One person fires most of its firepower. | Three players cleared the largest Vanduul contracts. | [S77], [S87] |

A fully crewed Hammerhead is where the sources split. An October tier list puts it at the top for guarding against fighters [S60]. Players in September and October call its turrets no real threat [S76], [S84], [S85]. The players' posts are firsthand, so I follow them.

## 6. Five measures, checked against the verdicts

All five come from the game files [S50]. "Best guns that fit" means: for each mount the pilot controls, the gun of that size with the most damage per second it can keep up. Built-in guns stay as they are. Ranks are among the 57 fighters, interceptors and interdiction ships players can fly.

| Measure | How to work it out | Ships players rate | Ares Ion | Result |
|---|---|---|---|---|
| **1. Turning** | Average of nose-up and nose-sideways speed, degrees a second. | Arrow 66, Talon 61, Gladius 60: top quarter. Buccaneer 46, Hornet 45, Meteor 42: lower half. M80 34: second from last. | 36, 54th | Fails alone. It puts the M80 below the Ion. |
| **2. Turn or run** | The better of turning ÷ 60 and boost speed ÷ 560. | Arrow 1.10, Buccaneer 1.07, Scorpius 1.05, Talon and Meteor 1.02, Gladius and M80 1.00. Hornet 0.86. | 0.69, last | Works. No fighter scores near the Ion. Weak on the Hornet. |
| **3. Damage on small ships** | Damage per second from the pilot's guns, best guns that fit. A gun under 100 shots a minute counts in proportion. A fixed gun counts in proportion to turning ÷ 50. | M80 4,712 (2nd), Guardian MX 4,328, Hornet 3,897, Meteor 2,740, Buccaneer 2,327, Talon 2,164. Gladius 1,300 and Arrow 1,245 sit low. | 1,358, 34th | Works for the ships good pilots pick. It wrongly lifts the F8C (7th) and Inferno (9th). |
| **4. Damage on large ships** | The same, counting only guns whose single shot beats a Hammerhead's armor, with the best such guns that fit. | Corsair 5,383. M80 3,857 (2nd), Meteor 3,813, Hornet 3,327, Guardian MX 3,053. Light fighters 900 to 1,800. | 3,429, 5th | Right for large AI targets. It does not push the Ion down. It shows other ships match it. |
| **5. Size and staying power** | Length × width from above. Shields + hull + armor. | Size: Arrow 211 m², Buccaneer 255, Talon 360, Gladius 368. Hornet 495, Meteor 510, M80 554. Staying power: Buccaneer, Arrow and Talon are in the bottom ten. | 810 m², 51st. Staying power 47,520, 4th. | Size works. Staying power runs backwards for duels and is right for AI contracts. |

**The stock-gun trap.** Measure 3 on stock guns ranks the Inferno 4th, the Ion 20th and the Talon 43rd. The Talon ships with weak guns, and players refit it. Work the measures out on the best guns that fit.

**Why the Ion tops the list today.** Damage per second on stock guns and shield strength are measures 4 and 5 in disguise. The Ion is 5th and 4th on those. It is last, 51st and 34th on the three that match how fighters win.

**Put together.** Measure 3 × measure 2 ÷ the square root of size gives: M80 1st, Guardian MX 2nd, Buccaneer 3rd, F7A Hornet Mk II 4th, Super Hornet Mk II 5th, Meteor 6th, Talon 11th, Arrow 17th, Hurricane 19th, Gladius 27th, Scorpius 28th, Sabre 30th, Inferno 31st, Vanguard 42nd, Ion 49th. Its misses: the F8C lands 18th, and the Avenger Stalker and Warlock land 7th and 8th, because nothing in it counts staying power. The Esperia Stinger, a ship I found no reports on, tops measures 3 and 4.

**Read this with care.** I picked the 60, 560, 100 and 50 after seeing the verdicts, and about twenty ships have verdicts to check against. Try the numbers on the whole list before trusting them.

**Faults in the files that the measures trip on**

- **The M80's size is wrong.** The 4.10.2 files give it 11.5 by 11 metres, the same as the tiny M50. The wiki lists 32 by 17.3 [S93]. I used the wiki's figure. A check that would catch this: weight per square metre far outside the ship's class.
- **Who fires what.** The files count all eight Scorpius guns and the Constellation Mk V's turret guns as the pilot's. Players say those turrets need a person [S79]. The Paladin runs the other way: the files give the pilot nothing, and the pilot fires the side guns [S81], [S103]. This needs a hand-kept list.
- **The catalogue is one patch behind.** 4.10.3 changed the armor of the Polaris and Constellation Mk V [S57].
- **Shots through shields.** The files do not say whether a bullet is tested against the armor threshold before or after the shield takes its share. I assumed before.

## 7. Three sample reasons

> **Ares Star Fighter Ion**
> Its one big gun fires less than once a second, and the ship is slow to turn, so small fighters step out of the way. It can crack a large ship's armor, but a Corsair does that faster behind far stronger shields.

> **M80**
> It is fast enough to pick its fights and to leave them. Its four gun mounts take cannons that hurt anything from a Gladius to a Hammerhead.

> **Perseus**
> With one friend on the guns it is the ship players pick to kill large ships. Alone, its four big cannons stay silent.

## 8. What is still unsettled

- **A new balance pass is in testing for 5.0.** The test notes raise armor, lower size 4 and 5 ballistic guns and strengthen turrets [S106]. Players in the test thread already compare it with the live game [S67]. Every verdict here is for 4.10.3.
- **The Ion has few fresh reports.** Three posts since August: the "junk" list [S73], the owner who moved to a Corsair [S58] and the request for a buff [S88]. The longer Ares threads are older [S94], [S95].
- **Scorpius.** One veteran calls it "pretty good" [S1]. Another lists it as junk with the other heavy fighters [S73]. Both posts are from this month.
- **Arrow and Wolf.** Tier lists put them at the top of the light fighters [S60]. A November reply says players bring them "even though it's sub optimal" and rely on skill [S1].
- **Do AI ships take extra damage?** The September test builds made AI ships weaker than players' [S58]. I found no statement that the live game does.
- **Torpedoes against AI.** Two players in one thread say opposite things [S86].
- **Defend and escort contracts.** No ship-by-ship reports.
- **New ships.** The Galaxy and Liberator arrived in 4.10.3 and are missing from the 4.10.2 catalogue. Galaxy owners say its pilot fires six size 5 guns, enough for low and middle AI contracts, and that it cannot dogfight [S78], [S79]. The Marauder fighter is on show with seven size 3 guns. I found no reports from anyone who has flown it [S68], [S73].
- **What I could not read.** Spectrum threads opened only as search excerpts. Reddit and the video page did not open. Two guide pages opened only as excerpts [S66], [S100].

## Sources

Spectrum threads: I read search excerpts of the opening post and replies. The thread pages themselves returned only their header from this session. Where Spectrum showed how long ago a thread last changed and no post date, the date is marked "about". Videos: the search listing only. Reddit would not open. "Test build" means the post describes a build that was not live. I contacted nobody for this brief.

| # | Source | Read as | Date · patch |
|---|---|---|---|
| S1 | [Ships that actually see use][S1] | Spectrum thread | 18 Nov 2026 · 4.10.3 |
| S34 | [Generally Speaking, Combat Missions Pay Like Ass][S34] | Spectrum thread, as read for the 19 November brief | 26 Oct 2026 · 4.10.2 |
| S40 | [Alpha 4.10.3][S40] (Star Citizen Wiki) | Wiki page | 12 Nov 2026 · 4.10.3 |
| S50 | [CitizenSolver data export][S50] | Game files: flight, armor, shields, guns | 4.10.2 |
| S55 | [Alpha 4.10.0 patch notes][S55] (Star Citizen Wiki) | Wiki page | 26 Aug 2026 · 4.10.0 |
| S56 | [Alpha 4.10.2 patch notes][S56] (RSI) | Official notes | 9 Oct 2026 · 4.10.2 |
| S57 | [4.10.3 data notes][S57] (MrKraken) | Article on values changed in the files | 12 Nov 2026 · 4.10.3 |
| S58 | [Alpha 4.10.2 test notes, wave 1][S58] | Spectrum thread: the balance test and players' replies | 25 Sep to about 24 Oct 2026 · test build and 4.10.2 |
| S59 | [Shields, Armour and TTK][S59] (The Impound) | Guide to the live rules and the test | 6 Oct 2026 · 4.10.1 |
| S60 | [Ship tier list][S60] (ExpCarry) | Article by a boosting service; its tiers are editorial | 11 Oct 2026 · 4.10.2 |
| S61 | [PvP guide][S61] (ExpCarry) | Article | 12 Oct 2026 · 4.10.2 |
| S62 | [Best ships for missions][S62] (ExpCarry) | Article | 23 Oct 2026 · 4.10.2 |
| S63 | [Best PvP ships][S63] (LTI Hangar) | Article | about 7 Oct 2026 · 4.10.1 |
| S64 | [Best combat ships][S64] (LTI Hangar) | Article | 19 Sep 2026 · 4.10.0 data |
| S65 | [Best combat ship, Alpha 4.10.1][S65] (timesaver.gg) | Article | 28 Sep 2026 · 4.10.1 |
| S66 | [4.10 best ship weapons][S66] (GGWTB) | Article, read as a search excerpt | 1 Sep 2026 · 4.10.0 |
| S67 | [5.0 PTU feedback: ship balancing update 5][S67] | Spectrum thread; players compare the test with the live game | 12 to 20 Nov 2026 · test build |
| S68 | [Many small guns on a heavy fighter, why?][S68] | Spectrum thread | 7 to about 14 Nov 2026 · 4.10.3 |
| S69 | [Fighter Combat Feedback: LIVE vs. TECH PREVIEW][S69] | Spectrum thread | about 20 Sep 2026 · 4.10.1 |
| S70 | [Balance test, tech preview 3][S70] | Spectrum thread | 17 to about 24 Sep 2026 · test build |
| S71 | [TMSB-5 Gatling forgotten weapon][S71] | Spectrum thread | 27 Aug 2026 · 4.10.0 |
| S72 | [Meteor vs Guardian MX vs M80][S72] | Spectrum thread | about 27 Aug 2026 · 4.10.0 |
| S73 | [CIG, please help me understand why we couldn't have the F8A][S73] | Spectrum thread | 11 to about 15 Nov 2026 · 4.10.3 |
| S74 | [Getting jousted by a ballistic m80][S74] | Spectrum thread | about 17 Sep 2026 · 4.10.1 |
| S75 | [4.10.2 LIVE feedback: Constellation Mk V Centaurus][S75] | Spectrum thread | about 4 Nov 2026 · 4.10.2 |
| S76 | [Ship Showdown 2956: the Perseus replies][S76] | Spectrum thread | about 25 Sep 2026 · 4.10.1 |
| S77 | [Would You Rather Crew a Perseus or an Idris?][S77] | Spectrum thread | about 27 Aug 2026 · 4.10.0 |
| S78 | [Pilot-Controlled Weapons Make Sense for the Galaxy][S78] | Spectrum thread | about 13 Nov 2026 · 4.10.3 |
| S79 | [Galaxy Guns Controversy][S79] | Spectrum thread | about 13 Nov 2026 · 4.10.3 |
| S80 | [RSI Galaxy: Not a Corsair story?][S80] | Spectrum thread | about 10 Nov 2026 · 4.10.2 |
| S81 | [The Poor Paladin][S81] | Spectrum thread | about 2 Nov 2026 · 4.10.2 |
| S82 | [Open letter to John Crewe on the Redeemer][S82] | Spectrum thread | about 30 Aug 2026 · 4.10.0 |
| S83 | [The MKV is not broken][S83] | Spectrum thread | about 17 Oct 2026 · 4.10.2 |
| S84 | [The TTK thing is causing drama][S84] | Spectrum thread | about 9 Sep 2026 · 4.10.0 |
| S85 | [Alpha 4.10.2 release-candidate notes][S85] | Spectrum thread, replies | October 2026 · 4.10.2 |
| S86 | [The Mauler: When Your Endgame Strategy Is Hoping the Torpedoes Work][S86] | Spectrum thread | about 6 Nov 2026 · 4.10.2 |
| S87 | [Vanduul Missions][S87] | Spectrum thread | 15 Nov 2026 · 4.10.3 |
| S88 | [So, Mauler was buffed 1200+%][S88] | Spectrum thread | about 2 Nov 2026 · 4.10.3 test build |
| S89 | [PVP or Seal Clubbing][S89] | Spectrum thread | about 12 Oct 2026 · 4.10.2 |
| S90 | [I don't like the idea of a de-buff for NPC ships][S90] | Spectrum thread | about 25 Sep 2026 · 4.10.1 |
| S91 | [I am really trying hard][S91] | Spectrum thread | about 29 Sep 2026 · 4.10.1 |
| S92 | [Alpha 4.10.2 LIVE release notes][S92] | Spectrum thread, replies | about 3 Nov 2026 · 4.10.2 |
| S93 | [M80][S93] (Star Citizen Wiki) | Wiki page | 13 Nov 2026 |
| S94 | [Ares Inferno, more like Ares Dogwater][S94] | Spectrum thread, older | 22 Jun 2026 · 4.8 |
| S95 | [4.8 PTU feedback: ship balance changes][S95] | Spectrum thread, older | about 15 May 2026 · 4.8 test build |
| S96 | [There Are Only Four MC Ships In The Game][S96] | Spectrum thread, older | about 17 Jul 2026 · 4.9 |
| S100 | [4.10 best solo ships][S100] (GGWTB) | Article, read as a search excerpt | 30 Aug 2026 · 4.10.0 |
| S101 | [My Top 3 PvP Ships in Star Citizen Right Now][S101] | Video, read as a search listing: Talon, F7A Hornet Mk II, M80 | about 9 Nov 2026 · 4.10.2 |
| S102 | [Bounty hunting][S102] (Star Citizen Wiki) | Wiki page | 14 Oct 2026 |
| S103 | [Paladin][S103] (RSI) | Official ship page | no date |
| S104 | [Ares Ion][S104] (RSI) | Official ship page | no date |
| S105 | [But it's not power creep?][S105] | Spectrum thread | about 17 Oct 2026 · 4.10.2 |
| S106 | [Alpha 5.0 test notes, wave 1][S106] | Spectrum thread: official test notes | about 19 Nov 2026 · test build |
| S107 | [PTU feedback: IFCS, ESP, auto-convergence, ship heat][S107] | Spectrum thread: official note on the flight rework | about 26 Apr 2026 · 4.8 test build |

The facts file also cites S18, S36 and S37 from the 19 November brief, and S97, an older Spectrum thread. All four are listed in the file itself.

[S1]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/ships-that-actually-see-use
[S34]: https://robertsspaceindustries.com/spectrum/community/SC/forum/4/thread/generally-speaking-combat-missions-pay-like-ass
[S40]: https://starcitizen.tools/Star_Citizen_Alpha_4.10.3
[S50]: ../data/export-12913470/ships.json
[S55]: https://starcitizen.tools/Update:Star_Citizen_Alpha_4.10.0
[S56]: https://robertsspaceindustries.com/en/comm-link/Patch-Notes/21351-Star-Citizen-Alpha-4102
[S57]: https://mrkraken.space/sc/4-10-3-patch-notes/
[S58]: https://robertsspaceindustries.com/spectrum/community/SC/forum/190048/thread/star-citizen-alpha-4-10-2-ptu-patch-notes-1
[S59]: https://theimpound.com/blogs/guides/star-citizen-combat-shields-armour-ttk-october-2026
[S60]: https://expcarry.com/star-citizen-ship-tier-list
[S61]: https://expcarry.com/star-citizen-pvp-guide
[S62]: https://expcarry.com/star-citizen-best-ships-for-missions
[S63]: https://www.ltihangar.com/blogs/star-citizen-ships-guide/best-pvp-ships-star-citizen
[S64]: https://www.ltihangar.com/blogs/star-citizen-ships-guide/best-combat-ships-star-citizen
[S65]: https://timesaver.gg/blog/star-citizen-best-combat-ship-alpha-4-10-1
[S66]: https://ggwtb.com/blog/star-citizen-4-10-best-ship-weapons-meta-picks-for-size-1-5-hardpoints
[S67]: https://robertsspaceindustries.com/spectrum/community/SC/forum/4/thread/5-0-ptu-feedback-ship-ttk-balancing-update-5
[S68]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/many-small-guns-on-a-heavy-fighter-why
[S69]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/fighter-combat-feedback-live-vs-tech-preview
[S70]: https://robertsspaceindustries.com/spectrum/community/SC/forum/190048/thread/ttk-tdd-balance-test-tech-preview-3
[S71]: https://robertsspaceindustries.com/spectrum/community/SC/forum/4/thread/tmsb-5-gatling-forgotten-weapon
[S72]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/meteor-vs-guardian-mx-vs-m80
[S73]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/cig-please-help-me-understand-why-we-couldn-t-have
[S74]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/getting-jousted-by-a-ballistic-m80-show-how-much-t
[S75]: https://robertsspaceindustries.com/spectrum/community/SC/forum/4/thread/4-10-2-live-feedback-rsi-centaurus
[S76]: https://robertsspaceindustries.com/spectrum/community/SC/forum/1/thread/ship-showdown-2956-and-the-winner-is
[S77]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/would-you-rather-crew-a-perseus-or-an-idris
[S78]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/pilot-controlled-weapons-make-sense-for-the-galaxy
[S79]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/galaxy-guns-controversy
[S80]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/rsi-galaxy-not-a-corsair-story
[S81]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/the-poor-paladin
[S82]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/open-letter-to-john-crewe-thanks-for-answering-on-
[S83]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/the-mkv-is-not-broken
[S84]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/the-ttk-thing-is-causing-drama-and-rightfully-so-b
[S85]: https://robertsspaceindustries.com/spectrum/community/SC/forum/190048/thread/all-backer-star-citizen-alpha-4-10-2-ptu-rc2-patch
[S86]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/the-mauler-when-your-endgame-strategy-is-hoping-th
[S87]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/vanduul-missions
[S88]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/so-mauler-was-buffed-1200-this-is-good-but
[S89]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/pvp-or-seal-clubbing-i-m-almost-done-with-this-pro
[S90]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/i-don-t-like-the-idea-of-a-de-buff-for-npc-ships
[S91]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/i-am-really-trying-hard-but-my-anger-is-rising-con
[S92]: https://robertsspaceindustries.com/spectrum/community/SC/forum/190048/thread/star-citizen-alpha-4-10-2-live-release-notes
[S93]: https://starcitizen.tools/M80
[S94]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/ares-inferno-more-like-ares-dogwater
[S95]: https://robertsspaceindustries.com/spectrum/community/SC/forum/4/thread/4-8-ptu-feedback-ship-projectile-velocities-amp--1
[S96]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/there-are-only-four-mc-ships-in-the-game
[S100]: https://ggwtb.com/blog/star-citizen-4-10-best-solo-ships-combat--cargo--mining--salvage--and-stealth
[S101]: https://www.youtube.com/watch?v=0ZLri0ga80Y
[S102]: https://starcitizen.tools/Bounty_hunting
[S103]: https://robertsspaceindustries.com/en/pledge/ships/paladin/Paladin
[S104]: https://robertsspaceindustries.com/en/pledge/ships/crusader-ares/Ares-Ion
[S105]: https://robertsspaceindustries.com/spectrum/community/SC/forum/3/thread/but-it-s-not-power-creep
[S106]: https://robertsspaceindustries.com/spectrum/community/SC/forum/190048/thread/star-citizen-alpha-5-0-ptu-patch-notes
[S107]: https://robertsspaceindustries.com/spectrum/community/SC/forum/4/thread/ptu-feedback-ifcs-esp-auto-convergence-ship-heat
