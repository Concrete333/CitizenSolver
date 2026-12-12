'use strict';
// Optional Playwright checks through the normal form, cards, comparison and owned editor.
const assert = require('node:assert/strict');
const {chromium} = require('playwright');

module.exports = async function journeys(url, scenarios, check) {
  const browser=await chromium.launch({headless:true,executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  const page=await browser.newPage({viewport:{width:1440,height:1000},locale:'en-US'});
  const errors=[], output={version:browser.version(), cases:{}, errors};
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',route=>route.request().url().startsWith(url+'/')?route.continue():route.abort());
  page.setDefaultTimeout(12000);
  const el=s=>page.locator(s), click=s=>el(s).click();
  const answer=(key,value)=>click('[data-answer="'+key+'"][data-value="'+value+'"]');
  const ready=()=>el('#solve:enabled').waitFor();
  const cards=el('#results .ship-card'), status=el('#search-status');
  async function form(key) {
    const {session, request, results}=scenarios[key];
    await click('#start-again');
    if(session.who) await answer('who',session.who);
    if(session.people) await el('#people').fill(String(session.people));
    if(session.solo) await answer('solo',session.solo);
    if(session.jobs) await el('#crew-jobs').selectOption(session.jobs);
    for(const a of session.activities) await answer('activities',a);
    if(session.focus) await answer('focus',session.focus);
    for(const kind of session.companion) await answer('companion',kind);
    if(request.max_auec) await el('#budget-band').selectOption(String(request.max_auec));
    if(request.max_usd) {
      await el('#budget-band').selectOption('custom');
      await el('#budget-currency').selectOption('usd');
      await el('#budget').fill(String(request.max_usd));
    }
    await click('#solve');
    await ready();
    await el(results.length?'#results .ship-card-lead':'#results .empty').waitFor();
    const names=await cards.locator('h3').allTextContents();
    assert.deepEqual(names,results.map(r=>r.title),key);
    output.cases[key]={names,status:await status.innerText(),context:await el('#result-context').innerText(),
      lead:await el('#results .ship-card-lead, #results .empty').first().innerText()};
  }
  try {
    await page.goto(url);
    await ready();
    await click('#solve');
    assert.match(await status.innerText(),/at least one preference/);
    for(const key of ['New','Forward','Reverse','Specialist','Living','Pledge','Racer','MineCrew','Ride','Load','Bedding','Duo'])
      await form(key);
    // Re-adding the exact hull after changing who plays should reflect the new fit.
    await click('[data-compare-ship="0"]');
    const guns=el('#ship-comparison tr').filter({hasText:'Guns firing'}).locator('td').first();
    const before=await guns.innerText();
    await answer('who','alone');
    await ready();
    await click('.remaining-ships button');
    const ship=cards.filter({has:page.getByRole('heading',{name:'Freelancer',exact:true})});
    const now=await ship.locator('.card-reason').innerText();
    await ship.locator('[data-compare-ship]').click();
    output.repeatComparison={before,now,after:await guns.innerText()};
    check(now.includes(output.repeatComparison.after+' fitted guns'),'F7 comparison retained old crew');
    await click('#clear-ship-comparison');
    await form('Bounty');
    await el('#budget-band').selectOption('500000');
    await el('[data-suggest]').waitFor();
    output.raise=await el('[data-suggest]').innerText();
    await click('[data-suggest]');
    await cards.first().waitFor();
    assert.equal(await el('#budget').inputValue(),'515970');
    await form('Quiet');
    await click('[data-upgrade="0"]');
    await el('#selected-fit').waitFor();
    output.quiet={mode:await el('[data-editor-action="stealth-mode"]').getAttribute('aria-checked'),
      status:await status.innerText(), goal:await el('#goal').inputValue()};
    assert.equal(output.quiet.mode,'true');
    await click('#guided-view');
    await click('.remaining-ships button');
    const mx=cards.filter({has:page.getByRole('heading',{name:'Guardian MX',exact:true})});
    await mx.locator('[data-upgrade]').click();
    await ready();
    await click('[data-editor-action="stealth-mode"]');
    await ready();
    output.quiet.switchBack=await el('#power-status').innerText();
    check(await el('[data-editor-action="stealth-mode"]').getAttribute('aria-checked')==='false',
      'F8 quiet Guardian MX cannot switch to ordinary power');
    await click('#guided-view');
    await form('Duo');
    await click('[data-upgrade="0"]');
    await el('#selected-fit').waitFor();
    await ready();
    assert.equal(await el('#fight-people').inputValue(),'2');
    await click('#solve');
    await el('#results [data-choose="0"]').waitFor();
    output.upgrade=await el('#results .card-reason').first().innerText();
    assert.match(output.upgrade,/6 fitted guns firing with 1 gunner/);
    // Follow a paid suggestion all the way to a named target on the saved-build screen.
    await el('#ship').selectOption('AEGS_Sabre_Firebird');
    await el('#fight-people').fill('1');
    await click('#solve');
    await ready();
    output.basket=await el('#results .upgrade-cost').first().innerText();
    await click('[data-save="0"]');
    await el('#save-status').filter({hasText:'Saved'}).waitFor();
    await click('#library-view');
    await el('[data-compare-id]').check();
    await el('#comparison-target').selectOption('stock:AEGS_Gladius');
    await click('#compare-saved');
    await el('#named-stock-heading').waitFor();
    const match=page.getByRole('region',{name:/Against stock .*Gladius/});
    output.matchup=await match.innerText();
    assert.match(output.matchup,/500 m/);
    assert.match(output.matchup,/1,000 m/);
    await click('#advanced-view');
    await el('#equipment-mode').selectOption('stock');
    if(!await el('[data-preset="pvp"]').isVisible()) await click('.priority-panel > summary');
    for(const goal of ['pvp','pve']) {
      await click('[data-preset="'+goal+'"]');
      await click('#solve');
      await ready();
      output[goal]=await el('#results .fit-card h3').allTextContents();
      assert.ok(output[goal].length);
    }
    await click('[data-preset="cargo"]');
    await el('#budget-band').selectOption('2000000');
    await click('#upgrade-controls .advanced > summary');
    output.prices={};
    for(const mode of ['strict','include-unknown-prices','ingame']) {
      if(mode!=='strict') await el('#'+mode).check();
      await click('#solve');
      await ready();
      const first=el('#results .fit-card').first();
      output.prices[mode]={status:await status.innerText(), lead:await first.innerText()};
      if(mode==='include-unknown-prices') {
        await first.locator('.card-details > summary').click();
        output.prices[mode].detailWarning=/Budget cannot be checked|no recorded AUEC|price unknown/i.test(await first.innerText());
      }
    }
    await click('#owned-view');
    await el('#ship').selectOption('AEGS_Avenger_Titan');
    await el('#equipment-mode').selectOption('stock');
    await el('#goal').selectOption('stealth');
    await el('#parts-budget').fill('0');
    assert.ok(await el('#full-flight').isChecked());
    await click('#stock-start');
    await ready();
    await click('.equipment-editor > summary');
    await el('#exact-pips').check();
    const flight=el('.pip-editor label').filter({hasText:'Avenger Titan Standard Flight Blade'}).locator('input');
    assert.equal(await flight.inputValue(),'4');
    await flight.fill('1');
    await click('[data-editor-action="apply"]');
    await ready();
    await click('[data-editor-action="starting-fit"]');
    await click('#solve');
    await ready();
    await click('[data-choose="0"]');
    await ready();
    output.flight={checked:await el('#full-flight').isChecked(), returned:await flight.inputValue(),
      max:await flight.getAttribute('max')};
    check(output.flight.returned===output.flight.max,'E01 retained flight power below enforced maximum');
    await click('#guided-view');
    await page.setViewportSize({width:390,height:844});
    for(const key of ['Carry','HaulDuo','Group','Explore']) await form(key);
    assert.deepEqual(errors,[]);
    return output;
  } catch(error) {
    console.error(Object.keys(output.cases), await status.innerText(), errors);
    throw error;
  } finally {await browser.close();}
};
