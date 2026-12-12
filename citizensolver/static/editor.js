'use strict';
let chosenBuild, chosenRequest, componentOptions, lockedPorts = new Set();
let chosenScenario = {}, buildHistory = [], openedBuild, chosenEntry, chosenName;
function editState() {return BuildLibrary.clone({build:chosenBuild,request:chosenRequest,locks:[...lockedPorts],
  scenario:chosenScenario,components:componentOptions,entry:chosenEntry,name:chosenName});}
function restoreEdit(state) {
  chosenBuild=state.build; chosenRequest=state.request; lockedPorts=new Set(state.locks); chosenScenario=state.scenario;
  componentOptions=state.components; chosenEntry=state.entry; chosenName=state.name;
}
function insightHTML(build) {
  const s = build.stealth, h = build.maneuverability, m = build.metrics;
  const top = `<div class="metric-grid">${[['reference_duration_dps','Average damage per second across three target sizes',''],['shield_hp','Shield strength',''],['em','Power signature','',true],['ir','Heat signature','',true]].map(d=>metricHTML(m,d)).join('')}</div>`;
  const signs = [m.em!=null?`power signature ${ShipUI.round(m.em)}`:'', m.ir!=null?`heat signature ${ShipUI.round(m.ir)}`:'',
    s?.axes?`hull size on radar up to ${ShipUI.round(Math.max(...Object.values(s.axes)))}`:''].filter(Boolean);
  const radars = (s?.own_radars || []).map(r=>escapeHTML(r.name)).filter(Boolean);
  const spot = signs.length ? `<details class="fit-details"><summary>How easy it is to spot</summary><p>${signs.join(', ').replace(/^./,c=>c.toUpperCase())}. Lower numbers are harder to spot.</p>${radars.length?`<p>Its radar: ${radars.join(', ')}.</p>`:''}</details>` : '';
  const axes = [['Pitch','Nose up or down'],['Yaw','Nose left or right'],['Roll','Roll']].filter(([axis])=>h?.rated_turning?.[axis]!=null);
  const boost = axes.some(([axis])=>h.rated_boost_turning?.[axis]!=null);
  const speeds = [m.scm_speed!=null?`combat speed ${number(m.scm_speed)} m a second`:'', m.max_speed!=null?`top speed ${number(m.max_speed)} m a second`:''].filter(Boolean);
  const timing = h?.zero_to_scm_seconds!=null && h?.scm_to_zero_seconds!=null ? ` It reaches combat speed in ${number(h.zero_to_scm_seconds,1)} seconds and stops in ${number(h.scm_to_zero_seconds,1)}.` : '';
  const turning = axes.length ? `<details class="fit-details"><summary>Turning and speed</summary><div class="table-wrap"><table><thead><tr><th>Turning</th><th>Degrees a second</th>${boost?'<th>With boost</th>':''}</tr></thead><tbody>${axes.map(([axis,label])=>`<tr><td>${label}</td><td>${ShipUI.round(h.rated_turning[axis])}</td>${boost?`<td>${h.rated_boost_turning?.[axis]==null?'':ShipUI.round(h.rated_boost_turning[axis])}</td>`:''}</tr>`).join('')}</tbody></table></div>${speeds.length||timing?`<p>${speeds.length?speeds.join(', ').replace(/^./,c=>c.toUpperCase())+'.':''}${timing}</p>`:''}</details>` : '';
  return top+spot+turning;
}
const VIOLATIONS = [[/^Power demand .* exceeds supply/,'These parts need more power than the ship makes'],[/^Insufficient modeled cooling/,'These parts need more cooling than the ship has'],
  [/^Insufficient power for ballistic weapons/,'The guns need more power']];
