'use strict';
const $ = id => document.getElementById(id);
const {escapeHTML, number, metricHTML} = ShipUI;
const reportDate = value => {const date=new Date(typeof value === 'number' ? value*1000 : value); return value && Number.isFinite(date.getTime()) ? date.toLocaleDateString() : 'date unknown';};
const definitions = {
  firepower: ['Damage', 'Against small, medium and large ships'],
  shields: ['Shields', 'How much the shields hold'],
  stealth: ['Stealth', 'How hard it is to spot'],
  handling: ['Turning', 'Turning, braking and speeding up'],
  speed: ['Top speed', 'Fastest flight speed'],
  hull: ['Hull', 'Set by the ship'],
  armor: ['Armor', 'Set by the ship'],
  cargo: ['Cargo', 'Set by the ship'],
};
const presets = {
  balanced: {weights: {firepower:50, stealth:50}, text:'Damage and stealth count the same.'},
  pve: {weights: {firepower:65, shields:25, handling:10}, text:'Damage and shields first, then turning.'},
  pvp: {weights: {handling:75, firepower:20, shields:5}, text:'Turning first, then damage and shields.'},
  cargo: {weights: {cargo:65, shields:15, speed:15, handling:5}, text:'Cargo first, then shields and speed.'},
};
let options, lastResult, busy = false, view = 'guided', weights = makeWeights(presets.pve.weights);
let manualPreparation = false;
let viewDefaults, retryAction, selectedFitView, answers = {};
let declaredStart;
const views = {guided:{}, owned:{}, advanced:{}};
const budgetControls = ['budget-band','budget-currency','budget','ship-size','crew'];
const guidedControls = ['budget-band','budget-currency','budget'];
const fitLimits = ['min-range','min-shield','min-dps','min-velocity','min-pitch','min-yaw','max-em','max-ir'];
const fitControls = ['ship-filter','ship','min-cargo','equipment-mode','goal','fight-people','full-flight','allow-scatterguns',
  ...fitLimits,'retention','duration','depth'];
const viewControls = {guided:guidedControls, owned:[...fitControls,'parts-budget'],
  advanced:[...budgetControls,...fitControls,'role','include-unknown-prices','include-variants','ingame','hangar']};
