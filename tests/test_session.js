'use strict';
// Find a ship from a player's session: synthetic ships shaped like the reviewer's acceptance cases.
const assert=require('node:assert/strict');
global.BuildRanking=require('../citizensolver/static/ranking.js');
const S=require('../citizensolver/static/session.js');
const ui=require('../citizensolver/static/ship-ui.js');

const activities={
  combat:{name:'Fight',roles:['Medium Fighter','Gunship','Corvette','Medium Freight / Gun Ship'],goal:'custom'},
  hauling:{name:'Haul cargo',roles:['Medium Freight','Medium Freight / Gun Ship'],goal:'custom'},
  mining:{name:'Mine',roles:['Light Mining','Medium Mining','Starter / Light Mining'],goal:'catalogue'},
  salvage:{name:'Salvage',roles:['Light Salvage'],goal:'catalogue'},
  exploration:{name:'Wandering and living aboard',roles:['Expedition'],goal:'catalogue'},
  ground:{name:'Missions on the ground',roles:[],qualify:'ground',goal:'catalogue'},
  medical:{name:'Rescue',roles:['Medical'],goal:'catalogue'},
  racing:{name:'Race',roles:['Racing'],goal:'speed'},
  general:{name:'A bit of everything',roles:['Generalist','Medium Freight / Gun Ship'],goal:'custom'},
};
const bed=(beds,size='small')=>({beds,size,reach_km:size==='small'?50:8000,returns:size==='small'?2:4});
const fact=extra=>({sources:['S2'],date:'2026-11-17',...extra});
const jobs=(gun=0,mining=0,salvage=0)=>({gun,mining,salvage});
const SHIPS={
  pisces:['Anvil C8R Pisces Rescue','Medical',{size:1,cargo:0,pilot_guns:2,gun_size:1,crew_guns:0,jobs:jobs(),claim:{minutes:4.59,fast_minutes:1.53,fee:2301},medical:bed(1)},{auec:555660,hangar:'Small'}],
  red:['Drake Cutlass Red','Medical',{size:3,cargo:12,pilot_guns:4,gun_size:3,crew_guns:0,jobs:jobs(),claim:{minutes:14.99,fast_minutes:5,fee:6310},medical:bed(2)},{auec:2714800,hangar:'Small'}],
  taurus:['RSI Constellation Mk IV Taurus','Medium Freight',{size:4,cargo:174,pilot_guns:4,gun_size:5,crew_guns:2,jobs:jobs(1),claim:{minutes:17.1,fast_minutes:5.7,fee:9531},
    fits_inside:[fact({what:'an Ursa Medivac medical rover',kind:'vehicle',medivac:true})]},{auec:7641650,hangar:'Medium'}],
  tac:['MISC Starlancer TAC','Gunship',{size:5,cargo:96,pilot_guns:4,gun_size:4,crew_guns:10,jobs:jobs(6),claim:{minutes:13.33,fast_minutes:3.33,fee:7190},medical:bed(2),
    fits_inside:[fact({what:'a ground vehicle',kind:'vehicle',where:'in its garage'}),fact({what:'a small fighter',kind:'ship',where:'in its hangar'})],
    gives_up:[fact({text:'It is slow, most of all when leaving a planet.'})],compare:[fact({ship:'centaurus'})]},{auec:13381200,hangar:'Medium'}],
  centaurus:['RSI Constellation Mk V Centaurus','Medium Freight / Gun Ship',{size:5,cargo:240,pilot_guns:12,gun_size:5,crew_guns:0,jobs:jobs(2),claim:{minutes:13.5,fast_minutes:4.5,fee:6750},
    fits_inside:[fact({what:'an Ursa Medivac medical rover',kind:'vehicle',where:'on its cargo lift',medivac:true}),fact({what:'two Ursa rovers',kind:'vehicle',where:'on its cargo lift'})],
    compare:[fact({ship:'tac'})]},{usd:300,pledge_on_sale:true,hangar:'Large'}],
  clipper:['Drake Clipper','Generalist',{size:2,cargo:12,pilot_guns:4,gun_size:3,crew_guns:0,jobs:jobs(),claim:{minutes:8.17,fast_minutes:2.05,fee:6910},medical:bed(1),
    fits_inside:[fact({what:'a Pulse hoverbike',kind:'vehicle'})]},{auec:3619730,hangar:'Medium'}],
  prospector:['MISC Prospector','Light Mining',{size:2,cargo:0,pilot_guns:2,gun_size:1,crew_guns:0,jobs:jobs(),pilot_mines:true,claim:{minutes:9,fast_minutes:3,fee:3040},
    gives_up:[fact({text:'Many rocks are too big for its laser to crack.'})],compare:[fact({ship:'golem'}),fact({ship:'mole'})]},{auec:2783020,hangar:'Small'}],
  golem:['Drake Golem','Starter / Light Mining',{size:2,cargo:0,pilot_guns:2,gun_size:1,crew_guns:0,jobs:jobs(),pilot_mines:true,claim:{minutes:3,fast_minutes:.75,fee:1030},
    compare:[fact({ship:'prospector',why:'the step most solo miners take next'})]},{auec:1005480,hangar:'Small'}],
  mole:['Argo MOLE','Medium Mining',{size:3,cargo:32,pilot_guns:2,gun_size:2,crew_guns:0,jobs:jobs(0,3),claim:{minutes:13.5,fast_minutes:4.5,fee:5715},
    compare:[fact({ship:'prospector'})]},{auec:8483740,hangar:'Small'}],
  polaris:['RSI Polaris','Corvette',{size:6,cargo:576,pilot_guns:0,gun_size:null,crew_guns:29,jobs:jobs(8),auto_guns:7,tractor:true,claim:{minutes:75.83,fast_minutes:18.96,fee:44030},medical:bed(4,'medium'),
    fits_inside:[fact({what:'ground vehicles',kind:'vehicle',where:'in the hold'}),fact({what:'a Meteor and three Pitbull fighters',kind:'ship',where:'in its hangar'})],
    hangar:fact({size:'Extra Large'})},{usd:975,hangar:'Extra Large'}],
};
// The flags the server derives from the facts file (ship_facts.profile).
for(const [, , p] of Object.values(SHIPS)) {
  const fits=p.fits_inside || [];
  Object.assign(p,{ground:!!p.medical || fits.some(f=>f.medivac),vehicle:fits.some(f=>f.kind==='vehicle'),small_ship:fits.some(f=>f.kind==='ship')});
}
const metrics=(p,m)=>({reference_duration_dps:(p.pilot_guns || 0)*100,shield_hp:5000,maneuverability_score:.4,cargo_scu:p.cargo,max_speed:1000,
  pitch:30,yaw:30,signature:5000,em:1000,ir:1000,minimum_weapon_range:2000,minimum_projectile_speed:1000});
