'use strict';
// Optional offline browser acceptance against the exported, pinned catalogue.
const {chromium}=require('playwright'), assert=require('node:assert/strict');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  try {
    const page=await browser.newPage({viewport:{width:390,height:844}});
    await page.route(/^https:\/\//,route=>route.abort());
    await page.goto(process.argv[2]); await page.waitForSelector('[data-answer]');
    const answer=(k,v)=>page.locator('[data-answer="'+k+'"][data-value="'+v+'"]').click();
    await answer('activities','hauling'); await answer('who','alone'); await answer('length','hour');
    await page.selectOption('#budget-band','5000000');
    const first=performance.now(); await page.click('#solve');
    await page.waitForFunction(()=>document.querySelector('.ship-card h3')?.textContent==='RAFT');
    console.log('First 5m shortlist, click to RAFT:',Math.round(performance.now()-first)+'ms');
    const start=performance.now();
    await page.selectOption('#budget-band','2000000');
    await page.waitForFunction(()=>document.querySelector('.ship-card h3') && ![...document.querySelectorAll('.ship-card h3')].some(el=>el.textContent==='RAFT'));
    console.log('5m to 2m, RAFT removed:',Math.round(performance.now()-start)+'ms');
    await page.click('#start-again'); await answer('who','alone'); await answer('activities','exploration'); await answer('brings','vehicle');
    await page.selectOption('#budget-band','500000'); await page.click('#solve');
    const empty=await page.locator('.empty p').textContent();
    await page.click('[data-suggest]'); const name=await page.locator('.ship-card h3').first().textContent();
    assert.ok(empty.includes(name),empty+' / '+name);
    await page.click('[data-upgrade="0"]');
    await page.waitForFunction(()=>document.activeElement===document.querySelector('#goal'));
    const nav=await page.locator('#library-view').boundingBox();
    assert.ok(nav.x>=0 && nav.x+nav.width<=390);
    console.log('500k suggestion:',empty,'Returned:',name,'Upgrade and Saved builds accessible at 390px.');
    for(const [ship,goal,people,solo,price,facts] of [
      ['RSI_Scorpius','pvp',2,true,'144,280',['With 2 aboard, it wins 47 of 54 duels, up from 42','Alone, it wins 36 of 54 duels, up from 30']],
      ['AEGS_Gladius','pvp',1,false,'72,140',['Wins 26 of 54 duels, up from 22']],
      ['AEGS_Hammerhead_GS','pve',4,false,'1,082,120',["Its standard guns can't finish the bounty against a Redeemer.",'With these parts it finishes in about 20 seconds.']],
    ]) {
      await page.fill('#ship-filter',ship);
      await page.selectOption('#ship',ship);
      await page.selectOption('#equipment-mode','shop');
      await page.selectOption('#goal',goal);
      await page.fill('#fight-people',String(people));
      await page.locator('#fight-solo').setChecked(solo);
      assert.equal(await page.isChecked('#full-flight'),true);
      await page.click('#solve');
      const card=page.locator('.fit-card').filter({hasText:facts[0]}).first();
      const text=await card.innerText();
      for(const fact of facts) assert.ok(text.includes(fact),text);
      assert.ok(text.includes(price+' aUEC'),text);
      console.log('Rendered upgrade:',ship,price,...facts);
    }
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});

