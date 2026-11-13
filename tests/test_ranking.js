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
console.log('Browser ranking, seller-refresh overlays, carrier exclusions, no-gun reasons and exact replay passed');
