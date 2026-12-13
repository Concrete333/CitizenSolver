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
const metrics=p=>({reference_duration_dps:(p.pilot_guns || 0)*100,reference_medium_duration_dps:(p.pilot_guns || 0)*100,shield_hp:5000,maneuverability_score:.4,cargo_scu:p.cargo,max_speed:1000,
  pitch:30,yaw:30,signature:5000,em:1000,ir:1000,minimum_weapon_range:2000,minimum_projectile_speed:1000});
Object.assign(SHIPS.mole[2],{crew_places:4,solo_mining:'seat_change'});
const market={};
const index={schema:1,generation:'g',data:{revision:'r'},model_version:'m',conditions:{duration:120,full_flight_power:true,allow_scatterguns:false},
  fitted_reference:{version:1,duration:120,target:{name:'Argo MOLE'}},
  objectives:[{id:'fitted_combat',metric:'reference_medium_duration_dps'},{id:'custom',metric:'reference_duration_dps'},{id:'catalogue',metric:'cargo_scu'},{id:'speed',metric:'max_speed'}],
  activities,size_bands:{small:[1,2],medium:[3,4],large:[5,6]},hangars:['Small','Medium','Large','Extra Large'],market:{ships:market},
  ships:Object.entries(SHIPS).map(([id,[name,role,profile,price]])=>{
    market[id]=price;
    if(price.auec) price.in_game_listing=true;
    const m=metrics(profile);
    return {ship:{id,name,role,size:profile.size,crew:4,cargo:profile.cargo,profile},quantum_drive:true,roster_exclusions:[null,null],errors:{},file:id+'.json',
      facts:{metrics:m},candidates:[{id:id+'-stock',metric_key:id,modes:['stock'],metrics:m,changed_items:[],fitted:{'stock:1':{people:1,gunners:0,guns:profile.pilot_guns}}}]};
  })};
const base={revision:'r',model_version:'m',scope:'class',search:{}};
const run=(answers,extra={})=>S.rank(index,{...base,...extra},answers);
const names=report=>report.results.map(r=>r.ship.id);
const text=(report,i=0)=>S.reason(report.results[i],report).join(' ');
const all=r=>r.results.concat(r.remaining);
const find=(r,id)=>all(r).find(x=>x.ship.id===id);
let report=run({who:'alone',activities:['ground'],focus:'one_job'});
assert.equal(names(report)[0],'clipper');
assert.ok(!find(report,'prospector'));
const groundTac=find(report,'tac');
assert.match(S.reason(groundTac,report).join(' '),/two medical beds.*It is slow/);
assert.ok(find(report,'red'),'Can offer treatment without carrying a rover');
const carrier=find(report,'polaris');
assert.doesNotMatch(S.reason(carrier,report).join(' '),/Meteor|Pitbull/);
assert.match(ui.sessionCardHTML(carrier,0,report,activities),/Fits aboard.*Ground vehicles.*Ships and snub craft.*a Meteor and three Pitbull fighters in its hangar/);

// Direct tools precede seat changes. The solo tie is decided by claim time, never price.
report=run({who:'alone',activities:['mining']});
assert.deepEqual(names(report),['golem','prospector','mole']);
assert.match(text(report),/You mine from the pilot seat/);
assert.match(text(report,2),/leave the pilot seat/);
assert.doesNotMatch(text(report),/cheaper|aUEC/);
assert.deepEqual(names(run({who:'alone',activities:['mining'],pilotOnly:true})),['golem','prospector']);
assert.deepEqual(names(run({who:'friend',activities:['mining']})),['mole']);
report=run({who:'group',people:4,activities:['mining'],solo:'yes'});
assert.deepEqual(names(report),['mole']);
assert.match(text(report),/three mining laser operators/);
assert.deepEqual(names(run({who:'group',people:5,jobs:'passengers',activities:['mining']})),[]);
const expedition=structuredClone(index);
const explorer=expedition.ships.find(e=>e.ship.id==='taurus').ship;
explorer.role='Expedition';
Object.assign(explorer.profile,{travel_seats:2,bunks:1,quantum_range_km:3000000});
const trip={who:'friend',jobs:'passengers',activities:['exploration']};
report=S.rank(expedition,base,trip);
assert.deepEqual(names(report),['taurus']);
assert.match(text(report),/One bunk and 3 million km/);
assert.deepEqual(names(S.rank(expedition,base,{...trip,overnight:true})),[]);
assert.deepEqual(names(S.rank(expedition,base,{...trip,who:'group'})),[]);
explorer.profile.crew_places=null;
assert.deepEqual(names(S.rank(expedition,base,trip)),[],'An explicit unknown outranks legacy crew data');

