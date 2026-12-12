'use strict';
const assert=require('node:assert/strict');
const Ranking=require('../citizensolver/static/ranking.js');
const index={schema:1,generation:'generation',data:{revision:'revision'},model_version:'model',conditions:{duration:120,full_flight_power:true,allow_scatterguns:false},
  equipment_downloaded_at:'2026-11-13',objectives:[{id:'custom',metric:'reference_duration_dps'}],size_bands:{small:[1,2]},hangars:['Small'],market:{ships:{}},ships:[]};
const body={scope:'class',goal:'custom',search:{weights:{firepower:100}}};
assert.deepEqual(Ranking.rank(index,body).results,[]);
for(const search of [{duration:60},{allow_scatterguns:true},{full_flight_power:false},{locks:{p0:'gun'}},{mounts:{p1:'fixed'}},{seed_swaps:{p0:'gun'}},{weights:{firepower:NaN}},{weights:{garbage:100}},{min_range:-1}]) {
  assert.throws(()=>Ranking.rank(index,{...body,search:{...body.search,...search}}));
}
for(const filter of [{ship_size:'huge'},{max_auec:NaN},{max_crew:0},{hangar:'unknown'},{include_unknown_prices:'yes'},{revision:'stale'}]) assert.throws(()=>Ranking.rank(index,{...body,...filter}));
const metrics={reference_duration_dps:0,shield_hp:1000,em:null,ir:null,signature:null,pitch:0,yaw:0,minimum_weapon_range:null};
assert.equal(Ranking.utility(metrics,'stealth'),0);
assert.equal(Ranking.score({...metrics,reference_duration_dps:1500},'custom',{firepower:100}),.5);
const build={equipment:{p0:'gun'},power:{allocation:{weapons:2}},scenario:{duration_seconds:120},mounts:{},metrics};
const detail={generation:'generation',ship:'ship',builds:{build},baseline:null};
const spec={ship:'ship',revision:'revision',model_version:'model',duration:120,equipment:{p0:'gun'},pips:{weapons:2},mounts:{}};
assert.deepEqual(Ranking.replay(index,detail,spec).metrics,metrics);
for(const changed of [{revision:'old'},{model_version:'old'},{duration:60},{pips:{weapons:3}},{equipment:{p0:'guessed-gun'}},{mounts:{p0:'fixed'}}]) assert.throws(()=>Ranking.replay(index,detail,{...spec,...changed}));
assert.throws(()=>Ranking.hydrate(index,{results:[{ship:{id:'ship'},id:'build',metrics:{...metrics,shield_hp:999999}}]},{ship:detail}),/does not match/);
assert.throws(()=>Ranking.hydrate(index,{results:[{ship:{id:'ship'},id:'build',metrics}]},{ship:{...detail,generation:'stale'}}),/another catalogue/);
const trading={...index,component_prices:{gun:[{shop:'New shop',price:75}]},equipment_source:{downloaded_at:'new'},
  ships:[{ship:{id:'ship',name:'Ship',cargo:0,crew:1,size:2},quantum_drive:true,roster_exclusions:[null,null],errors:{},file:'ship.json',
    candidates:[{id:'build',modes:['shop','best'],changed_items:['gun'],metrics:{...metrics,reference_duration_dps:100},metric_key:'key',scatterguns:false}]}]};
const changed={...detail,builds:{build:{...build,metrics:{...metrics,reference_duration_dps:100},ship:{id:'ship'},
  loadout:[{id:'gun',name:'Gun',changed:true},{id:'gun',name:'Gun',changed:true}],shopping:{total:10}}}};
let ranked=Ranking.rank(trading,{...body,search:{...body.search,equipment_mode:'shop'}});
const repriced=Ranking.hydrate(trading,ranked,{ship:changed}).results[0];
assert.equal(repriced.shopping.total,150,'Use current prices, never cached detail prices');
assert.equal(repriced.loadout[0].purchase.offers[0].shop,'New shop');
assert.equal(changed.builds.build.shopping.total,10,'Do not mutate saved physical build');
const existing={parts_owned:{a:'gun',b:'obsolete'},equipment:{a:'gun',b:'stock',c:'radar'},loadout:[
  {port:'a',id:'gun',name:'Gun',changed:true},{port:'b',id:'stock',name:'Stock part',changed:false},
  {port:'c',id:'radar',name:'Radar',changed:false,purchase:{offers:[]}}]};
