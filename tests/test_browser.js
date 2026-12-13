'use strict';
// Optional real-browser journeys: requires Playwright + Chromium, synthetic data only.
const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const assert=require('node:assert/strict');
const path=require('node:path');
const root=path.resolve(__dirname,'..');
(async()=>{
  const server=spawn('python',['-u','tests/browser_fixture.py'],{cwd:root,env:{...process.env,PYTHONIOENCODING:'utf-8'}});
  server.stderr.resume();
  let browser;
  try {
    const address=await new Promise((resolve,reject)=>{
      let text=''; server.stdout.on('data',chunk=>{text+=chunk; if(text.includes('\n')) resolve(JSON.parse(text.split('\n')[0]).url);});
      server.on('error',reject); server.on('exit',code=>reject(new Error('Fixture exited: '+code)));
    });
    browser=await chromium.launch({headless:true,executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
    const context=await browser.newContext({viewport:{width:1440,height:1000}});
    await context.route(/^https:\/\//,route=>route.abort());
    const page=await context.newPage(), errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    await page.clock.install();
    await page.goto(address);
    await page.waitForFunction(()=>document.getElementById('solve').disabled===false);
    const scripts=await page.locator('script[defer][src]').evaluateAll(tags=>tags.map(tag=>tag.getAttribute('src')));
    for(const script of scripts) {
      const recover=await context.newPage();
      await recover.route('**'+script,route=>route.abort('connectionrefused'),{times:1});
      await recover.goto(address);
      await recover.locator('#startup-error a').click();
      await recover.waitForFunction(()=>document.querySelector('#startup-error').hidden && !document.querySelector('#solve').disabled);
      await recover.close();
    }
    const resumed=await context.newPage();
    await resumed.addInitScript(()=>sessionStorage.setItem('citizensolver-job',
      JSON.stringify({id:'unfinished',path:'/api/market/refresh'})));
    await resumed.route('**/api/jobs/unfinished',route=>route.fulfill({json:{status:'complete',result:{}}}));
    await resumed.goto(address);
    await resumed.getByText('Prices updated.',{exact:true}).waitFor();
    assert.equal(await resumed.evaluate(()=>sessionStorage.getItem('citizensolver-job')),null);
    await resumed.close();

    const answer=(key,value)=>page.locator(`[data-answer="${key}"][data-value="${value}"]`);
    const status=page.locator('#search-status'), cards=page.locator('#results .ship-card');
    assert.equal(await page.locator('[data-question="length"], [data-question="brings"], #item').count(),0);
    const carryQuestion=page.locator('[data-question="focus"] + [data-question="companion"]');
    assert.match(await carryQuestion.locator('legend').innerText(),/^What would you like to carry aboard\?/);
    assert.deepEqual(await carryQuestion.locator('button').allTextContents(),[
      'Small ground vehicle / hoverbike','Medium ground vehicle','Large ground vehicle',
      'Small snub craft','Small fighter','Medium fighter / utility ship','Larger fighter / utility ship',
    ]);
    await page.locator('#solve').click();
    assert.match(await status.textContent(),/Choose an activity, crew or load/);
    assert.equal(await cards.count(),0);
    assert.equal(await page.locator('#budget-band').isVisible(),false);
    await page.evaluate(()=>localStorage.setItem('citizensolver-preferences',JSON.stringify({
      version:2,view:'guided',settings:{guided:{controls:{'budget-band':'custom','budget-currency':'auec',budget:'999'}}}
    })));
    await page.reload();
    await page.waitForSelector('#solve:enabled');
    await page.locator('#solve').click();
    assert.match(await status.textContent(),/Choose an activity, crew or load/);
    assert.equal(await cards.count(),0);
    await answer('activities','combat').click();
    await page.locator('#solve').click();
    await page.getByText('No ships match these filters',{exact:true}).waitFor();
    assert.equal(await page.locator('#ship-price-limit').inputValue(),'999');
    await page.locator('#clear-ship-filters').click();
    await cards.first().waitFor();
    await page.locator('#start-again').click();
    const options=await (await context.request.get(address+'/options.json')).json();
    const heldReason='Candidate held by validation: Reviewed ship UUID changed: TEST_Ship';
    const failedPrep=await context.newPage();
    await failedPrep.route('**/options.json',route=>route.fulfill({json:{...options,
      updates:{state:'held',message:heldReason}, preparation:{state:'failed',error:'Storage timed out.'}}}));
    await failedPrep.goto(address);
    await failedPrep.waitForFunction(()=>!document.getElementById('solve').disabled);
    await failedPrep.locator('.data-details summary').click();
    assert.equal(await failedPrep.locator('#update-status').innerText(),heldReason);
    assert.match(await failedPrep.locator('#build-catalogue').innerText(),/Could not prepare ready-made builds\. Storage timed out\./);
    await failedPrep.close();
    await page.route('**/options.json',route=>route.fulfill({json:{...options,precomputed:{ready:false}}}));
    await page.reload();
    await page.waitForFunction(()=>!document.getElementById('solve').disabled);
    await answer('who','alone').click();
    await answer('activities','combat').click();
    await page.locator('#solve').click();
    await cards.getByText('#1 · Armed output',{exact:true}).waitFor();
    assert.deepEqual(await cards.locator('h3').allTextContents(),['Test Ship']);
    assert.match(await cards.first().textContent(),/gun damage in 120 seconds against/);
    assert.doesNotMatch(await status.textContent(),/being prepared/);
    assert.equal(await page.locator('[data-question="fight"]').count(),0);
    assert.equal(await cards.getByText('Fits aboard',{exact:true}).count(),0);
    await page.unroute('**/options.json');
    await page.evaluate(()=>{
      const key='citizensolver-preferences';
      const saved=JSON.parse(localStorage.getItem(key));
      Object.assign(saved.settings.guided.answers,{length:'hour',brings:'vehicle',item:'an Oversize Rover',companion:'medium_vehicle'});
      localStorage.setItem(key,JSON.stringify(saved));
    });
    await page.route('**/stock.json',async route=>{
      const response=await route.fetch();
      const stock=await response.json();
      const ship=stock.ships.find(entry=>entry.ship.id==='TEST_Ship').ship;
      ship.profile.fits_inside=[
        {kind:'vehicle',what:'a Test Rover',where:'on its loading ramp',categories:['medium_vehicle']},
        {kind:'ship',what:'a Test Shuttle',where:'in its hangar',categories:['medium_fighter'],activity:'salvage'},
        {kind:'ship',what:'a Test Snub',categories:['snub']},
        {kind:'vehicle',what:'an Oversize Rover',categories:['large_vehicle'],fits:false},
      ];
      ship.profile.fits_together=[{items:['a Test Rover','a Test Shuttle'],sources:['test'],date:'2026-12-10'}];
      ship.profile.carry_bays=[{name:'cargo bay',size_m:[22,13,5],door_m:[11,5],examples:[
        {what:'Test Rover',category:'medium_vehicle',size_m:[6,4,3]},
        {what:'Test Fighter',category:'small_fighter',size_m:[15,10,4]},
      ]}];
      await route.fulfill({response,json:stock});
    });
    const savedAnswers=()=>page.evaluate(()=>JSON.parse(localStorage.getItem('citizensolver-preferences')).settings.guided.answers);
    const mediumVehicle=answer('companion','medium_vehicle'), mediumFighter=answer('companion','medium_fighter');
    const snub=answer('companion','snub');
    await page.reload();
    await page.waitForFunction(()=>!document.getElementById('solve').disabled);
    assert.equal(await answer('who','alone').getAttribute('aria-pressed'),'true');
    assert.equal(await answer('activities','combat').getAttribute('aria-pressed'),'true');
    assert.equal(await mediumVehicle.getAttribute('aria-pressed'),'true');
    await page.locator('#solve').click();
    await cards.getByText('Fits aboard',{exact:true}).waitFor();
    assert.deepEqual(await cards.locator('h3').allTextContents(),['Test Ship']);
    const shipCard=cards.first();
    for(const label of ['Ground vehicles','Ships and snub craft',/Test Rover.*on its loading ramp/,/Test Shuttle.*in its hangar/]) {
      assert.equal(await shipCard.getByText(label).isVisible(),true);
    }
    assert.doesNotMatch(await shipCard.innerText(),/Oversize Rover|about an hour/);
    const matches=shipCard.locator('.carry-match');
    await shipCard.getByText(/Fit confirmed/).waitFor();
    assert.deepEqual(await matches.allTextContents(),['a Test Rover on its loading ramp']);
    assert.deepEqual((await savedAnswers()).companion,['medium_vehicle']);
    assert.match(await status.textContent(),/1 ship · standard equipment/);
    assert.equal(await page.locator('#results .remaining-ships').count(),0);

    await mediumFighter.click();
    await matches.filter({hasText:/Test Shuttle.*in its hangar/}).waitFor();
    assert.deepEqual(await matches.allTextContents(),['a Test Rover on its loading ramp','a Test Shuttle in its hangar']);
    assert.match(await shipCard.locator('.carry-status').innerText(),/have been carried together/);
    assert.equal(await mediumVehicle.getAttribute('aria-pressed'),'true');
    assert.equal(await mediumFighter.getAttribute('aria-pressed'),'true');
    await mediumFighter.click();
    assert.equal(await mediumFighter.getAttribute('aria-pressed'),'false');
    assert.equal(await mediumVehicle.getAttribute('aria-pressed'),'true');

    const fighter=answer('companion','small_fighter');
    await fighter.click();
    await shipCard.getByText('Likely fit',{exact:true}).waitFor();
    await shipCard.getByText('Check dimensions',{exact:true}).click();
    assert.match(await shipCard.innerText(),/Opening · 11 × 5 m/);
    assert.doesNotMatch(await shipCard.innerText(),/been carried together|Fit confirmed/);
    await fighter.click();
    await snub.click();
    await shipCard.getByText('Possible fit',{exact:true}).waitFor();
    await answer('companion','large_vehicle').click();
    const noCarriers=page.getByRole('heading',{name:'No carriers match your search',exact:true});
    await noCarriers.waitFor();
    assert.equal(await cards.count(),0);
    assert.equal(await page.locator('#results .remaining-ships, #results [data-suggest]').count(),0);
    const persisted=await savedAnswers();
    assert.deepEqual(persisted.activities,['combat']);
    assert.deepEqual(persisted.companion,['medium_vehicle','snub','large_vehicle']);
    assert.ok(['length','brings','item'].every(field=>!Object.hasOwn(persisted,field)));
    await page.reload();
    await page.waitForFunction(()=>!document.getElementById('solve').disabled);
    assert.equal(await mediumVehicle.getAttribute('aria-pressed'),'true');
    assert.equal(await snub.getAttribute('aria-pressed'),'true');
    await page.locator('#solve').click();
    await noCarriers.waitFor();
    await page.getByRole('button',{name:'Clear carry choices',exact:true}).click();
    await shipCard.getByText('#1 · Armed output',{exact:true}).waitFor();
    assert.equal(await carryQuestion.locator('[aria-pressed="true"]').count(),0);
    assert.equal(await answer('activities','combat').getAttribute('aria-pressed'),'true');
    assert.deepEqual((await savedAnswers()).companion,[]);
    await answer('activities','salvage').click();
    await answer('focus','everything').click();
    await mediumVehicle.click();
    await page.locator('#solve').click();
    await shipCard.getByText('Deploys a Test Shuttle for salvage.',{exact:true}).waitFor();
    assert.deepEqual(await matches.allTextContents(),['a Test Rover on its loading ramp','a Test Shuttle in its hangar']);
    assert.match(await shipCard.locator('.carry-status').innerText(),/have been carried together/);
    await page.unroute('**/stock.json');
    await page.locator('#start-again').click();
    await answer('activities','combat').click();
    await page.locator('#solve').click();
    await cards.first().waitFor();
    await page.locator('#ship-price-limit').fill('0');
    await page.getByText('No ships match these filters',{exact:true}).waitFor();
    await page.locator('#clear-ship-filters').click();
    await cards.first().waitFor();
    await page.locator('#start-again').click();
    assert.equal(await answer('activities','combat').isVisible(),true);
    assert.equal(await page.locator('[data-question="solo"]').isVisible(),false);
    await answer('who','group').click();
    assert.equal(await page.locator('[data-question="solo"]').isVisible(),true,'Anyone who plays with friends gets the follow-up');
    await answer('who','alone').click();
    assert.equal(await page.locator('[data-question="solo"]').isVisible(),false);
    assert.equal(await page.locator('#available-crew').count(),0);
    assert.equal(await page.locator('#goal').isVisible(),false);
    assert.equal(await page.locator('#parts-budget').isVisible(),false);
    assert.equal(await page.locator('#scenario-hit').count(),0);
    await answer('activities','exploration').click();
    await page.locator('#solve').click();
    await page.locator('#ship-price-limit').fill('500');
    await page.locator('#advanced-view').click();
    await page.locator('.priority-panel summary').first().click();
    await page.locator('[data-preset="cargo"]').click();
    await page.locator('#guided-view').click();
    assert.equal(await answer('activities','exploration').getAttribute('aria-pressed'),'true');
    assert.equal(await page.locator('#ship-price-limit').inputValue(),'500');
    await page.locator('#owned-view').click();
    await page.locator('#solve').click();
    await page.locator('[data-choose="0"]').waitFor();
    assert.equal(await page.locator('#results-heading').evaluate(el=>el===document.activeElement),true);
    const comparison=page.locator('#ship-comparison');
    await page.locator('[data-compare-ship="0"]').click();
    assert.equal(await comparison.locator('h3').innerText(),'Compare');
    await page.locator('#guided-view').click();
    assert.equal(await comparison.isVisible(),false);
    await answer('activities','combat').click();
    await answer('focus','one_job').click();
    await page.locator('#clear-ship-filters').click();
    await page.locator('#solve').click();
    await page.locator('[data-upgrade="0"]').waitFor();
    assert.ok(await page.locator('#results-heading').evaluate(el=>el.getBoundingClientRect().top>=document.querySelector('.site-header').getBoundingClientRect().bottom));
    const shortlist=await page.locator('#results .ship-card h3').allTextContents();
    assert.deepEqual(shortlist,['Test Ship']);
    await page.locator('[data-compare-ship="0"]').click();
    assert.equal(await comparison.locator('h3').innerText(),'Compare ships');
    await comparison.locator('#clear-ship-comparison').click();
    assert.equal(await comparison.isVisible(),false);
    assert.equal(await page.locator('#rank-by').inputValue(),'combat');
    assert.match(await cards.first().innerText(),/from the pilot seat/);
    await page.locator('#results .ship-card details.ship-facts summary').first().click();
    assert.equal(await page.locator('#results .ship-card .fact-alone dd').first().textContent(),'The pilot controls the fitted guns.');
    await page.locator('[data-upgrade="0"]').click();
    await page.locator('#selected-fit').waitFor();
    const selectedShip=await page.locator('#ship').inputValue();
    assert.equal(await comparison.locator('h3').innerText(),'Compare');
    await comparison.locator('#clear-ship-comparison').click();
    assert.equal(await comparison.isVisible(),false);
    await page.locator('#guided-view').click();
    assert.deepEqual(await page.locator('#results .ship-card h3').allTextContents(),shortlist);
    assert.equal(await answer('who','alone').getAttribute('aria-pressed'),'true');
    assert.equal(await answer('activities','exploration').getAttribute('aria-pressed'),'true');
    assert.equal(await answer('activities','combat').getAttribute('aria-pressed'),'true');
    await page.locator('#owned-view').click();
    assert.equal(await page.locator('#ship').inputValue(),selectedShip);
    assert.equal(await page.locator('#ship-fields').isVisible(),true);
    await page.locator('#goal').selectOption('shields');
    await page.locator('#equipment-mode').selectOption('best');
    await page.locator('#min-cargo').fill('8');
    await page.locator('#parts-budget').fill('0');
    await page.locator('#solve').click();
    await page.locator('[data-choose="0"]').waitFor();
    await page.locator('[data-save="0"]').click();
    await page.waitForFunction(()=>document.querySelector('#save-status')?.textContent===`Saved “${document.querySelector('#build-name')?.value}” in this browser.` &&
      JSON.parse(localStorage.getItem('citizensolver-builds-v1')).length===1);
    const cardSave=await page.evaluate(()=>BuildLibrary.read(localStorage)[0]);
    assert.equal(cardSave.result.ship.id,selectedShip);
    await page.evaluate(id=>BuildLibrary.remove(localStorage,id),cardSave.id);
    await page.locator('#build-name').fill('First exact build');
    await page.locator('#scenario-duration').fill('60'); await page.locator('#scenario-duration').press('Tab');
    await page.locator('#scenario-hit').fill('0.5'); await page.locator('#scenario-hit').press('Tab');
    await page.locator('[data-editor-action="save"]').click();
    await page.waitForFunction(()=>JSON.parse(localStorage.getItem('citizensolver-builds-v1')).length===1);
    const original=await page.evaluate(()=>JSON.parse(localStorage.getItem('citizensolver-builds-v1'))[0]);
    assert.equal(original.scenario.hit_fraction,.5);
    assert.equal(original.request.min_cargo,8);
    assert.equal(original.request.max_parts_auec,0);
    assert.equal(original.result.shopping.total,0);
    assert.equal(original.request.max_crew ?? null,null);
    assert.equal(original.request.max_auec ?? null,null);
    assert.equal(original.result.shield_configuration.hp_basis,'all_fitted');
    await page.reload();
    await page.waitForFunction(()=>document.getElementById('solve').disabled===false);
    assert.equal(await page.locator('#min-cargo').inputValue(),'8');
    assert.equal(await page.locator('#parts-budget').inputValue(),'0');
    await page.locator('#goal').selectOption('stealth');
    await page.locator('#min-cargo').fill('0');
    await page.locator('#parts-budget').fill('15000');
    await page.locator('#library-view').click();
    await page.locator('[data-library-action="open"]').click();
    await page.locator('#scenario-hit').waitFor();
    assert.equal(await page.locator('#upgrade-start').innerText(),'Starting fit: standard parts');
    assert.equal(await page.getByRole('button',{name:'I have these parts fitted'}).isVisible(),true);
    assert.equal(await page.locator('#scenario-hit').inputValue(),'0.5');
    assert.equal(await page.locator('#goal').inputValue(),original.request.goal);
    assert.equal(await page.locator('#min-cargo').inputValue(),'8');
    assert.equal(await page.locator('#parts-budget').inputValue(),'0');
    await page.locator('[data-library-action="duplicate"]').click();
    await page.waitForFunction(()=>JSON.parse(localStorage.getItem('citizensolver-builds-v1')).length===2);
    await page.waitForFunction(()=>document.getElementById('build-name').value.includes('· copy'));
    await page.locator('#selected-fit summary').filter({hasText:'Change parts'}).click();
    await page.locator('#component-0').selectOption('cannon');
    await page.locator('[data-lock="0"]').check();
    await page.locator('[data-editor-action="share"]').click();
    const draftShare=await page.locator('#build-share input').inputValue();
    assert.deepEqual(await page.evaluate(async link=>(await BuildLibrary.readShare(link)).locks,draftShare),{});
    const recipient=await browser.newPage();
    await recipient.route(/^https:\/\//,route=>route.abort());
    await recipient.route('**/saved.js',async route=>{
      await new Promise(resolve=>setTimeout(resolve,600));
      await route.continue();
    });
    await recipient.goto(draftShare);
    await recipient.locator('#save-status').getByText('Shared build opened. Press Save to keep it.',{exact:true}).waitFor();
    assert.equal(await recipient.locator('#ship').inputValue(),original.result.ship.id);
    await recipient.close();
    await page.locator('[data-editor-action="apply"]').click();
    await page.waitForFunction(()=>document.getElementById('editor-status').textContent.startsWith('Parts changed'));
    assert.equal(await page.locator('#component-0').inputValue(),'cannon');
    const changes=page.getByRole('region',{name:'Slots to change'});
    assert.match(await changes.locator('[data-port="p0"]').innerText(),/Slot0 · laser → cannon/);
    assert.equal(await changes.locator('li').count(),1);
    await page.locator('[data-editor-action="undo"]').click();
    assert.equal(await page.locator('#component-0').inputValue(),'laser');
    assert.equal(await page.locator('[data-lock="0"]').isChecked(),false);
    assert.equal(await changes.count(),0);
    await page.locator('[data-editor-action="reset"]').click();
    assert.equal(await page.locator('#component-0').inputValue(),'laser');
    await page.locator('[data-compare-id]').nth(0).check();
    await page.locator('[data-compare-id]').nth(1).check();
    await page.locator('#compare-duration').fill('60'); await page.locator('#compare-hit').fill('0.5');
    const targetPicker=page.getByLabel('Target ship (optional)');
    await targetPicker.selectOption(`saved:${original.id}`);
    assert.equal(await page.locator('#comparison-ranges').isVisible(),false);
    await page.locator('#compare-saved').click();
    await page.locator('#comparison h3').filter({hasText:'Weapon calculation'}).waitFor();
    assert.deepEqual(await page.locator('#comparison').getByRole('row',{name:/^Saved damage settings/})
      .getByRole('cell').allTextContents(),[original.scenario,original.scenario]
      .map(({duration,hit_fraction})=>`${duration} seconds, ${hit_fraction*100}% of shots hit`));
    assert.match(await page.locator('#comparison').innerText(),/Every build uses 60 seconds .* with 50% of shots hitting/);
    assert.match(await page.locator('#comparison').innerText(),/The Test Ship has 1,000 shield strength/);
    assert.equal(await page.locator('#comparison').getByRole('rowheader',{name:'Average damage per second across three target sizes',exact:true}).count(),1);
    assert.equal(await page.locator('#comparison').getByRole('rowheader',{name:'Power signature',exact:true}).count(),1);
    await targetPicker.selectOption({label:'Test Ship (TEST_Ship)'});
    assert.equal(await targetPicker.inputValue(),'stock:TEST_Ship');
    const firstRange=page.getByLabel('First range'), secondRange=page.getByLabel('Second range');
    assert.equal(await firstRange.isVisible(),false);
    await page.getByText('Comparison distances',{exact:true}).click();
    assert.equal(await firstRange.inputValue(),'500');
    assert.equal(await secondRange.inputValue(),'1000');
    await secondRange.selectOption('500');
    await page.locator('#compare-saved').click();
    assert.match(await page.locator('#library-status').innerText(),/Choose two different ranges/);
    await secondRange.selectOption('3000');
    const [comparisonResponse]=await Promise.all([
      page.waitForResponse(response=>response.url().endsWith('/api/compare')),
      page.locator('#compare-saved').click(),
    ]);
    assert.equal(comparisonResponse.status(),200);
    const {stock_target,target,ranges_m}=comparisonResponse.request().postDataJSON();
    assert.deepEqual([stock_target,target,ranges_m],['TEST_Ship',null,[500,3000]]);
    const matchup=page.getByRole('region',{name:'Against stock Test Ship (TEST_Ship)'});
    await matchup.getByRole('heading',{name:'First exact build · 1 aboard',exact:true}).waitFor();
    const firstBuild=matchup.getByRole('table').first();
    assert.match(await firstBuild.getByRole('row',{name:/^500 m /}).innerText(),/\d+(\.\d+)? s/);
    assert.match(await firstBuild.getByRole('row',{name:/^3,000 m /}).innerText(),/No finish within 60 seconds/);
    assert.match(await matchup.innerText(),/Active guns on saved build laser/);
    const rangeDetails=matchup.getByRole('table',{name:'Projectile flight time at the selected ranges'}).first();
    assert.equal(await rangeDetails.isVisible(),false);
    await matchup.getByText('Fitted weapon cycles and targeting data',{exact:true}).first().click();
    await rangeDetails.getByRole('columnheader',{name:'500 m',exact:true}).waitFor();
    assert.equal(await rangeDetails.getByRole('columnheader',{name:'3,000 m',exact:true}).count(),1);
    assert.deepEqual(await rangeDetails.getByRole('row',{name:/^laser /}).getByRole('cell').allTextContents(),
      ['1,000 m/s','2,000 m','0.5 s','Out of reach','0.45']);
    assert.match(await matchup.innerText(),/uses your chosen hit share/);
    assert.match(await matchup.innerText(),/distance-based damage curve is unavailable/);
    assert.match(await matchup.innerText(),/s firing, .*s recovery/);
    assert.match(await page.locator('#comparison').innerText(),/with 50% of shots hitting/);
    assert.equal(await page.getByText('Damage over time',{exact:true}).count(),1);
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
    await page.setViewportSize({width:1440,height:1000});
    const tiedReport=await comparisonResponse.json();
    const tied=tiedReport.named_matchup.results[0].ranges[0].saved;
    Object.assign(tied,{target_seconds:null,attacker_seconds:42,
      target_timing_reason:'Per-projectile damage reaching armor equals its deflection threshold (100 energy).'});
    await page.route('**/api/compare',route=>route.fulfill({json:tiedReport}),{times:1});
    await page.locator('#compare-saved').click();
    const tiedCell=firstBuild.getByRole('row',{name:/^500 m /}).getByRole('cell').first();
    await firstBuild.getByText(/Timing unavailable.*100 energy/).first().waitFor();
    assert.match(await tiedCell.innerText(),/Time to this fit’s hull threshold from target guns 42 s/);
    assert.doesNotMatch(await tiedCell.innerText(),/No finish within/);
    await targetPicker.selectOption({label:'Test Ship (TEST_Ship_Variant)'});
    await page.locator('#compare-saved').click();
    const unavailable=page.getByRole('region',{name:'Against stock Test Ship (TEST_Ship_Variant)'});
    await unavailable.getByText(/Weapon timing unavailable.*armor inputs/).first().waitFor();
    assert.match(await unavailable.innerText(),/Target gun timing unavailable/);
    assert.doesNotMatch(await unavailable.innerText(),/No finish within/);
    assert.equal(await page.getByText('Damage over time',{exact:true}).count(),1);
    assert.doesNotMatch(await page.locator('main').innerText(),/\b(DPS|SCM|pips?|unverified|modell?ed|archived|snapshot|Erkul|preference points)\b/i,'Plain words on the build screens');
    await page.locator('[data-library-action="recalculate"]').first().click();
    await page.waitForFunction(()=>JSON.parse(localStorage.getItem('citizensolver-builds-v1')).length===3);
    assert.equal(await targetPicker.inputValue(),'stock:TEST_Ship_Variant');
    assert.equal(await secondRange.inputValue(),'3000');
    assert.deepEqual(await page.evaluate(()=>JSON.parse(localStorage.getItem('citizensolver-builds-v1'))[0]),original);
    // An imported archive opens without calling the current calculation core.
    const archived={...original,id:'archived',name:'Old patch',result:{...original.result,model_version:'older-model'}};
    await page.locator('#import-build').setInputFiles({name:'archive.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(archived))});
    await page.locator('[data-library-action="open"]').last().click();
    await page.getByText(/This build uses older game data/).waitFor();
    assert.equal(await page.locator('[data-editor-action="apply"]').isVisible(),false);
    const originalRow=page.locator('.saved-row').filter({hasText:'First exact build'}).first();
    await originalRow.locator('[data-library-action="rename"]').click();
    await originalRow.locator('.rename-build input').fill('Renamed original');
    await originalRow.locator('.rename-build input').press('Enter');
    await page.locator('.saved-row').filter({hasText:'Old patch'}).locator('[data-library-action="remove"]').click();
    const remaining=await page.evaluate(()=>JSON.parse(localStorage.getItem('citizensolver-builds-v1')));
    assert.deepEqual(remaining[0],{...original,name:'Renamed original'});
    assert.equal(remaining.length,3);
    await page.screenshot({path:path.join(root,'verification/browser-journey-desktop.jpg'),fullPage:true,type:'jpeg'});
    await page.setViewportSize({width:390,height:844});
    await page.locator('#guided-view').click();
    await answer('activities','combat').focus(); await page.keyboard.press('Tab');
    assert.equal(await answer('activities','ground').evaluate(el=>el===document.activeElement),true);
    await page.keyboard.press('Enter');
    assert.equal(await answer('activities','ground').getAttribute('aria-pressed'),'false','A third activity keeps both selected answers');
    await answer('activities','combat').click();
    await answer('activities','ground').click();
    assert.equal(await answer('activities','ground').getAttribute('aria-pressed'),'true');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
    await page.locator('#library-view').click();
    await page.locator('.saved-row').filter({hasText:'Renamed original'}).locator('[data-library-action="open"]').click();
    await page.locator('.equipment-editor summary').click();
    const firstPort=page.locator('.editor-port').first();
    assert.equal(await firstPort.evaluate(port=>{
      const [select, lock]=[port.querySelector('select'),port.querySelector('.check')].map(el=>el.getBoundingClientRect());
      return select.right<=window.innerWidth && lock.right<=window.innerWidth && lock.top>=select.bottom && lock.height>=44;
    }),true);
    await page.screenshot({path:path.join(root,'verification/browser-journey-mobile.jpg'),fullPage:true,type:'jpeg'});
    const originalChoice=page.getByRole('checkbox',{name:'Renamed original',exact:true});
    await originalChoice.check();
    await page.locator('#component-0').selectOption('cannon');
    await page.locator('[data-editor-action="apply"]').click();
    await page.getByText('Parts changed.',{exact:true}).waitFor();
    await page.locator('[data-editor-action="save"]').click();
    await page.getByText('Saved “Renamed original · revision” in this browser.',{exact:true}).waitFor();
    const revisionChoice=page.getByRole('checkbox',{name:'Renamed original · revision',exact:true});
    assert.equal(await originalChoice.getAttribute('data-compare-id'),original.id);
    assert.equal(await originalChoice.isChecked(),true);
    assert.equal(await revisionChoice.isChecked(),false);
    const savedRevision=await page.evaluate(()=>BuildLibrary.read(localStorage).at(-1));
    assert.equal(savedRevision.result.equipment.p0,'cannon');
    assert.deepEqual(await page.evaluate(()=>BuildLibrary.read(localStorage)[0]),{...original,name:'Renamed original'});

    // Isolate the UI protocol from catalogue physics. The normal restore uses the actual test API.
    if (!await page.locator('#exact-pips').isVisible()) await page.locator('.equipment-editor summary').click();
    await page.locator('#exact-pips').check();
    const shieldPower=page.locator('[data-pip="p3"]');
    const normalShield=(await shieldPower.inputValue())==='2' ? '1' : '2';
    await shieldPower.fill(normalShield);
    await page.locator('[data-editor-action="apply"]').click();
    await page.getByText('Parts changed.',{exact:true}).waitFor();
    await page.locator('#build-name').fill('Owner manual power');
    await page.locator('[data-editor-action="save"]').click();
    await page.getByText('Saved “Owner manual power” in this browser.',{exact:true}).waitFor();
    const normal=await page.evaluate(()=>BuildLibrary.read(localStorage).at(-1));
    const requests=[];
    await page.route('**/api/evaluate',route=>{
      const spec=route.request().postDataJSON();
      requests.push(spec);
      if(spec.profile!=='stealth_mode') return route.continue();
      const b=normal.result;
      return route.fulfill({json:{...b,scenario:{...b.scenario,power_profile:spec.profile},
        power:{...b.power,allocation:spec.pips || {...b.power.allocation,weapons:0,p3:1,p4:1}},
        cooling:{demand:8,available:14},metrics:{...b.metrics,em:731.8,ir:302.2,duration_dps:0,reference_duration_dps:0},
        weapons:[]}});
    });
    const stealthSwitch=page.getByRole('switch',{name:'Stealth mode',exact:true});
    await stealthSwitch.click();
    await page.getByText('Stealth mode is on.',{exact:true}).waitFor();
    assert.equal(await stealthSwitch.getAttribute('aria-checked'),'true');
    assert.equal(Object.hasOwn(requests.at(-1),'pips'),false);
    const operating=page.getByRole('table',{name:'Operating systems and signatures'});
    assert.match(await operating.getByRole('row',{name:/^Cooling used/}).innerText(),/57\.14%/);
    assert.match(await operating.getByRole('row',{name:/^Guns/}).innerText(),/Off/);
    if (!await page.locator('[data-pip="p4"]').isVisible()) await page.getByText('Adjust Stealth mode power',{exact:true}).click();
    await page.locator('[data-pip="p4"]').fill('2');
    await page.getByRole('button',{name:'Apply power',exact:true}).click();
    await page.getByText('Stealth mode power applied.',{exact:true}).waitFor();
    assert.equal(requests.at(-1).profile,'stealth_mode');
    assert.equal(requests.at(-1).pips.weapons,0);
    assert.equal(requests.at(-1).pips.p4,2);
    await page.locator('#build-name').fill('Owner Stealth mode');
    await page.locator('[data-editor-action="save"]').click();
    await page.getByText('Saved “Owner Stealth mode” in this browser.',{exact:true}).waitFor();
    const quietFit=await page.evaluate(()=>BuildLibrary.read(localStorage).at(-1));
    assert.deepEqual(quietFit.scenario.normal_power.allocation,normal.result.power.allocation);
    await page.locator('[data-library-action="open"]').last().click();
    await page.waitForFunction(()=>!document.getElementById('solve').disabled);
    await operating.getByRole('row',{name:/^Guns/}).waitFor();
    assert.equal(await stealthSwitch.getAttribute('aria-checked'),'true');
    await page.locator('[data-editor-action="share"]').click();
    const quietLink=await page.getByLabel('Build share link',{exact:true}).inputValue();
    const staticPage=await browser.newPage();
    await staticPage.route(/^https:\/\//,route=>route.abort());
    await staticPage.route('**/options.json',route=>route.fulfill({json:{...options,local_api:false}}));
    await staticPage.goto(quietLink);
    const localLink=staticPage.getByRole('link',{name:'Open this build',exact:true});
    await localLink.waitFor();
    assert.equal(await localLink.getAttribute('href'),'http://127.0.0.1:8765/'+new URL(quietLink).hash);

    // A prepared normal result can match the same parts, duration, mounts and pips.
    const collision=await page.evaluate(async entry=>{
      const b=entry.result;
      const stealth={...entry,result:{...b,scenario:{...b.scenario,power_profile:'stealth_mode'}}};
      return {normal:BuildLibrary.spec(entry),stealth:BuildLibrary.spec(stealth),
        link:await BuildLibrary.shareLink(stealth,location.origin)};
    },normal);
    assert.notEqual(collision.normal.profile,collision.stealth.profile);
    assert.deepEqual({...collision.normal,profile:'stealth_mode'},collision.stealth);
    await staticPage.goto(collision.link);
    const exactHandoff='http://127.0.0.1:8765/'+new URL(collision.link).hash;
    await staticPage.waitForFunction(url=>document.querySelector('#library-share a')?.href===url,exactHandoff);
    await staticPage.locator('#import-build').setInputFiles({name:'stealth.json',mimeType:'application/json',
      buffer:Buffer.from(JSON.stringify(quietFit))});
    await staticPage.getByText('Imported as a new copy.',{exact:true}).waitFor();
    await staticPage.locator('[data-library-action="open"]').click();
    const readOnly=staticPage.getByRole('table',{name:'Operating systems and signatures'});
    await readOnly.getByRole('row',{name:/^Guns/}).waitFor();
    assert.match(await readOnly.getByRole('row',{name:/^Heat signature/}).innerText(),/302\.2/);
    assert.equal(await staticPage.getByRole('switch',{name:'Stealth mode',exact:true}).count(),0);
    await staticPage.getByRole('checkbox',{name:quietFit.name,exact:true}).check();
    await staticPage.locator('#compare-saved').click();
    await staticPage.locator('#comparison').getByText('To calculate weapon damage, open CitizenSolver on your computer.',{exact:true}).waitFor();
    await staticPage.close();
    await stealthSwitch.click();
    await page.getByText('Previous normal power restored.',{exact:true}).waitFor();
    assert.equal(await stealthSwitch.getAttribute('aria-checked'),'false');
    assert.deepEqual(requests.at(-1).pips,normal.result.power.allocation);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);

    // Use the fixture server for the normal column and supply the pending stealth replay response.
    const quietSpec=await page.evaluate(entry=>BuildLibrary.spec(entry),quietFit);
    await page.route('**/api/compare',async route=>{
      const body=route.request().postDataJSON();
      const response=await route.fetch({postData:{builds:[collision.normal],scenario:body.scenario}});
      const report=await response.json();
      const active=report.results[0];
      const zero={...active,power:quietFit.result.power,weapons:[],timeline:active.timeline.map(t=>({...t,
        potential_damage:{Physical:0,Energy:0,Thermal:0,Distortion:0},ammunition_remaining:{}}))};
      const target_defense=body.target ? {ship:quietFit.result.ship,shield_hp:quietFit.result.metrics.shield_hp,
        nominal_regen_per_second:quietFit.result.metrics.shield_regen} : null;
      await route.fulfill({response,json:{...report,target_defense,results:body.builds.map(s=>s.profile==='stealth_mode'?zero:active)}});
    });
    for (const box of await page.locator('[data-compare-id]').all()) await box.uncheck();
    await page.getByRole('checkbox',{name:'Owner manual power',exact:true}).check();
    const quietBox=page.getByRole('checkbox',{name:'Owner Stealth mode',exact:true});
    await quietBox.check();
    await targetPicker.selectOption('');
    const savedComparison=page.locator('#comparison');
    const compareFits=async()=>{
      const [response]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/compare')),
        page.locator('#compare-saved').click()]);
      assert.equal(response.status(),200);
      await savedComparison.getByRole('heading',{name:'Weapon calculation',exact:true}).waitFor();
      return [response.request().postDataJSON(),await response.json()];
    };
    const [mixedPost,mixedReport]=await compareFits();
    assert.deepEqual(mixedPost.builds,[collision.normal,quietSpec]);
    assert.equal(mixedPost.target,null);
    assert.deepEqual(await savedComparison.getByRole('row',{name:/^Power mode/}).getByRole('cell').allTextContents(),
      ['Normal','Stealth mode']);
    const physical=savedComparison.getByRole('row',{name:/^Physical/}).getByRole('cell');
    assert.equal(await physical.last().innerText(),'0');
    const outgoing=mixedReport.results[0].timeline.at(-1).potential_damage;
    assert.ok(outgoing.Physical>0);
    await quietBox.uncheck();
    await targetPicker.selectOption('saved:'+quietFit.id);
    const [targetPost,targetReport]=await compareFits();
    assert.deepEqual(targetPost.builds,[collision.normal]);
    assert.deepEqual(targetPost.target,quietSpec);
    assert.deepEqual(targetReport.results[0].timeline.at(-1).potential_damage,outgoing);
    await savedComparison.getByText(/The Test Ship has 1,000 shield strength/).waitFor();
    assert.deepEqual(await page.evaluate(()=>BuildLibrary.read(localStorage).at(-1)),quietFit);
    assert.deepEqual(errors,[]);
    console.log('Browser journeys passed: guided search, saved fits and comparisons, archived import, keyboard, 390px mobile, Stealth mode save/share and exact power restore.');
  } finally {
    if(browser) await browser.close();
    server.stdin.end('stop\n');
    if(server.exitCode===null) await once(server,'exit');
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