// Specialists retain independent complete orderings. The common winner can appear on both lists.
report=run({who:'alone',activities:['mining','combat'],focus:'one_job'});
assert.equal(report.rank_by,'combat');
assert.equal(names(report)[0],'centaurus');
assert.deepEqual(names(S.present(report,{},'mining')),['golem','prospector','mole']);
assert.ok(find(report,'golem'));
assert.equal(report.requests.combat.goal,'fitted_combat');
const top=report.results[0];
const hydrated=BuildRanking.hydrate(index,{...report,request:report.requests.combat,results:[top]},
  {[top.ship.id]:{generation:'g',ship:top.ship.id,builds:{[top.id]:{metrics:top.metrics,ship:{}}}}});
assert.ok(hydrated.results[0].fitted_combat.guns>0);

for(const empty of [run({length:'hour',brings:'ship',item:'a Mirai Fury'}),run({},{max_auec:5000000})]){
  assert.equal(empty.needs_preference,true);
  assert.deepEqual(all(empty),[]);
}
assert.ok(run({who:'alone'}).results.length);
const hauling=structuredClone(index);
hauling.market.ships.taurus.auec=4000000;
report=S.rank(hauling,{...base,max_auec:5000000},{who:'alone',activities:['hauling'],load:100});
assert.deepEqual(names(report),['taurus']);
assert.ok(all(report).every(r=>r.ship.cargo>=100 && r.market.auec>0 && r.market.auec<=5000000));
report=run({activities:['mining']},{max_auec:500000});
assert.equal(report.results.length,0);
assert.equal(report.hidden_by_filters,3);
assert.deepEqual(names(S.present(report)),['golem','prospector','mole']);

// The Polaris card keeps size, flying and the job apart, and leaves missing facts out.
const polaris=index.ships.find(e=>e.ship.id==='polaris').ship;
const three=Object.fromEntries(S.three(polaris,activities));
assert.equal(three.size,'Large ship');
assert.equal(three.fly,undefined);
assert.equal(three.job,'The pilot has no guns; its weapons need a crew');
const seven=Object.fromEntries(S.seven(polaris,SHIPS.polaris[3]).map(([k,,t])=>[k,t]));
assert.equal(seven.claim,'Back in 76 minutes, or 19 minutes for 44,030 aUEC.');
assert.match(seven.alone,/The pilot has no guns\. Eight seats need someone else\. Seven automatic guns fire on their own\./);
assert.equal(seven.medical,'Four beds. You wake up on board within 8,000 km, four times per refill.');
assert.equal(seven.hangar,'Needs an extra-large hangar.');
assert.match(seven.cargo,/^576 SCU\. A built-in tractor beam loads it\.$/);
const golem=Object.fromEntries(S.seven(index.ships.find(e=>e.ship.id==='golem').ship,{}).map(([k,,t])=>[k,t]));
assert.equal(golem.alone,'The pilot controls the fitted guns.');
assert.equal(golem.claim,'Back in 3 minutes, or under a minute for 1,030 aUEC.');
assert.ok(!('medical' in golem) && !('fits' in golem) && !('hangar' in golem),'Missing facts leave their line out');
assert.equal(Object.fromEntries(S.three(index.ships.find(e=>e.ship.id==='mole').ship,activities)).job,'Mining means leaving the pilot seat');


// Cards render the reason, the facts, the price and the actions, all escaped.
report=run({who:'alone',activities:['ground'],focus:'one_job'});
const pisces=find(report,'pisces');
const card=ui.sessionCardHTML(pisces,0,report,activities);
for(const part of ['C8R Pisces Rescue','#'+pisces.rank+' · Ground support','Lost ship','555,660 aUEC in game','data-upgrade="0"','data-compare-ship="0"']) assert.ok(card.includes(part),part);
const compare=ui.plainCompareHTML([pisces,find(report,'red')],activities);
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
assert.deepEqual(split.results.map(r=>[r.ship.id,r.rank_by]),[['tac','combat']]);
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
assert.equal(groundCarrier.results[0].other,undefined);
assert.doesNotMatch(ui.sessionCardHTML(groundCarrier.results[0],0,groundCarrier,activities),/Zeus/);
const budgetCarrier=S.rank(carriers,{...base,max_auec:2000000},largeChoice);
assert.deepEqual(budgetCarrier.results,[]);
assert.deepEqual(budgetCarrier.remaining,[]);
assert.equal(budgetCarrier.hidden_by_filters,1);
assert.equal(S.rank(carriers,{...base,max_auec:2000000},{...largeChoice,companion:['large_vehicle']}).hidden_by_filters,0);

