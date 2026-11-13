'use strict';
let chosenBuild, chosenRequest, componentOptions, lockedPorts = new Set();
let chosenScenario = {}, buildHistory = [], openedBuild, chosenEntry;
function editState() {return BuildLibrary.clone({build:chosenBuild, request:chosenRequest, locks:[...lockedPorts], scenario:chosenScenario, components:componentOptions});}
function restoreEdit(state) {chosenBuild=state.build; chosenRequest=state.request; lockedPorts=new Set(state.locks); chosenScenario=state.scenario; componentOptions=state.components;}
function purchaseHTML(row) {
  const purchase = row.purchase || {};
  const status = purchase.status === 'stock' ? 'Included with this ship' : purchase.status === 'listed' ? 'Recorded NPC sellers' : 'No recorded NPC seller';
  return `<strong>${status}</strong>${(purchase.offers || []).map(o => `<div>${escapeHTML(o.shop)} · ${number(o.price)} aUEC · patch ${escapeHTML(o.game_version || 'unknown')} · ${escapeHTML(reportDate(o.reported_at))}</div>`).join('')}`;
}
function insightHTML(build) {
  const s = build.stealth, h = build.maneuverability, m = build.metrics;
  const axes = Object.entries(s.axes).map(([axis,value]) => `<tr><td>${axis}</td><td>${number(value)}</td><td>${number(s.signal_by_axis[axis])}</td></tr>`).join('');
  const radar = s.own_radars.map(r => `<p><strong>${escapeHTML(r.name)}</strong>: ${Object.entries(r.sensitivity || {}).filter(([k])=>['IR','EM','CS'].includes(k)).map(([k,v])=>`${escapeHTML(k)} sensitivity ${number(v,2)}`).join(' · ') || 'Sensitivity unknown'}. These are receiver ratings, not distances. Radar aiming-assist range is a separate targeting value.</p>`).join('');
  const turn = ['Pitch','Yaw','Roll'].map(axis=>`<tr><td>${axis}</td><td>${number(h.rated_turning[axis],1)} °/s</td><td>${number(h.rated_boost_turning[axis],1)} °/s</td></tr>`).join('');
  return `<div class="metric-grid">${[['reference_duration_dps','Mean reference damage','DPS'],['shield_hp','Shield capacity','HP'],['em','Estimated EM',''],['ir','Estimated IR','']].map(d=>metricHTML(m,d)).join('')}</div>
    <details class="fit-details" open><summary>Stealth profile · emissions & silhouette</summary><p>EM reflects electrical activity; IR reflects heat; cross-section describes the hull's radar signature. Lower EM or IR cannot remove the hull's silhouette.</p><div class="table-wrap"><table><thead><tr><th>Hull axis</th><th>Effective cross-section</th><th>Strongest signal¹</th></tr></thead><tbody>${axes}</tbody></table></div><p>¹ The larger of EM, IR and that axis's cross-section. Axis-average ranking signal: <strong>${number(m.signature)}</strong>. ${escapeHTML(s.scope)}</p><p>${escapeHTML(s.operation_note)}</p><p>${escapeHTML(s.detection_note)}</p>${radar}<p>Cross-section includes the exported hull multiplier. These axes are shown as X/Y/Z because front, side and top mappings have not been validated.</p><p><a href="https://robertsspaceindustries.com/en/comm-link/engineering/14926-Design-Notes-Electronic-Warfare" target="_blank" rel="noopener">CIG signature design notes (historical)</a> · <a href="https://www.cstone.space/resources/knowledge-base/89-know-your-hardware-the-complete-list-of-ship-installed-radars-and-their-ir-em-cs-and-rs-values" target="_blank" rel="noopener">Radar data explained by Cornerstone</a></p></details>
    <details class="fit-details"><summary>Maneuverability · turning, acceleration & braking</summary><div class="table-wrap"><table><thead><tr><th>Axis</th><th>Rated</th><th>Boost rating</th></tr></thead><tbody>${turn}</tbody></table></div><p>Forward acceleration: <strong>${number(h.forward_acceleration,1)} m/s²</strong> · Braking: <strong>${number(h.braking_acceleration,1)} m/s²</strong>.</p><p>SCM: ${number(m.scm_speed)} m/s · Maximum: ${number(m.max_speed)} m/s. Ideal 0 → SCM: ${number(h.zero_to_scm_seconds,2)} s; SCM → 0: ${number(h.scm_to_zero_seconds,2)} s.</p><p>${escapeHTML(h.scope)}</p><p>${escapeHTML(h.limits)}</p><p><a href="https://robertsspaceindustries.com/en/comm-link/transmission/20935-Engineering-Gameplay-Guide" target="_blank" rel="noopener">CIG engineering guide</a> · <a href="https://support.robertsspaceindustries.com/hc/en-us/articles/360025028633-Getting-Started-in-the-Verse" target="_blank" rel="noopener">CIG flight guide</a></p></details>`;
}
async function chooseFit(build, request, keepLocks = false) {
  setBusy(true);
  try {
    const current = build.data.revision === options.data.revision && build.model_version === options.model_version;
    const components = current && options.local_api!==false ? await api('/api/components?ship=' + encodeURIComponent(build.ship.id) + '&mounts=' + encodeURIComponent(JSON.stringify(build.mounts || {}))) : {ports:[], revision:build.data.revision};
    chosenBuild = build; chosenRequest = structuredClone(request); componentOptions = components;
    if (!keepLocks) lockedPorts = new Set();
    chosenScenario = {duration:build.scenario.duration_seconds, hit_fraction:1};
    chosenEntry = null; buildHistory=[]; openedBuild=editState();
    renderChosen(); $('selected-fit').scrollIntoView({behavior:'smooth', block:'start'});
  } catch(error) {setStatus(error.message, 'error');}
  finally {setBusy(false);}
}
function renderChosen(editorOpen = false) {
  const b = chosenBuild, shop = chosenRequest.search.equipment_mode !== 'best';
  const current = b.data.revision === options.data.revision && b.model_version === options.model_version;
  const editable = current && options.local_api!==false;
  const rows = componentOptions.ports.map((port,index) => {
    const fitted = b.loadout.find(i=>i.port===port.port);
    const portName = (fitted.path || [fitted.hardpoint]).map(p=>p.replace(/^hardpoint_/,'').replaceAll('_',' ')).join(' › ');
    const choices = port.choices.map(c=>`<option value="${escapeHTML(c.id)}" ${c.id===fitted.id?'selected':''} ${shop && c.id!==port.stock && !c.offers.length?'disabled':''}>${escapeHTML(c.name)}${c.id===port.stock?' · stock':c.offers.length?' · shop listed':' · seller unknown'}</option>`).join('');
    return `<tr><td><label for="component-${index}">${escapeHTML(portName)}</label><small>${escapeHTML(fitted.type)} · S${number(fitted.size)}</small></td><td><select id="component-${index}" data-component="${index}" aria-label="${escapeHTML(portName)} component">${choices}</select></td><td><label class="check"><input type="checkbox" data-lock="${index}" ${lockedPorts.has(port.port)?'checked':''} aria-label="Lock ${escapeHTML(portName)}">Lock</label></td></tr>`;
  }).join('');
  $('selected-fit').hidden = false;
  $('selected-fit').innerHTML = `<div class="fit-top"><div><p class="eyebrow">YOUR SELECTED BUILD</p><h3>${escapeHTML(b.ship.name)}</h3><p class="hint">${shop?'Recorded sellers / stock':'Unrestricted theorycrafting'} · ${number(b.power.used)} / ${number(b.power.available)} allocated power pips</p><p class="hint">${escapeHTML(b.ship.id)} · ${escapeHTML(b.data.game_version)} · ${escapeHTML(b.model_version)}</p></div></div>
    <div class="save-controls"><label for="build-name">Build name</label><input id="build-name" maxlength="120" value="${escapeHTML(chosenEntry?.name || b.ship.name + ' build')}"><div class="editor-actions"><button class="quiet" type="button" data-editor-action="save">Save named copy</button><button class="quiet" type="button" data-editor-action="export">Export JSON</button><button class="quiet" type="button" data-editor-action="share">Share link</button><button class="quiet" type="button" data-editor-action="undo" ${buildHistory.length?'':'disabled'}>Undo</button><button class="quiet" type="button" data-editor-action="reset">Reset to opened build</button></div><div id="build-share" hidden></div><p id="save-status" class="status" role="status"></p>${current?'': '<p class="status dirty">Archived result: data or model changed. Original calculations remain intact. Recalculate a copy from the saved library to edit against current data.</p>'}<p class="hint">Saving records the applied equipment and exact pips. Unapplied component drafts are not included.</p></div>
    ${options.local_api===false?'<p class="hint">Static preview: inspect, save and share these calculated builds. Equipment changes, recalculation and common-conditions tests require the local workbench.</p>':''}${insightHTML(b)}${referenceDamageHTML(b)}${missileHTML(b.missiles)}${weaponReachHTML(b.weapons, chosenRequest.search.min_range)}${fittedSystemsHTML(b)}
    <details class="fit-details"><summary>Changed-component shopping list</summary>${shoppingHTML(b)}<p>Stock parts come with the ship. Reports are not live stock guarantees. Cache downloaded: ${escapeHTML(b.equipment_source?.downloaded_at || 'not downloaded')}.</p></details>
    <details class="fit-details" ${editorOpen?'open':''} ${editable?'':'hidden'}><summary>Change equipment, locks & power · optional</summary>${mountEditorHTML(b)}<p>Locks keep equipment fixed. Optimize recalculates power. Manual power applies only with “Use exact pips” checked.</p><div class="table-wrap"><table class="editor-table"><thead><tr><th>Port</th><th>Equipment</th><th>Keep fixed</th></tr></thead><tbody>${rows}</tbody></table></div><label for="edit-profile">Automatic power preference</label><select id="edit-profile"><option value="damage">Firepower</option><option value="balanced">Balanced</option><option value="stealth">Lower emissions</option></select><label class="check"><input id="exact-pips" type="checkbox">Use exact pips when applying</label><div class="pip-editor">${Object.entries(b.power.bounds).map(([port, bounds],i)=>`<label for="pip-${i}">${escapeHTML(b.loadout.find(r=>r.port===port)?.name || port)}<input id="pip-${i}" data-pip="${escapeHTML(port)}" type="number" min="${Number(bounds[0])}" max="${Number(bounds[1])}" step="1" value="${Number(b.power.allocation[port])}"></label>`).join('')}</div><p class="hint">Shield HP does not include recovery trade-offs. Flight rates remain source ratings at every pip allocation.</p><div class="editor-actions"><button type="button" class="quiet" data-editor-action="apply">Apply equipment & power</button><button type="button" class="quiet" data-editor-action="optimize">Optimize unlocked equipment ↗</button></div><p id="editor-status" class="status" role="status">Equipment changes are drafts until applied or optimized.</p></details>
    <details class="fit-details" open><summary>Test after selection · common firing conditions</summary><p>Save builds, then select up to four in the library to compare. Choose a saved target to inspect its shield facts. Damage through defenses and destruction times remain unsupported.</p><label for="scenario-duration">Test duration · seconds</label><input id="scenario-duration" type="number" min="1" max="3600" value="${chosenScenario.duration}"><label for="scenario-hit">Assumed hit fraction · 0 to 1</label><input id="scenario-hit" type="number" min="0" max="1" step="0.05" value="${chosenScenario.hit_fraction}"><p class="hint">All projectiles/pellets use this editable assumption. It is not a measured accuracy model. Conditions are saved with the build.</p></details>`;
  $('edit-profile').value = b.scenario.power_profile;
}
function editorDraft() {
  const swaps = {}, locks = {};
  componentOptions.ports.forEach((port,index) => {
    const id = $('component-'+index).value;
    if (id !== port.stock) swaps[port.port] = id;
    if (lockedPorts.has(port.port)) locks[port.port] = id;
  });
  return {swaps,locks};
}
$('selected-fit').addEventListener('input', event => {
  if (event.target.id === 'scenario-duration') chosenScenario.duration=Number(event.target.value);
  if (event.target.id === 'scenario-hit') chosenScenario.hit_fraction=Number(event.target.value);
});
$('selected-fit').addEventListener('change', event => {
  if (event.target.dataset.lock !== undefined) {
    const port = componentOptions.ports[Number(event.target.dataset.lock)].port;
    if (event.target.checked) lockedPorts.add(port); else lockedPorts.delete(port);
  }
  if ($('editor-status')) $('editor-status').textContent = 'Draft changed. Apply equipment or optimize the unlocked ports.';
});
$('selected-fit').addEventListener('click', async event => {
  const action = event.target.closest('[data-editor-action]')?.dataset.editorAction;
  if (!action || busy) return;
  if (['save','export','share'].includes(action)) {
    try {
      chosenScenario = {duration:Number($('scenario-duration').value), hit_fraction:Number($('scenario-hit').value)};
      const entry = BuildLibrary.create($('build-name').value, chosenBuild, chosenRequest,
        Object.fromEntries(chosenBuild.loadout.filter(r=>lockedPorts.has(r.port)).map(r=>[r.port,r.id])), chosenScenario);
      if (action === 'save') {BuildLibrary.save(localStorage, entry); chosenEntry=entry; renderLibrary(); $('save-status').textContent='Saved in this browser. Original saved copies are unchanged.';}
      else if (action === 'share') await showShare(entry, $('build-share'));
      else download(entry, entry.name+'.json');
    } catch(error) {$('save-status').textContent=error.message;}
    return;
  }
  if (action === 'undo' || action === 'reset') {
    if (action === 'reset') {buildHistory.push(editState()); restoreEdit(BuildLibrary.clone(openedBuild));}
    else if (buildHistory.length) restoreEdit(buildHistory.pop());
    renderChosen(true); return;
  }
  if (action === 'mounts') {
    const previous=editState(); setBusy(true);
    try {
      const mounts=Object.fromEntries([...document.querySelectorAll('[data-mount]')].filter(e=>e.value==='fixed').map(e=>[e.dataset.mount,'fixed']));
      const report=await api('/api/mounts', {build:BuildLibrary.spec({result:chosenBuild}), mounts});
      buildHistory.push(previous); chosenBuild=report.result; componentOptions=report.components;
      lockedPorts=new Set([...lockedPorts].map(p=>report.port_map[p] || p));
      chosenRequest.search.mounts=chosenBuild.mounts;
      chosenRequest.search.seed_swaps=chosenBuild.swaps;
      chosenRequest.search.locks=Object.fromEntries([...lockedPorts].map(p=>[p,chosenBuild.equipment[p]]));
      renderChosen(true); $('editor-status').textContent='Mounts applied. Fitted guns, locks and exact power preserved.';
    } catch(error) {$('editor-status').textContent=error.message;}
    finally {setBusy(false);}
    return;
  }
  const draft = editorDraft(), profile = $('edit-profile').value;
  const previous = editState();
  setBusy(true); $('editor-status').textContent = action === 'apply' ? 'Checking this equipment…' : 'Searching the unlocked ports…';
  try {
    if (action === 'apply') {
      const result = await api('/api/evaluate', {ship:chosenBuild.ship.id, swaps:draft.swaps, profile,
        model_version:chosenBuild.model_version, mounts:chosenBuild.mounts || {},
        pips:$('exact-pips').checked ? Object.fromEntries([...document.querySelectorAll('[data-pip]')].map(input=>[input.dataset.pip, Number(input.value)])) : undefined,
        duration:chosenBuild.scenario.duration_seconds, revision:componentOptions.revision});
      if (!result.feasible) throw new Error(result.violations.join('. ') + '. Your previous build is unchanged.');
      buildHistory.push(previous); chosenBuild = result; chosenRequest.search.locks=draft.locks; chosenRequest.search.seed_swaps=draft.swaps; renderChosen(true);
      $('editor-status').textContent = 'Equipment applied. Stats describe this manual build; it has not been ranked against your search limits.';
    } else {
      const request = {...chosenRequest, scope:'ship', ship:chosenBuild.ship.id, revision:componentOptions.revision,
        search:{...chosenRequest.search, mounts:chosenBuild.mounts || {}, seed_swaps:draft.swaps, locks:draft.locks}};
      const result = await runJob('/api/search', request);
      if (!result.results.length) throw new Error('No fit meets your original limits with these locks. Unlock a component or change the limits and search again.');
      buildHistory.push(previous); chosenBuild = result.results[0]; chosenRequest = request; showResults(result); renderChosen(true);
      $('editor-status').textContent = `${Object.keys(draft.locks).length} component locks preserved. Other equipment and power were optimized.`;
    }
  } catch(error) {$('editor-status').textContent = error.message; $('editor-status').className = 'status error';}
  finally {setBusy(false);}
});

