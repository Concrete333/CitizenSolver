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
console.log('Browser ranking boundaries and exact static share replay passed');
