'use strict';
// Replay the actual Finder client without refreshing its inputs. Diagnostics count cases, not players.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const S = require('../citizensolver/static/session.js');
const R = require('../citizensolver/static/ranking.js');
const UI = require('../citizensolver/static/ship-ui.js');
const [url, folder] = process.argv.slice(2);
const base = {scope:'class', guided:true, role_first:true, search:{}};
const solo = {who:'alone'}, duo = {who:'friend'}, four = {who:'group', people:4, solo:'yes'};
const cases = {
  New: [solo, ['general'], 'everything', 2e6],
  Bounty: [solo, ['combat'], null, 5e6],
  Duo: [duo, ['combat'], null, 5e6],
  Mining: [solo, ['mining'], 'one_job'],
  Salvage: [{...duo,solo:'yes'}, ['salvage']],
  Trade: [solo, ['hauling'], null, 5e6],
  Explore: [solo, ['exploration'], 'one_job'],
  Carry: [{companion:['small_vehicle','snub']}, []],
  PvP: [solo, ['combat'], 'one_job'],
  Quiet: [solo, ['combat','stealth'], 'everything'],
  Group: [four, ['combat']],
  Forward: [solo, ['combat','hauling'], 'everything', 5e6],
  Reverse: [solo, ['hauling','combat'], 'everything', 5e6],
  Specialist: [solo, ['combat','hauling'], 'one_job', 5e6],
  Living: [solo, ['hauling','exploration'], 'everything', 5e6],
  Pledge: [solo, ['hauling'], null, null, 300],
  Racer: [four, ['racing']],
  MineCrew: [four, ['mining']],
  Ride: [{...four,jobs:'passengers'}, ['mining']],
  Load: [{companion:['large_vehicle','larger_ship']}, []],
  Bedding: [solo, ['exploration','stealth'], 'everything'],
  HaulDuo: [duo, ['hauling'], null, 2e6],
  TwoTools: [solo, ['mining','salvage'], 'everything'],
};
const id = row => row.ship.id;
const all = r => r.results.concat(r.remaining);
const lead = r => r.results[0]?.ship.id;
const jobs = S.CHOICES.map(([k])=>k).filter(k=>k!=='stealth');
const pairs = jobs.flatMap((x,i)=>jobs.slice(i+1).map(y=>[x,y]));
const sets = [[], ...jobs.map(x=>[x]), ...pairs].flatMap(a=>[a,[...a,'stealth']]);
const categories = S.QUESTIONS.companion[1].map(([k])=>k);
const loads = Array.from({length:2**categories.length-1},(_,n)=>categories.filter((_,i)=>(n+1)&(1<<i)));
const named = (index,[crew,activities,focus,max_auec,max_usd]) =>
  S.rank(index,{...base,max_auec,max_usd},{...crew,activities,focus});
