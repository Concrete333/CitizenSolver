'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const lib=require('../citizensolver/static/library.js');
const handlers={}, elements={
  'selected-fit':{addEventListener:(type,fn)=>handlers[type]=fn},
  'build-name':{value:'Shared fixed build'},
  'scenario-duration':{value:'60'},'scenario-hit':{value:'0.5'},
  'save-status':{},'build-share':{}
};
const context=vm.createContext({BuildLibrary:lib,$:id=>elements[id],busy:false,
  showShare:async entry=>{context.shared=entry;}});
vm.runInContext(fs.readFileSync('citizensolver/static/editor.js','utf8'),context);
context.number=require('../citizensolver/static/ship-ui.js').number;
const detection=context.passiveDetectionHTML({metrics:{em:800,ir:1000},stealth:{axes:{X:50000}}},
  {1:{em:.8,ir:.4},2:{em:.6,ir:.9}});
assert.match(detection,/S1<\/th><td>640 m/);
assert.match(detection,/S2<\/th><td>900 m/);
assert.match(detection,/S3<\/th><td>Unavailable/);
assert.doesNotMatch(context.passiveDetectionHTML({metrics:{em:800,ir:null}},{}),/<table/);
context.result={ship:{id:'TEST'},data:{revision:'a'.repeat(40)},model_version:'scm-estimate-7',
  equipment:{m:'laser'},mounts:{m:'fixed'},loadout:[{port:'m',id:'laser'}],power:{allocation:{weapons:3}},
  metrics:{duration_dps:100},scenario:{duration_seconds:120,power_profile:'damage'}};
vm.runInContext(`chosenBuild=result; chosenRequest={search:{}}; chosenScenario={duration:120,hit_fraction:1};
  lockedPorts=new Set(['m']); componentOptions={ports:[{port:'m'}],mounts:[{port:'m',gun_port:'m.gun'}]};`,context);
(async()=>{
  // Saving/sharing captures visible inputs even before a native change/blur event.
  await handlers.click({target:{closest:()=>({dataset:{editorAction:'share'}})}});
  assert.deepEqual(context.shared.scenario,{duration:60,hit_fraction:.5});
  assert.deepEqual(context.shared.locks,{m:'laser'});
  assert.deepEqual(context.shared.result.mounts,{m:'fixed'});
  handlers.input({target:{id:'scenario-hit',value:'0.7'}});
  assert.equal(vm.runInContext('chosenScenario.hit_fraction',context),.7);
  vm.runInContext(`const previous=editState(); componentOptions={ports:[{port:'m.gun'}]};
    lockedPorts=new Set(['m.gun']); chosenBuild={mounts:{}}; restoreEdit(previous);`,context);
  assert.equal(vm.runInContext('componentOptions.ports[0].port',context),'m');
  assert.equal(vm.runInContext('lockedPorts.has("m") && chosenBuild.mounts.m === "fixed"',context),true);
  elements['component-0']={value:'cannon'};
  elements['selected-fit'].querySelector=()=>({checked:true});
  vm.runInContext("lockedPorts=new Set(); componentOptions.ports[0].stock='laser';", context);
  assert.equal(vm.runInContext('editorDraft().locks.m',context),'cannon');
  await handlers.click({target:{closest:()=>({dataset:{editorAction:'share'}})}});
  assert.deepEqual(context.shared.locks,{});
  assert.equal(context.shared.result.equipment.m,'laser');

  const posts=[];
  Object.assign(elements,{'edit-profile':{value:'stealth'},'exact-pips':{checked:false},
    'power-status':{},'editor-status':{}});
  elements['component-0'].value='laser';
  elements['selected-fit'].querySelector=()=>({checked:true,open:true,focus(){}});
  elements['selected-fit'].querySelectorAll=()=>[
    {dataset:{pip:'weapons'},valueAsNumber:0},{dataset:{pip:'radar'},valueAsNumber:0},
    {dataset:{pip:'engines'},valueAsNumber:2}];
  context.setBusy=()=>{};
  context.api=async (route, spec)=>{
    assert.equal(route,'/api/evaluate');
    posts.push(lib.clone(spec));
    return {...context.result,feasible:true,fight_ports:['m'],scenario:{...context.result.scenario,power_profile:spec.profile},
      power:{allocation:spec.pips || {weapons:0,radar:0,engines:1}}};
  };
  vm.runInContext(`
    renderChosen=()=>{};
    chosenBuild={...result,swaps:{},fight_ports:['m'],scenario:{...result.scenario,power_profile:'stealth'},
      power:{allocation:{weapons:3,radar:2,engines:4}}};
    chosenRequest={people:2,search:{full_flight_power:true}};
  `,context);
  await vm.runInContext("changePowerMode('stealth-mode')",context);
  assert.equal(posts[0].profile,'stealth_mode');
  assert.equal(Object.hasOwn(posts[0],'pips'),false);
  assert.deepEqual(posts[0].fight_ports,['m']);
  assert.deepEqual(posts[0].mounts,{m:'fixed'});
  assert.equal(posts[0].full_flight_power,false);
  assert.equal(elements['power-status'].textContent,'Stealth mode is on.');
  const normal={profile:'stealth',allocation:{weapons:3,radar:2,engines:4}};
  assert.deepEqual(lib.clone(vm.runInContext('chosenScenario.normal_power',context)),normal);

  await vm.runInContext("changePowerMode('stealth-pips')",context);
  assert.equal(posts[1].profile,'stealth_mode');
  assert.deepEqual(posts[1].pips,{weapons:0,radar:0,engines:2});
  assert.equal(elements['editor-status'].textContent,'Stealth mode power applied.');
  assert.deepEqual(lib.clone(vm.runInContext('chosenScenario.normal_power',context)),normal);
  assert.equal(vm.runInContext('chosenRequest.people',context),2);
  assert.deepEqual(lib.clone(vm.runInContext('chosenLocks()',context)),{m:'laser'});

  await vm.runInContext("changePowerMode('stealth-mode')",context);
  assert.equal(posts[2].profile,'stealth');
  assert.deepEqual(posts[2].pips,normal.allocation);
  assert.equal(elements['power-status'].textContent,'Previous normal power restored.');
  assert.equal(vm.runInContext('chosenScenario.normal_power',context),undefined);
  vm.runInContext(`restoreEdit(buildHistory.at(-1)); delete chosenScenario.normal_power;`,context);
  await vm.runInContext("changePowerMode('stealth-mode')",context);
  assert.equal(posts[3].profile,'damage');
  assert.equal(Object.hasOwn(posts[3],'pips'),false);
  assert.equal(elements['power-status'].textContent,'Normal power calculated for these parts.');
  console.log('Editor: exact power mode, crew, mounts, Keep, automatic fallback, share and undo passed.');
})().catch(error=>{console.error(error);process.exitCode=1;});