const market={};
const index={schema:1,generation:'g',data:{revision:'r'},model_version:'m',conditions:{duration:120,full_flight_power:true,allow_scatterguns:false},
  objectives:[{id:'custom',metric:'reference_duration_dps'},{id:'catalogue',metric:'cargo_scu'},{id:'speed',metric:'max_speed'}],
  activities,size_bands:{small:[1,2],medium:[3,4],large:[5,6]},hangars:['Small','Medium','Large','Extra Large'],market:{ships:market},
  ships:Object.entries(SHIPS).map(([id,[name,role,profile,price]])=>{
    market[id]=price;
    const m=metrics(profile);
    return {ship:{id,name,role,size:profile.size,crew:4,cargo:profile.cargo,profile},quantum_drive:true,roster_exclusions:[null,null],errors:{},file:id+'.json',
      facts:{metrics:m},candidates:[{id:id+'-stock',metric_key:id,modes:['stock'],metrics:m,changed_items:[]}]};
  })};
const base={revision:'r',model_version:'m',scope:'class',search:{}};
const run=(answers,extra={})=>S.rank(index,{...base,...extra},answers);
const names=report=>report.results.map(r=>r.ship.id);
const text=(report,i=0)=>S.reason(report.results[i],report).join(' ');
const sentences=t=>(t.match(/[^.!?]+[.!?]+/g) || []).length;
const plain=t=>assert.doesNotMatch(t,/\b(DPS|SCM|EM|IR|pips?|unverified|estimate|modell?ed|may|might|could change|recorded|reference)\b/i,t);