function describe(r) {
  return {qualified:r.ships_qualified, complete:all(r).filter(x=>r.session.activities.every(k=>x.activities.includes(k))).length,
    cards:r.results.map(x=>({ship:x.ship.name, label:S.label(x,r), auec:x.market.auec, usd:x.market.usd,
      onSale:x.market.pledge_on_sale, matches:x.activities, rank:x.category_fit, guns:x.combat_fit?.fitted_combat.guns,
      gunners:x.combat_fit?.fitted_combat.gunners, dps:x.combat_fit?.score, quietParts:x.quiet?.parts,
      reason:S.reason(x,r).join(' ')}))};
}
function carry(index) {
  const matches = {}, singles = {};
  for(const companion of loads) {
    const r = S.rank(index,base,{companion});
    for(const {ship} of all(r)) {
      const items=S.matchCarry(ship,companion);
      assert.ok(items.length && companion.every(k=>items.some(f=>f.categories.includes(k))));
      if(companion.length>1) {
        assert.equal(new Set(items).size,companion.length);
        assert.ok(ship.profile.fits_together.some(load=>items.every(f=>load.items.includes(f.what))));
      }
    }
    if(companion.length===1) singles[companion[0]]=r.ships_qualified;
    else if(r.results.length) matches[companion.join('+')]=all(r).map(id);
  }
  return {singles, combinations:Object.keys(matches).length, matches};
}
function coverage(index) {
  const entries = index.ships.filter(e=>e.quantum_drive && !e.roster_exclusions[0]);
  const profiles = entries.map(e=>e.ship.profile);
  const role = a=>S.rank(index,base,{...solo, activities:[a]});
  return {eligible:entries.length, loads:profiles.reduce((n,p)=>n+(p.fits_together?.length||0),0),
    carry:carry(index), byActivity:Object.fromEntries([...jobs,'stealth'].map(a=>{
      const r=role(a);
      return [a,[r.ships_qualified, lead(r), all(r).filter(f=>!f.market.auec).length]];
    }))};
}
function stress(index) {
  const counts = {calls:0,empty:0,rows:0,shortlist:0};
  const warnings = {}, examples = {}, winners = {}, cheapest = {};
  function flag(key,r) {
    warnings[key]=(warnings[key]||0)+1;
    examples[key]??={...r.session, ships:r.results.map(id)};
  }
  function run(answers,filters={}) {
    const r=S.rank(index,{...base,...filters},answers), rows=all(r);
    counts.calls++; counts.rows+=rows.length; counts.shortlist+=r.results.length;
    if(!rows.length) counts.empty++;
    assert.equal(rows.length,r.ships_qualified);
    assert.equal(new Set(rows.map(id)).size,rows.length);
    assert.ok(r.results.length<=3 && (!rows.length || r.results.length));
    for(const x of rows) {
      for(const k of ['auec','usd']) if(filters['max_'+k]!=null)
        assert.ok(x.market[k]>0 && x.market[k]<=filters['max_'+k], id(x));
      if(filters.require_ingame) assert.equal(x.market.in_game_listing,true);
      if(r.session.companion.length) {
        const items=x.carry_match ?? S.matchCarry(x.ship,r.session.companion);
        assert.ok(r.session.companion.every(k=>items.some(f=>f.categories.includes(k) && f.fits!==false)));
        if(r.session.companion.length>1) {
          assert.equal(new Set(items).size,r.session.companion.length);
          assert.ok(x.ship.profile.fits_together.some(load=>items.every(f=>load.items.includes(f.what))));
        }
      }
      if(x.combat_fit) assert.ok(x.combat_fit.score>0 && x.combat_fit.fitted_combat.gunners<=2);
    }
    const a=r.session, first=r.results[0];
    if(!first) return r;
    if(filters.max_usd) counts.nonEmptyDollarSearches=(counts.nonEmptyDollarSearches||0)+1;
    const cheaper=r.results.find(x=>S.label(x,r)==='A cheaper start');
    if(cheaper) {
      const k=filters.max_usd?'usd':'auec';
      assert.ok(cheaper.market[k]>0 && cheaper.market[k]<=first.market[k]*.9);
      cheapest.labels=(cheapest.labels||0)+1;
      if(rows.some(x=>x.market[k]>0 && x.market[k]<cheaper.market[k] &&
        cheaper.activities.every(a=>x.activities.includes(a)))) cheapest.lowerSameRoles=(cheapest.lowerSameRoles||0)+1;
    }
    if(a.focus==='everything' && first.activities.length<a.activities.length) {
      flag('partialLead',r);
      if(a.activities.some(k=>!r.results.some(x=>x.activities.includes(k)) && rows.some(x=>x.activities.includes(k))))
        flag('achievableChoiceAbsentFromCards',r);
    }
    if(filters.max_usd && r.results.some(x=>x.market.pledge_on_sale===false)) flag('offSaleCard',r);
    for(const x of r.results) {
      const p=x.ship.profile;
      if(a.who==='group' && a.people && p.seats<a.people && x.ship.crew<a.people && x===first)
        flag('bothCapacityFieldsBelowGroup',r);
    }
    return r;
  }
  const crews=[{},solo,duo,{...duo,solo:'yes'},{...duo,solo:'no'},{...duo,jobs:'passengers'},
    {who:'group'},{who:'group',people:3,solo:'no'},four,{...four,jobs:'passengers'},
    {who:'group',people:8},{who:'group',people:30}];
  const order={tests:0, changed:0, nonStealth:0, changedNonStealth:0, fullBoth:0, changedFull:0,
    noSharedHull:0, percentileChanges:0};
  for(const crew of crews) for(const activities of sets) for(const focus of [null,'everything','one_job']) {
    const r=run({...crew,activities,focus});
    if(crew===solo && focus==='everything' && lead(r))
      (winners[lead(r)]??=[]).push(activities.join('+') || 'no activity');
    if(focus!=='everything' || activities.length<2) continue;
    const q=run({...crew,activities:activities.toReversed(),focus});
    assert.deepEqual(all(r).map(id).sort(),all(q).map(id).sort());
    // Diagnostic only. Reuse Finder's existing category strengths with canonical tie breaking.
    function common(report) {
      const keys=activities.toSorted();
      const scores=x=>keys.map(k=>x.category_fit[k].strength);
      const sum=x=>scores(x).reduce((a,b)=>a+b,0);
      return all(report).filter(x=>keys.every(k=>x.category_fit[k])).sort((a,b)=>
        sum(b)-sum(a) || Math.min(...scores(b))-Math.min(...scores(a)) || id(a).localeCompare(id(b)))[0];
    }
    const left=common(r), right=common(q);
    if(!left && !right) order.noSharedHull++;
    if(left?.ship.id!==right?.ship.id) order.percentileChanges++;
    const changed=lead(r)!==lead(q);
    order.tests++; order.changed+=Number(changed);
    if(!activities.includes('stealth')) {order.nonStealth++; order.changedNonStealth+=Number(changed);}
    if(r.results[0]?.activities.length===activities.length && q.results[0]?.activities.length===activities.length) {
      order.fullBoth++; order.changedFull+=Number(changed);
    }
  }
  const gridCalls=counts.calls;
  for(const activities of sets) for(const cap of [500000,2e6,5e6,1e7,45,100,300])
    run({...solo,activities,focus:'everything'},cap<500000?{max_usd:cap}:{max_auec:cap});
  for(const companion of loads) for(const activities of [[],['mining','salvage'],['combat','stealth']])
    run({...solo,activities,companion});
  for(const activities of sets) run({...duo,activities},{require_ingame:true});
  // Tight budget, exact minimum, and the immediately adjacent values for each single activity.
  let boundaries=0;
  for(const a of [...jobs,'stealth']) for(const k of ['auec','usd']) {
    const answers={...solo,activities:[a]}, price=x=>x.market[k];
    const min=Math.min(...all(run(answers)).map(price).filter(n=>n>0));
    if(!Number.isFinite(min)) continue;
    for(const cap of [0,min-1,min,min+1]) {
      const r=run(answers,{['max_'+k]:cap});
      assert.equal(!!r.results.length,cap>=min);
      if(cap<min) assert.equal(r.suggestion?.amount,min);
      boundaries++;
    }
  }
  assert.equal(S.rank(index,base,{}).needs_preference,true);
  assert.throws(()=>S.rank(index,{...base,max_auec:-1},solo),/nonnegative/);
  assert.deepEqual(S.normal({...solo,people:4,solo:'yes',activities:['bad','mining','mining','general','combat','stealth']}),
    {who:'alone',solo:null,activities:['mining','general','stealth'],focus:null,companion:[]});
  return {counts, crews:crews.length, sets:sets.length, gridCalls, boundaries, order, warnings, examples, cheapest, winners};
}
function decisionChecks(index, scenarios) {
  // Illustrative player requirements in physical units. These do not alter a score.
  const usable=all(scenarios.Forward).filter(x=>x.combat_fit && x.activities.includes('hauling'));
  const cargo=usable.filter(x=>x.ship.cargo>=64).map(x=>({ship:id(x),scu:x.ship.cargo,price:x.market.auec,
    dps:x.combat_fit.score,claim:x.ship.profile.claim?.minutes,shields:x.combat_fit.metrics.shield_hp}));
  const travel=all(scenarios.Explore).filter(({ship:s})=>s.profile.bunks>0 && s.cargo>=2 && s.profile.quantum_range_km>=1e8)
    .map(x=>({ship:id(x),price:x.market.auec,range:x.ship.profile.quantum_range_km})).filter(x=>x.price>0)
    .sort((a,b)=>a.price-b.price);
  const sensitivity=[4535999,4536000].map(cap=>{
    const r=named(index,[solo,['combat','stealth'],'everything',cap]);
    const sample=all(r).filter(x=>['RSI Meteor','Aegis Sabre','Kruger L-22 Alpha Wolf'].includes(x.ship.name));
    return {cap,lead:lead(r),rows:sample.map(x=>({ship:id(x),price:x.market.auec,dps:x.combat_fit?.score,
      ranges:x.quiet?.ranges_m, ranks:x.category_fit}))};
  });
  return {dual:usable.length,cargo,quick:cargo.filter(x=>x.claim<=10),large:cargo.filter(x=>x.scu>=100),
    travel,sensitivity};
}
async function rearm(report) {
  // Switching an opened quiet fit back to normal keeps its parts. Compare that fit to the card.
  const results={};
  for(const row of all(report).filter(r=>r.combat_fit && r.quiet)) {
    const response=await fetch(url+'/api/evaluate',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ship:id(row),swaps:row.quiet.swaps,profile:'damage',full_flight_power:true,duration:120})});
    const b=await response.json();
    if(!response.ok) {
      assert.equal(response.status,400);
      results[id(row)]={error:b.error};
      continue;
    }
    assert.deepEqual(b.swaps,row.quiet.swaps);
    results[id(row)]={feasible:b.feasible, violations:b.violations, parts:b.shopping.total,
      cardShield:row.combat_fit.metrics.shield_hp, armedShield:b.metrics.shield_hp,
      cardDps:row.combat_fit.score, armedDps:b.metrics.reference_medium_duration_dps};
  }
  return results;
}
async function main() {
  const read=async route=>{
    const response=await fetch(url+'/'+route+'.json');
    assert.equal(response.status,200);
    return response.json();
  };
  const opts=await read('options'), index=R.decode(await read('stock'));
  index.market=opts.market;
  index.stealth=await read('stealth');
  assert.equal(index.stealth.equipment_date,opts.equipment.downloaded_at);
  assert.equal(index.market_downloaded_at,opts.market.downloaded_at);
  for(const doc of [opts,index.stealth]) {
    assert.equal(doc.model_version,index.model_version);
    assert.equal((doc.data||doc).revision,index.data.revision);
  }
  const source=JSON.parse(fs.readFileSync(path.join(folder,'source.json')));
  const failures=[];
  const check=(ok,issue)=>{if(!ok) failures.push(issue);};
  const scenarios=Object.fromEntries(Object.entries(cases).map(([k,p])=>[k,named(index,p)]));
  let browser;
  if(process.argv.includes('--browser')) {
    const journeys=require('./audit_finder_browser.js');
    const forms={};
    for(const [k,r] of Object.entries(scenarios))
      forms[k]={session:r.session,request:r.request,results:r.results.map(x=>({title:S.shortName(x.ship.name)}))};
    browser=await journeys(url,forms,check);
  }
  const audit={game:index.data.game_version, revision:index.data.revision, model:index.model_version,
    market:index.market_downloaded_at, equipment:index.stealth.equipment_date, source,
    active:coverage(index), matrix:stress(index), scenarios:{}, browser, rearmed:await rearm(scenarios.Quiet),
    decisions:decisionChecks(index,scenarios)};
  const controlPath=path.join(folder,'control.json');
  if(fs.existsSync(controlPath)) {
    const control=R.decode(JSON.parse(fs.readFileSync(controlPath)));
    control.market=index.market;
    control.stealth=index.stealth; // identical quiet results held fixed, not a fresh stealth benchmark
    audit.control={revision:control.data.revision,...coverage(control)};
    audit.control.scenarios={};
    for(const key of ['Load','Carry','TwoTools','New','Group'])
      audit.control.scenarios[key]=describe(named(control,cases[key]));
    check(JSON.stringify(audit.active.carry)===JSON.stringify(audit.control.carry),'F1 combined loads lost on name change');
  }
  for(const [key,r] of Object.entries(scenarios)) audit.scenarios[key]=describe(r);
  const sc=audit.scenarios, first=key=>sc[key].cards[0];
  check(first('Forward')?.ship===first('Reverse')?.ship,'F2 combined winner depends on click order');
  check(!sc.Specialist.cards.some(c=>c.label==='Best for moving cargo' && c.rank.hauling.rank>1),
    'F2 lower-ranked cargo specialist');
  check(!sc.Pledge.cards.some(c=>c.onSale===false),'F3 off-sale pledge offered');
  check(!sc.Racer.cards.some(c=>c.ship==='Origin M50 Interceptor'),'F4 four aboard a single-seater');
  check(sc.Ride.qualified>=sc.MineCrew.qualified,'F4 permitting passengers removes mining options');
  check(!sc.Bedding.cards.some(c=>c.ship==='Anvil Terrapin' && c.reason.includes('three bunks')),
    'F5 Terrapin bed accessories counted as bunks');
  const working=S.rank(index,base,{...duo,activities:['combat']});
  audit.passengerConflicts=all(working).filter(row=>{
    const card=UI.sessionCardHTML(row,0,working,index.activities);
    return row.fitted_combat.gunners && /ride along/.test(card);
  }).map(id);
  check(!audit.passengerConflicts.length,'F6 active gunner described as passenger');
  console.log(JSON.stringify({...audit,failures},null,2));
  if(failures.length && process.argv.includes('--strict')) process.exitCode=1;
}
main().catch(error=>{console.error(error); process.exitCode=1;});
