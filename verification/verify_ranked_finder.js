'use strict';
const assert=require('node:assert/strict');
const path=require('node:path');
const [url,root]=process.argv.slice(2);
const before=process.argv.includes('--before');
const R=require(path.join(root,'citizensolver/static/ranking.js'));
const S=require(path.join(root,'citizensolver/static/session.js'));
const all=r=>r.results.concat(r.remaining);
const ids=r=>all(r).map(x=>x.ship.id);
const base={scope:'class', guided:true, role_first:true, search:{}};
const scenarios={
  trader:{who:'alone',activities:['hauling']}, mining:{who:'alone',activities:['mining']},
  crew:{who:'group',people:4,activities:['mining']}, racing:{who:'group',people:4,activities:['racing']},
  duo:{who:'friend',activities:['combat']}, solo:{who:'alone',activities:['combat']},
  quiet:{who:'alone',activities:['combat','stealth'],focus:'everything'},
  cargo:{who:'alone',activities:['combat','hauling'],focus:'everything'},
  living:{who:'alone',activities:['hauling','exploration'],focus:'everything'},
  overnight:{who:'alone',activities:['exploration']}, salvage:{who:'friend',solo:'yes',activities:['salvage']},
  carrier:{companion:['small_vehicle','snub']}, daily:{who:'alone',activities:['general']},
  ground:{who:'alone',activities:['ground']}, rescue:{who:'alone',activities:['medical']},
};
async function measure(report) {
  const {chromium}=require('playwright');
  const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',r=>r.request().url().startsWith(url+'/')?r.continue():r.abort());
  page.setDefaultTimeout(12000);
  try {
    await page.goto(url);
    await page.waitForSelector('#solve:enabled');
    const timings=await page.evaluate(async()=>{
      const results={};
      async function timed(name,action,n=1) {
        const samples=[];
        for(let i=0;i<n;i++) {
          const start=performance.now();
          await action(i);
          document.getElementById('results').getBoundingClientRect();
          samples.push(performance.now()-start);
        }
        results[name]=samples;
      }
      const solve=()=>submit({preventDefault(){}},false);
      answers={who:'alone',activities:['hauling']}; showAnswers();
      await timed('firstList',solve);
      await timed('repeatList',solve,10);
      await timed('filter',async i=>{
        if(document.getElementById('ship-price-limit')) {
          const field=document.getElementById('ship-price-limit');
          field.value=i%2?'':'5000000';
          field.dispatchEvent(new Event('input',{bubbles:true}));
        } else {
          document.getElementById('budget-band').value=i%2?'':'5000000';
          await solve();
        }
      },10);
      results.stockBytes=performance.getEntriesByType('resource').filter(x=>x.name.endsWith('/stock.json')).map(x=>x.encodedBodySize);
      return results;
    });
    assert.ok(await page.locator('.ship-card').count());
    const first=page.locator('[data-upgrade="0"]');
    const start=performance.now();
    await first.click();
    await page.waitForSelector('#solve:enabled');
    await page.waitForSelector('#selected-fit:not([hidden])');
    timings.openSelected=performance.now()-start;
    await page.locator('#ship').selectOption('DRAK_Cutlass_Black');
    await page.locator('#goal').selectOption('shields');
    await page.locator('#equipment-mode').selectOption('shop');
    const quick=performance.now();
    await page.locator('#solve').click();
    await page.waitForSelector('.fit-card');
    timings.quickShield=performance.now()-quick;
    report.browser={timings,errors,version:browser.version()};
    if(!before) await interactions(page,report);
    assert.deepEqual(errors,[]);
  } finally {await browser.close();}
}
function matrix(index) {
  const crews=[{}, {who:'alone'},{who:'friend'},{who:'friend',solo:'yes'},{who:'friend',solo:'no'},
    {who:'friend',jobs:'passengers'},{who:'group'},{who:'group',people:3,solo:'no'},
    {who:'group',people:4,solo:'yes'},{who:'group',people:4,solo:'yes',jobs:'passengers'},
    {who:'group',people:8},{who:'group',people:30}];
  const jobs=S.CHOICES.map(([k])=>k).filter(k=>k!=='stealth');
  const sets=[[],...jobs.map(k=>[k]),...jobs.flatMap((k,i)=>jobs.slice(i+1).map(j=>[k,j]))].flatMap(v=>[v,v.concat('stealth')]);
  const tally={requests:0,reversals:0,filtered:0,combinedLoads:0,estimatedLoads:0,separatePairs:0};
  const sig=r=>all(r).map(x=>[x.ship.id,x.id,x.rank_by,x.combat_fit?.fitted_combat.gunners,x.keys,S.reason(x,r)]);
  for(const crew of crews) for(const activities of sets) for(const focus of [null,'everything','one_job']) {
    const a={...crew,activities,focus}, r=S.rank(index,base,a);
    tally.requests++;
    assert.equal(new Set(ids(r)).size,r.ships_qualified);
    for(const row of all(r)) {
      assert.ok(row.activities.every(k=>row.keys[k]));
      assert.ok(row.rank>0);
      if(crew.people) assert.ok(row.ship.profile.crew_places>=crew.people);
      if(row.quiet) assert.deepEqual(row.quiet.swaps,{});
      if(row.combat_fit) assert.ok(!row.combat_fit.changed_items.length);
    }
    if(activities.length>1 && focus==='everything') {
      const reversed=S.rank(index,base,{...a,activities:activities.toReversed()});
      assert.deepEqual(sig(r),sig(reversed));
      assert.deepEqual(r.skipped,reversed.skipped);
      tally.reversals++;
    }
    if(crew.who!=='alone' || focus!=='everything') continue;
    for(const [currency,cap] of [['auec',0],['auec',5e5],['auec',2e6],['auec',5e6],['usd',45],['usd',300]]) {
      const limit={['max_'+currency]:cap};
      const expected=sig(r).filter((_,i)=>{
        const m=all(r)[i].market;
        return m[currency]>0 && m[currency]<=cap && (currency==='usd'?m.pledge_on_sale:m.in_game_listing);
      });
      assert.deepEqual(sig(S.present(r,limit)),expected);
      assert.deepEqual(sig(S.rank(index,{...base,...limit},a)),expected);
      tally.filtered++;
    }
  }
  const carry=S.QUESTIONS.companion[1].map(([k])=>k);
  for(let mask=1;mask<2**carry.length;mask++) {
    const companion=carry.filter((_,i)=>mask&(1<<i)), r=S.rank(index,base,{companion});
    const rows=all(r);
    const signature=report=>all(report).map(x=>[x.ship.id,x.carry_confidence,x.rank]);
    assert.deepEqual(signature(r),signature(S.rank(index,base,{companion:[...companion].reverse()})));
    const tiers=['confirmed','likely','possible'];
    let previous=0;
    for(const row of rows) {
      const tier=tiers.indexOf(row.carry_confidence);
      assert.ok(tier>=previous);
      previous=tier;
      const items=row.carry_match;
      if(companion.length>1) assert.equal(new Set(items.map(item=>item.what)).size,companion.length);
      if(row.carry_confidence==='confirmed') {
        assert.deepEqual(items,S.matchCarry(row.ship,companion));
        if(companion.length>1)
          assert.ok(row.ship.profile.fits_together.some(load=>items.every(item=>load.items.includes(item.what))));
      } else {
        assert.deepEqual(S.matchCarry(row.ship,companion),[]);
        if(row.carry_confidence==='possible') {
          assert.equal(companion.length,2);
          assert.ok(items.every(item=>S.fitsAboard(row.ship).includes(item)));
          assert.ok(companion.every(choice=>items.some(item=>item.categories.includes(choice))));
        } else {
          assert.deepEqual(items.map(f=>f.category).sort(),[...companion].sort());
          for(const bay of new Set(items.map(f=>f.bay))) {
            assert.ok(row.ship.profile.carry_bays.includes(bay));
            const group=items.filter(f=>f.bay===bay);
            for(const {size_m:[l,w,h]} of group)
              assert.ok(l<bay.size_m[0] && w<Math.min(bay.size_m[1],bay.door_m[0]) && h<Math.min(bay.size_m[2],bay.door_m[1]));
            assert.ok([0,1].some(axis=>group.reduce((n,f)=>n+f.size_m[axis],0)<bay.size_m[axis]));
          }
        }
      }
    }
    if(companion.length<2) continue;
    if(rows.some(row=>row.carry_confidence==='confirmed')) tally.combinedLoads++;
    if(rows.some(row=>row.carry_confidence==='likely')) tally.estimatedLoads++;
    if(rows.some(row=>row.carry_confidence==='possible')) tally.separatePairs++;
  }
  assert.ok(tally.estimatedLoads>0 && tally.separatePairs>0);
  assert.equal(tally.reversals,972);
  const rank=(name,opts={})=>S.rank(index,{...base,...opts},scenarios[name]);
  const low=rank('quiet',{max_auec:4535999}), high=rank('quiet',{max_auec:4536000});
  const wolf='KRIG_L22_AlphaWolf';
  assert.ok(ids(high).includes(wolf) && !ids(low).includes(wolf));
  assert.deepEqual(ids(low),ids(high).filter(id=>id!==wolf));
  for(const key of ['RSI_Meteor','AEGS_Sabre']) assert.ok(ids(high).includes(key));
  assert.ok(ids(rank('crew')).includes('ARGO_MOLE'));
  assert.ok(!ids(rank('racing')).includes('ORIG_m50'));
  assert.ok(ids(rank('living')).includes('MISC_Freelancer_DUR'));
  assert.equal(tally.combinedLoads,32);
  assert.ok(ids(rank('carrier')).includes('ANVL_Liberator'));
  const crates=n=>ids(S.rank(index,base,{who:'alone',activities:['hauling'],load:64,crate:n}));
  assert.ok(crates(1).includes('MISC_Freelancer'));
  assert.ok(!crates(32).includes('MISC_Freelancer'));
  assert.ok(!crates(1).includes('MISC_Hull_C'));
  assert.ok(crates(32).includes('CRUS_Spirit_C1'));
  const original=index.market;
  index.market={ships:{}};
  try {
    assert.deepEqual(sig(rank('quiet')),sig(S.present(high,{})));
    assert.deepEqual(ids(rank('quiet',{max_auec:999999999})),[]);
  } finally {index.market=original;}
  return tally;
}