const preferenceKey = 'citizensolver-preferences';
const finderPrompt = 'Choose at least one preference or set a ship budget to see your shortlist.';
const compareShips = [];
function makeWeights(values) { return Object.fromEntries(Object.keys(definitions).map(k => [k, values[k] || 0])); }
function scope() {return view==='advanced' ? document.querySelector('input[name="scope"]:checked').value : view==='owned' ? 'ship' : 'class';}
function gunOwnership(ship,source=options) {return source.ships.find(row=>row.id===ship)?.gun_ownership;}
function buildCompatibility(build) {
  return BuildLibrary.compatibility(build,options.data,options.model_version,gunOwnership(build.ship.id));
}
function startingFit(ship) {
  return declaredStart && declaredStart.build.ship.id===ship && !buildCompatibility(declaredStart.build) ? declaredStart : null;
}
function showUpgradeStart() {
  const start=startingFit($('ship').value);
  $('upgrade-start').hidden=view!=='owned';
  $('upgrade-start').textContent=start ? 'Starting fit: '+start.name : 'Starting fit: standard parts';
  $('stock-start').textContent=start ? 'Use standard parts instead' : 'Open its standard parts';
}
function startFields(build, mounts) {
  if(!build) return {};
  if(BuildLibrary.isStealth(build))
    throw Error('Switch off Stealth mode and set the restored build as your starting fit before looking for upgrades.');
  const original=build.mounts || {}, selected=mounts || {};
  if(Object.keys(original).length!==Object.keys(selected).length || Object.entries(original).some(([id,value])=>selected[id]!==value))
    throw Error('The mounts differ from your starting fit. Set the current fitted loadout as your starting fit, or use standard parts.');
  return {base_swaps:build.swaps || {},base_pips:build.power.allocation,base_ports:build.fight_ports};
}
function stampBankBuild(build,source) {
  const ownership=gunOwnership(build.ship.id,source);
  return ownership && build.equipment && build.gun_ownership==null && build.data.revision===source.data.revision && build.model_version===source.model_version
    ? {...build,gun_ownership:ownership} : build;
}
function focusSection(element) {
  element.tabIndex=-1;
  element.focus();
  element.scrollIntoView({block:'start'});
}
function setStatus(text, kind = '', retry = null) {
  $('search-status').textContent = text;
  $('search-status').className = 'status ' + kind;
  retryAction=retry;
  $('retry').hidden=!retry;
}
function markDirty() {
  if(view==='guided' && views.guided.report && !busy) {submit({preventDefault(){}},false); return;}
  if(lastResult && !busy) {
    views[view].dirty=true;
    setStatus('You changed something. Press the button again to update the list.', 'dirty');
  }
}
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
  try {
    const saved=JSON.parse(localStorage.getItem(preferenceKey) || 'null');
    if(saved?.version===2) {
      for(const name of Object.keys(views)) if(saved.settings?.[name]) views[name].settings=saved.settings[name];
      if(Object.hasOwn(views,saved.view)) view=saved.view;
    } else if(saved?.controls) {
      const controls={...saved.controls};
      if(controls.budget && !controls['budget-band']) controls['budget-band']='custom';
      views.guided.settings={controls:Object.fromEntries(viewControls.guided.filter(id=>id in controls).map(id=>[id,controls[id]]))};
      views.advanced.settings={...saved,controls};
      if(saved.scope==='ship') {
        views.owned.settings={...saved,controls};
        view='owned';
      }
    }
  } catch(error) {libraryStatus('Preferences could not be restored: '+error.message);}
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
function clearResults() {
  views[view].report=lastResult=null;
  views[view].dirty=false;
  for(const id of ['result-limits','exclusions','export']) $(id).hidden=true;
  $('results').replaceChildren();
  $('result-context').textContent='';
}
function switchView(next, moveFocus = true) {
  if(!options || !viewDefaults || next===view) return;
  storePreferences();
  view=next;
  applySettings();
  const state=views[view];
  if(state.report) {
    showResults(state.report);
    if(state.dirty) markDirty();
  } else {
    clearResults();
    setStatus(view==='guided'?'Answer what you like, then press Show my ships.':view==='owned'?'Choose your ship to see its equipment.':'Set what you need, then press Find fits.');
  }
  $('selected-fit').hidden=selectedFitView!==view;
  renderShipComparison();
  storePreferences();
  if(moveFocus) focusSection($(state.report?'results-heading':'setup-heading'));
}
async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  return ShipUI.responseJSON(response);
}
function renderPriorityControls() {
  $('priorities').innerHTML = Object.entries(definitions).map(([key, [name, hint]]) => `<div class="priority"><label for="weight-${key}"><span class="stat-name">${name}</span><output id="value-${key}" for="weight-${key}"></output></label><input id="weight-${key}" data-weight="${key}" type="range" min="0" max="100" step="1" aria-label="${name} priority"><small>${hint}</small></div>`).join('');
  $('priorities').addEventListener('input', event => {
    const key = event.target.dataset.weight;
    if (!key) return;
    weights = PriorityBudget.redistribute(weights, key, Number(event.target.value));
    document.querySelectorAll('[data-preset]').forEach(b => b.classList.remove('active'));
    $('preset-description').textContent = 'Your custom mix. Priorities always total 100%.';
    updateWeights();
  });
  updateWeights();
}
function updateWeights() {
  for (const [key, value] of Object.entries(weights)) {
    const input = $('weight-' + key);
    input.value = value; input.style.setProperty('--value', value + '%');
    input.setAttribute('aria-valuetext', value + ' percent priority');
    $('value-' + key).textContent = value + '%';
  }
  $('total').innerHTML = `${Object.values(weights).reduce((a,b) => a+b,0)}<span>% shared</span>`;
}
function updateGoal() {
  const fitted=$('goal').value==='fitted_combat';
  $('owned-fight').hidden=view!=='owned' || !fitted;
  $('parts-budget-field').hidden=view!=='owned' || $('goal').value==='cargo';
  $('parts-budget').disabled=busy || $('parts-budget-field').hidden;
  const custom = $('goal').value === 'custom';
  const objective = options.objectives.find(o => o.id === $('goal').value);
  $('goal-description').textContent = objective?.detail || '';
  $('damage-retention').hidden = !['balanced','stealth'].includes($('goal').value);
  $('retention-value').textContent = $('retention').value + '%';
  for (const id of [...fitLimits,'duration']) $(id).disabled = busy || view==='guided' || $('goal').value === 'cargo';
  if(fitted) $('duration').disabled=true;
  document.querySelector('.priority-panel').classList.toggle('inactive', !custom);
  document.querySelectorAll('[data-weight]').forEach(el => {el.disabled = busy || !custom;});
  $('preset-description').textContent = custom ? 'Share the points between what you care about.' : 'Pick a mix above to share points between several things.';
  $('fixed-traits').textContent = scope() === 'ship' ? "Cargo, hull and armor come with the ship. Parts can't add more." : 'Cargo, hull and armor count when comparing ships.';
}
function updateScope() {
  $('ship-fields').hidden = scope() !== 'ship'; $('class-fields').hidden = view!=='advanced' || scope() !== 'class';
  const guided=view==='guided';
  $('advanced-scope').hidden=view!=='advanced';
  $('guided-start').hidden=!guided;
  $('upgrade-controls').hidden=guided;
  $('browse-filters').hidden=scope()==='ship';
  document.querySelectorAll('[data-class-only]').forEach(el=>{el.hidden=scope()==='ship';});
  for(const id of budgetControls) $(id).disabled=busy || scope()==='ship';
  for(const id of fitControls) $(id).disabled=busy || guided;
  document.querySelector('.priority-panel').hidden=guided;
  $('setup-heading').textContent=guided?'Tell us how you play':view==='owned'?'Improve your ship':'Advanced search';
  $('page-title').textContent=guided?'Find your next ship':view==='owned'?'Improve your ship':'Advanced search';
  $('hero-lede').textContent=guided?'Tell us how you play. You get a short list of ships, each with reasons you could repeat to a friend.'
    :view==='owned'?'Pick your ship, then choose what to improve. You see the parts to buy and what they change.'
    :'Search every ship and fit with your own limits and priorities.';
  $('results-heading').textContent=guided?'Your shortlist':view==='owned'?'Upgrades for your ship':'Builds to compare';
  $('goal-label').textContent=view==='owned'?'What do you want to improve?':'Rank by';
  $('mining-guide').hidden=scope()!=='ship' || !$('mining-guide').textContent;
  $('stock-start').hidden=view!=='owned';
  showUpgradeStart();
  for(const name of Object.keys(views)) $(name+'-view').setAttribute('aria-pressed',String(name===view));
  for(const id of ['solve','solve-priorities']) $(id).textContent=busy?'Working…':guided?'Show my ships':
    view==='owned'?'Find upgrades':'Find fits';
  updateGoal();
  applyCapabilities();
}
function shipOptions() {
  const selected = $('ship').value;
  const rows = ShipUI.pickerRows(options.ships, options.market, $('ship-filter').value);
  $('ship').replaceChildren(...rows.map(s=>new Option(s.label,s.id)));
  if (rows.some(s=>s.id===selected)) $('ship').value=selected;
  shipFacts();
}
function selectShip(id) {
  $('ship-filter').value='';
  shipOptions();
  if([...$('ship').options].some(option=>option.value===id)) $('ship').value=id;
  shipFacts();
}
function shipFacts() {
  showUpgradeStart();
  const ship=options.ships.find(s=>s.id===$('ship').value);
  const miningGuide=ShipUI.miningNote(ship,options.activities.mining?.roles) || (options.activities.salvage?.roles.includes(ship?.role)?'Salvage equipment: '+(ship.role_facts || []).join(', ')+'. Shield and flight upgrades can be compared here.':'');
  $('mining-guide').textContent=miningGuide;
  $('mining-guide').hidden=scope()!=='ship' || !miningGuide;
  $('ship-preview').innerHTML=''; $('ship-prices').textContent='';
  if (!ship) {$('ship-facts').textContent='No ship by that name. Try another.'; return;}
  const m=options.market.ships[ship.id.toLowerCase()] || {};
  $('ship-facts').textContent=[SessionPicks.maker(ship.name),ship.role].filter(Boolean).join(' · ');
  $('ship-prices').textContent=ShipUI.money(m,{}).join(' · ');
  $('ship-preview').innerHTML=ShipUI.previewHTML(ship,m)+(ship.profile?ShipUI.factsHTML(ship,m,options.activities):'');
  $('ship-preview').querySelector('img.ship-pic')?.addEventListener('error',event=>{
    event.target.replaceWith(Object.assign(document.createElement('span'),{className:'ship-pic ship-pic-none',innerHTML:`<span>${escapeHTML(event.target.alt)}</span>`}));
  },{once:true});
}
function readRequest(requestScope = scope()) {
  const numeric = id => $(id).value === '' ? null : Number($(id).value);
  const quick = $('depth').value !== 'deep';
  const band=$('budget-band').value, currency=band==='custom'?$('budget-currency').value:'auec', ceiling=band==='custom'?numeric('budget'):Number(band)||null;
  const filters=requestScope==='class'?{
    max_crew:numeric('crew'),ship_size:$('ship-size').value || null,
    max_auec:currency==='auec'?ceiling:null,
    max_usd:currency==='usd'?ceiling:null,
  }:{};
  if(view==='guided') return {revision:options.data.revision, model_version:options.model_version, scope:'class', guided:true, role_first:true,
    max_auec:filters.max_auec, max_usd:filters.max_usd, search:{}};
  const fitFilters=$('goal').value==='cargo'?{}:Object.fromEntries(fitLimits.map(id=>[
    id.replace('-','_'),numeric(id) ?? (id.startsWith('min-')?0:null)]));
  return {revision:options.data.revision, model_version:options.model_version, guided:false, activity:'custom', min_cargo:numeric('min-cargo') || 0,
    scope:requestScope, ship:$('ship').value, goal:$('goal').value, ...filters,
    ...(view==='owned' && $('goal').value!=='cargo'?{max_parts_auec:numeric('parts-budget')}:{}),
    ...($('goal').value==='fitted_combat'?{people:view==='owned' ? numeric('fight-people') || 1 : 1}:{}),
    ...(requestScope==='class'?{role:$('role').value, include_unknown_prices:$('include-unknown-prices').checked,
      include_variants:$('include-variants').checked, require_ingame:$('ingame').checked, hangar:$('hangar').value || null}:{}),
    search:{equipment_mode:$('equipment-mode').value === 'shop' && !options.equipment.downloaded_at ? 'stock' : $('equipment-mode').value,
      full_flight_power:$('full-flight').checked, allow_scatterguns:$('allow-scatterguns').checked, weights:{...weights}, duration:['cargo','fitted_combat'].includes($('goal').value) ? 120 : numeric('duration'), damage_floor:Number($('retention').value)/100,
      ...fitFilters,
      beam:quick ? 3 : 6, passes:quick ? 1 : 2, max_evaluations:quick ? 3000 : 15000, limit:5}};
}
function setBusy(value) {
  busy = value;
  document.querySelectorAll('#solver input, #solver select, #solver button:not([title]), #refresh-market').forEach(el => {el.disabled = value;});
  $('progress').hidden = !value;
  if (!value && typeof buildHistory !== 'undefined') {
    const undo=document.querySelector('[data-editor-action="undo"]'); if(undo) undo.disabled=!buildHistory.length;
  }
  updateScope();
  applyCapabilities();
}
function applyCapabilities() {
  if(!options) return;
  const local=options.local_api!==false;
  $('static-capability').hidden=local;
  for(const id of ['refresh-market','refresh-equipment','check-updates','prepare-builds']) $(id).hidden=!local;
  for(const option of $('depth').options) option.disabled=!local && option.value!=='precomputed';
  if(!local) {
    $('depth').value='precomputed'; $('duration').value='120';
    $('full-flight').checked=true; $('allow-scatterguns').checked=false;
  }
  for(const id of ['duration','allow-scatterguns','full-flight']) {
    const input=$(id), label=document.querySelector(`label[for="${id}"]`) || input.closest('label');
    const hidden=!local;
    if(label) label.hidden=hidden;
    input.hidden=hidden;
    const hint=input.nextElementSibling?.classList.contains('hint')?input.nextElementSibling:label?.nextElementSibling?.classList.contains('hint')?label.nextElementSibling:null;
    if(hint) hint.hidden=hidden;
  }
}
let buildIndex, stockIndex;
const shipDetails=new Map(), stockSources=new WeakMap();
const expandedStockResults=new WeakSet();
async function loadBuildIndex() {
  const source=options.precomputed;
  if(!source?.ready) throw Error("Ready-made builds aren't prepared yet. Press Prepare ready-made builds under Game data and prices, or choose a fresh search under More limits.");
  if(buildIndex?.generation===source.generation && buildIndex.market_version===source.version) return buildIndex;
  const index=BuildRanking.decode(await api(source.url));
  if(index.schema!==1 || index.generation!==source.generation || index.data.revision!==options.data.revision || index.model_version!==options.model_version)
    throw Error('The game data changed. Reload the page.');
  buildIndex=index; return index;
}
async function loadShipDetail(index,entry) {
  const key=index.generation+':'+entry.ship.id;
  if(!shipDetails.has(key)) {
    const path=index.dynamic ? '/api/stock-detail?'+new URLSearchParams({generation:index.generation,ship:entry.ship.id}) :
      `/precomputed/${index.generation}/${entry.file}`;
    const promise=api(path);
    shipDetails.set(key,promise);
    promise.catch(()=>shipDetails.delete(key));
  }
  return shipDetails.get(key);
}
async function rankStock(request) {
  const isCurrent=index=>index?.data.revision===options.data.revision && index.model_version===options.model_version &&
    index.market_downloaded_at===(options.market.downloaded_at ?? null) && index.fitted_reference?.version===options.fitted_reference?.version;
  if(!isCurrent(stockIndex)) {
    const index=BuildRanking.decode(await api('/stock.json'));
    if(index.schema!==1) throw Error('Please reload the page to get the latest ships.');
    if(!isCurrent(index)) {
      await loadOptions();
      if(!isCurrent(index))
        throw Error('The ship data was updating. Please try again.');
      request={...request, revision:options.data.revision, model_version:options.model_version};
    }
    stockIndex={...index,market:options.market,sourceOptions:options};
  }
  if(request.guided && view==='guided' && answers.activities?.includes('stealth')) {
    const matches=ratings=>ratings && ratings.revision===stockIndex.data.revision &&
      ratings.model_version===stockIndex.model_version && ratings.equipment_date===(options.equipment.downloaded_at ?? null);
    if(!matches(stockIndex.stealth)) {
      const ratings=await api('/stealth.json');
      if(!matches(ratings)) throw Error('The Stealth ratings and shop listings changed. Refresh the page to use the new ratings.');
      stockIndex.stealth=ratings;
    }
  }
  const report=request.guided && view==='guided' ? SessionPicks.rank(stockIndex,request,answers) : BuildRanking.rank(stockIndex,request);
  stockSources.set(report,stockIndex);
  return report;
}
async function stockBuild(report,row) {
  const activity=row.pick_for || row.activities[0];
  if(activity==='combat' && row.combat_fit) row=row.combat_fit;
  const index=stockSources.get(report), entry=index.ships.find(e=>e.ship.id===row.ship.id);
  const details=row.id==='facts'?{}:{[row.ship.id]:await loadShipDetail(index,entry)};
  const request=report.requests?.[activity] || report.request;
  const build=BuildRanking.hydrate(index,{...report,request,results:[row]},details).results[0];
  return stampBankBuild(build,index.sourceOptions);
}
async function openStock(report, row) {
  const request=readRequest('ship');
  if(!request.ship) {setStatus('Choose a ship to continue.','error'); return;}
  setBusy(true); setStatus('Opening its standard parts…');
  try {
    let build;
    if(row?.quiet) {
      const quiet=row.quiet;
      build=options.local_api===false ? await api('/'+quiet.file) : await api('/api/evaluate',{
        ship:request.ship,revision:request.revision,model_version:request.model_version,
        swaps:quiet.swaps,pips:quiet.pips,profile:'stealth_mode'});
      if(build.ship.id!==request.ship || build.data.revision!==request.revision || build.model_version!==request.model_version ||
          build.metrics.em!==quiet.em || build.metrics.ir!==quiet.ir)
        throw Error('The rated Stealth fit changed. Search again for the current fit.');
    }
    else if(report && row.id!=='facts') build=await stockBuild(report,row);
    else if(options.local_api!==false) build=await api('/api/evaluate',{ship:request.ship,revision:request.revision,
      model_version:request.model_version,duration:request.search.duration,full_flight_power:request.search.full_flight_power});
    else {
      const source=options;
      const index=report ? stockSources.get(report) : await loadBuildIndex();
      const entry=index.ships.find(e=>e.ship.id===request.ship);
      if(!entry) throw Error("This ship isn't in the ready-made builds.");
      const detail=await loadShipDetail(index,entry);
      if(detail.generation!==index.generation || detail.ship!==request.ship) throw Error('The game data changed. Reload the page.');
      if(!detail.baseline) throw Error("This ship's standard parts aren't on record.");
      build=stampBankBuild({...detail.baseline,data:index.data},index.sourceOptions || source);
    }
    if(!await chooseFit(build,request)) return;
    if(lastResult && lastResult.request.ship!==request.ship) clearResults();
    if(report) {setBusy(false);focusSection($('goal'));}
    setStatus(row?.quiet?'The ranked Stealth fit is open.':'Standard parts opened. Change a part, or choose what to improve.');
    return true;
  } catch(error) {
    setStatus(error.message,'error',()=>openStock(report,row));
    focusSection($('search-status'));
  } finally {setBusy(false);}
}
async function rankBuilds(request) {
  const source=options;
  const index=await loadBuildIndex(), started=performance.now();
  const report=BuildRanking.rank(index,request);
  report.precomputed.ranking_ms=performance.now()-started;
  const details=Object.fromEntries(await Promise.all([...new Set(report.results.filter(r=>r.id!=='facts').map(r=>r.ship.id))].map(async id=>{
    const entry=index.ships.find(e=>e.ship.id===id); return [id,await loadShipDetail(index,entry)];
  })));
  const hydrated=BuildRanking.hydrate(index,report,details);
  hydrated.results=hydrated.results.map(build=>stampBankBuild(build,source));
  return hydrated;
}
async function runJob(path, body) {
  const job = await api(path, body);
  sessionStorage.setItem('citizensolver-job', JSON.stringify({id:job.id, path}));
  return await followJob(job.id, path);
}
async function followJob(id, path) {
  // The server performs the work once; the UI follows its progress.
  const preparing=path==='/api/precompute';
  let available=false;
  for (;;) {
    const state = await api('/api/jobs/' + id);
    if (state.status==='error' || state.status==='complete') {
      if (!preparing) sessionStorage.removeItem('citizensolver-job');
      if (state.status==='error') throw new Error(state.error);
      return state.result;
    }
    const p = state.progress;
    if (preparing) {
      renderPreparation({...options.preparation,...p,state:'running'});
    } else {
      if(path!=='/api/search' && p.total && !available) {
        await loadOptions(); available=options.precomputed?.ready;
        if(available) setBusy(false);
      }
      if (p.total) {$('progress').max = p.total; $('progress').value = p.done;}
      else $('progress').removeAttribute('value');
      setStatus(path!=='/api/search' && p.total ? `Preparing saved builds · ${p.ship} · ${p.done} of ${p.total} ships complete` : path.includes('refresh') ? 'Refreshing source reports…' : `Searching ${p.ship} · ${p.done} of ${p.total || '…'} ships complete`);
    }
    await new Promise(resolve => setTimeout(resolve, 800));
  }
}
function download(value, name) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value,null,2)], {type:'application/json'}));
  const link = document.createElement('a'); link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const displayMetrics = [
  ['reference_duration_dps','Damage per second',''], ['shield_hp','Shield strength',''],
  ['shield_regen','Shield recharge','a second'], ['cargo_scu','Cargo','SCU'],
];
const round=ShipUI.round;
function weaponReachHTML(weapons, minimum) {
  if (!weapons?.length) return '';
  const groups = new Map();
  for (const weapon of weapons) {
    const group = groups.get(weapon.id) || {...weapon, count:0, burst:0, sustained:0};
    group.count++; group.burst += weapon.burst_dps; group.sustained += weapon.sustained_dps;
    groups.set(weapon.id, group);
  }
  const pellets = weapons.some(w => w.pellets_per_shot > 1);
  const rows = [...groups.values()].map(w => `<tr><td>${w.count} × ${escapeHTML(w.name)}</td><td>${w.range_m==null?'':number(w.range_m)+' m'}</td><td>${round(w.sustained)}</td><td>${round(w.burst)}</td>${pellets?`<td>${number(w.pellets_per_shot)}</td>`:''}</tr>`).join('');
  return `<section class="fit-details weapon-reach" aria-label="Guns"><strong>Guns</strong>${minimum ? `<p>Every gun reaches at least ${number(minimum)} m.</p>` : ''}<div class="table-wrap"><table><thead><tr><th>Gun</th><th>Reach</th><th>Damage per second, steady</th><th>First seconds</th>${pellets?'<th>Pellets a shot</th>':''}</tr></thead><tbody>${rows}</tbody></table></div></section>`;
}
function referenceDamageHTML(build) {
  const targets = build.reference_damage?.targets || {};
  const cards = ['small','medium','large'].filter(band => targets[band]?.duration_dps != null).map(band => {
    const name = targets[band].target?.name;
    return `<div class="metric"><label>${band[0].toUpperCase()+band.slice(1)} ship${name ? `, like the ${escapeHTML(SessionPicks.shortName(name))}` : ''}</label><strong>${round(targets[band].duration_dps)}</strong></div>`;
  }).join('');
  return cards ? `<section class="fit-details reference-damage" aria-label="Damage per second against ships"><strong>Damage per second against ships</strong><div class="metric-grid">${cards}</div></section>` : '';
}
function missileHTML(missiles) {
  if (!missiles?.count) return '';
  const rows = (missiles.groups || []).map(r=>`<tr><td>${r.count} × ${escapeHTML(r.name)}</td><td>${round(r.single_round_damage)}</td><td>${r.export_damage_per_round == null ? '' : round(r.count*r.export_damage_per_round)}</td></tr>`).join('');
  return `<section class="fit-details missiles" aria-label="Missiles and bombs"><strong>Missiles and bombs · ${number(missiles.count)} aboard</strong>${missiles.carried_damage ? `<p>${round(missiles.carried_damage)} damage in all.</p>` : ''}${rows ? `<div class="table-wrap"><table><thead><tr><th>Missile or bomb</th><th>Damage each</th><th>Damage in all</th></tr></thead><tbody>${rows}</tbody></table></div>` : ''}</section>`;
}
function fittedSystemsHTML(build) {
  const shields = build.shield_configuration;
  if (!shields?.active?.length) return '';
  const names = rows => (rows || []).map(s=>escapeHTML(s.name)).join(', ');
  return `<section class="fit-details"><strong>Shields</strong><p>In use: ${names(shields.active)}.${shields.spares?.length ? ` Spare, not in use: ${names(shields.spares)}.` : ''}</p></section>`;
}
function shipMarketHTML(market) {
  const rows = (offers, mode) => offers.filter(p=>p.price!=null).map(p=>`<tr><td>${mode}</td><td>${escapeHTML(p.name)}</td><td>${number(p.price)}${mode==='Rent'?' a day':''}</td></tr>`).join('');
  const body = rows(market.locations || [],'Buy') + rows(market.rental_locations || [],'Rent');
  return body ? `<details class="fit-details ship-prices"><summary>Where to buy or rent it</summary><div class="table-wrap"><table><thead><tr><th></th><th>Where</th><th>aUEC</th></tr></thead><tbody>${body}</tbody></table></div></details>` : '';
}
function resultDetailsHTML(r,report) {
  const m=r.metrics, market=r.market || {}, cargoOnly=r.kind==='ship';
  const rows=r.loadout || [];
  const changed=row=>r.parts_owned ? r.parts_owned[row.port]!==row.id : row.changed;
  const changedPorts=rows.filter(changed).length;
  const changeLabel=r.parts_owned?'changed':'new';
  const changeSummary=r.parts_owned?`${changedPorts} ${changedPorts===1?'slot':'slots'} changed`:`${changedPorts} new`;
  const baseline=r.stock_comparison?.result || (report.baseline?.ship.id===r.ship.id ? report.baseline:null);
  const pips=r.power?.allocation || {};
  const loadout=rows.map(i=>`<tr><td>${escapeHTML(ShipUI.portLabel(i))}</td><td class="${changed(i)?'changed':''}">${escapeHTML(i.name)}${changed(i)?' · '+changeLabel:''}</td><td>${escapeHTML(ShipUI.partKind(i.type,i.size))}</td><td>${pips[i.port] ?? (i.type==='WeaponGun'?'Shared':'')}</td></tr>`).join('');
  const extraStats=[...displayMetrics,['signature','Radar signature','',true],['maneuverability_score','Handling','/ 100',false,100],['max_speed','Top speed','m/s'],['scm_speed','Combat speed','m/s'],['roll','Roll speed','° a second'],['sustained_dps','Gun damage per second, steady',''],['burst_dps','Gun damage per second, first seconds',''],['hull_hp','Hull strength',''],['armor_hp','Armor strength','']];
  const weights=report.request.search.weights || {};
  return `${shipMarketHTML(market)}
    ${r.shopping?.items?.length?`<details class="fit-details"><summary>Parts to buy</summary>${ShipUI.shoppingHTML(r)}</details>`:''}
    <div class="metric-grid">${extraStats.map(s=>metricHTML(m,s,baseline,r.parts_owned?'your starting fit':'standard parts')).join('')}</div>
    ${referenceDamageHTML(r)}${missileHTML(r.missiles)}
    ${cargoOnly?'':weaponReachHTML(r.weapons,report.request.search.min_range)+fittedSystemsHTML(r)}
    ${cargoOnly || !rows.length?'':`<details class="fit-details"><summary>Parts and power${changedPorts?' · '+changeSummary:''}</summary>${r.power?`<p>Power used: ${number(r.power.used)} of ${number(r.power.available)}.${r.cooling?` Cooling used: ${round(r.cooling.demand)} of ${round(r.cooling.available)}.`:''}</p>`:''}<div class="table-wrap"><table><thead><tr><th>Slot</th><th>Part</th><th>Kind</th><th>Power</th></tr></thead><tbody>${loadout}</tbody></table></div>${pips.weapons?`<p>Power for the guns: ${number(pips.weapons)}.</p>`:''}</details>`}
    ${r.priority_scores?`<details class="fit-details"><summary>Why it ranks here</summary><div class="table-wrap"><table><thead><tr><th>What matters</th><th>Your share</th><th>Its score out of 100</th><th>Points</th></tr></thead><tbody>${Object.entries(r.priority_scores).map(([k,v])=>`<tr><td>${definitions[k][0]}</td><td>${weights[k]}%</td><td>${round(v)}</td><td>${round(v*weights[k]/100)}</td></tr>`).join('')}</tbody></table></div></details>`:''}`;
}
function stockDetail(panel,report,row) {
  if(panel.dataset.loading || panel.dataset.loaded) return;
  panel.dataset.loading='true';
  const content=panel.querySelector('.stock-detail-content');
  content.innerHTML='<p role="status">Loading parts and prices…</p>';
  stockBuild(report,row).then(build=>{
    content.innerHTML=resultDetailsHTML(build,report);
    panel.dataset.loaded='true';
  }).catch(error=>{
    content.innerHTML=`<p role="status">${escapeHTML(error.message)}</p><button class="quiet" type="button">Try again</button>`;
    content.querySelector('button').onclick=()=>stockDetail(panel,report,row);
  }).finally(()=>delete panel.dataset.loading);
}
function renderResultCards(container,report,rows,offset=0) {
  if(report.session) {
    container.innerHTML=rows.map((row,index)=>ShipUI.sessionCardHTML(row,index+offset,report,options.activities)).join('');
    container.querySelectorAll('img.ship-pic').forEach(img=>img.addEventListener('error',()=>{
      img.replaceWith(Object.assign(document.createElement('span'),{className:'ship-pic ship-pic-none',innerHTML:`<span>${escapeHTML(img.alt)}</span>`}));
    },{once:true}));
    return;
  }
  const lazy=stockSources.has(report);
  container.innerHTML=rows.map((row,index)=>ShipUI.cardHTML(row,index+offset,report,
    lazy?'<div class="stock-detail-content"></div>':resultDetailsHTML(row,report))).join('');
  if(lazy) container.querySelectorAll('.card-details').forEach((panel,index)=>{
    panel.addEventListener('toggle',()=>{if(panel.open) stockDetail(panel,report,rows[index]);});
  });
  container.querySelectorAll('img').forEach(img=>img.addEventListener('error',()=>{
    img.hidden=true;
  },{once:true}));
}
function resultRow(report,index) {
  return index<report.results.length?report.results[index]:report.remaining?.[index-report.results.length];
}
function emptyResults(report) {
  const {request,suggestion}=report;
  if(report.session) {
    const money=amount=>request.max_usd!=null?'$'+number(amount):number(amount)+' aUEC';
    const raise=suggestion?.amount!=null;
    const carry=report.session.companion.length;
    return `<div class="empty has-art"><img class="empty-art" src="/brand/empty-search.webp" width="170" height="170" alt=""><div><h3>${carry?'No confirmed carriers match your search':'No ship fits every answer'}</h3>
      <p>${raise?`A budget of ${escapeHTML(money(suggestion.amount))} brings in the ${escapeHTML(SessionPicks.shortName(suggestion.ship))}.`
        :carry>1?'No documented load matches all of your carry choices. Try selecting fewer types.':carry?'Try another carry category, or clear your choice to search without a carry requirement.':'Try another answer, or skip one.'}</p>
      ${raise?`<button type="button" class="btn btn-plain btn-small" data-suggest>Raise my budget to ${escapeHTML(money(suggestion.amount))}</button>`:''}
      ${carry?`<button type="button" class="btn btn-plain btn-small" data-clear-companion>Clear carry ${carry===1?'choice':'choices'}</button>`:''}</div></div>`;
  }
  return `<div class="empty has-art"><img class="empty-art" src="/brand/empty-search.webp" width="170" height="170" alt=""><div><h3>No fit meets these limits</h3><p>${report.skipped.length?'The list below says why each ship was left out. ':''}Try loosening a limit${report.precomputed && options.local_api!==false?', or choose a new search under More limits':''}.</p></div></div>`;
}
function sessionContext(report) {
  const a=report.session, q=SessionPicks.QUESTIONS, amount=report.request.max_usd ?? report.request.max_auec;
  const word=(key,value)=>q[key][1].find(([id])=>id===value)?.[1];
  return [a.people?a.people+' people aboard':word('who',a.who), a.solo==='yes'?'Useful alone too':a.solo==='no'?'Crew outings only':null,
    ...a.activities.map(id=>word('activities',id)), word('focus',a.focus), ...a.companion.map(id=>word('companion',id)),
    amount!=null&&(report.request.max_usd!=null?'Up to $'+number(amount):'Up to '+number(amount)+' aUEC')].filter(Boolean).join(' · ');
}
// Why a ship was left out, in the words a player would use.
const SKIP_WORDS=[[/^Over the (AUEC|USD) budget$/,'Costs more than your budget'],[/^No recorded AUEC price$/,'No in-game price'],[/^No recorded USD price$/,'No pledge price'],
  [/^No recorded in-game shop listing$/,'Not sold in game'],[/^Hangar fit is not known$/,'Hangar size not known'],[/^Requires a larger hangar$/,'Needs a bigger hangar'],
  [/^No recorded acquisition route/,"Can't be bought in game or on the pledge store"],[/^Ship identity\/acquisition unreviewed/,'Not yet matched to a ship you can buy'],
  [/^Needs a carrier ship/,'Has no quantum drive, so it needs a carrier ship'],[/^Hidden by ship review: Mission copy/,'A mission-only copy'],
  [/^Hidden by ship review: Superseded export duplicate/,'A duplicate of another ship'],[/^Hidden by ship review: Non-player/,"Players can't own it"],
  [/^Hidden by ship review/,'Not a ship players can buy'],[/^Ship size unknown$/,'Size not known'],[/^Outside selected ship size band$/,'Not the size you chose'],
  [/^Hauling requires positive known cargo-grid capacity$/,'No cargo space'],[/^Cargo capacity (unknown|is not known)$/,'Cargo space not known'],
  [/^Cargo capacity is below your minimum$/,'Less cargo than you asked for'],[/^No precomputed fit meets these limits/,'No ready-made build meets your limits'],
  [/^No modeled feasible build satisfies/,'No build meets your limits']];
