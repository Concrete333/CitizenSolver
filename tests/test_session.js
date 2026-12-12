'use strict';
// Find a ship from a player's session: synthetic ships shaped like the reviewer's acceptance cases.
const assert=require('node:assert/strict');
global.BuildRanking=require('../citizensolver/static/ranking.js');
const S=require('../citizensolver/static/session.js');
const ui=require('../citizensolver/static/ship-ui.js');

const activities={
  combat:{name:'Fight',roles:['Medium Fighter','Gunship','Corvette','Medium Freight / Gun Ship'],goal:'fitted_combat'},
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
    fits_inside:[fact({what:'a ground vehicle',kind:'vehicle',categories:['medium_vehicle'],where:'in its garage'}),fact({what:'a small fighter',kind:'ship',categories:['small_fighter'],where:'in its hangar'})],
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
const metrics=(p,m)=>({reference_duration_dps:(p.pilot_guns || 0)*100,reference_medium_duration_dps:(p.pilot_guns || 0)*100,shield_hp:5000,maneuverability_score:.4,cargo_scu:p.cargo,max_speed:1000,
  pitch:30,yaw:30,signature:5000,em:1000,ir:1000,minimum_weapon_range:2000,minimum_projectile_speed:1000});
const market={};
const index={schema:1,generation:'g',data:{revision:'r'},model_version:'m',conditions:{duration:120,full_flight_power:true,allow_scatterguns:false},
  fitted_reference:{version:1,duration:120,target:{name:'Argo MOLE'}},
  objectives:[{id:'fitted_combat',metric:'reference_medium_duration_dps'},{id:'custom',metric:'reference_duration_dps'},{id:'catalogue',metric:'cargo_scu'},{id:'speed',metric:'max_speed'}],
  activities,size_bands:{small:[1,2],medium:[3,4],large:[5,6]},hangars:['Small','Medium','Large','Extra Large'],market:{ships:market},
  ships:Object.entries(SHIPS).map(([id,[name,role,profile,price]])=>{
    market[id]=price;
    const m=metrics(profile);
    return {ship:{id,name,role,size:profile.size,crew:4,cargo:profile.cargo,profile},quantum_drive:true,roster_exclusions:[null,null],errors:{},file:id+'.json',
      facts:{metrics:m},candidates:[{id:id+'-stock',metric_key:id,modes:['stock'],metrics:m,changed_items:[],fitted:{'stock:1':{people:1,gunners:0,guns:profile.pilot_guns}}}]};
  })};
const base={revision:'r',model_version:'m',scope:'class',search:{}};
const run=(answers,extra={})=>S.rank(index,{...base,...extra},answers);
const names=report=>report.results.map(r=>r.ship.id);
const text=(report,i=0)=>S.reason(report.results[i],report).join(' ');
const sentences=t=>(t.match(/[^.!?]+[.!?]+/g) || []).length;
const plain=t=>assert.doesNotMatch(t,/\b(DPS|SCM|EM|IR|pips?|unverified|estimate|modell?ed|may|might|could change|recorded|reference)\b/i,t);

// On my own, missions on the ground, best tool for one job.
let report=run({who:'alone',activities:['ground'],focus:'one_job'});
assert.deepEqual(names(report).slice(0,2),['pisces','red']);
let reason=text(report);
assert.match(reason,/If you die within 50 km, you wake up on board, twice per refill\./);
assert.match(reason,/For loot room and larger pilot guns, look at the Cutlass Red\./);
assert.match(text(report,1),/room for the loot/);
for(const row of [...report.results,...report.remaining]) {const t=S.reason(row,report).join(' '); assert.ok(sentences(t)>=4 && sentences(t)<=6,t); plain(t);}
assert.ok(!report.results.concat(report.remaining).some(r=>r.ship.id==='prospector'),'Ground missions need a bed or a recorded medical-rover fit');

// Ground missions use the crew and the hull's own capabilities to make picks.
report=run({who:'group',activities:['ground']});
const groundRows=[...report.results,...report.remaining];
const groundTac=groundRows.find(r=>r.ship.id==='tac');
reason=S.reason(groundTac,report).join(' ');
assert.doesNotMatch(reason,/Everyone gets a job/,'Ground outings are not ranked by gunner seats');
assert.match(reason,/Two medical beds are built in/);
assert.match(reason,/It is slow, most of all when leaving a planet\./);
assert.ok(groundRows.some(r=>r.ship.id==='red'),'A ground mission ship can qualify without a recorded vehicle fit');
const carrier=groundRows.find(r=>r.ship.id==='polaris');
assert.doesNotMatch(S.reason(carrier,report).join(' '),/Meteor|Pitbull/);
assert.match(ui.sessionCardHTML(carrier,0,report,activities),/Fits aboard.*Ground vehicles.*Ships and snub craft.*a Meteor and three Pitbull fighters in its hangar/);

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

// Exploration still requires travel seats. Bunks and range are reported as ship facts.
const expedition=structuredClone(index);
const explorer=expedition.ships.find(e=>e.ship.id==='taurus').ship;
explorer.role='Expedition';
Object.assign(explorer.profile,{travel_seats:2,bunks:1,quantum_range_km:3000000});
report=S.rank(expedition,base,{who:'friend',activities:['exploration'],length:'evening'});
assert.deepEqual(names(report),['taurus']);
assert.match(text(report),/It has one bunk and can travel 3 million km on a full quantum tank\./);
assert.deepEqual(names(S.rank(expedition,base,{who:'group',activities:['exploration']})),[]);

// One ship for everything favors ships that fight, carry cargo and hold a vehicle.
report=run({activities:['ground'],focus:'everything'});
assert.equal(names(report)[0],'clipper');
assert.match(text(report),/It fights, carries 12 SCU and can carry a ground vehicle\./);

// Two activities and the best tool for one job: one pick for each.
const splitIndex=structuredClone(index);
report=S.rank(splitIndex,base,{who:'alone',activities:['mining','combat'],focus:'one_job'});
assert.deepEqual(report.results.slice(0,2).map(r=>r.pick_for),['mining','combat']);
assert.equal(S.label(report.results[0],report),'Best for mining');
assert.match(text(report),/^You play alone and want to mine and to fight other ships\./);
assert.match(text(S.rank(splitIndex,base,{activities:['exploration','combat']})),/^You want to wander and live aboard, and to fight other ships\./);
assert.ok(report.results[1].activities.includes('combat'));
assert.equal(report.requests.combat.goal,'fitted_combat','Each row keeps the search it was ranked with');
const hydrated=BuildRanking.hydrate(index,{...report,request:report.requests.combat,results:[report.results[1]]},
  {[report.results[1].ship.id]:{generation:'g',ship:report.results[1].ship.id,builds:{[report.results[1].id]:{metrics:report.results[1].metrics,ship:{}}}}});
assert.ok(hydrated.results[0].fitted_combat.guns>0);

// No preference means no shortlist. One useful answer still works.
report=run({length:'hour',brings:'ship',item:'a Mirai Fury'});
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
report=run({who:'alone',activities:['ground'],focus:'one_job'});
const card=ui.sessionCardHTML(report.results[0],0,report,activities);
for(const part of ['C8R Pisces Rescue','Best fit','One person can fly it','Lost ship','555,660 aUEC in game','data-upgrade="0"','data-compare-ship="0"']) assert.ok(card.includes(part),part);
const compare=ui.plainCompareHTML(report.results,activities);
assert.match(compare,/<th scope="row">.*Medical bed<\/th><td>One bed\./);
assert.match(compare,/Cargo<\/th><td>No cargo space\.<\/td><td>12 SCU\.<\/td>/);
assert.deepEqual(S.normal({who:'friend',solo:'yes',activities:['ground','mining','combat'],length:'hour',brings:'vehicle',item:'an Ursa rover'}),
  {who:'friend',solo:'yes',activities:['ground','mining'],focus:null,companion:[]});
assert.equal(S.normal({who:'alone',solo:'yes'}).solo,null,'The follow-up only applies with friends');
assert.deepEqual(S.normal({companion:'a named model'}).companion,[]);
assert.deepEqual(S.normal({companion:'small_fighter'}).companion,['small_fighter']);
assert.deepEqual(S.normal({companion:['medium_vehicle','small_fighter','a named model','medium_vehicle','larger_ship']}).companion,
  ['medium_vehicle','small_fighter','larger_ship']);

// Fitted damage controls the order. Staffed crew and price remain independent.
const combat=structuredClone(index);
const tac=combat.ships.find(e=>e.ship.id==='tac');
const centaurus=combat.ships.find(e=>e.ship.id==='centaurus');
const clipper=combat.ships.find(e=>e.ship.id==='clipper');
combat.activities.combat.qualify='fights'; clipper.ship.profile.fights=true;
const crew=(entry, damage, guns)=>{const solo=entry.candidates[0]; entry.candidates.push({...solo,id:solo.id+'-crew',metric_key:solo.id+'-crew',modes:[],
  metrics:{...solo.metrics,reference_medium_duration_dps:damage},fitted:{'stock:2':{people:2,gunners:1,guns}}});};
crew(tac,1500,10); crew(centaurus,1300,14);
// Give the weakest ship an old first-place rating to prove it cannot affect the new order.
clipper.ship.fight={players:{good:true,rows:[{place:1,band:99,why:'Wins simulated duels'}]}};
report=S.rank(combat,base,{who:'alone',activities:['combat'],fight:'players'});
assert.equal(names(report)[0],'centaurus');
centaurus.ship.profile.fits_inside.push({kind:'vehicle',what:'a Greycat ROC',fits:false});
const legacyCombat=S.rank(combat,base,{who:'alone',activities:['combat'],length:'hour',brings:'vehicle',item:'a Greycat ROC'});
assert.deepEqual(names(legacyCombat),names(report),'A legacy vehicle request does not disqualify the top combat ship');
assert.deepEqual(legacyCombat.remaining.map(r=>r.ship.id),report.remaining.map(r=>r.ship.id));
assert.equal(report.results[0].combat_fit.fitted_combat.guns,12);
const fittedCard=ui.sessionCardHTML(report.results[0],0,report,activities);
assert.match(fittedCard,/144,000 gun damage in 120 seconds against Argo MOLE armor/);
assert.match(fittedCard,/5,000 fitted shield HP/);
assert.doesNotMatch(fittedCard,/Wins simulated duels/);
const carryChoice={who:'alone',activities:['combat'],companion:['small_fighter']};
const confirmed=S.rank(combat,base,carryChoice);
assert.deepEqual(names(confirmed),['tac']);
assert.deepEqual(confirmed.remaining,[]);
assert.equal(confirmed.ships_qualified,1);
assert.match(ui.sessionCardHTML(confirmed.results[0],0,confirmed,activities),/Fit confirmed.*carry-match.*a small fighter/);
const unknown=S.rank(combat,base,{...carryChoice,companion:['large_vehicle']});
assert.deepEqual(unknown.results,[]);
assert.deepEqual(unknown.remaining,[]);
assert.equal(unknown.ships_qualified,0);
const split=S.rank(combat,base,{...carryChoice,activities:['mining','combat'],focus:'one_job'});
assert.deepEqual(split.results.map(r=>[r.ship.id,r.pick_for]),[['tac','combat']]);
assert.deepEqual(split.remaining,[]);

// A cheaper, stronger fighter with a different fit cannot replace a confirmed carrier.
const carriers=structuredClone(combat);
const zeus=structuredClone(centaurus);
Object.assign(zeus.ship,{id:'zeus',name:'RSI Zeus Test Ship'});
zeus.ship.profile.fits_inside.push(
  fact({kind:'ship',what:'a medium fighter',categories:['medium_fighter']}),
  fact({kind:'ship',what:'a larger utility ship',categories:['larger_ship'],fits:false}),
);
zeus.candidates[0].metrics.reference_medium_duration_dps=2000;
carriers.ships.push(zeus);
carriers.market.ships.zeus={auec:2000000,hangar:'Medium'};
const carrierTac=carriers.ships.find(e=>e.ship.id==='tac');
carrierTac.ship.profile.fits_inside.push(fact({kind:'ship',what:'a larger utility ship',categories:['larger_ship']}));
carrierTac.ship.profile.compare.unshift(fact({ship:'zeus'}));
assert.equal(names(S.rank(carriers,base,{...carryChoice,companion:[]}))[0],'zeus');
const medium=S.rank(carriers,base,{...carryChoice,companion:['medium_fighter']});
assert.deepEqual(names(medium),['zeus']);
assert.deepEqual(medium.remaining,[]);
assert.match(ui.sessionCardHTML(medium.results[0],0,medium,activities),/Fit confirmed.*carry-match.*a medium fighter/);
const largeChoice={...carryChoice,companion:['larger_ship']};
const large=S.rank(carriers,base,largeChoice);
assert.deepEqual(names(large),['tac']);
assert.deepEqual(large.remaining,[]);
assert.deepEqual(names(S.rank(carriers,base,{companion:['larger_ship']})),['tac'],
  'Without an activity, carry-only searches include carriers outside the generalist role');
const groundCarrier=S.rank(carriers,base,{...largeChoice,activities:['ground']});
assert.deepEqual(names(groundCarrier),['tac']);
assert.equal(groundCarrier.results[0].other,null);
assert.doesNotMatch(ui.sessionCardHTML(groundCarrier.results[0],0,groundCarrier,activities),/Zeus/);
const budgetCarrier=S.rank(carriers,{...base,max_auec:2000000},largeChoice);
assert.deepEqual(budgetCarrier.results,[]);
assert.deepEqual(budgetCarrier.remaining,[]);
assert.deepEqual(budgetCarrier.suggestion,{ship:carrierTac.ship.name,filter:'max_auec',amount:13381200});
assert.equal(S.rank(carriers,{...base,max_auec:2000000},{...largeChoice,companion:['large_vehicle']}).suggestion,null);

const pair=['medium_vehicle','small_fighter'];
const combination={...carryChoice,companion:pair};
const tacShip=carrierTac.ship;
const [vehicle,fighter,utility]=tacShip.profile.fits_inside;
assert.deepEqual(S.matchCarry(tacShip,[pair[0]]),[vehicle]);
assert.deepEqual(S.matchCarry(tacShip,[pair[1]]),[fighter]);
assert.deepEqual(names(S.rank(carriers,base,combination)),[],'Two separate fits are insufficient');
tacShip.profile.fits_together=[fact({items:[vehicle.what,fighter.what]}),fact({items:[fighter.what,utility.what]})];
assert.deepEqual(S.matchCarry(tacShip,pair),[vehicle,fighter]);
assert.deepEqual(names(S.rank(carriers,base,combination)),['tac']);
const triple=[...pair,'larger_ship'];
assert.deepEqual(S.matchCarry(tacShip,triple),[],'Two overlapping pairs do not establish a combined fit for all three');
assert.deepEqual(names(S.rank(carriers,base,{...combination,companion:[pair[0],'larger_ship']})),[]);
tacShip.profile.fits_together.push(fact({items:[vehicle.what,fighter.what,utility.what]}));
assert.deepEqual(S.matchCarry(tacShip,triple),[vehicle,fighter,utility]);

// A combat hull can cover an industrial job through craft in the same documented load.
const industrial=structuredClone(combat);
const industrialTac=industrial.ships.find(e=>e.ship.id==='tac').ship;
const nova=fact({kind:'vehicle',what:'a Tumbril Nova tank',categories:['large_vehicle']});
const m80=fact({kind:'ship',what:'an Origin M80',categories:['larger_ship']});
const pulse=fact({kind:'vehicle',what:'a Mirai Pulse',categories:['small_vehicle']});
const vulture=fact({kind:'ship',what:'a Drake Vulture',categories:['larger_ship'],activity:'salvage',where:'in its hangar'});
industrialTac.profile.fits_inside.push(nova,m80,pulse,vulture);
industrialTac.profile.fits_together=[fact({items:[nova.what,m80.what]}),fact({items:[nova.what,pulse.what,vulture.what]})];
const salvageSpecialist=structuredClone(industrial.ships.find(e=>e.ship.id==='prospector'));
Object.assign(salvageSpecialist.ship,{id:'vulture',name:'Drake Vulture',role:'Light Salvage'});
Object.assign(salvageSpecialist.ship.profile,{pilot_mines:false,pilot_salvages:true});
industrial.ships.push(salvageSpecialist);
industrial.market.ships.vulture={auec:2600000,hangar:'Small'};

const salvageTrip={who:'friend',solo:'yes',activities:['combat','salvage'],focus:'everything'};
report=S.rank(industrial,base,{...salvageTrip,companion:['large_vehicle','larger_ship']});
const salvageCarrier=report.results[0];
assert.equal(salvageCarrier.ship.id,'tac');
assert.deepEqual(salvageCarrier.activities,['combat','salvage']);
assert.equal(salvageCarrier.activity_craft.salvage,vulture);
assert.deepEqual(salvageCarrier.carry_match,[nova,vulture]);
const industrialCard=ui.sessionCardHTML(salvageCarrier,0,report,activities);
assert.match(industrialCard,/carry-match.*a Drake Vulture in its hangar/);
assert.match(industrialCard,/Deploys <strong>a Drake Vulture<\/strong> for salvage\./);

report=S.rank(industrial,base,{...salvageTrip,companion:['small_vehicle']});
assert.equal(report.results[0].activity_craft.salvage,vulture);
assert.deepEqual(report.results[0].carry_match,[pulse]);

industrialTac.profile.fits_together.pop();
report=S.rank(industrial,base,{...salvageTrip,companion:['large_vehicle','larger_ship']});
assert.equal(report.results[0].ship.id,'tac');
assert.deepEqual(report.results[0].activities,['combat']);
assert.deepEqual(S.matchCarry(report.results[0].ship,report.session.companion),[nova,m80]);
assert.equal(report.results[0].activity_craft?.salvage,undefined);

industrialTac.profile.fits_inside=industrialTac.profile.fits_inside.filter(fit=>fit!==vulture);
report=S.rank(industrial,base,salvageTrip);
const specialist=report.results.find(row=>row.ship.id==='vulture');
assert.ok(specialist,'A specialist remains visible when the available picks cover different activities');
assert.equal(S.label(specialist,report),'Best for salvaging wrecks');

const miningTrip={...salvageTrip,activities:['combat','mining']};
const miningCarriers=structuredClone(combat);
miningCarriers.ships=miningCarriers.ships.filter(e=>['centaurus','taurus'].includes(e.ship.id));
const prospectorFit=fact({kind:'ship',what:'a MISC Prospector',categories:['larger_ship'],activity:'mining'});
miningCarriers.ships.find(e=>e.ship.id==='taurus').ship.profile.fits_inside.push(prospectorFit);
report=S.rank(miningCarriers,base,miningTrip);
const miningCarrier=report.results.find(row=>row.ship.id==='taurus');
assert.ok(miningCarrier);
assert.deepEqual(miningCarrier.activities,['mining']);
assert.equal(miningCarrier.activity_craft.mining,prospectorFit);
assert.equal(S.label(miningCarrier,report),'Best for mining');

report=S.rank(combat,base,{who:'friend',activities:['combat']});
assert.equal(names(report)[0],'tac');
assert.equal(report.results[0].combat_fit.fitted_combat.guns,10);
assert.match(ui.sessionCardHTML(report.results[0],0,report,activities),/10 fitted guns firing with 1 gunner/);
tac.combat_hold='Gun ownership unresolved for the remote turret';
report=S.rank(combat,base,{who:'friend',activities:['combat']});
assert.equal(names(report)[0],'centaurus');
assert.equal(report.skipped.find(row=>row.ship==='tac').reason,tac.combat_hold);
assert.equal(S.QUESTIONS.fight,undefined);
const hidden=structuredClone(combat);
hidden.activities.stealth={name:'Stealth',roles:[],goal:'catalogue'};
hidden.stealth={ships:{}};
hidden.ships=hidden.ships.filter(e=>['tac','centaurus','clipper'].includes(e.ship.id));
for(const [i,entry] of hidden.ships.entries()) {
  const metres=entry.ship.id==='tac'?100:200+i*10;
  hidden.stealth.ships[entry.ship.id]={ranges_m:[metres,metres*1.1,metres*1.2],
    cooling:{demand:1,available:2},parts:[],em:metres,ir:metres};
}
assert.equal(S.rank(hidden,base,{activities:['stealth']}).results[0].ship.id,'tac');
for(const order of [['combat','stealth'],['stealth','combat']]) {
  const mixed=S.rank(hidden,base,{activities:order,who:'friend'});
  assert.ok(mixed.results[0].category_fit.combat && mixed.results[0].category_fit.stealth);
  const specialist=mixed.results.find(r=>r.ship.id==='tac');
  assert.equal(specialist.category_fit.stealth.rank,1);
  assert.equal(specialist.category_fit.combat,undefined);
  assert.match(ui.sessionCardHTML(specialist,1,mixed,hidden.activities),/Armed combat · unrated/);
}
assert.deepEqual(S.normal({activities:['hauling','combat','stealth']}).activities,['hauling','combat','stealth']);
console.log('Find a ship: qualification, hauling, fitted damage and crew ordering, and ownership holds passed.');