function mountEditorHTML(build) {
  const rows=(componentOptions.mounts || []).map(m=>`<label>${escapeHTML(m.name.replace(/^hardpoint_/,'').replaceAll('_',' '))}<select data-mount="${escapeHTML(m.port)}" aria-label="${escapeHTML(m.name)} mount"><option value="gimbal" ${build.mounts?.[m.port]?'':'selected'}>Stock gimbal · S${m.gimbal_min}–${m.gimbal_max}</option><option value="fixed" ${build.mounts?.[m.port]?'selected':''}>Fixed gun · S${m.fixed_min}–${m.fixed_max}</option></select></label>`).join('');
  return `<details class="fit-details"><summary>Gimbal / fixed mounts · ${rows?'verified choices':'no verified swaps'}</summary>${rows || '<p>No removable single-gun pilot gimbals verified for this ship. Locked, crew-controlled and multi-gun mounts stay fitted.</p>'}<p class="hint">Only original single-gun pilot gimbals without fitted gun attachments are supported. Port sizes and tags come from this snapshot. Removing a gimbal gives no assumed size bonus. Aiming modes, accuracy and fire-rate effects are unverified and do not change scores.</p>${rows?'<button type="button" class="quiet" data-editor-action="mounts">Apply mounts</button><p class="hint">Moves the applied guns and locks, retaining exact pips. Apply any equipment drafts first; changing mounts discards unapplied drafts. Undo restores the previous build.</p>':''}</details>`;
}