// On my own, about an hour, missions on the ground, best tool for one job, nothing comes along.
let report=run({who:'alone',length:'hour',activities:['ground'],focus:'one_job',brings:'nothing'});
assert.deepEqual(names(report).slice(0,2),['pisces','red']);
let reason=text(report);
assert.match(reason,/If you die within 50 km, you wake up on board, twice per refill\./);
assert.match(reason,/For loot room and larger pilot guns, look at the Cutlass Red\./);
assert.match(text(report,1),/room for the loot/);
for(const row of [...report.results,...report.remaining]) {const t=S.reason(row,report).join(' '); assert.ok(sentences(t)>=4 && sentences(t)<=6,t); plain(t);}
assert.ok(!report.results.concat(report.remaining).some(r=>r.ship.id==='prospector'),'Ground missions need a bed or a recorded medical-rover fit');

// A regular group of three, a whole evening, missions on the ground, a ground vehicle.
report=run({who:'group',length:'evening',activities:['ground'],brings:'vehicle'});
assert.equal(names(report)[0],'tac');
assert.equal(report.results[1].ship.id,'centaurus');
assert.equal(S.label(report.results[1],report),'The other choice');
reason=text(report);
assert.doesNotMatch(reason,/Everyone gets a job/,'Ground outings are not ranked by gunner seats');
assert.match(reason,/Two medical beds are built in/);
assert.match(reason,/It is slow, most of all when leaving a planet, so it suits a long evening\./);
assert.ok(reason.includes(S.shortName(report.results.find(r=>r.pick==='cheaper').ship.name)));
const unchecked=report.remaining.find(r=>r.ship.id==='red');
assert.ok(unchecked && !S.reason(unchecked,report).join(' ').includes('has not been checked'));
const exact=structuredClone(index);
exact.ships.find(e=>e.ship.id==='red').ship.profile.fits_inside=[{kind:'vehicle',what:'an Ursa rover',fits:false}];
const requested=S.rank(exact,base,{activities:['ground'],brings:'vehicle',item:'an Ursa rover'});
assert.ok(![...requested.results,...requested.remaining].some(r=>r.ship.id==='red'));
assert.ok([...S.rank(exact,base,{activities:['ground'],brings:'vehicle'}).remaining].some(r=>r.ship.id==='red'));

// Mining alone and with a group.
report=run({who:'alone',activities:['mining']});
assert.deepEqual(names(report),['prospector','golem']);
assert.equal(S.label(report.results[1],report),'A cheaper start');
assert.match(text(report),/You mine from the pilot seat\..*For a cheaper start, look at the Golem, which costs 1,005,480 aUEC\./);
assert.match(S.reason(report.remaining.find(r=>r.ship.id==='mole'),report).join(' '), /leave the pilot seat/);
const mole=report.remaining.find(r=>r.ship.id==='mole');
assert.match(ui.sessionCardHTML(mole,2,report,activities),/Players also weigh it against the Prospector\./);
const unrecorded=structuredClone(index);
const moleEntry=unrecorded.ships.find(r=>r.ship.id==='mole');
moleEntry.ship.profile.compare=[fact({ship:'tac'})];
const unrecordedReport=S.rank(unrecorded,base,{who:'alone',activities:['mining']});
const unrecordedMole=unrecordedReport.remaining.find(r=>r.ship.id==='mole');
assert.doesNotMatch(ui.sessionCardHTML(unrecordedMole,2,unrecordedReport,activities),/Players also weigh it against/);
assert.match(S.reason(unrecordedMole,unrecordedReport).join(' '),/The Prospector costs less at 2,783,020 aUEC\./);
const noRelevantGain=structuredClone(unrecorded);
noRelevantGain.ships.find(r=>r.ship.id==='prospector').ship.profile.compare=[];
noRelevantGain.ships.find(r=>r.ship.id==='golem').ship.profile.gun_size=2;
noRelevantGain.market.ships.golem.auec=noRelevantGain.market.ships.prospector.auec;
const noGainReport=S.rank(noRelevantGain,base,{who:'alone',activities:['mining']});
assert.equal(noGainReport.results[0].other.row.ship.id,'golem');
assert.deepEqual(noGainReport.results[0].other.gains,[]);
assert.doesNotMatch(ui.sessionCardHTML(noGainReport.results[0],0,noGainReport,activities),/look at the Golem|Players also weigh it against/);
assert.match(text(report,1),/For the step most solo miners take next, look at the Prospector\.$/,'With nothing better to say, the players\' own reason');
report=run({who:'friend',activities:['mining']});
assert.equal(names(report)[0],'mole');
assert.match(text(report),/Your friend gets a job: you fly and they take a mining laser\./);
assert.deepEqual(names(report),['mole'],'A solo miner cannot fill a shared mining role');
report=run({who:'group',people:4,activities:['mining']});
assert.equal(names(report)[0],'mole');
assert.match(text(report),/the others take the mining lasers/);
assert.doesNotMatch(text(report),/For nights alone/);
report=run({who:'group',solo:'yes',activities:['mining']});
assert.equal(names(report)[0],'mole','Can mine alone by leaving the pilot seat');