const plainViolation = text => VIOLATIONS.find(([pattern])=>pattern.test(text))?.[1] || text;
async function chooseFit(build, request, entry = null) {
  setBusy(true);
  try {
    const current = buildCompatibility(build)===null;
    const hasLoadout=Array.isArray(build.loadout) && build.power.bounds && Number.isFinite(build.scenario?.duration_seconds);
    const quoteItems=hasLoadout ? [...ShipUI.partsToBuy(build).keys()] : [];
    const params=new URLSearchParams({ship:build.ship.id,mounts:JSON.stringify(build.mounts || {}),fight_ports:JSON.stringify(build.fight_ports || null)});
    if(quoteItems.length) params.set('quote_items',JSON.stringify(quoteItems));
    const components = hasLoadout && current && options.local_api!==false ? await api('/api/components?'+params) : {ports:[], revision:build.data.revision};
    if(components.revision!==build.data.revision || components.ship && components.ship!==build.ship.id ||
      components.model_version && components.model_version!==build.model_version)
      throw Error('The game data changed. Your previous build is still open.');
    if(!components.ports.every(port=>build.loadout.some(row=>row.port===port.port && (port.choices.some(choice=>choice.id===row.id) ||
      BuildLibrary.isStealth(build) && row.type==='WeaponGun' && !build.power.allocation.weapons && row.id===port.stock))))
      throw Error("This build's parts don't match the game data. Your previous build is still open.");
    let quotes=components;
    if(entry && current && quoteItems.length && options.local_api===false && options.precomputed?.ready) {
      try {quotes=await loadBuildIndex();} catch { /* The saved copy has its own reported quotes. */ }
    }
    if(quoteItems.length && quotes.equipment_source?.downloaded_at) {
      build=BuildRanking.reprice(quotes,BuildLibrary.clone(build),quoteItems);
    } else if(current && hasLoadout && build.parts_owned) {
      build=repriceCapturedParts(BuildLibrary.clone(build));
    }
    const previous=chosenBuild?editState():null;
    chosenBuild = build; chosenRequest = structuredClone(request); componentOptions = components;
    lockedPorts = new Set(Object.keys(entry?.locks || {}));
    chosenScenario = entry ? BuildLibrary.clone(entry.scenario) : {duration:build.scenario?.duration_seconds || 120, hit_fraction:1};
    chosenEntry=entry;
    if(request.combat) chosenScenario.combat=structuredClone(request.combat);
    chosenName=entry?.name || build.ship.name+' build';
    try {renderChosen();} catch(error) {if(previous) restoreEdit(previous); else chosenBuild=null; throw error;}
    selectedFitView=view; buildHistory=[]; openedBuild=editState();
    if(retryAction) setStatus('Build opened.');
    focusSection($('selected-fit').querySelector('h3'));
    return true;
  } catch(error) {
    setStatus(error.message,'error',()=>entry?openEntry(entry):chooseFit(build,request));
    focusSection($('search-status'));
    return false;
  }
  finally {setBusy(false);}
}
function quantumPanelHTML(comparison, equipment) {
  if (!comparison) return '';
  const fitted=comparison.choices?.find(drive=>drive.id===equipment[comparison.port]);
  const tanksMatch=comparison.tanks && Object.entries(comparison.tanks).every(([port,id])=>equipment[port]===id);
  const reason=comparison.reason || (!fitted || !tanksMatch ? 'The fitted drive or fuel tank could not be verified.' : '');
  const summary='<summary>Compare quantum drives</summary>';
  if (reason) return `<details class="fit-details">${summary}<p>${escapeHTML(reason)}</p></details>`;
  const alternatives=comparison.choices.filter(drive=>drive.id!==fitted.id);
  return `<details class="fit-details">${summary}
    <p>Fitted drive <strong>${escapeHTML(fitted.name)}</strong>. Full tank ${number(comparison.tank_units,3)} fuel units (${number(comparison.tank_scu,3)} SCU).</p>
    ${alternatives.length?`<label for="quantum-alternative">Alternative drive to compare</label>
      <select id="quantum-alternative"><option value="">Choose a compatible drive</option>
      ${alternatives.map(drive=>`<option value="${escapeHTML(drive.id)}">${escapeHTML(drive.name)}</option>`).join('')}</select>
      <div id="quantum-ratings" aria-live="polite"></div>
      <p class="hint">Comparison only. Standard-jump top speed and spool are drive ratings. Total trip time also depends on distance, acceleration and braking.</p>`
      : '<p>No compatible alternative with verified ratings is listed for this port.</p>'}</details>`;
}
function quantumRatingsHTML(fitted, alternative) {
  if (!alternative) return '';
  const rows=[['Full-tank range (Gm)', 'range_gm', 1, 1], ['Fuel per Gm (tank units)', 'fuel_per_gm', 3, 1],
    ['Standard-jump top speed (million m/s)', 'speed_m_s', 1, 1e6], ['Standard-jump spool (s)', 'spool_seconds', 1, 1]];
  return `<div class="table-wrap"><table aria-label="Quantum drive ratings"><thead><tr><th scope="col">Rating</th>
    <th scope="col">${escapeHTML(fitted.name)} (fitted)</th><th scope="col">${escapeHTML(alternative.name)}</th>
    <th scope="col">Change</th></tr></thead><tbody>${rows.map(([label,key,decimals,scale])=>{
      const before=fitted[key]/scale, after=alternative[key]/scale;
      const delta=Math.round((after-before)*10**decimals)/10**decimals;
      return `<tr><th scope="row">${label}</th><td>${number(before,decimals)}</td><td>${number(after,decimals)}</td>
        <td>${delta>0?'+':''}${number(delta,decimals)}</td></tr>`;
    }).join('')}</tbody></table></div>`;
}
function passiveDetectionHTML(build, references) {
  const {em,ir}=build.metrics || {};
  if (!references || !Number.isFinite(em) || !Number.isFinite(ir)) {
    return '<p>Passive detection range is unavailable. It needs both signatures and radar data from the fit’s catalogue.</p>';
  }
  const rows=[1,2,3].map(size=>{
    const radar=references?.[size];
    let range='Unavailable';
    if (Number.isFinite(radar?.em) && Number.isFinite(radar?.ir)) {
      range=ShipUI.detectionDistance(Math.max(em*radar.em,ir*radar.ir));
    }
    return `<tr><th scope="row">S${size}</th><td>${range}</td></tr>`;
  }).join('');
  return `<div class="table-wrap"><table aria-label="Estimated passive detection range">
    <caption>Estimated passive detection range</caption><thead><tr><th scope="col">Military Grade A radar</th>
    <th scope="col">Range in quiet space</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="hint">Uses the stronger of your steady EM and IR signals as seen by each radar. An active ping can also reveal your hull.</p>`;
}
function powerPanelHTML(build, local) {
  const stealth=BuildLibrary.isStealth(build);
  const hint=stealth ? (chosenScenario.normal_power
    ? 'Switch off to restore the previous power allocation.'
    : 'Switching off will calculate a fresh normal allocation for these parts.')
    : 'Switch on to use a low-power allocation for these parts.';
  const rows=ShipUI.operatingRows(build).filter(([,value])=>value!=null && value!=='—');
  return `<section class="fit-details" aria-label="Stealth mode">
    <div class="editor-actions">${local
      ? `<button class="quiet" type="button" role="switch" aria-checked="${stealth}" aria-describedby="power-mode-hint" data-editor-action="stealth-mode">Stealth mode</button>`
      : '<strong>Stealth mode</strong>'}
      <span class="pip-chip" aria-hidden="true">${stealth?'On':'Off'}</span>
      ${local?'':`<span class="sr-only">${stealth?'On':'Off'}</span>`}</div>
    ${local?`<p id="power-mode-hint" class="hint">${hint}</p>`:options.local_api===false?'<p class="hint">Use Open on my computer to change power modes.</p>':''}
    ${chosenRequest.stock_quiet_range && !chosenEntry && !Object.keys(build.swaps || {}).length && !build.parts_owned?
      '<button class="quiet" type="button" data-editor-action="quiet-upgrade">Check optional Stealth upgrade</button>':''}
    <p id="power-status" class="status" role="status"></p>
    ${passiveDetectionHTML(build,build.data?.revision===options.data.revision ? options.military_a_radars : null)}
    <details ${stealth?'open':''}><summary>Operating systems and signatures</summary>
    <div class="table-wrap"><table aria-label="Operating systems and signatures"><tbody>${rows.map(([label,value])=>
      `<tr><th scope="row">${label}</th><td>${escapeHTML(value)}</td></tr>`).join('')}</tbody></table></div></details></section>`;
}
async function previewQuietUpgrade() {
  const request=chosenRequest, panel=$('power-status');
  setBusy(true);
  try {
    panel.textContent='Checking quieter equipment…';
    let rating;
    if(options.local_api===false) {
      const index=await api('/stealth.json');
      if(index.revision!==request.revision || index.model_version!==request.model_version)
        throw Error('The game data changed. Reload this page.');
      rating=index.ships[request.ship];
    } else rating=await api('/api/quiet-fit',{ship:request.ship,revision:request.revision,model_version:request.model_version});
    if(!rating?.ranges_m || !Object.keys(rating.swaps).length || rating.ranges_m[1]>=request.stock_quiet_range) {
      panel.textContent=rating?.reason || 'No shorter passive detection range found against the S2 receiver.';
      return;
    }
    const build=await quietBuild(request,rating);
    panel.textContent='Passive detection at S2 with guns off falls from '+number(request.stock_quiet_range)+' m to '+number(rating.ranges_m[1])+' m. '+
      rating.parts.join(', ')+'. This separate fit has no verified armed result. Opening it replaces unsaved edits. ';
    const button=document.createElement('button');
    button.className='quiet';
    button.type='button';
    button.textContent='Open optional quiet fit';
    button.onclick=async()=>{
      if(busy || chosenRequest!==request) return;
      const next={...request,search:{...request.search,equipment_mode:'shop'}};
      delete next.stock_quiet_range;
      if(await chooseFit(build,next)) setStatus('Optional quiet fit opened. Its armed performance is unverified.');
    };
    panel.append(button);
  } catch(error) {panel.textContent=error.message;}
  finally {setBusy(false);}
}
function powerInputsHTML(build, stealth) {
  return `<div class="pip-editor">${Object.entries(build.power.bounds || {}).map(([port,[min,max]],i)=>
    `<label for="pip-${i}">${escapeHTML(build.loadout?.find(r=>r.port===port)?.name || (port==='weapons'?'Guns':port))}
    <input id="pip-${i}" data-pip="${escapeHTML(port)}" type="number" min="${stealth?0:min}" max="${max}" step="1" value="${Number(build.power.allocation[port])}">
    <small>${stealth && min>0?'Off at 0 · ':''}${min} to ${max}</small></label>`).join('')}</div>`;
}
function renderChosen(editorOpen = false) {
  const b = chosenBuild, shop = chosenRequest.search.equipment_mode !== 'best';
  const compatibility=buildCompatibility(b);
  const stealth=BuildLibrary.isStealth(b);
  const editable = !compatibility && options.local_api!==false && componentOptions.ports.length>0;
  const powerEditable=!compatibility && options.local_api!==false && Object.keys(b.power?.bounds || {}).length>0 && b.feasible!==false;
  const archiveNotice=compatibility==='gun_ownership'
    ? 'Gun controls changed for this ship. This build shows its saved figures. To change it, open Saved builds and press Update to new game data.'
    : 'This build uses older game data. To change it, open Saved builds and press Update to new game data.';
  const miner=options.activities.mining?.roles.includes(b.ship.role);
  const roleFacts=options.ships.find(ship=>ship.id===b.ship.id)?.role_facts || [];
  const installation=view==='owned' ? ShipUI.installationHTML(b,componentOptions.ports) : '';
  const rows = (editable && !stealth ? componentOptions.ports : []).map((port,index) => {
    const fitted = b.loadout.find(i=>i.port===port.port);
    const portName = ShipUI.portLabel(fitted) || fitted.port;
    const choices = port.choices.map(c=>`<option value="${escapeHTML(c.id)}" ${c.id===fitted.id?'selected':''} ${shop && c.id!==port.stock && !c.offers.length?'disabled':''}>${escapeHTML(c.name)}${c.id===port.stock?' · comes with the ship':c.offers.length?' · sold in game':''}</option>`).join('');
    return `<div class="editor-port" role="group" aria-labelledby="port-${index}"><div><label id="port-${index}" for="component-${index}">${escapeHTML(portName)}</label><small>${escapeHTML(ShipUI.partKind(fitted.type,fitted.size))}</small></div><select id="component-${index}" data-component="${index}">${choices}</select><label class="check"><input type="checkbox" data-lock="${index}" ${lockedPorts.has(port.port)?'checked':''} aria-label="Keep ${escapeHTML(portName)}">Keep</label></div>`;
  }).join('');
  $('selected-fit').innerHTML = `<div class="fit-top"><div><p class="eyebrow">YOUR BUILD</p><h3>${escapeHTML(b.ship.name)}</h3></div></div>
    <div class="save-controls"><label for="build-name">Build name</label><input id="build-name" maxlength="120" value="${escapeHTML(chosenName || b.ship.name + ' build')}"><div class="editor-actions"><button class="quiet" type="button" data-editor-action="save">Save</button><button class="quiet" type="button" data-editor-action="export">Download</button><button class="quiet" type="button" data-editor-action="share">Share link</button><button class="quiet" type="button" data-editor-action="compare">Compare</button><button class="quiet" type="button" data-editor-action="undo" ${buildHistory.length?'':'disabled'} ${editable?'':'hidden'}>Undo</button>${editable?'<button class="quiet" type="button" data-editor-action="reset">Back to how it opened</button>':''}${options.local_api===false?'<button class="quiet" type="button" data-editor-action="continue-local">Open on my computer</button>':''}</div><div id="build-share" hidden></div><p id="save-status" tabindex="-1" class="status" role="status"></p>${compatibility?`<p class="status dirty">${archiveNotice}</p>`:''}</div>
    ${options.local_api===false?'<p class="hint">To change parts, open CitizenSolver on your computer.</p>':''}
    ${view==='owned' && !compatibility && b.feasible && b.equipment && Array.isArray(b.loadout)?'<div class="editor-actions"><button class="quiet" type="button" data-editor-action="starting-fit">I have these parts fitted</button></div>':''}
    <details class="fit-details" ${installation || b.shopping?.items?.length?'open':''}><summary>Parts to buy</summary>${installation}${ShipUI.shoppingHTML(b,!!chosenEntry &&
      (!!compatibility || !options.equipment.downloaded_at || b.equipment_source?.downloaded_at!==options.equipment.downloaded_at))}</details>
    ${view==='owned' && (powerEditable || stealth || b.metrics?.em!=null || b.metrics?.ir!=null) ? powerPanelHTML(b,powerEditable) : ''}
    ${insightHTML(b)}${referenceDamageHTML(b)}${missileHTML(b.missiles)}${weaponReachHTML(b.weapons, chosenRequest.search.min_range)}${stealth?'':fittedSystemsHTML(b)}
    ${view==='owned' && !compatibility ? quantumPanelHTML(componentOptions.quantum_comparison,b.equipment) : ''}
    ${stealth?`<details class="fit-details equipment-editor" ${editorOpen?'open':''} ${powerEditable?'':'hidden'}><summary>Adjust Stealth mode power</summary>
    <p>Set a system to 0 to turn it off. Switch off Stealth mode to change or improve the fitted parts.</p>
    ${powerInputsHTML(b,true)}<div class="editor-actions"><button class="quiet" type="button" data-editor-action="stealth-pips">Apply power</button></div>
    <p id="editor-status" class="status" role="status"></p></details>`
    :`<details class="fit-details equipment-editor" ${editorOpen?'open':''} ${editable?'':'hidden'}><summary>Change parts</summary>
    ${miner?`<p>Mining parts stay as they are here.${roleFacts.length?' It comes with '+escapeHTML(roleFacts.join(', '))+'.':''}</p>`:''}
    <p>Tick Keep on a part to hold on to it when you look for the best parts.</p>
    <div class="editor-ports">${rows}</div><button class="quiet" type="button" data-editor-action="preferences">Change what to improve</button><label for="edit-profile">Power goes to</label><select id="edit-profile"><option value="damage">Guns</option><option value="balanced">A bit of everything</option><option value="stealth">Staying hidden</option></select><label class="check"><input id="exact-pips" type="checkbox">Set power by hand</label>${powerInputsHTML(b,false)}<div class="editor-actions"><button type="button" class="quiet" data-editor-action="apply">Use these parts</button><button type="button" class="quiet" data-editor-action="optimize">Find the best for the rest</button></div><p id="editor-status" class="status" role="status">Pick parts, then press Use these parts.</p></details>`}
    <details class="fit-details" open ${options.local_api===false || compatibility==='gun_ownership'?'hidden':''}><summary>Weapon calculation</summary><p>Saved builds use these when you compare them.</p><label for="scenario-duration">Calculation time (seconds)</label><input id="scenario-duration" type="number" min="1" max="3600" value="${chosenScenario.duration}"><label for="scenario-hit">Share of shots that hit (0 to 1)</label><input id="scenario-hit" type="number" min="0" max="1" step="any" value="${chosenScenario.hit_fraction}"></details>`;
  if (!stealth) $('edit-profile').value = b.scenario?.power_profile || 'damage';
  $('selected-fit').hidden = false;
}
function editorDraft() {
  const swaps = {...chosenBuild.swaps}, locks = {};
  componentOptions.ports.forEach((port,index) => {
    const id = $('component-'+index).value;
    if (id !== port.stock) swaps[port.port] = id; else delete swaps[port.port];
    if ($('selected-fit').querySelector(`[data-lock="${index}"]`).checked) locks[port.port] = id;
  });
  return {swaps,locks};
}
function editorPips() {
  return Object.fromEntries([...$('selected-fit').querySelectorAll('[data-pip]')].map(input=>[input.dataset.pip,input.valueAsNumber]));
}
function sameFitMap(a,b) {
  return Object.keys(a).length===Object.keys(b).length && Object.entries(a).every(([key,value])=>b[key]===value);
}
async function changePowerMode(action) {
  const current=chosenBuild, stealth=BuildLibrary.isStealth(current), manual=action==='stealth-pips';
  const panel=$('selected-fit'), statusId=manual?'editor-status':'power-status';
  const expanded=panel.querySelector('.equipment-editor').open;
  const previous=editState(), normal=chosenScenario.normal_power;
  const profile=manual || !stealth ? BuildLibrary.stealthProfile : normal?.profile || 'damage';
  const pips=manual ? editorPips() : stealth ? normal?.allocation : undefined;
  let locks=chosenLocks();
  try {
    if (!stealth) {
      const draft=editorDraft();
      if (!sameFitMap(draft.swaps,current.swaps || {}) || $('edit-profile').value!==current.scenario.power_profile ||
          ($('exact-pips').checked && !sameFitMap(editorPips(),current.power.allocation))) {
        throw Error('Apply or undo your pending edits before switching power modes.');
      }
      locks=draft.locks;
    }
    if (manual && Object.values(pips).some(value=>!Number.isInteger(value) || value<0)) {
      throw Error('Enter a whole power value for each system.');
    }
    setBusy(true);
    $(statusId).textContent='Checking power…';
    const result=await api('/api/evaluate',{ship:current.ship.id,swaps:current.swaps,revision:current.data.revision,
      model_version:current.model_version,mounts:current.mounts || {},fight_ports:current.fight_ports,
      profile,pips,duration:current.scenario.duration_seconds,
      full_flight_power:profile!==BuildLibrary.stealthProfile && !!chosenRequest.search.full_flight_power});
    if (!result.feasible) throw Error(result.violations.map(plainViolation).join('. ') + '. Your power is unchanged.');
    if (result.scenario?.power_profile!==profile || !sameFitMap(result.equipment,current.equipment) ||
        !sameFitMap(result.mounts || {},current.mounts || {}) || JSON.stringify(result.fight_ports)!==JSON.stringify(current.fight_ports) ||
        (pips && !sameFitMap(result.power.allocation,pips))) throw Error('The exact power change could not be applied. Your build is unchanged.');
    if (current.parts_owned) {
      result.parts_owned=current.parts_owned;
      result.stock_comparison=current.stock_comparison;
      repriceCapturedParts(result);
    }
    buildHistory.push(previous);
    if (!manual) {
      if (stealth) delete chosenScenario.normal_power;
      else chosenScenario.normal_power={profile:current.scenario.power_profile,allocation:current.power.allocation};
    }
    chosenBuild=result; chosenEntry=null; lockedPorts=new Set(Object.keys(locks));
    chosenRequest.search.locks=locks;
    renderChosen(expanded);
    $(statusId).textContent=manual ? 'Stealth mode power applied.' : !stealth ? 'Stealth mode is on.'
      : normal ? 'Previous normal power restored.' : 'Normal power calculated for these parts.';
  } catch(error) {
    $(statusId).textContent=error.message; $(statusId).className='status error';
  } finally {
    setBusy(false);
    panel.querySelector(`[data-editor-action="${action}"]`)?.focus({preventScroll:true});
  }
}
function repriceCapturedParts(build) {
  return BuildRanking.reprice({component_prices:Object.fromEntries(build.loadout.map(row=>[row.id,row.purchase?.offers || []])),
    equipment_source:build.equipment_source},build);
}
function priceFromStartingFit(build, starting) {
  const {ship,data,model_version,equipment,metrics,feasible}=starting;
  const loadout=starting.loadout.map(({port,id,name,path,hardpoint})=>({port,id,name,path,hardpoint}));
  build.parts_owned={...equipment};
  build.stock_comparison={result:{ship,data,model_version,equipment,metrics,feasible,loadout}};
  return repriceCapturedParts(build);
}
function chosenLocks() {
  return Object.fromEntries(Object.entries(chosenBuild.equipment).filter(([port])=>lockedPorts.has(port)));
}
$('selected-fit').addEventListener('input', event => {
  if (event.target.id === 'build-name') chosenName=event.target.value;
  if (event.target.id === 'scenario-duration') chosenScenario.duration=Number(event.target.value);
  if (event.target.id === 'scenario-hit') chosenScenario.hit_fraction=Number(event.target.value);
});
$('selected-fit').addEventListener('change', event => {
  if (event.target.id==='quantum-alternative') {
    const comparison=componentOptions.quantum_comparison;
    const fitted=comparison.choices.find(drive=>drive.id===chosenBuild.equipment[comparison.port]);
    const alternative=comparison.choices.find(drive=>drive.id===event.target.value);
    $('quantum-ratings').innerHTML=quantumRatingsHTML(fitted,alternative);
  }
  if(event.target.closest('.equipment-editor')) $('editor-status').textContent = BuildLibrary.isStealth(chosenBuild)
    ? 'Press Apply power to use these settings.' : 'Press Use these parts to see the change.';
});
$('selected-fit').addEventListener('click', async event => {
  const action = event.target.closest('[data-editor-action]')?.dataset.editorAction;
  if (!action || busy) return;
  if(action==='quiet-upgrade') {await previewQuietUpgrade();return;}
  if(action==='starting-fit') {
    chosenBuild=priceFromStartingFit(BuildLibrary.clone(chosenBuild),chosenBuild);
    declaredStart={build:BuildLibrary.clone(chosenBuild),name:chosenName.trim() || chosenBuild.ship.name+' build',
      locks:chosenLocks(),scenario:BuildLibrary.clone(chosenScenario)};
    showUpgradeStart();
    markDirty();
    renderChosen($('selected-fit').querySelector('.equipment-editor').open);
    $('save-status').textContent='Upgrades will compare prices and benefits from this fitted loadout.';
    $('selected-fit').querySelector('[data-editor-action="starting-fit"]').focus();
    return;
  }
  if(action==='compare') {addComparison(chosenBuild,chosenName,chosenScenario); return;}
  if(action==='preferences') {focusSection($('setup-heading')); return;}
  if (['save','export','share','continue-local'].includes(action)) {
    try {
      chosenScenario = {...chosenScenario,duration:Number($('scenario-duration').value), hit_fraction:Number($('scenario-hit').value)};
      const entry = BuildLibrary.create($('build-name').value, chosenBuild, chosenRequest,
        Object.fromEntries(Object.entries(chosenBuild.equipment).filter(([port])=>lockedPorts.has(port))), chosenScenario);
      if (action === 'save') {
        chosenEntry=BuildLibrary.save(localStorage, entry, {distinctName:true});
        chosenName=$('build-name').value=chosenEntry.name;
        renderLibrary();
        $('save-status').textContent=`Saved “${chosenEntry.name}” in this browser.`;
      }
      else if (action === 'share') await showShare(entry, $('build-share'));
      else if(action==='continue-local') {
        const url=await BuildLibrary.shareLink(entry,'http://127.0.0.1:8765/');
        showLocalBuild(new URL(url).hash,$('build-share'));
      }
      else download(entry, entry.name+'.json');
    } catch(error) {$('save-status').textContent=error.message;}
    return;
  }
  if (buildCompatibility(chosenBuild)) {renderChosen(); return;}
  if (action==='stealth-mode' || action==='stealth-pips') {await changePowerMode(action); return;}
  if (action === 'undo' || action === 'reset') {
    if (action === 'reset') {buildHistory.push(editState()); restoreEdit(BuildLibrary.clone(openedBuild));}
    else if (buildHistory.length) restoreEdit(buildHistory.pop());
    renderChosen(true); return;
  }
  const draft = editorDraft(), profile = $('edit-profile').value;
  const previous = editState();
  setBusy(true); $('editor-status').textContent = action === 'apply' ? 'Checking these parts…' : 'Finding the best parts…';
  try {
    const starting=view==='owned' ? startingFit(chosenBuild.ship.id)?.build : null;
    if (action === 'apply') {
      const result = await api('/api/evaluate', {ship:chosenBuild.ship.id, swaps:draft.swaps, profile,
        fight_ports:chosenBuild.fight_ports, combat:readRequest('ship').combat, model_version:chosenBuild.model_version, mounts:chosenBuild.mounts || {},
        pips:$('exact-pips').checked ? editorPips() : undefined,
        duration:chosenBuild.scenario.duration_seconds, revision:componentOptions.revision, full_flight_power:chosenRequest.search.full_flight_power ?? false});
      if (!result.feasible) throw new Error(result.violations.map(plainViolation).join('. ') + '. Your build is unchanged.');
      if(starting) priceFromStartingFit(result,starting);
      if(JSON.stringify(result.fight_ports)!==JSON.stringify(chosenBuild.fight_ports)) {
        componentOptions=await api('/api/components?ship='+encodeURIComponent(result.ship.id)+'&mounts='+encodeURIComponent(JSON.stringify(result.mounts || {}))+'&fight_ports='+encodeURIComponent(JSON.stringify(result.fight_ports || null)));
      }
      buildHistory.push(previous); chosenBuild = result; chosenEntry=null; lockedPorts=new Set(Object.keys(draft.locks));
      const combat=readRequest('ship').combat;
      if(combat) {chosenRequest.combat=combat; chosenScenario.combat=combat; chosenRequest.goal=$('goal').value;}
      else {delete chosenRequest.combat;delete chosenScenario.combat;}
      chosenRequest.search.locks=draft.locks; chosenRequest.search.seed_swaps=draft.swaps; renderChosen(true);
      $('editor-status').textContent = 'Parts changed.';
    } else {
      if(view==='owned' && !$('parts-budget').validity.valid)
        throw Error('Enter a nonnegative parts budget in aUEC, or leave it blank.');
      const current=readRequest('ship');
      if(current.goal==='cargo') throw Error('Choose what to improve first.');
      const basis=startFields(starting,chosenBuild.mounts);
      const request = {...current, ...(view==='owned'?{upgrade:true,...basis}:{}), ship:chosenBuild.ship.id, revision:componentOptions.revision,
        search:{...current.search, mounts:chosenBuild.mounts || {}, seed_swaps:draft.swaps, locks:draft.locks}};
      const result = await runJob('/api/search', request);
      if (!result.results.length) throw new Error('Nothing fits with the parts you kept. Untick Keep on a part, or loosen a limit.');
      const next=result.results[0];
      if(JSON.stringify(next.fight_ports)!==JSON.stringify(chosenBuild.fight_ports)) {
        componentOptions=await api('/api/components?ship='+encodeURIComponent(next.ship.id)+'&mounts='+encodeURIComponent(JSON.stringify(next.mounts || {}))+'&fight_ports='+encodeURIComponent(JSON.stringify(next.fight_ports || null)));
      }
      buildHistory.push(previous); chosenBuild = next; chosenEntry=null; chosenRequest = request;
      if(request.combat) chosenScenario.combat=structuredClone(request.combat);
      lockedPorts=new Set(Object.keys(draft.locks)); showResults(result); renderChosen(true);
      const lockCount=Object.keys(draft.locks).length;
      $('editor-status').textContent = lockCount ? `Kept ${lockCount} ${lockCount===1?'part':'parts'} and picked the best for the rest.` : 'Picked the best parts.';
    }
  } catch(error) {$('editor-status').textContent = error.message; $('editor-status').className = 'status error';}
  finally {setBusy(false);}
});