const plainSkip=reason=>SKIP_WORDS.find(([pattern])=>pattern.test(reason || ''))?.[1] || reason;
function showResults(report) {
  $('selected-fit').hidden = true;
  views[view].report = report;
  lastResult = report; $('export').hidden = !!report.session;
  if(report.session) {
    $('result-context').textContent=sessionContext(report);
    const n=report.ships_qualified;
    setStatus(n && report.session.companion.length ? `${number(n)} ${n===1?'ship has':'ships have'} ${report.session.companion.length>1?'a documented load for all your carry choices':'a confirmed fit for what you want to carry'}.`
      : n?`${number(n)} ${n===1?'ship fits':'ships fit'} your answers.${n>report.results.length?' These fit best.':''}`:'');
    $('result-limits').hidden=true;
    if(report.session.activities.includes('stealth') && report.session.activities.length>1) {
      const complete=[...report.results,...report.remaining].filter(row=>Object.keys(row.category_fit).length===report.session.activities.length).length;
      const coverage=report.session.activities.length===2?'both choices':'all three choices';
      setStatus(`${complete} rated for ${coverage} · ${n-complete} partial matches. The combined fit gives each choice equal weight.`);
    }
    if(report.results.length) renderResultCards($('results'),report,report.results);
    else $('results').innerHTML=emptyResults(report);
    moreShips(report);
    showExclusions(report);
    return;
  }
  const request=report.request, amount=request.max_usd ?? request.max_auec;
  const context=request.scope==='ship' ? SessionPicks.shortName(report.results[0]?.ship.name || options.ships.find(s=>s.id===request.ship)?.name || '') :
    options.objectives.find(o=>o.id===request.goal)?.name;
  const budget=request.scope==='class' && amount!=null ? request.max_usd!=null?'Up to $'+number(amount):'Up to '+number(amount)+' aUEC' : '';
  const partsBudget=request.max_parts_auec==null?'':'Up to '+number(request.max_parts_auec)+' aUEC for parts';
  $('result-context').textContent=[context,budget,partsBudget].filter(Boolean).join(' · ');
  const count = report.results.length;
  setStatus(request.scope==='ship' ? `${count} ${count===1?'build':'builds'} found.` : `${count} ${count===1?'build':'builds'} from ${number(report.ships_eligible)} ships.`);
  $('result-limits').hidden = true;
  if(count) renderResultCards($('results'),report,report.results);
  else $('results').innerHTML=emptyResults(report);
  moreShips(report);
  showExclusions(report);
}
function showExclusions(report) {
  $('exclusions').hidden = !report.skipped.length;
  $('exclusions').querySelector('summary').textContent = `${report.skipped.length} ${report.skipped.length===1?'ship':'ships'} left out · see why`;
  const labels=new Map(ShipUI.pickerRows(options.ships,options.market).map(s=>[s.id,s.label]));
  $('exclusions').querySelector('div').innerHTML = report.skipped.map(s=>`<p><strong>${escapeHTML(labels.get(s.ship) || s.name || s.ship)}</strong> — ${escapeHTML(plainSkip(s.reason))}</p>`).join('');
}
function moreShips(report) {
  if(!report.remaining?.length) return;
  const remaining=report.remaining.length, count=report.results.length;
  $('results').insertAdjacentHTML('beforeend','<section class="remaining-ships"><button type="button" class="btn btn-plain" aria-controls="more-stock-ships"></button><div id="more-stock-ships"></div></section>');
  const button=$('results').querySelector('.remaining-ships button'), more=$('more-stock-ships');
  const update=()=>{
    const expanded=expandedStockResults.has(report);
    const qualification=report.session ? ` that ${remaining===1?'fits':'fit'}` : ' that qualify';
    button.textContent=`${expanded?'Hide':'Show'} ${remaining} more ${remaining===1?'ship':'ships'}${qualification}`;
    button.setAttribute('aria-expanded',String(expanded));
    more.hidden=!expanded;
    if(expanded && !more.hasChildNodes()) renderResultCards(more,report,report.remaining,count);
  };
  button.onclick=()=>{
    if(expandedStockResults.has(report)) expandedStockResults.delete(report);
    else expandedStockResults.add(report);
    update();
  };
  update();
}
const UPDATE_WORDS = {checking:'Checking for new game data.', current:'Your game data is up to date.', activated:'New game data is in use.',
  held:'The update needs review. The current game data is still in use.', failed:'Could not update game data. The current data is still in use.',
  fallback:'Using the last game data that worked.'};