// About an hour favors small and medium hangars that come back fast; a whole evening opens up the large ones.
const hour=run({length:'hour',activities:['ground'],focus:'one_job'}), evening=run({length:'evening',activities:['ground'],focus:'one_job'});
const at=(r,id)=>[...r.results,...r.remaining].findIndex(row=>row.ship.id===id);
assert.ok(at(hour,'polaris')>at(hour,'taurus'),'An hour: the medium Taurus comes back in 17 minutes; the Polaris takes 76');
assert.ok(at(evening,'polaris')<at(evening,'taurus'),'An evening: the Polaris and its medical beds come first');
assert.ok(S.quick(hour.results[0]));

// One ship for everything favors ships that fight, carry cargo and hold a vehicle.
report=run({activities:['ground'],focus:'everything'});
assert.equal(names(report)[0],'clipper');
assert.match(text(report),/It fights, carries 12 SCU and holds a Pulse hoverbike\./);

// Two activities and the best tool for one job: one pick for each.
const splitIndex=structuredClone(index);
splitIndex.ships.find(r=>r.ship.id==='centaurus').ship.fight={any:{rows:[{band:1,place:1}]}};
report=S.rank(splitIndex,base,{who:'alone',activities:['mining','combat'],focus:'one_job'});
assert.deepEqual(report.results.slice(0,2).map(r=>r.pick_for),['mining','combat']);
assert.equal(S.label(report.results[0],report),'Best for mining');
assert.match(text(report),/^You play alone and want to mine and to fight other ships\./);
assert.match(text(S.rank(splitIndex,base,{activities:['exploration','combat']})),/^You want to wander and live aboard, and to fight other ships\./);
assert.ok(report.results[1].activities.includes('combat'));
assert.equal(report.requests.combat.search.weights.firepower,65,'Each row keeps the search it was ranked with');
const hydrated=BuildRanking.hydrate(index,{...report,request:report.requests.combat,results:[report.results[1]]},
  {[report.results[1].ship.id]:{generation:'g',ship:report.results[1].ship.id,builds:{[report.results[1].id]:{metrics:report.results[1].metrics,ship:{}}}}});
assert.match(hydrated.results[0].explanation.reason,/Largest preference contributions: firepower/);

// No preference means no shortlist. One useful answer still works.
report=run({});
assert.equal(report.needs_preference,true);
assert.deepEqual(report.results,[]);
assert.deepEqual(report.remaining,[]);
report=run({who:'alone'});
assert.ok(report.results.length>0);
assert.match(text(report),/^You play alone\./);
report=run({},{max_auec:5000000});
assert.ok(report.results.length>0 && report.results.every(r=>r.market.auec<=5000000));
assert.match(text(report),/^It fits your ship budget\./);
const hauling=structuredClone(index);
hauling.market.ships.taurus.auec=4000000;
report=S.rank(hauling,{...base,max_auec:5000000},{who:'alone',activities:['hauling']});
assert.deepEqual(names(report),['taurus']);
assert.ok(report.results.every(r=>r.ship.cargo>0 && r.market.auec>0 && r.market.auec<=5000000));
report=run({activities:['mining']},{max_auec:500000});
assert.equal(report.results.length,0);
assert.equal(report.suggestion.amount,1005480);

