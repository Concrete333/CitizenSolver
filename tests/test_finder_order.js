'use strict';
const assert=require('node:assert/strict');
const S=require('../citizensolver/static/session');
const mk=(id,damage,price,range)=>({
  ship:{id,name:id,crew:1,role:'Fighter',profile:{pilot_guns:2,seats:1,jobs:{},fitted_guns:true}},
  discovery_exclusion:null, quantum_drive:true,roster_exclusions:[null,null],errors:{},price,
  candidates:[{id:id+'-stock',modes:['stock'],metrics:{reference_medium_duration_dps:damage,shield_hp:1500},
    fitted:{'stock:1':{people:1,gunners:0,guns:2}}}],
  stock_quiet:{ranges_m:[range,range,range],parts:[],swaps:{},pips:{weapons:0},cooling:{demand:1,available:3}}
});
const fixture=ships=>({
  ships,market:{ships:Object.fromEntries(ships.map(e=>[e.ship.id.toLowerCase(),{auec:e.price,in_game_listing:true}]))},
  fitted_reference:{version:1,duration:120,target:{name:'MOLE'}},data:{revision:'r'},model_version:'m',
  conditions:{duration:120,full_flight_power:true,allow_scatterguns:false},
  activities:{combat:{roles:['Fighter'],goal:'fitted_combat'},stealth:{roles:[],goal:'catalogue'}},
  objectives:[{id:'catalogue'},{id:'fitted_combat',metric:'reference_medium_duration_dps'}],
  stealth:{ships:Object.fromEntries(ships.map(e=>[e.ship.id,e.stock_quiet]))}
});
const solo={who:'alone',activities:['combat']}, both={...solo,activities:['combat','stealth'],focus:'everything'};
const rank=(i,cap=null,a=solo)=>S.rank(i,{scope:'class',guided:true,role_first:true,max_auec:cap,search:{}},a);
const rows=r=>[...r.results,...r.remaining];
const ids=r=>rows(r).map(x=>x.ship.id);
const i=fixture([mk('A',2000,1000,200),mk('B',1500,750,100),mk('C',1000,600,300),mk('D',300,400,400)]);
assert.deepEqual(ids(rank(i)),['A','B','C','D']);
assert.deepEqual(ids(rank(i,750)),['B','C','D']);
assert.deepEqual(ids(rank(i,0)),[]);
assert.equal(rank(i,0).hidden_by_filters,4);
assert.equal(rank(i,750,{}).needs_preference,true);
assert.equal(rank(i,null,{focus:'everything'}).needs_preference,true);
const mixed=rank(i,null,both);
assert.deepEqual(ids(mixed),ids(rank(i,null,{...both,activities:['stealth','combat']})));
assert.deepEqual(ids(S.present(mixed,{},'stealth')),['B','A','C','D']);
assert.deepEqual(ids(S.present(mixed,{max_auec:750})),['B','C','D']);
for(const cap of [399,400,401,599,600,601,749,750,751,999,1000,1001]) {
  const filtered=rows(S.present(mixed,{max_auec:cap}));
  assert.deepEqual(filtered.map(x=>[x.ship.id,x.id,x.keys]),rows(mixed).filter(x=>x.market.auec<=cap).map(x=>[x.ship.id,x.id,x.keys]));
}
const evaluator=global.BuildRanking || require('../citizensolver/static/ranking');
const saved=evaluator.rank;
try {
  evaluator.rank=()=>{throw Error('Refiltering or changing jobs must reuse the measured rows');};
  assert.deepEqual(ids(S.present(mixed,{max_auec:600},'stealth')),['C','D']);
  assert.deepEqual(ids(S.present(mixed,{})),ids(mixed));
} finally {evaluator.rank=saved;}
const tied=fixture([mk('Y',1000,10,200),mk('X',1000,20,200),mk('Z',999,1,100)]);
assert.deepEqual(rows(rank(tied)).map(x=>[x.ship.id,x.rank]),[['X',1],['Y',1],['Z',3]]);
tied.ships.push(mk('W',100,50,500));
assert.deepEqual(ids(rank(tied)).slice(0,3),['X','Y','Z']);
const quote=i.market.ships.a;
quote.usd=200; quote.pledge_on_sale=false;
assert.deepEqual(ids(S.present(mixed,{max_usd:300})),[]);
quote.pledge_on_sale=true;
assert.deepEqual(ids(S.present(mixed,{max_usd:300})),['A']);
quote.pledge_on_sale=false;
assert.deepEqual(ids(S.present(mixed,{require_pledge:true})),[]);
quote.auec=null;
assert.deepEqual(ids(rank(i,1000)),['B','C','D']);
assert.deepEqual(ids(rank(i)),['A','B','C','D']);
const many=fixture(Array.from({length:65},(_,n)=>mk('S'+n,200-n,1000-n,200)));
const full=ids(rank(many));
assert.equal(full.length,65);
assert.deepEqual(ids(rank(many,940)),full.slice(60));
many.ships.reverse();
assert.deepEqual(ids(rank(many)),full);
for(const e of many.ships) e.roster_exclusions=['No recorded acquisition route','No recorded acquisition route'];
many.market.ships={};
assert.deepEqual(ids(rank(many)),full);
assert.deepEqual(ids(rank(many,4000)),[]);
many.ships[0].stock_quiet.swaps={port:'other'};
assert.ok(!ids(rank(many,null,both)).includes('S64'));
console.log('Guided Finder full-order, stock identity and price independence passed');