const pair=['medium_vehicle','small_fighter'];
const combination={...carryChoice,companion:pair};
const tacShip=carrierTac.ship;
const [vehicle,fighter,utility]=tacShip.profile.fits_inside;
assert.deepEqual(S.matchCarry(tacShip,[pair[0]]),[vehicle]);
assert.deepEqual(S.matchCarry(tacShip,[pair[1]]),[fighter]);
const possible=S.rank(carriers,base,combination);
assert.deepEqual(names(possible),['tac']);
assert.equal(possible.results[0].carry_confidence,'possible');
const possibleHTML=ui.sessionCardHTML(possible.results[0],0,possible,activities);
assert.match(possibleHTML,/Possible fit.*separately/);
assert.doesNotMatch(possibleHTML,/been carried together|Fit confirmed|One documented load/);
assert.deepEqual(S.matchCarry(tacShip,pair),[],'Separate sightings are not documentary proof');
tacShip.profile.fits_together=[fact({items:[vehicle.what,fighter.what]}),fact({items:[fighter.what,utility.what]})];
assert.deepEqual(S.matchCarry(tacShip,pair),[vehicle,fighter]);
assert.deepEqual(names(S.rank(carriers,base,combination)),['tac']);
const triple=[...pair,'larger_ship'];
assert.deepEqual(S.matchCarry(tacShip,triple),[],'Two overlapping pairs do not establish a combined fit for all three');
assert.equal(S.rank(carriers,base,{...combination,companion:[pair[0],'larger_ship']}).results[0].carry_confidence,'possible');
tacShip.profile.fits_together.push(fact({items:[vehicle.what,fighter.what,utility.what]}));
assert.deepEqual(S.matchCarry(tacShip,triple),[vehicle,fighter,utility]);

// Geometry alone can qualify a load. The order of the player's clicks cannot change it.
const measured=structuredClone(carriers);
measured.market.ships.zeus.in_game_listing=true;
const measuredProfile=measured.ships.find(e=>e.ship.id==='zeus').ship.profile;
const rover={what:'Rover',category:'medium_vehicle',size_m:[6,4,3]};
const plane={what:'Fighter',category:'small_fighter',size_m:[15,10,4]};
const bay={name:'rear bay',size_m:[22,13,5],door_m:[11,5],examples:[rover,plane]};
measuredProfile.fits_inside=[];
measuredProfile.carry_bays=[bay];
const estimated=S.rank(measured,base,combination);
assert.deepEqual(estimated.results.map(r=>[r.ship.id,r.carry_confidence]),[['tac','confirmed'],['zeus','likely']],
  'The higher-damage ship cannot displace the confirmed load');
const likely=estimated.results[1];
assert.equal(likely.rank,2);
assert.match(ui.sessionCardHTML(likely,1,estimated,activities),/Likely fit[\s\S]*Rover \+ Fighter[\s\S]*end to end/);
assert.match(ui.plainCompareHTML(estimated.results,activities),/Requested load.*Confirmed fit.*Likely fit/);
assert.equal(S.present(estimated,{max_auec:2000000}).results[0].ship.id,'zeus');
assert.deepEqual(find(S.rank(measured,base,{...combination,companion:[...pair].reverse()}),'zeus').carry_match,likely.carry_match);
assert.equal(find(S.rank(measured,base,carryChoice),'zeus').carry_confidence,'likely');
assert.equal(find(S.rank(measured,base,{companion:pair}),'zeus').carry_confidence,'likely');
bay.size_m=[21,14,5];
assert.ok(!find(S.rank(measured,base,combination),'zeus'),'No positive combined clearance on either axis');
bay.size_m=[20,15,5];
const wide=S.rank(measured,base,combination);
assert.match(ui.sessionCardHTML(find(wide,'zeus'),1,wide,activities),/side by side/);
bay.size_m=[20,12,5];
measuredProfile.carry_bays.push({...bay,name:'garage',examples:[rover]});
assert.equal(find(S.rank(measured,base,combination),'zeus').carry_confidence,'likely','Separate spaces can qualify together');
assert.ok(!find(S.rank(measured,base,{...combination,companion:triple}),'zeus'));

// Public results keep only the named placements for each exact selection.
const published=structuredClone(measured);
const pubProfile=published.ships.find(e=>e.ship.id==='zeus').ship.profile;
delete pubProfile.carry_bays;
pubProfile.estimated_loads={[pair.slice().sort().join('+')]:[
  {what:'Rover',where:'in the garage'}, {what:'Fighter',where:'in the rear bay'}]};