// The Polaris card keeps size, flying and the job apart, and leaves missing facts out.
const polaris=index.ships.find(e=>e.ship.id==='polaris').ship;
const three=Object.fromEntries(S.three(polaris,activities));
assert.equal(three.size,'Large ship');
assert.equal(three.fly,'One person can fly it');
assert.equal(three.job,'The pilot has no guns; its weapons need a crew');
const seven=Object.fromEntries(S.seven(polaris,SHIPS.polaris[3]).map(([k,,t])=>[k,t]));
assert.equal(seven.claim,'Back in 76 minutes, or 19 minutes for 44,030 aUEC.');
assert.match(seven.alone,/The pilot has no guns\. Eight seats need someone else\. Seven automatic guns fire on their own\./);
assert.equal(seven.medical,'Four beds. You wake up on board within 8,000 km, four times per refill.');
assert.equal(seven.hangar,'Needs an extra-large hangar.');
assert.match(seven.cargo,/^576 SCU\. A built-in tractor beam loads it\.$/);
const golem=Object.fromEntries(S.seven(index.ships.find(e=>e.ship.id==='golem').ship,{}).map(([k,,t])=>[k,t]));
assert.equal(golem.alone,'Everything works from the pilot seat.');
assert.equal(golem.claim,'Back in 3 minutes, or under a minute for 1,030 aUEC.');
assert.ok(!('medical' in golem) && !('fits' in golem) && !('hangar' in golem),'Missing facts leave their line out');
assert.equal(Object.fromEntries(S.three(index.ships.find(e=>e.ship.id==='mole').ship,activities)).job,'Mining means leaving the pilot seat');
for(const id of Object.keys(SHIPS)) for(const [,, line] of S.seven(index.ships.find(e=>e.ship.id===id).ship,SHIPS[id][3])) plain(line);

// Cards render the reason, the facts, the price and the actions, all escaped.
report=run({who:'alone',length:'hour',activities:['ground'],focus:'one_job'});
const card=ui.sessionCardHTML(report.results[0],0,report,activities);
for(const part of ['C8R Pisces Rescue','Best fit','One person can fly it','Lost ship','555,660 aUEC in game','data-upgrade="0"','data-compare-ship="0"']) assert.ok(card.includes(part),part);
const compare=ui.plainCompareHTML(report.results,activities);
assert.match(compare,/<th scope="row">.*Medical bed<\/th><td>One bed\./);
assert.match(compare,/Cargo<\/th><td>No cargo space\.<\/td><td>12 SCU\.<\/td>/);
assert.deepEqual(S.normal({who:'friend',solo:'yes',activities:['ground','mining','combat'],length:'nope',fight:'big'}),{who:'friend',solo:'yes',length:null,activities:['ground','mining'],fight:null,focus:null,brings:null});
assert.equal(S.normal({who:'alone',solo:'yes'}).solo,null,'The follow-up only applies with friends');

// Fighting ships follow the fight measure for the fight the player picks and the friends who come along.
assert.deepEqual(S.QUESTIONS.fight[1].map(([id])=>id),['players','small','big','any']);
assert.equal(S.normal({activities:['combat'],fight:'big'}).fight,'big');
assert.equal(S.normal({activities:['mining'],fight:'big'}).fight,null,'The follow-up only applies to fighting');
const fightIndex=JSON.parse(JSON.stringify(index));
fightIndex.activities.combat.qualify='fights';
const seconds='It brings down an F7C Hornet Mk II in about 10 seconds of continuous hits, longer if the target dodges.';
const put=(id,fight,fights)=>{const e=fightIndex.ships.find(x=>x.ship.id===id); e.ship.fight=fight; if(fights) e.ship.profile.fights=true;};
put('tac',{players:{good:false,rows:[{band:0,place:3,why:'Most fighters turn inside it up close.',seconds},{band:1,place:2,why:'With gunners aboard, its turrets keep fighters off it.',seconds},null]},
  any:{good:false,rows:[{band:0,place:3},{band:1,place:2},null]}});
put('centaurus',{players:{good:false,say:'Players say its four big guns hit hard.',rows:[{band:2,place:2,why:'On paper it out-guns most fighters, but most fighters turn inside it up close.',seconds,
  fit:'Fit ballistic cannons first: they win far more duels than its stock guns.'},null,null]},any:{good:false,rows:[{band:2,place:2},null,null]}});
