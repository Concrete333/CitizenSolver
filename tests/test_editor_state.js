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
  console.log('Editor: visible scenario settings shared; undo restores mount choices and moved locks.');
})().catch(error=>{console.error(error);process.exitCode=1;});