const publicMatch=find(S.rank(published,base,{companion:[...pair].reverse()}),'zeus');
assert.equal(publicMatch.carry_confidence,'likely');
assert.deepEqual(publicMatch.carry_match.map(f=>f.what),['Rover','Fighter']);
assert.deepEqual(S.matchCarry(publicMatch.ship,pair),[]);
assert.ok(!find(S.rank(published,base,{companion:triple}),'zeus'));

// Treatment aboard a separate craft also requires a documented simultaneous load.
const medics=structuredClone(carriers);
const medProfile=medics.ships.find(e=>e.ship.id==='taurus').ship.profile;
const medRover=medProfile.fits_inside[0];
const snub=fact({kind:'ship',what:'a snub',categories:['snub']});
medProfile.fits_inside.push(snub);
const medicalTrip={who:'alone',activities:['medical'],companion:['snub']};
assert.ok(!find(S.rank(medics,base,medicalTrip),'taurus'));
medProfile.fits_together=[fact({items:[medRover.what,snub.what]})];
assert.equal(find(S.rank(medics,base,medicalTrip),'taurus').activity_craft.medical,medRover);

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
assert.deepEqual(names(report),[],'A partial load cannot qualify');
assert.match(report.skipped.find(s=>s.ship==='tac').reason,/salvage/);
industrialTac.profile.fits_inside=industrialTac.profile.fits_inside.filter(fit=>fit!==vulture);
report=S.rank(industrial,base,{...salvageTrip,focus:'one_job',jobs:'passengers'});
const specialist=S.present(report,{},'salvage');
assert.deepEqual(names(specialist),['vulture']);
assert.equal(S.label(specialist.results[0]),'#1 · Salvage access');

const miningTrip={...salvageTrip,activities:['combat','mining'],jobs:'passengers',focus:'one_job',rankBy:'mining'};
const miningCarriers=structuredClone(combat);
miningCarriers.ships=miningCarriers.ships.filter(e=>['centaurus','taurus'].includes(e.ship.id));
const prospectorFit=fact({kind:'ship',what:'a MISC Prospector',categories:['larger_ship'],activity:'mining'});
miningCarriers.ships.find(e=>e.ship.id==='taurus').ship.profile.fits_inside.push(prospectorFit);
report=S.rank(miningCarriers,base,miningTrip);
const miningCarrier=report.results.find(row=>row.ship.id==='taurus');
assert.ok(miningCarrier);
assert.deepEqual(miningCarrier.activities,['mining']);
assert.equal(miningCarrier.activity_craft.mining,prospectorFit);
assert.equal(S.label(miningCarrier,report),'#1 · Mining access');

report=S.rank(combat,base,{who:'friend',activities:['combat']});
assert.equal(names(report)[0],'tac');
assert.equal(report.results[0].combat_fit.fitted_combat.guns,10);
assert.match(ui.sessionCardHTML(report.results[0],0,report,activities),/10 fitted guns firing with 1 gunner/);
tac.combat_hold='Gun ownership unresolved for the remote turret';
report=S.rank(combat,base,{who:'friend',activities:['combat']});
assert.equal(names(report)[0],'centaurus');
assert.ok(report.skipped.find(row=>row.ship==='tac').reason.includes(tac.combat_hold));
assert.equal(S.QUESTIONS.fight,undefined);
const hidden=structuredClone(combat);
hidden.activities.stealth={name:'Stealth',roles:[],goal:'catalogue'};
hidden.ships=hidden.ships.filter(e=>['tac','centaurus','clipper'].includes(e.ship.id));
for(const [i,entry] of hidden.ships.entries()) {
  const metres=entry.ship.id==='tac'?100:200+i*10;
  entry.stock_quiet={pips:{weapons:0},swaps:{},ranges_m:[metres,metres*1.1,metres*1.2],
    cooling:{demand:1,available:2},parts:[],em:metres,ir:metres};
}
assert.equal(S.rank(hidden,base,{activities:['stealth']}).results[0].ship.id,'tac');
for(const order of [['combat','stealth'],['stealth','combat']]) {
  const mixed=S.rank(hidden,base,{activities:order,who:'friend'});
  assert.deepEqual(names(mixed),['centaurus']);
  assert.ok(mixed.results[0].keys.combat && mixed.results[0].keys.stealth);
  assert.ok(mixed.skipped.find(x=>x.ship==='tac').unknown);
  assert.equal(mixed.rank_by,'combat');
}
assert.deepEqual(S.normal({activities:['hauling','combat','stealth']}).activities,['hauling','combat','stealth']);
console.log('Find a ship: qualification, hauling, fitted damage and crew ordering, and ownership holds passed.');