Ranking.reprice({component_prices:{stock:[{price:12,shop:null},{price:null,shop:'Test shop'}],
  radar:[{price:50,shop:'Test shop'}]}},existing,['stock','radar']);
assert.deepEqual(existing.shopping.items.map(row=>[row.id,row.quantity,row.unit_price]),[['stock',1,null],['radar',1,50]]);
assert.equal(existing.shopping.total,null);
assert.equal(existing.shopping.known_subtotal,50);
const moved={parts_owned:{a:'gun',b:'shield',c:'gun'},equipment:{a:'shield',b:'gun',c:'gun'},loadout:[
  {port:'a',id:'shield',name:'Shield',changed:false},{port:'b',id:'gun',name:'Gun',changed:true}]};
Ranking.reprice(trading,moved);
assert.equal(moved.shopping.total,0,'Moving exact parts between sockets needs no purchases');
moved.equipment.a='gun';
moved.loadout[0]={port:'a',id:'gun',name:'Gun',changed:true};
Ranking.reprice(trading,moved);
assert.deepEqual(moved.shopping.items.map(row=>[row.id,row.quantity]),[['gun',1]]);
assert.equal(moved.shopping.total,75,'Count the gun that remains fitted at the unmodeled socket');
assert.equal(Ranking.rank({...trading,component_prices:{}},{...body,search:{...body.search,equipment_mode:'shop'}}).results.length,0,'A removed seller cannot remain eligible while rebuilding');
trading.ships[0].quantum_drive=false;
ranked=Ranking.rank(trading,body);
assert.equal(ranked.results.length,0);
assert.match(ranked.skipped[0].reason,/carrier ship/);
assert.equal(Ranking.rank(trading,{...body,scope:'ship',ship:'ship'}).results.length,1,'Exact carrier-dependent ships remain usable');
trading.ships[0].quantum_drive=true;
trading.ships[0].combat_unavailable='No verified pilot guns with positive modeled damage';
trading.ships[0].candidates[0].metrics.reference_duration_dps=0;
assert.match(Ranking.rank(trading,body).skipped[0].reason,/No verified pilot guns/);
const purchase={...index,activities:{combat:{roles:['Light Fighter']}},ships:[
  ['best',2000,true],['middle',1500,true],['third',1000,true],['lower',300,true],['carrier',200,false],
].map(([id,dps,quantum_drive])=>({...trading.ships[0],ship:{id,name:id,role:'Light Fighter'},
  quantum_drive,candidates:[{id,metric_key:id,modes:['stock'],metrics:{reference_duration_dps:dps,shield_hp:1000}}]})),
market:{ships:{best:{auec:1000,in_game_listing:true},middle:{auec:750,in_game_listing:true},
  third:{auec:600,in_game_listing:true},lower:{auec:400,in_game_listing:true},carrier:{auec:100,in_game_listing:true}}}};
const discovery={...body,guided:true,role_first:true,activity:'combat',search:{...body.search,equipment_mode:'stock',limit:3}};
const guided=Ranking.rank(purchase,discovery);
assert.deepEqual(guided.results.map(r=>r.id),['best','middle','third']);
assert.deepEqual(guided.remaining.map(r=>r.id),['lower']);
assert.deepEqual(guided.ordered.map(r=>r.id),['best','middle','third','lower']);
const capped=Ranking.rank(purchase,{...discovery,max_auec:750});
assert.deepEqual(capped.results.map(r=>r.id),['middle','third','lower']);
assert.deepEqual(capped.results.map(r=>[r.id,r.score,r.metrics]),guided.ordered.slice(1).map(r=>[r.id,r.score,r.metrics]));
assert.deepEqual(capped.remaining,[]);
assert.equal(guided.ships_qualified,4);
const held={...purchase,ships:purchase.ships.map(entry=>entry.ship.id==='best' ?
  {...entry,combat_hold:'Pilot gun ownership unresolved'} : entry)};