async function interactions(page,report) {
  const el=s=>page.locator(s), click=s=>el(s).click();
  const pick=(group,val)=>click('[data-answer="'+group+'"][data-value="'+val+'"]');
  const form=async (who,...goals)=>{
    await click('#start-again'); await pick('who',who);
    for(const goal of goals) await pick('activities',goal);
    await click('#solve'); await page.waitForSelector('#solve:enabled');
  };
  const names=()=>el('.ship-card h3').allTextContents();
  await click('#guided-view');
  await form('alone','combat','stealth');
  const limit=el('#ship-price-limit');
  assert.equal(await el('#rank-by').inputValue(),'combat');
  await limit.fill('4535999');
  const first=await names();
  await limit.fill('4536000');
  assert.deepEqual(await names(),first);
  await el('#rank-by').selectOption('stealth');
  assert.notDeepEqual(await names(),first);
  await limit.fill('0');
  assert.match(await el('#results').innerText(),/No ships match these filters/);
  await click('#clear-ship-filters');
  await click('.remaining-ships button');
  const expanded=await names();
  assert.ok(expanded.length>50);
  await limit.fill('5000000');
  assert.ok((await names()).length>3);
  const card=el('.ship-card').nth(3), name=await card.locator('h3').innerText();
  await card.locator('[data-compare-ship]').click();
  assert.ok((await el('#ship-comparison').innerText()).includes(name));
  await click('#clear-ship-comparison');
  await card.locator('[data-upgrade]').click();
  await page.waitForSelector('#solve:enabled');
  await page.waitForSelector('#selected-fit:not([hidden])');
  assert.ok((await el('#selected-fit h3').first().innerText()).includes(name));
  await click('#guided-view');
  await form('alone','combat','stealth');
  await click('.remaining-ships button');
  const mx=el('.ship-card').filter({has:page.getByRole('heading',{name:'Guardian MX',exact:true})});
  await mx.locator('[data-upgrade]').click();
  await page.waitForSelector('#solve:enabled');
  const state=()=>page.evaluate(()=>[chosenBuild.ship.id,chosenBuild.equipment,chosenBuild.power.allocation,chosenBuild.metrics.reference_medium_duration_dps]);
  const armed=await state();
  assert.equal(armed[0],'MRAI_Guardian_MX');
  assert.ok(armed[3]>0);
  const mode=el('[data-editor-action="stealth-mode"]');
  await mode.click();await page.waitForSelector('#solve:enabled');
  const quiet=await state();
  assert.deepEqual(quiet[1],armed[1]);
  assert.equal(quiet[2].weapons,0,await el('#power-status').innerText());
  await mode.click();await page.waitForSelector('#solve:enabled');
  assert.deepEqual(await state(),armed);
  await click('[data-editor-action="quiet-upgrade"]');
  await page.waitForSelector('#solve:enabled');
  const preview=el('#power-status');
  assert.match(await preview.innerText(),/no verified armed result/i);
  assert.deepEqual(await state(),armed);
  await preview.getByRole('button',{name:'Open optional quiet fit'}).click();
  await page.waitForSelector('#solve:enabled');
  assert.notDeepEqual((await state())[1],armed[1]);
  assert.equal((await state())[2].weapons,0);
  await click('#guided-view');
  await form('friend','combat');
  const freelancer=el('.ship-card').filter({has:page.getByRole('heading',{name:'Freelancer',exact:true})});
  const compare=async()=>{
    if(!await freelancer.count()) await click('.remaining-ships button');
    await freelancer.locator('[data-compare-ship]').click();
    return el('#ship-comparison tr').filter({hasText:'Guns firing'}).locator('td').first().innerText();
  };
  assert.equal(await compare(),'6');
  await pick('who','alone');
  assert.equal(await compare(),'4');
  await click('#clear-ship-comparison');
  await form('alone','stealth');
  await click('[data-upgrade="0"]');
  await page.waitForSelector('#solve:enabled');
  await page.waitForSelector('#selected-fit:not([hidden])');
  assert.equal(await el('[data-editor-action="stealth-mode"]').getAttribute('aria-checked'),'true',await el('#search-status').innerText());
  await click('#guided-view');
  await page.setViewportSize({width:390,height:844});
  await form('alone','hauling','combat');
  await el('#ship-load').fill('100');
  await el('#ship-crate').selectOption('32');
  assert.equal(await el('#ship-crate').inputValue(),'32');
  await el('#rank-by').selectOption('hauling');
  assert.equal(await el('#ship-load').inputValue(),'100');
  await page.waitForSelector('.ship-card');
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await limit.focus();
  await page.keyboard.press('Tab');
  assert.ok(await el('#ship-currency').evaluate(e=>document.activeElement===e));
  report.browser.expanded=expanded.length;
  report.browser.selected=name;
}