function renderPreparation(progress=options.preparation) {
  const ready=options.precomputed?.ready;
  const running=manualPreparation || progress?.state==='running';
  $('prepare-builds').disabled=running;
  let message=ready ? 'Ready-made builds are prepared.' : "Ready-made builds aren't prepared yet.";
  if (running) {
    message=`${progress?.resuming ? 'Resuming' : 'Preparing'} ready-made builds.`;
    if (progress?.total) {
      message+=` ${number(progress.done ?? 0)} of ${number(progress.total)} ships complete.`;
      if (progress.ship) message+=` Working on ${progress.ship}.`;
    }
  } else if (progress?.state==='failed') {
    message='Could not prepare ready-made builds.';
    if (progress.error) message+=` ${progress.error}`;
  }
  if (ready && (running || progress?.state==='failed')) message+=' Existing ready-made builds are available.';
  const status=$('build-catalogue');
  if (status.textContent!==message) status.textContent=message;
}
async function loadOptions(initial = false) {
  const previous=options;
  options = await api('/options.json');
  const reviewed=source=>JSON.stringify(source.ships.filter(ship=>ship.gun_ownership).map(ship=>[ship.id,ship.gun_ownership]));
  const gunControlsChanged=previous && reviewed(previous)!==reviewed(options);
  if (gunControlsChanged) stockIndex=undefined;
  renderPreparation();
  applyCapabilities();
  $('equipment-cache').textContent = options.equipment.downloaded_at ? `Shop prices from ${new Date(options.equipment.downloaded_at).toLocaleDateString()}.` : 'No shop prices yet, so only standard parts are used.';
  $('game-version').textContent = 'Star Citizen '+options.data.game_version.split('-')[0];
  const markets = options.ships.map(s=>options.market.ships[s.id.toLowerCase()] || {});
  $('coverage').textContent = `${options.ships.length} ships · ${markets.filter(m=>m.auec>0).length} in-game prices`;
  $('source-info').textContent = `Ships: Star Citizen game files via the Star Citizen Wiki · Prices: UEX and FleetYards${options.market.downloaded_at?', '+new Date(options.market.downloaded_at).toLocaleDateString():''}`;
  if (initial) {
    renderQuestions();
    $('goal').replaceChildren(...options.objectives.filter(o=>!['catalogue','pve','pvp'].includes(o.id)).map(o=>new Option(o.name,o.id)));
    $('role').append(...options.roles.map(r=>new Option(r,r)));
    $('role').value = '';
    $('goal').value = 'custom';
    shipOptions();
    const meteor = options.ships.find(s=>s.id.toLowerCase()==='rsi_meteor');
    if (meteor) $('ship').value = meteor.id;
  }
  shipFacts(); updateScope();
  if ((initial || gunControlsChanged) && typeof renderLibrary === 'function') renderLibrary();
  if (!initial && gunControlsChanged && typeof renderChosen==='function' && chosenBuild && selectedFitView===view) renderChosen();
  const update = options.updates || {};
  const reason = ['held','failed','fallback'].includes(update.state) && update.message;
  $('update-status').textContent = reason || UPDATE_WORDS[update.state] || '';
  $('data-provenance').textContent = `Game data from Star Citizen ${options.data.game_version.split('-')[0]}${options.data.downloaded_at?', '+new Date(options.data.downloaded_at).toLocaleDateString():''}.`;
}
async function submit(event, moveFocus = true) {
  event.preventDefault();
  if (busy || !options) return;
  if (scope()==='ship' && !$('ship').value) {setStatus('Choose a ship to continue.', 'error'); return;}
  const invalid=viewControls[view].map($).find(el=>!el.disabled && !el.closest('[hidden]') && !el.validity.valid);
  if(invalid) {
    const details=invalid.closest('details');
    if(details) details.open=true;
    invalid.reportValidity();
    return;
  }
  const request = readRequest();
  if(view==='guided' && !SessionPicks.hasPreference(SessionPicks.normal(answers),request)) {
    clearResults();setStatus(finderPrompt);
    if(moveFocus) focusSection($('search-status'));
    return;
  }
  storePreferences();
  // Changing an answer refreshes the shortlist in place, without moving the page.
  const loadingStealth=view==='guided' && answers.activities?.includes('stealth') &&
    (!stockIndex?.stealth || stockIndex.stealth.equipment_date!==(options.equipment.downloaded_at ?? null));
  const quiet=!moveFocus && view==='guided' && stockIndex && !loadingStealth;
  if(!quiet) {setBusy(true); setStatus(loadingStealth?'Comparing Stealth mode fits…':view==='guided'?'Finding your ships…':'Searching…');}
  try {
    const start=view==='owned' ? startingFit(request.ship) : null;
    if(view==='owned') {
      request.upgrade=true;
      if(options.local_api!==false && request.goal!=='cargo' && selectedFitView==='owned' &&
          chosenBuild?.ship.id===request.ship && BuildLibrary.isStealth(chosenBuild))
        throw Error('Switch off Stealth mode on the selected build before looking for upgrades.');
      if(start && options.local_api!==false && request.goal!=='cargo') {
        const chosen=selectedFitView==='owned' && chosenBuild?.ship.id===request.ship ? chosenBuild : null;
        const seed=chosen && !buildCompatibility(chosen) ? chosen : start.build;
        request.search.seed_swaps={...seed.swaps};
        request.search.mounts={...seed.mounts};
        request.search.locks=seed===chosen ? chosenLocks() : start.locks;
        Object.assign(request,startFields(start.build,request.search.mounts));
      }
      if(options.local_api===false && request.goal!=='cargo' && (start || request.max_parts_auec!=null)) {
        clearResults();
        if(start) {
          const handoff=BuildLibrary.create(start.name,start.build,{...request,people:Number($('fight-people').value) || 1},
            start.locks,start.scenario);
          if(!await chooseFit(handoff.result,handoff.request,handoff)) return;
          setStatus('To compare from your fitted parts, use Open on my computer on this build and set it as your starting fit there.');
        } else {
          if(!await openStock()) return;
          setStatus('Use Open on my computer to search within this parts budget.');
        }
        if(moveFocus) focusSection($('search-status'));
        return;
      }
    }
    const useBank=options.local_api===false || !request.upgrade && $('depth').value==='precomputed' && options.precomputed?.ready;
    const report=await (request.role_first ? rankStock(request) : useBank ? rankBuilds(request) : runJob('/api/search', request));
    if(options.local_api===false && request.upgrade && ['shields','shield_regen'].includes(request.goal)
      && report.results[0]?.loadout.some(row=>row.changed && row.type!=='Shield')) {
      clearResults();
      if(!await openStock()) return;
      setStatus('The ready-made shield upgrade includes other parts. Use Open on my computer to price a shield-only change.');
      if(moveFocus) focusSection($('search-status'));
      return;
    }
    showResults(report);
    if(selectedFitView===view) selectedFitView=null;
    views[view].dirty=false;
    if(moveFocus) focusSection($('results-heading'));
  } catch(error) {
    setStatus(error.message,'error',()=>submit({preventDefault(){}}));
    if(moveFocus) focusSection($('search-status'));
  } finally {if(!quiet) setBusy(false);}
}
renderPriorityControls();
$('solver').addEventListener('submit', submit);
$('solver').addEventListener('input', event => {
  if (event.target.name !== 'view' && !event.target.closest('#selected-fit, .library-panel')) markDirty();
});
$('solver').addEventListener('change', event => {
  if (event.target.name === 'scope') updateScope();
  if (event.target.name === 'view') $('priorities').className = 'priorities ' + event.target.value;
  if(!event.target.closest('#selected-fit, .library-panel')) storePreferences();
});
$('priorities').addEventListener('input',storePreferences);
$('ship-filter').addEventListener('input', shipOptions); $('ship').addEventListener('change', shipFacts);
$('goal').addEventListener('change',updateGoal);
$('stock-start').addEventListener('click',()=>{
  declaredStart=null;
  showUpgradeStart();
  openStock();
});
$('retention').addEventListener('input', () => {$('retention-value').textContent = $('retention').value + '%';});
document.querySelectorAll('[data-preset]').forEach(button => button.addEventListener('click', () => {
  const preset = presets[button.dataset.preset]; weights = makeWeights(preset.weights); $('goal').value = 'custom';
  document.querySelectorAll('[data-preset]').forEach(b=>b.classList.toggle('active',b===button));
  updateWeights(); updateGoal(); $('preset-description').textContent = preset.text; markDirty(); storePreferences();
}));
$('export').addEventListener('click', () => download(lastResult, 'citizensolver-results.json'));
$('results').addEventListener('click', event => {
  if(event.target.closest('[data-find-ship]') && !busy) {switchView('guided'); return;}
  if(event.target.closest('[data-clear-companion]') && !busy) {
    answers.companion=[];
    showAnswers(); storePreferences();
    submit({preventDefault(){}});
    return;
  }
  if(event.target.closest('[data-suggest]') && !busy) {
    const suggestion=lastResult.suggestion;
    if(suggestion.amount!=null) {
      $('budget-band').value='custom'; $('custom-budget').hidden=false;
      $('budget-currency').value=suggestion.filter==='max_usd'?'usd':'auec'; $('budget').value=suggestion.amount;
    } else $(suggestion.filter==='ship_size'?'ship-size':'crew').value='';
    submit({preventDefault(){}});
    return;
  }
  const upgrade=event.target.closest('[data-upgrade]');
  if(upgrade && !busy) {
    const report=lastResult, build=resultRow(report,Number(upgrade.dataset.upgrade));
    switchView('owned',false);
    selectShip(build.ship.id);
    const a=report.session;
    if(a) {
      const combat=build.activities?.includes('combat');
      $('goal').value=combat?'fitted_combat':'shields';
      $('fight-people').value=a.jobs==='passengers'?1:a.who==='group'?3:a.who==='friend'?2:1;
      updateGoal();
    }
    storePreferences();
    openStock(report,build);
  }
  const compare=event.target.closest('[data-compare-ship]');
  if(compare && !busy) compareResult(lastResult,resultRow(lastResult,Number(compare.dataset.compareShip)));
  const choose = event.target.closest('[data-choose]');
  if (choose && !busy) chooseFit(lastResult.results[Number(choose.dataset.choose)], lastResult.request);
  const save = event.target.closest('[data-save]');
  if (save && lastResult) {const build = lastResult.results[Number(save.dataset.save)]; if (build.kind === 'ship') download(build, build.ship.id+'-ship.json'); else chooseFit(build, lastResult.request).then(opened=>{if(opened) {document.querySelector('[data-editor-action="save"]').click(); $('save-status').focus();}});}
});
$('refresh-equipment').addEventListener('click', async () => {
  setBusy(true);
  try {await runJob('/api/equipment/refresh', {}); await loadOptions(); setStatus('Shop prices updated. Search again to use them.');}
  catch(error) {setStatus(error.message, 'error');}
  finally {setBusy(false);}
});
$('refresh-market').addEventListener('click', async () => {
  setBusy(true);
  try {await runJob('/api/market/refresh', {}); await loadOptions(); setStatus('Prices updated. Search again to use them.');}
  catch(error) {setStatus(error.message, 'error');}
  finally {setBusy(false);}
});
async function initialise() {
  try {
    setStatus('Loading ships…');
    await loadOptions(true);
    viewDefaults=captureSettings([...viewControls.advanced,'parts-budget']);
    views.owned.settings={controls:{goal:'shields'}};
    restorePreferences();
    $('solve').disabled = false; $('solve-priorities').disabled = false;
    // The guided page opens with its own empty shortlist that says what to do.
    setStatus(view==='guided'?'':'Set what you need, then press the button.');
    if (location.hash.startsWith('#build=')) await openSharedBuild(location.hash);
    const pending = options.local_api===false ? null : JSON.parse(sessionStorage.getItem('citizensolver-job') || 'null');
    if (pending?.path==='/api/precompute') sessionStorage.removeItem('citizensolver-job');
    else if (pending) {
      setBusy(true);
      const result = await followJob(pending.id, pending.path);
      if (pending.path === '/api/search') showResults(result); else {await loadOptions(); setStatus('Prices updated.');}
      setBusy(false);
    }
  } catch(error) {
    sessionStorage.removeItem('citizensolver-job');
    if(options) setBusy(false);
    setStatus('Something went wrong: '+error.message,'error',viewDefaults?null:initialise);
  }
}
window.addEventListener('load',()=>{
  if(typeof PriorityBudget!=='undefined' && typeof BuildLibrary!=='undefined' && typeof ShipUI!=='undefined' &&
    typeof BuildRanking!=='undefined' && typeof SessionPicks!=='undefined' && typeof chooseFit==='function' && typeof renderLibrary==='function')
    $('startup-error').hidden=true;
});
window.addEventListener('DOMContentLoaded',initialise,{once:true});
$('retry').addEventListener('click',()=>retryAction?.());