assert.equal(Ranking.rank(held,{...discovery,session_gunners:1}).ordered.some(row=>row.ship.id==='best'),false);
assert.equal(Ranking.rank(held,discovery).skipped.find(row=>row.ship==='best').reason,'Pilot gun ownership unresolved');
assert.equal(Ranking.rank(held,{...body,scope:'ship',ship:'best',search:{weights:{shields:100},equipment_mode:'stock'}}).results.length,1);
const empty=Ranking.rank(purchase,{...discovery,max_auec:200});
assert.equal(empty.ships_qualified,0);
assert.equal(empty.suggestion,undefined);
assert.deepEqual(empty.carrier,{name:'carrier',price:100});
const catalogue={...purchase,objectives:[...purchase.objectives,{id:'catalogue'}],
  ships:[...purchase.ships].reverse().map(entry=>({...entry,facts:{metrics:{}}}))};
const catalogueRequest={...discovery,goal:'catalogue'};
assert.deepEqual(Ranking.rank(catalogue,catalogueRequest).ordered.map(r=>r.ship.id),['best','lower','middle','third']);
assert.deepEqual(Ranking.rank(catalogue,{...catalogueRequest,guided:false}).results.map(r=>r.ship.id),['lower','third','middle']);
const recordedStock={...changed.builds.build,feasible:true,metrics:{...metrics,max_speed:1010,reference_duration_dps:60},loadout:[]};
const paidSameSpeed={...changed.builds.build,metrics:{...changed.builds.build.metrics,max_speed:1010}};
const fixedIndex={...trading,objectives:[...index.objectives,{id:'speed',metric:'max_speed'}],ships:[
  {...trading.ships[0],candidates:[recordedStock,paidSameSpeed].map((r,i)=>({
    id:String(i),metric_key:String(i),metrics:r.metrics,modes:['shop'],
  }))},
]};
const fixed=Ranking.rank(fixedIndex,{...body,scope:'ship',ship:'ship',goal:'speed',upgrade:true,search:{...body.search,equipment_mode:'shop'}});
const [stockChoice]=Ranking.hydrate(fixedIndex,fixed,{ship:{...detail,baseline:recordedStock,builds:{0:recordedStock,1:paidSameSpeed}}}).results;
assert.equal(stockChoice.shopping.total,0);
assert.equal(stockChoice.upgrade_improves_stock,false);
const duelRequest={...body,scope:'ship',ship:'ship',goal:'pvp',upgrade:true,combat:{opponent:'players',people:1},search:{...body.search,equipment_mode:'shop'}};
const duelIndex={...fixedIndex,objectives:[...fixedIndex.objectives,{id:'pvp'}],ships:[{...fixedIndex.ships[0],
  candidates:fixedIndex.ships[0].candidates.map((c,i)=>({...c,changed_items:i?['gun']:[],
    combat:{'players/0':{version:3,score:i ? 28/54 : 27/54,baseline_score:.5}}}))}]};
assert.throws(()=>Ranking.rank(duelIndex,duelRequest),/Prepare new builds/,'A legacy bank cannot produce a combat recommendation');
duelIndex.ships[0].candidates.forEach(row=>row.combat['players/0'].version=2);
const fittedIndex={...duelIndex,fitted_reference:{version:1,duration:120,target:{name:'Argo MOLE'}},objectives:[...duelIndex.objectives,{id:'fitted_combat'}]};
fittedIndex.ships[0].candidates.forEach((r,i)=>{r.fitted={'shop:1':{people:1,gunners:0,guns:1}}; r.metrics={...r.metrics,reference_medium_duration_dps:i?40:80};});
assert.deepEqual(Ranking.rank(fittedIndex,duelRequest).results.map(r=>r.id),['0'],'Direct damage decides, even when a stale duel outcome favors the other fit');
const oldFit=Ranking.replay(duelIndex,{...detail,builds:{0:recordedStock}},{...spec,combat:duelRequest.combat});
assert.deepEqual(oldFit.equipment,spec.equipment);
assert.equal(oldFit.combat_outcome,undefined,'Old combat scores are dropped without losing the exact saved fit');
console.log('Browser ranking, seller-refresh overlays, carrier exclusions, no-gun reasons and exact replay passed');