async function staticBrowser() {
  const {chromium}=require('playwright');
  const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  try {
    const page=await browser.newPage({viewport:{width:390,height:844}});
    const errors=[], requests=[];
    page.setDefaultTimeout(9000);
    page.on('pageerror',e=>errors.push(e.message));
    await page.route('**/*',r=>{
      if(!r.request().url().startsWith(url+'/')) return r.abort();
      requests.push(new URL(r.request().url()).pathname);
      return r.continue();
    });
    await page.goto(url);
    const click=s=>page.locator(s).click(), pick=(k,v)=>click('[data-answer="'+k+'"][data-value="'+v+'"]');
    const form=async(who,...jobs)=>{
      await click('#start-again');await pick('who',who);
      for(const job of jobs) await pick('activities',job);
      await click('#solve');await page.waitForSelector('#solve:enabled');
    };
    const choose=async name=>{
      if(await page.locator('.remaining-ships button').count()) await click('.remaining-ships button');
      await page.locator('.ship-card').filter({has:page.getByRole('heading',{name,exact:true})}).locator('[data-upgrade]').click();
      await page.waitForSelector('#solve:enabled');
      await page.waitForSelector('#selected-fit:not([hidden])');
    };
    await page.waitForSelector('#solve:enabled');
    await form('alone','hauling');
    assert.equal(await page.locator('.ship-card h3').first().textContent(),'Liberator');
    await page.fill('#ship-price-limit','5000000');
    assert.equal(await page.locator('.ship-card h3').first().textContent(),'RAFT');
    assert.ok(!requests.some(p=>p.startsWith('/precomputed/') || p==='/stealth.json'));
    await form('alone','stealth','combat');
    await page.fill('#ship-price-limit','4535999');
    const visible=()=>page.evaluate(()=>lastResult.results.concat(lastResult.remaining).map(r=>r.ship.id));
    const low=await visible();
    await page.fill('#ship-price-limit','4536000');
    const high=await visible();
    assert.ok(high.includes('KRIG_L22_AlphaWolf'));
    assert.deepEqual(low,high.filter(id=>id!=='KRIG_L22_AlphaWolf'));
    await click('#clear-ship-filters');
    await page.selectOption('#rank-by','stealth');
    await choose('Guardian MX');
    const armed=await page.evaluate(()=>[chosenBuild.ship.id,chosenBuild.equipment,chosenBuild.power.allocation.weapons]);
    assert.equal(armed[0],'MRAI_Guardian_MX');
    assert.ok(armed[2]>0);
    await click('#guided-view');
    await form('alone','stealth');
    await choose('Guardian MX');
    const quiet=await page.evaluate(()=>[chosenBuild.ship.id,chosenBuild.equipment,chosenBuild.power.allocation.weapons]);
    assert.deepEqual(quiet,[armed[0],armed[1],0]);
    await click('[data-editor-action="quiet-upgrade"]');
    await page.getByRole('button',{name:'Open optional quiet fit'}).click();
    await page.waitForSelector('#solve:enabled');
    assert.notDeepEqual(await page.evaluate(()=>chosenBuild.equipment),quiet[1]);
    await click('#guided-view');
    await form('friend','combat');
    await choose('Freelancer');
    assert.equal(await page.evaluate(()=>chosenBuild.fitted_combat.guns),6);
    assert.ok(!requests.some(p=>p.startsWith('/api/')));
    assert.deepEqual(errors,[]);
  } finally {await browser.close();}
}

async function main() {
  if(process.argv.includes('--static-browser')) return staticBrowser();
  const get=async route=>(await fetch(url+'/'+route+'.json')).json();
  const report={before,scenarios:{}};
  if(process.argv.includes('--browser')) await measure(report);
  const options=await get('options'), index=R.decode(await get('stock'));
  index.market=options.market;
  if(before) index.stealth=await get('stealth');
  report.revision=index.data.revision;
  for(const [name,a] of Object.entries(scenarios)) {
    const r=S.rank(index,base,a);
    (report.leaders ??={})[name]=all(r).filter(x=>x.rank===1).length;
    report.scenarios[name]=all(r).map(x=>[x.ship.id,S.reason(x,r).join(' ')]);
  }
  if(!before) report.matrix=matrix(index);
  console.log(JSON.stringify(report,null,2));
}
main().catch(e=>{console.error(e);process.exitCode=1;});
