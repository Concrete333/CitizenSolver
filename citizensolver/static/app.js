'use strict';
const $ = id => document.getElementById(id);
const {escapeHTML, number, metricHTML} = ShipUI;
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
let viewDefaults, retryAction, selectedFitView;
let declaredStart;
const views = {guided:{}, owned:{}, advanced:{}};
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
  $('browse-filters').hidden=guided || scope()==='ship';
  $('finder-tools').hidden=!guided || !views.guided.report;
  $('ship-currency').disabled=busy || !!$('ship-sale').value;
  document.querySelectorAll('[data-class-only]').forEach(el=>{el.hidden=scope()==='ship';});
  for(const id of budgetControls) $(id).disabled=busy || scope()==='ship';
  for(const id of fitControls) $(id).disabled=busy || guided;
  document.querySelector('.priority-panel').hidden=guided;
  $('setup-heading').textContent=guided?'Tell us how you play':view==='owned'?'Improve your ship':'Advanced search';
  $('page-title').textContent=guided?'Find your next ship':view==='owned'?'Improve your ship':'Advanced search';
  $('hero-lede').textContent=guided?'Choose the jobs and the crew. Compare ships on standard equipment, then explore upgrades.'
    :view==='owned'?'Pick your ship, then choose what to improve. You see the parts to buy and what they change.'
    :'Search every ship and fit with your own limits and priorities.';
  $('results-heading').textContent=guided?'Ranked ships':view==='owned'?'Upgrades for your ship':'Builds to compare';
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
function download(value, name) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value,null,2)], {type:'application/json'}));
  const link = document.createElement('a'); link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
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
  const fields=view==='guided' ? [...guidedControls,'people','ship-load'] : viewControls[view];
  const invalid=fields.map($).find(el=>!el.disabled && !el.closest('[hidden]') && !el.validity.valid);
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
  // Changing an answer refreshes the ranking in place, without moving the page.
  const quiet=!moveFocus && view==='guided' && stockIndex;
  if(!quiet) {setBusy(true); setStatus(view==='guided'?'Finding your ships…':'Searching…');}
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
    if(options.local_api===false && request.upgrade && !['isolated','broader'].includes(report.precomputed?.shield_choices) && ['shields','shield_regen'].includes(request.goal)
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

async function refreshData(path, message) {
  setBusy(true);
  try {
    await runJob(path, {});
    await loadOptions();
    setStatus(message);
  } catch(error) {
    setStatus(error.message,'error');
  } finally {
    setBusy(false);
  }
}

async function refreshOptions() {
  if (busy || !options || options.local_api===false) return;
  try {const previous=options.data.revision; await loadOptions();
    if(previous!==options.data.revision) {shipOptions(); renderLibrary(); if(chosenBuild && selectedFitView===view) renderChosen(); setStatus('New game data is in use. Search again to use it; saved builds stay as they were.','dirty');}
  } catch(error) { $('update-status').textContent='Could not check for new game data.'; }
}

async function prepareBuilds() {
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
}

function bindControls() {
  renderPriorityControls();
  $('solver').addEventListener('submit', submit);
  $('solver').addEventListener('input', event => {
    if(event.target.closest('#finder-tools')) return;
    if (event.target.name !== 'view' && !event.target.closest('#selected-fit, .library-panel')) markDirty();
  });
  $('solver').addEventListener('change', event => {
    if (event.target.name === 'scope') updateScope();
    if (event.target.name === 'view') $('priorities').className = 'priorities ' + event.target.value;
    if(!event.target.closest('#selected-fit, .library-panel')) storePreferences();
  });
  $('priorities').addEventListener('input',storePreferences);
  $('ship-filter').addEventListener('input', shipOptions);
  $('ship').addEventListener('change', shipFacts);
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
  $('results').addEventListener('click',handleResultClick);
  $('retry').addEventListener('click',()=>retryAction?.());

  $('guided-start').addEventListener('click',handleAnswer);
  $('finder-tools').addEventListener('input',updateFinderList);
  $('ship-price-limit').onkeydown=event=>{if(event.key==='Enter') event.preventDefault();};
  $('clear-ship-filters').onclick=()=>{resetShipFilters();updateFinderList();};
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

  $('refresh-equipment').addEventListener('click',()=>refreshData('/api/equipment/refresh', 'Shop prices updated. Search again to use them.'));
  $('refresh-market').addEventListener('click',()=>refreshData('/api/market/refresh', 'Prices updated. Search again to use them.'));
  $('check-updates').addEventListener('click',()=>refreshData('/api/updates/refresh', 'Checked for new game data.'));
  $('prepare-builds').addEventListener('click',prepareBuilds);
}

async function initialise() {
  try {
    setStatus('Loading ships…');
    await loadOptions(true);
    restorePreferences();
    $('solve').disabled = false; $('solve-priorities').disabled = false;
    // The guided page opens with its own empty shortlist that says what to do.
    setStatus(view==='guided'?'':'Set what you need, then press the button.');
    if (location.hash.startsWith('#build=')) await openSharedBuild(location.hash);
    await resumePendingJob();
  } catch(error) {
    clearPendingJob();
    if(options) setBusy(false);
    setStatus('Something went wrong: '+error.message,'error',viewDefaults?null:initialise);
  }
}

// Deferred scripts share the workbench state. Keep the reload link if any script failed.
function scriptsReady() {
  return typeof PriorityBudget!=='undefined' && typeof BuildLibrary!=='undefined' && typeof ShipUI!=='undefined' &&
    typeof BuildRanking!=='undefined' && typeof SessionPicks!=='undefined' &&
    typeof api==='function' && typeof restorePreferences==='function' &&
    typeof showResults==='function' && typeof renderShipComparison==='function' &&
    typeof chooseFit==='function' && typeof renderLibrary==='function';
}
window.addEventListener('DOMContentLoaded',()=>{
  if (!scriptsReady()) return;
  bindControls();
  setInterval(refreshOptions, 30000);
  initialise();
},{once:true});
window.addEventListener('load',()=>{
  if (scriptsReady()) $('startup-error').hidden=true;
});
