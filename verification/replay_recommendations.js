'use strict';
// Feed the recorded UI answers to the same ranking entry point as the browser.
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const S=require('../citizensolver/static/session.js'), R=require('../citizensolver/static/ranking.js');
const read=file=>JSON.parse(fs.readFileSync(file,'utf8'));
const [, , root, mode]=process.argv, historical=mode==='historical', options=read(path.join(root,'options.json'));
assert.ok(historical || mode==='current', 'Choose historical or current recommendations');
const loadIndex=name=>({...R.decode(read(path.join(root,name))),market:options.market});
const exists=name=>fs.existsSync(path.join(root,name));
const cold=loadIndex('cold.json'), measured=exists('measured-cold.json');
const primary=measured ? loadIndex('measured-cold.json') : cold;
const indexes=exists('prepared.json') ? [primary,loadIndex('prepared.json'),loadIndex('stock.json')] : [primary];
const cards=report=>report.results.map(row=>[row.ship.id,S.label(row,report),S.reason(row,report).join(' ')]);
const names=report=>report.results.map(row=>S.shortName(row.ship.name)).join(' | ');
const pinnedPicks=[
  'Cutter | Syulen | Mustang Alpha',
  'Aurora Mk II | Syulen | Mustang Alpha',
  'Buccaneer | Aurora Mk II',
  'Constellation Mk IV Andromeda | Cutlass Black | Gladiator',
  'RAFT | Freelancer MAX | Freelancer',
  'Prospector | Golem',
  'Perseus | Polaris | Corsair',
  'Fortune | Vulture | Salvation',
  'M80 | Corsair | Talon',
  'Zeus Mk II ES | Cutter',
  'Asgard | Corsair | Cutter',
  'C8R Pisces Rescue | Cutlass Red',
  'M50 Interceptor | 350r | Mustang Gamma',
  'Constellation Mk IV Taurus | Freelancer MAX | Cutter',
  'Constellation Mk IV Taurus | Cutlass Black',
  'Hull C | Ironclad | Hermes',
  'MOLE',
];
const runs=fs.readFileSync(path.join(__dirname,'fit-for-purpose-runs-2026-11-20.md'),'utf8').split(/^### Player /m).slice(1);
assert.equal(runs.length,17);
let recommendations=0;
for(const [i, section] of runs.entries()) {
  const title=section.split('\n')[0].trim(), words=section.match(/^Answers: (.*)/m)[1].trim().replace(/\.$/,'').split(' · ');
  const answers={activities:[]}, base={search:{}};
  for(const word of words) {
    if(word.startsWith('Useful alone:')) answers.solo=word.endsWith('Yes')?'yes':'no';
    else if(word.includes('million')) base.max_auec=Number(word.match(/\d+/)[0])*1e6;
    else if(word.startsWith('$')) base.max_usd=Number(word.match(/\d+/)[0]);
    else if(word!=='Any budget') {
      const match=Object.entries(S.QUESTIONS).filter(([key])=>key!=='fight' || answers.activities.includes('combat')).flatMap(([key,[,opts]])=>opts.filter(([,label])=>label===word).map(([id])=>[key,id]));
      assert.equal(match.length,1,word);
      const [k,id]=match[0];
      if(k==='activities') answers.activities.push(id); else answers[k]=id;
    }
  }
  const start=performance.now();
  const combat=answers.activities.includes('combat');
  const pending=S.rank(cold,base,answers);
  assert.equal(Boolean(pending.fight_pending),combat,'cold fight status '+title);
  const withoutCombat=answers.activities.filter(activity=>activity!=='combat');
  if(combat && !withoutCombat.length) assert.equal(pending.results.length,0,'pending combat '+title);
  if(combat && withoutCombat.length) {
    assert.ok([...pending.results,...pending.remaining].every(row=>!row.activities.includes('combat')),'pending mixed results '+title);
  }
  const results=indexes.map(index=>S.rank(index,base,answers));
  const first=results[0];
  for(const [i, report] of results.entries()) {
    assert.equal(Boolean(report.fight_pending),combat && !measured,'fight status '+title);
    if(!report.fight_pending || withoutCombat.length) {
      assert.equal(report.data.revision,options.data.revision,title);
      assert.equal(report.market_downloaded_at,options.market.downloaded_at,title);
    }
    assert.equal(new Set(report.results.map(row=>row.ship.id)).size,report.results.length,title);
    for(const [limit,currency] of [['max_auec','auec'],['max_usd','usd']]) {
      if(base[limit]!=null) assert.ok(report.results.every(row=>row.market[currency]>0 && row.market[currency]<=base[limit]),title);
    }
    if(i) assert.deepEqual(cards(report),cards(first),(i===1?'cold/prepared ':'cold/export ')+title);
  }
  recommendations+=first.results.length;
  if(historical) assert.equal(names(first),pinnedPicks[i],'historical picks '+title);
  if(historical && title==='3') assert.ok(first.results.some(r=>r.ship.id==='DRAK_Cutlass_Black'));
  if(historical && title==='4') {
    for(const [budget,name,scu] of [[3e6,'Golem OX',64],[5e6,'Freelancer',66],[10e6,'RAFT',192]]) {
      const report=S.rank(indexes[0],{...base,max_auec:budget},answers);
      const cheaper=report.results.find(r=>S.label(r,report)==='A cheaper start');
      assert.equal(S.shortName(cheaper.ship.name),name);
      assert.equal(cheaper.ship.cargo,scu);
      assert.ok(cheaper.market.auec<=report.results[0].market.auec*.9);
      assert.equal(new Set(report.results.map(r=>r.ship.id)).size,report.results.length);
    }
  }
  if(historical && title==='14') {
    const rows=[...first.results,...first.remaining];
    const hauler=rows.find(r=>r.ship.id==='CRUS_Starlifter_C2');
    assert.ok(hauler && results[0].results.every(r=>r.ship.profile.seats>=3));
    console.log('C2 eligible:',hauler.ship.cargo,'SCU;',hauler.ship.profile.seats,'recorded seats.');
  }
  console.log(title,names(first) || (first.fight_pending?'Combat ratings pending':'No eligible ships'),
    ((performance.now()-start)/(indexes.length+1)).toFixed(1)+'ms');
}
assert.ok(recommendations,'No recommendations from the selected snapshot');
const mixed=S.rank(cold,{search:{}},{who:'alone',activities:['hauling','combat'],fight:'big'});
assert.ok(mixed.fight_pending && mixed.results.length,'Cold combat should still allow hauling picks');
assert.ok(mixed.results.every(row=>row.activities.length===1 && row.activities[0]==='hauling'));
if(!historical) {
  const budget=5e6;
  const hauling=S.rank(primary,{search:{},max_auec:budget},{who:'alone',length:'hour',activities:['hauling'],focus:'one_job'});
  assert.ok(hauling.results.length && hauling.results.every(row=>
    row.ship.cargo>0 && row.market.auec>0 && row.market.auec<=budget),'Solo hauling should offer ships with cargo under 5m aUEC');
  console.log('Solo hauling within 5m aUEC:',names(hauling));
  console.log('Current-patch recommendation smoke passed for',options.data.game_version);
  process.exit(0);
}
for(const index of indexes) {
  for(const [id,jobs] of [['DRAK_Corsair',3],['ORIG_400i',2],['CRUS_Starlifter_C2',1],['AEGS_Vanguard_Harbinger',1]]) {
    assert.equal(index.ships.find(row=>row.ship.id===id).ship.profile.jobs.gun,jobs,id);
  }
  const crew=S.rank(index,{search:{}},{who:'friend',solo:'no',activities:['combat'],fight:'players'});
  assert.equal(crew.results[0].ship.id,'RSI_Scorpius');
  const explorers=S.rank(index,{search:{},max_usd:350},{who:'friend',solo:'no',length:'evening',activities:['exploration']});
  assert.ok(explorers.results.some(r=>['RSI Constellation Mk IV Aquila','Origin 400i','Drake Corsair'].includes(r.ship.name)));
  assert.ok(explorers.results.every(r=>r.ship.profile.travel_seats>=2 && r.ship.profile.bunks>=2 && r.market.usd>0 && r.market.usd<=350));
  if(index===indexes[0]) console.log('Two aboard:', crew.results[0].ship.name, '| Evening voyage:', explorers.results.map(r=>r.ship.name).join(' | '));
}
const group=S.rank(indexes[0],{search:{}},{who:'group',people:4,solo:'no',activities:['combat'],fight:'big'});
const candidates=[...group.results,...group.remaining];
for(const id of ['RSI_Perseus','AEGS_Hammerhead_GS']) assert.ok(candidates.some(x=>x.ship.id===id),id);
assert.ok(group.results.every(x=>x.ship.profile.jobs.gun>=3));
console.log('Four aboard:',group.results.map(x=>S.shortName(x.ship.name)));
const bank=R.decode(read(path.join(root,'combat-index.json')));
for(const example of read(path.join(root,'comparisons.json'))) {
  const report=R.rank(bank,example.request);
  const key=example.request.ship, detail=read(path.join(root,key+'.json'));
  const build=R.hydrate(bank,report,{[key]:detail}).results[0];
  assert.equal(build.score,example.score); assert.equal(build.shopping.total,example.price);
  assert.deepEqual(build.equipment,example.equipment);assert.deepEqual(build.power.allocation,example.pips);
  const shared=R.replay(bank,detail,{ship:key,equipment:build.equipment,pips:build.power.allocation,duration:build.scenario.duration_seconds,
    mounts:build.mounts,revision:bank.data.revision,model_version:bank.model_version,fight_ports:build.fight_ports,combat:example.request.combat});
  assert.equal(shared.combat_outcome.score,example.score);assert.equal(shared.shopping.total,example.price);
  const html=require('../citizensolver/static/ship-ui.js').cardHTML(build,0,report,'');
  if(key==='RSI_Scorpius') {
    assert.match(html,/With 2 aboard, it wins 47 of 54 duels, up from 42 with its standard parts\. Alone, it wins 36 of 54 duels, up from 30/);
    assert.equal(shared.combat_outcome.alone.wins,36);
  }
  if(key==='AEGS_Gladius') assert.match(html,/Wins 26 of 54 duels, up from 22/);
  if(key==='AEGS_Hammerhead_GS') {
    assert.match(html,/standard guns can&#39;t finish the bounty against a Redeemer\. With these parts it finishes in about \d+ seconds/);
    assert.doesNotMatch(html,/faster than with/);
  }
  if(key==='DRAK_Buccaneer') {
    assert.match(html,/Wins 46 of 54 duels, up from 31 with its standard parts\./);
    const onlyOld={...bank,ships:[{...bank.ships.find(s=>s.ship.id===key),candidates:[read(path.join(root,'old-offer.json'))]}]};
    assert.equal(R.rank(onlyOld,example.request).results.length,0,'A losing offer must be declined even with no other qualifying upgrade');
  }
  console.log('Live/static exact fit:',key,build.score,build.shopping.total);
}

