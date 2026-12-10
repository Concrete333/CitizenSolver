'use strict';
const assert=require('node:assert/strict');
const {gzipSync}=require('node:zlib');
const lib=require('../citizensolver/static/library.js');
const result={ship:{id:'AEGS_Gladius'},data:{revision:'a'.repeat(40)},model_version:'scm-estimate-7',
  equipment:{'loadout.12':'laser'},mounts:{'loadout.12':'fixed'},power:{allocation:{weapons:3}},
  metrics:{duration_dps:123},scenario:{duration_seconds:90,power_profile:'stealth'}};
const entry=lib.create('Étoile 🚀',result,{scope:'ship',ship:'AEGS_Gladius',search:{goal:'custom',weights:{firepower:100}}},
  {'loadout.12':'laser'},{duration:60,hit_fraction:.5},'original');
const hash=v=>'#build=v1.'+gzipSync(typeof v==='string'?v:JSON.stringify(v)).toString('base64url');
(async()=>{
  const link=await lib.shareLink(entry,'http://127.0.0.1:8765/?discard=1');
  assert.equal(new URL(link).search,'');
  const shared=await lib.readShare(link);
  assert.deepEqual(shared.build,lib.spec(entry));
  assert.deepEqual(shared.request,entry.request);
  assert.deepEqual(shared.locks,entry.locks);
  assert.deepEqual(shared.scenario,entry.scenario);
  assert.equal(shared.name,entry.name);
  assert.equal(shared.build.metrics,undefined); // Recompute locally, never trust sender's totals.
  assert.deepEqual(await lib.readShare(new URL(link).hash),shared);
  const imported=lib.create(shared.name,result,shared.request,shared.locks,shared.scenario,'new-copy');
  assert.equal(imported.id,'new-copy'); assert.equal(entry.id,'original');
  await assert.rejects(lib.readShare('#build=v2.abc'),/unsupported/);
  await assert.rejects(lib.readShare('#build=v1.'+'a'.repeat(65536)),/Invalid/);
  await assert.rejects(lib.readShare(link.slice(0,-8)));
  await assert.rejects(lib.readShare(hash({...shared,locks:{'loadout.12':'different'}})),/invalid/);
  await assert.rejects(lib.readShare(hash({...shared,scenario:{duration:60,hit_fraction:2}})),/invalid/);
  await assert.rejects(lib.readShare(hash('{"__proto__":{}}')),/Invalid share field/);
  await assert.rejects(lib.readShare(hash(' '.repeat(65537))),/size limit/);
  assert.equal(result.metrics.duration_dps,123);
  assert.equal(lib.isStealth(result),false);
  const quiet={...result,scenario:{...result.scenario,power_profile:'stealth_mode'},power:{allocation:{weapons:0}}};
  const normal_power={profile:'stealth',allocation:{weapons:3}};
  const inStealth=lib.create(entry.name,quiet,entry.request,entry.locks,{...entry.scenario,normal_power},'quiet');
  const quietShared=await lib.readShare(await lib.shareLink(inStealth,'http://127.0.0.1:8765/'));
  assert.equal(quietShared.build.profile,'stealth_mode');
  assert.deepEqual(quietShared.build.pips,{weapons:0});
  assert.deepEqual(quietShared.scenario.normal_power,normal_power);
  assert.throws(()=>lib.validate({...inStealth,result}),/invalid/);
  await assert.rejects(lib.readShare(hash({...quietShared,scenario:{...inStealth.scenario,
    normal_power:{profile:'stealth_mode',allocation:{weapons:0}}}})),/invalid/);
  assert.notEqual(lib.fitIdentity(quiet),lib.fitIdentity({...quiet,scenario:result.scenario}));
  console.log('Share links: exact Unicode/settings/mount/lock round trip; malformed, oversized and invalid payloads rejected.');
})().catch(error=>{console.error(error);process.exitCode=1;});
