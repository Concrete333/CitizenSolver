'use strict';
// Optional real-snapshot static preview smoke; existing Playwright + Chromium required.
const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const path=require('node:path');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
(async()=>{
  const server=spawn('python',['-u','-c',`
import json,sys
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from threading import Thread
with ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory='builds/static-preview')) as server:
 thread=Thread(target=server.serve_forever,daemon=True);thread.start()
 print(json.dumps({'url':f'http://127.0.0.1:{server.server_port}'}),flush=True)
 sys.stdin.readline();server.shutdown();thread.join(timeout=5)
`],{cwd:root,env:{...process.env,PYTHONIOENCODING:'utf-8'}});
  server.stderr.resume();
  let browser;
  try {
    const address=await new Promise((resolve,reject)=>{
      let buffer='';
      server.stdout.on('data',chunk=>{buffer+=chunk;if(buffer.includes('\n')) resolve(JSON.parse(buffer.split('\n')[0]).url);});
      server.on('error',reject);server.on('exit',code=>reject(Error('Preview exited: '+code)));
    });
    browser=await chromium.launch({headless:true,executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
    const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[],files=[];
    await page.route('**/*',route=>route.request().url().startsWith(address)?route.continue():route.abort());
    page.on('pageerror',error=>errors.push(error.message));
    page.on('response',response=>files.push({path:new URL(response.url()).pathname,status:response.status(),bytes:Number(response.headers()['content-length'] || 0)}));
    await page.goto(address);
    await page.waitForFunction(()=>!document.getElementById('solve').disabled);
    assert.equal(await page.locator('#scenario-hit').count(),0);
    await page.locator('#solve').click();
    await page.locator('[data-upgrade="0"]').waitFor();
    const combat=await page.locator('#results h3').allTextContents();
    for(const activity of ['mining','hauling']) {
      await page.locator(`[data-activity="${activity}"]`).click();
      await page.locator('#solve').click();
      await page.waitForFunction(()=>!document.getElementById('solve').disabled);
      assert.ok(await page.locator('[data-upgrade]').count()>0);
    }
    const constrained=await page.evaluate(async()=>{
      const reports=[];
      for(const ship of ['MISC_Freelancer_MAX','CRUS_Spirit_C1']) {
        const report=await rankBuilds({scope:'ship',ship,goal:'custom',guided:false,
          search:{equipment_mode:'shop',full_flight_power:true,max_em:8000,limit:1,weights:{firepower:65,shields:25,handling:10}}});
        reports.push({ship,score:report.results[0]?.score,em:report.results[0]?.metrics.em});
      }
      return reports;
    });
    for(const row of constrained) assert.ok(row.score>0 && row.em<=8000);
    await page.screenshot({path:path.join(root,'verification/catalogue-desktop-2026-11-13.jpg'),fullPage:true,type:'jpeg'});
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    await page.screenshot({path:path.join(root,'verification/catalogue-mobile-2026-11-13.jpg'),fullPage:true,type:'jpeg'});
    assert.deepEqual(errors,[]);
    assert.equal(files.filter(f=>f.path.endsWith('/ranking.json')).length,1);
    assert.ok(files.every(f=>f.status===200 && !f.path.startsWith('/api/') && !f.path.endsWith('/index.json')));
    const receipt={combat,constrained,files,errors,mobile_width:390};
    fs.writeFileSync(path.join(root,'verification/catalogue-browser-2026-11-13.json'),JSON.stringify(receipt,null,2));
    console.log(JSON.stringify({combat,constrained,catalogue:files.find(f=>f.path.endsWith('/ranking.json')),api_requests:0,errors}));
  } finally {
    if(browser) await browser.close();
    server.stdin.end('stop\n');
    if(server.exitCode===null) await once(server,'exit');
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
