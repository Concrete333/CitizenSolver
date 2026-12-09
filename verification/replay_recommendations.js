'use strict';
// Feed the recorded UI answers to the same ranking entry point as the browser.
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const S=require('../citizensolver/static/session.js'), R=require('../citizensolver/static/ranking.js');
const read=file=>JSON.parse(fs.readFileSync(file,'utf8'));
const root=process.argv[2], options=read(path.join(root,'options.json'));
const indexes=['cold.json','prepared.json','stock.json'].map(name=>({...R.decode(read(path.join(root,name))),market:options.market}));
const runs=fs.readFileSync(path.join(__dirname,'fit-for-purpose-runs-2026-11-20.md'),'utf8').split(/^### Player /m).slice(1);
assert.equal(runs.length,17);
for(const section of runs) {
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
  const results=indexes.map(index=>S.rank(index,base,answers));
  const cards=r=>r.results.map(x=>[x.ship.id,S.label(x,r),S.reason(x,r).join(' ')]);
  assert.deepEqual(cards(results[0]),cards(results[1]),'cold/prepared '+title);
  assert.deepEqual(cards(results[1]),cards(results[2]),'prepared/export '+title);
  if(title==='3') assert.ok(results[0].results.some(r=>r.ship.id==='DRAK_Cutlass_Black'));
  if(title==='4') {
    for(const [budget,name,scu] of [[3e6,'Golem OX',64],[5e6,'Freelancer',66],[10e6,'RAFT',192]]) {
      const report=S.rank(indexes[0],{...base,max_auec:budget},answers);
      const cheaper=report.results.find(r=>S.label(r,report)==='A cheaper start');
      assert.equal(S.shortName(cheaper.ship.name),name);
      assert.equal(cheaper.ship.cargo,scu);
      assert.ok(cheaper.market.auec<=report.results[0].market.auec*.9);
      assert.equal(new Set(report.results.map(r=>r.ship.id)).size,report.results.length);
    }
  }
  if(title==='14') {
    const rows=[...results[0].results,...results[0].remaining];
    const hauler=rows.find(r=>r.ship.id==='CRUS_Starlifter_C2');
    assert.ok(hauler && results[0].results.every(r=>r.ship.profile.seats>=3));
    console.log('C2 eligible:',hauler.ship.cargo,'SCU;',hauler.ship.profile.seats,'recorded seats.');
  }
  console.log(title,results[0].results.map(x=>S.shortName(x.ship.name)).join(' | '),((performance.now()-start)/3).toFixed(1)+'ms');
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

