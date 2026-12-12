'use strict';
// Each view saves just its own controls under the same versioned storage key.
const budgetControls = ['budget-band','budget-currency','budget','ship-size','crew'];
const guidedControls = ['ship-price-limit','ship-currency','ship-sale'];
const fitLimits = ['min-range','min-shield','min-dps','min-velocity','min-pitch','min-yaw','max-em','max-ir'];
const fitControls = ['ship-filter','ship','min-cargo','equipment-mode','goal','fight-people','full-flight','allow-scatterguns',
  ...fitLimits,'retention','duration','depth'];
const viewControls = {guided:guidedControls, owned:[...fitControls,'parts-budget'],
  advanced:[...budgetControls,...fitControls,'role','include-unknown-prices','include-variants','ingame','hangar']};
const preferenceKey = 'citizensolver-preferences';

function captureSettings(ids) {
  return {
    controls:Object.fromEntries(ids.map(id=>[id,$(id).type==='checkbox' ? $(id).checked : $(id).value])),
    scope:scope(), weights, style:document.querySelector('input[name="view"]:checked').value,
    ...(view==='guided'?{answers:SessionPicks.normal(answers)}:{}),
  };
}
function storePreferences() {
  if(!viewDefaults) return;
  views[view].settings=captureSettings(viewControls[view]);
  try {
    const settings=Object.fromEntries(Object.entries(views).map(([name,state])=>[name,state.settings]));
    localStorage.setItem(preferenceKey,JSON.stringify({version:2,view,settings}));
  } catch(error) {libraryStatus('Preferences could not be saved: '+error.message);}
}
function applySettings() {
  const settings=views[view].settings;
  const controls={...viewDefaults.controls,...settings?.controls};
  if(['pvp','pve'].includes(controls.goal)) controls.goal='fitted_combat';
  if(Number(controls['fight-people'])>3) controls['fight-people']=3;
  for(const id of viewControls[view]) {
    if(id==='ship') continue;
    if($(id).type==='checkbox') $(id).checked=controls[id];
    else $(id).value=controls[id];
  }
  if(view!=='guided') {
    shipOptions();
    if([...$('ship').options].some(option=>option.value===controls.ship)) $('ship').value=controls.ship;
    shipFacts();
    weights=makeWeights(settings?.weights || viewDefaults.weights);
    updateWeights();
    const style=settings?.style==='sliders'?'sliders':'pips';
    document.querySelector(`input[name="view"][value="${style}"]`).checked=true;
    $('priorities').className='priorities '+style;
  }
  if(view==='advanced') document.querySelector(`input[name="scope"][value="${settings?.scope==='ship'?'ship':'class'}"]`).checked=true;
  if(view==='guided') {
    // Older saves kept a single activity.
    answers=settings?.answers ? SessionPicks.normal(settings.answers) : settings?.controls?.activity ? {activities:[settings.controls.activity]} : {};
    showAnswers();
  }
  $('custom-budget').hidden=$('budget-band').value!=='custom';
  updateScope();
}
function restorePreferences() {
  viewDefaults=captureSettings([...viewControls.advanced,...guidedControls,'parts-budget']);
  views.owned.settings={controls:{goal:'shields'}};
  try {
    const saved=JSON.parse(localStorage.getItem(preferenceKey) || 'null');
    if(saved?.version===2) {
      for(const name of Object.keys(views)) if(saved.settings?.[name]) views[name].settings=saved.settings[name];
      if(Object.hasOwn(views,saved.view)) view=saved.view;
    } else if(saved?.controls) {
      const controls={...saved.controls};
      if(controls.budget && !controls['budget-band']) controls['budget-band']='custom';
      views.guided.settings={controls};
      views.advanced.settings={...saved,controls};
      if(saved.scope==='ship') {
        views.owned.settings={...saved,controls};
        view='owned';
      }
    }
  } catch(error) {libraryStatus('Preferences could not be restored: '+error.message);}
  const old=views.guided.settings?.controls;
  if(old && old['budget-band'] && old['ship-price-limit']==null) {
    old['ship-price-limit']=old['budget-band']==='custom'?old.budget || '':old['budget-band'];
    old['ship-currency']=old['budget-band']==='custom'?old['budget-currency'] || 'auec':'auec';
  }
  applySettings();
}
function restoreOwnedSettings(entry) {
  const request=entry.request, search=request.search;
  const availableGoals=[...$('goal').options].map(option=>option.value);
  const savedWeights=makeWeights(search.weights || {});
  const values=Object.values(savedWeights);
  const validWeights=values.every(value=>typeof value==='number' && value>=0 && value<=100) &&
    Math.abs(values.reduce((total,value)=>total+value,0)-100)<1e-6;
  const fields={
    'ship-filter':'', ship:entry.result.ship.id,
    'fight-people':Math.min(3,request.people || request.combat?.people || 1),
    goal:availableGoals.includes(request.goal)?request.goal:['pvp','pve'].includes(request.goal)?'fitted_combat':'shields',
    'min-cargo':request.min_cargo,
    'parts-budget':request.max_parts_auec,
    'equipment-mode':['stock','shop','best'].includes(search.equipment_mode)?search.equipment_mode:undefined,
    'full-flight':search.full_flight_power, 'allow-scatterguns':search.allow_scatterguns,
    duration:search.duration ?? entry.result.scenario?.duration_seconds,
    retention:search.damage_floor==null?undefined:search.damage_floor*100,
    depth:search.beam>=6 || search.passes>=2 || search.max_evaluations>3000?'deep':'quick',
    ...Object.fromEntries(fitLimits.map(id=>[id,search[id.replace('-','_')]])),
  };
  views.owned.settings={
    controls:Object.fromEntries(Object.entries(fields).filter(([,value])=>value!=null)),
    weights:validWeights?savedWeights:undefined, style:views.owned.settings?.style,
  };
  applySettings();
  storePreferences();
}