put('clipper',{players:{good:true,rows:[{band:2,place:4,why:'It is faster than most fighters, so it picks the distance.',seconds},null,null]},any:{good:true,rows:[{band:1,place:5},null,null]}},true);
put('red',{players:{good:false,rows:[{band:0,place:9,why:'Most fighters turn inside it up close.',seconds},null,null]},any:{good:false,rows:[{band:0,place:9},null,null]}},true);
const fightRun=answers=>S.rank(fightIndex,base,answers);
report=fightRun({who:'alone',activities:['combat'],fight:'players'});
const every=r=>[...r.results,...r.remaining].map(x=>x.ship.id);
assert.equal(names(report)[0],'clipper','A ship players rate good comes first in its band, and a player-rated ship qualifies whatever its role');
assert.deepEqual(every(report).sort(),['centaurus','clipper','red','tac'],'Ships the measure has not rated for this fight are left out');
assert.ok(!report.results.some(r=>r.ship.id==='red'),'A cheaper start two bands below the lead is no start at all');
assert.ok(every(report).indexOf('centaurus')<every(report).indexOf('tac'),'A higher band comes first');
const centaurus=S.reason([...report.results,...report.remaining].find(r=>r.ship.id==='centaurus'),report).join(' ');
assert.match(centaurus,/^You play alone and want to fight other players\. Players say its four big guns hit hard\. On paper it out-guns most fighters/);
assert.ok(!centaurus.includes('when the pilot dodges') && centaurus.includes('continuous hits') && centaurus.includes('Fit ballistic cannons first'),centaurus);
for(const row of [...report.results,...report.remaining]) {const t=S.reason(row,report).join(' '); assert.ok(sentences(t)>=4 && sentences(t)<=6,t); plain(t);}
report=fightRun({who:'friend',activities:['combat'],fight:'players'});
assert.deepEqual(every(report),['tac'],'With a friend aboard, the rows for one friend decide');
assert.match(text(report),/With gunners aboard, its turrets keep fighters off it\./);
const crewmates=structuredClone(fightIndex);
const second=crewmates.ships.find(e=>e.ship.id==='centaurus').ship;
second.fight.players.good=true;
second.fight.players.rows[1]={band:1,place:90};
second.profile.jobs.gun=1;
assert.equal(S.rank(crewmates,base,{who:'friend',activities:['combat'],fight:'players'}).results[0].ship.id,'tac');
const passengers=structuredClone(fightIndex);
const transport=passengers.ships.find(e=>e.ship.id==='clipper');
transport.ship.profile.seats=3;
transport.ship.fight.players.rows[2]=transport.ship.fight.players.rows[0];
const passengerRun=S.rank(passengers,base,{who:'group',people:3,jobs:'passengers',activities:['combat'],fight:'players'});
assert.ok(passengerRun.results.some(r=>r.ship.id==='clipper'),'A measured pilot can fight with seated passengers');
assert.equal(names(fightRun({who:'alone',activities:['combat']}))[0],'centaurus','Skipping the question counts as a bit of everything');
const pending=run({who:'alone',activities:['combat'],fight:'players'});
assert.equal(pending.fight_pending,true);
assert.deepEqual(every(pending),[]);
const mixed=run({who:'alone',activities:['combat','mining'],fight:'players'});
assert.equal(mixed.fight_pending,true);
assert.deepEqual(names(mixed),['prospector','golem']);
assert.equal(S.label(mixed.results[0],mixed),'Best for mining');
assert.ok([...mixed.results,...mixed.remaining].every(r=>r.activities.join()==='mining'));
assert.equal(fightRun({who:'alone',activities:['combat'],fight:'players'}).fight_pending,false);
const preparedEmpty={...index,fight_ready:true};
assert.equal(S.rank(preparedEmpty,base,{who:'alone',activities:['combat']}).fight_pending,false);
assert.deepEqual(every(S.rank(preparedEmpty,base,{who:'alone',activities:['combat']})),[]);
console.log('Find a ship: qualification, answer order, other choice, cheaper start, plain reasons, the seven card facts and the fight measure passed.');