// ---------- Find a ship ----------
function renderQuestions() {
  const S=SessionPicks, q=S.QUESTIONS;
  const seg=(key,choices)=>`<div class="seg seg-wide" role="group" aria-labelledby="q-${key}">${choices.map(([value,label])=>
    `<button type="button" data-answer="${key}" data-value="${value}" aria-pressed="false">${escapeHTML(label)}</button>`).join('')}</div>`;
  const tiles=S.CHOICES.map(([id,label,tile])=>`<button type="button" class="activity-tile" data-answer="activities" data-value="${id}" aria-pressed="false">${tile?
    `<img src="/brand/tile-${tile}.webp" width="180" height="180" alt="" loading="lazy">`:`<span class="tile-art tile-${id}" aria-hidden="true"></span>`}<span>${escapeHTML(label)}</span></button>`).join('');
  const block=(key,body,extra='')=>`<fieldset class="question${key==='solo'?' follow-up':''}" data-question="${key}"${key==='solo'?' hidden':''}><legend id="q-${key}">${escapeHTML(q[key][0])}${extra}</legend>${body}</fieldset>`;
  $('guided-start').innerHTML='<p class="questions-lede">Skip any you like.</p>'+
    block('who',seg('who',q.who[1])+'<label id="group-count" hidden>People aboard, including the pilot <input id="people" type="number" min="3" step="1" placeholder="At least 3"></label>')+
    block('solo',seg('solo',q.solo[1])+'<label>Crew jobs<select id="crew-jobs"><option value="working">Everyone wants a job</option><option value="passengers">Some can ride along</option></select></label>')+
    block('activities',`<div class="activity-tiles">${tiles}</div>`,' <small>Pick up to two activities. You can also choose Stealth.</small>')+
    block('focus',seg('focus',q.focus[1]))+
    block('companion',seg('companion',q.companion[1]),' <small>Select each type you want to carry together.</small>')+
    '<button type="button" id="start-again">Start again</button>';
  $('crew-jobs').onchange=()=>{answers.jobs=$('crew-jobs').value;storePreferences();markDirty();};
  $('people').oninput=()=>{answers.people=Number($('people').value);storePreferences();};
  $('start-again').onclick=()=>{answers={}; $('budget-band').value=''; $('budget').value=''; $('custom-budget').hidden=true;clearResults();setStatus(finderPrompt);showAnswers();storePreferences();};
}
function showAnswers() {
  const a=SessionPicks.normal(answers);
  document.querySelectorAll('#guided-start [data-answer]').forEach(button=>{
    const key=button.dataset.answer, value=button.dataset.value;
    button.setAttribute('aria-pressed',String(Array.isArray(a[key])?a[key].includes(value):a[key]===value));
  });
  $('crew-jobs').value=a.jobs || 'working';
  $('group-count').hidden=a.who!=='group';
  $('people').value=a.people || '';
  document.querySelector('[data-question="solo"]').hidden=!['friend','group'].includes(a.who);
}
$('guided-start').addEventListener('click',event=>{
  const button=event.target.closest('[data-answer]');
  if(!button || busy) return;
  const key=button.dataset.answer, value=button.dataset.value;
  if(key==='activities' || key==='companion') {
    const current=SessionPicks.normal(answers)[key];
    const selected=current.includes(value);
    if(key==='activities' && value!=='stealth' && current.filter(id=>id!=='stealth').length>=2 && !selected) {setStatus('Choose up to two activities. Deselect one to change it.');return;}
    answers[key]=selected?current.filter(id=>id!==value):[...current,value];
  } else answers[key]=answers[key]===value?null:value;
  showAnswers(); storePreferences(); markDirty();
});
$('budget-band').addEventListener('change',()=>{
  $('custom-budget').hidden=$('budget-band').value!=='custom';
  if($('budget-band').value!=='custom') {$('budget-currency').value='auec'; $('budget').value=$('budget-band').value;}
});
for(const name of Object.keys(views)) $(name+'-view').addEventListener('click',()=>{
  if(busy || !viewDefaults) return;
  document.querySelector('.library-panel').hidden=true;
  if(view===name) focusSection($('setup-heading'));
  else switchView(name);
});
$('library-view').addEventListener('click',()=>{
  document.querySelector('.library-panel').hidden=false;
  focusSection($('library-heading'));
});
const plainCompare=[];
function renderPlainCompare(moveFocus=true) {
  const section=$('ship-comparison'); section.hidden=!plainCompare.length;
  if(!plainCompare.length) return;
  section.innerHTML=`<div class="compare-head"><h3>Compare ships</h3><button type="button" class="link-btn" id="clear-ship-comparison">Clear</button></div>${ShipUI.plainCompareHTML(plainCompare,options.activities,options.fitted_reference)}`;
  $('clear-ship-comparison').onclick=()=>{plainCompare.length=0;section.hidden=true;};
  if(moveFocus) focusSection(section.querySelector('h3'));
}
async function compareResult(report,row) {
  if(report.session) {
    if(!plainCompare.some(r=>r.ship.id===row.ship.id)) {if(plainCompare.length===3) plainCompare.shift(); plainCompare.push(row);}
    renderPlainCompare(); return;
  }
  if(!stockSources.has(report)) {addComparison(row); return;}
  setBusy(true);
  try {
    addComparison(await stockBuild(report,row));
    if(retryAction) setStatus('Added to comparison.');
  } catch(error) {
    setStatus(error.message,'error',()=>compareResult(report,row));
    focusSection($('search-status'));
  } finally {setBusy(false);}
}
function addComparison(build,name=build.ship.name,scenario={}) {
  const identity=BuildLibrary.fitIdentity(build,scenario);
  if(!compareShips.some(row=>row.identity===identity)) {
    if(compareShips.length===4) compareShips.shift();
    compareShips.push({build:structuredClone(build),market:structuredClone(ShipUI.comparisonMarket(build,options)),name,identity,scenario:{...scenario}});
  }
  renderShipComparison();
  focusSection($('ship-comparison').querySelector('h3'));
}
function renderShipComparison() {
  if(view==='guided') return renderPlainCompare(false);
  const section=$('ship-comparison'); section.hidden=!compareShips.length;
  const builds=compareShips.map(({build})=>build);
  const modes=builds.some(BuildLibrary.isStealth) ? builds.map(build=>BuildLibrary.isStealth(build)?'Stealth mode':'Normal') : [];
  const row=(label,cells)=>cells.some(c=>c!=null && c!=='')?`<tr><th scope="row">${label}</th>${cells.map(c=>`<td>${c==null || c===''?'—':c}</td>`).join('')}</tr>`:'';
  section.innerHTML=`<h3>Compare</h3><p class="hint">Add up to four builds.</p><div class="table-wrap"><table><thead><tr><th></th>${compareShips.map(({build,name})=>`<th scope="col">${escapeHTML(name)}<br><small>${Object.keys(build.swaps || {}).length?'New parts':'Standard parts'}</small></th>`).join('')}</tr></thead><tbody>
    ${ShipUI.comparisonRows(builds,modes)}
    ${row('Ship price in game (aUEC)',compareShips.map(({market})=>market.auec?number(market.auec):null))}
    ${row('Pledge price ($)',compareShips.map(({market})=>market.usd?number(market.usd):null))}
    ${row('Parts to buy (aUEC)',compareShips.map(({build})=>build.shopping?.total!=null?number(build.shopping.total):null))}
    ${row('Selected fight',compareShips.map(({build,scenario})=>{const f=build.combat_outcome || scenario.combat;return f?escapeHTML([f.opponent,number(f.people)+' aboard',ShipUI.combatSummary(f)].filter(Boolean).join(' · ')):null;}))}
    ${row('Weapon calculation',compareShips.map(({scenario})=>scenario.duration!=null?`${number(scenario.duration)} seconds, ${number(scenario.hit_fraction*100)}% of shots hit`:null))}</tbody></table></div>
    <button type="button" class="quiet" id="clear-ship-comparison">Clear comparison</button>`;
  $('clear-ship-comparison').onclick=()=>{compareShips.length=0;renderShipComparison();};
}
$('check-updates').addEventListener('click', async () => {
  setBusy(true);
  try {await runJob('/api/updates/refresh', {}); await loadOptions(); setStatus('Checked for new game data.');}
  catch(error) {setStatus(error.message,'error');} finally {setBusy(false);}
});
setInterval(async () => {
  if (busy || !options || options.local_api===false) return;
  try {const previous=options.data.revision; await loadOptions();
    if(previous!==options.data.revision) {shipOptions(); renderLibrary(); if(chosenBuild && selectedFitView===view) renderChosen(); setStatus('New game data is in use. Search again to use it; saved builds stay as they were.','dirty');}
  } catch(error) { $('update-status').textContent='Could not check for new game data.'; }
},30000);

$('prepare-builds').addEventListener('click',async()=>{
  if (!options || options.local_api===false || $('prepare-builds').disabled) return;
  manualPreparation=true;
  renderPreparation();
  let error;
  try {
    const job=await api('/api/precompute', {});
    await loadOptions().catch(()=>{});
    await followJob(job.id, '/api/precompute');
  } catch (cause) {error=cause;}
  try {await loadOptions();}
  catch (cause) {error ||= cause;}
  finally {
    manualPreparation=false;
    const reported=options.preparation?.state;
    renderPreparation(error && reported!=='running' && reported!=='failed' ? {state:'failed',error:error.message} : undefined);
  }
});
