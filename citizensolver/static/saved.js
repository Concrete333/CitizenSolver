'use strict';
function shoppingHTML(build) {
  const shopping = build.shopping;
  if (!shopping) return '<p>Shopping evidence was not recorded in this archived result.</p>';
  if (!shopping.items.length) return '<p>No changed components. Reported replacement cost: 0 aUEC.</p>';
  return `<p>${shopping.complete ? 'Reported total: ' + number(shopping.total) : 'Incomplete total. Known subtotal: ' + number(shopping.known_subtotal)} aUEC. Unknown items are not free.</p><div class="table-wrap"><table><thead><tr><th>Quantity / exact component</th><th>Unit / subtotal · aUEC</th><th>Locations & dated reports</th></tr></thead><tbody>${shopping.items.map(r=>`<tr><td>${number(r.quantity)} × ${escapeHTML(r.name)}<small>${escapeHTML(r.id)}</small></td><td>${number(r.unit_price)} / ${number(r.subtotal)}</td><td>${r.offers.length ? r.offers.map(o=>`${escapeHTML(o.shop)} · ${number(o.price)} · ${escapeHTML(o.game_version || 'patch unknown')} · ${escapeHTML(reportDate(o.reported_at))}`).join('<br>') : 'No recorded NPC seller'}</td></tr>`).join('')}</tbody></table></div>`;
}
function libraryStatus(message) {$('library-status').textContent=message;}
function renderLibrary() {
  try {
    const entries=BuildLibrary.read(localStorage);
    const checked=new Set([...document.querySelectorAll('[data-compare-id]:checked')].map(i=>i.dataset.compareId));
    $('saved-builds').innerHTML = entries.length ? entries.map(e=>`<article class="saved-row"><label class="check"><input type="checkbox" data-compare-id="${escapeHTML(e.id)}" ${checked.has(e.id)?'checked':''}>${escapeHTML(e.name)}</label><p>${escapeHTML(e.result.ship.id)} · ${escapeHTML(e.result.data.game_version)} · ${escapeHTML(e.result.model_version)}${options && !BuildLibrary.current(e, options.data, options.model_version)?' · archived':''}</p><div class="editor-actions">${['open','duplicate','export','share','recalculate'].map(a=>`<button type="button" class="quiet" data-library-action="${a}" ${a==='recalculate' && options?.local_api===false?'disabled title="Requires local workbench"':''} data-id="${escapeHTML(e.id)}">${{open:'Open',duplicate:'Duplicate experiment',export:'Export',share:'Share link',recalculate:'Recalculate a copy'}[a]}</button>`).join('')}</div></article>`).join('') +
      `<div class="editor-actions"><button type="button" class="quiet" id="compare-saved">Compare selected builds</button></div><p class="hint">Use the opened build's test conditions, or 120 seconds / all hits if none is open. Archived calculations are displayed as saved; recalculation is always explicit.</p><label for="comparison-target">Optional saved target · shield facts only</label><select id="comparison-target"><option value="">No target</option>${entries.map(e=>`<option value="${escapeHTML(e.id)}">${escapeHTML(e.name)}</option>`).join('')}</select>` : '<p class="hint">Choose a fit to save your first named build.</p>';
  } catch(error) {libraryStatus(error.message);}
}
async function openEntry(entry) {
  await chooseFit(entry.result, entry.request);
  if (chosenBuild !== entry.result) return;
  chosenEntry=entry; lockedPorts=new Set(Object.keys(entry.locks)); chosenScenario=BuildLibrary.clone(entry.scenario);
  openedBuild=editState(); renderChosen();
  if (entry.differences) $('save-status').textContent = `Recalculated from ${entry.parent_id}. ${entry.differences.length} changed values; details in the comparison below and exported JSON.`;
}
function comparisonTable(entries) {
  const keys=[['duration_dps','Original engagement DPS'],['shield_hp','Shield HP'],['shield_regen','Nominal shield regen / s'],
    ['signature','Signature proxy'],['maneuverability_score','Rated handling score'],['cargo_scu','Cargo SCU']];
  return `<div class="table-wrap"><table><thead><tr><th>Saved result</th>${entries.map(e=>`<th>${escapeHTML(e.name)}</th>`).join('')}</tr></thead><tbody><tr><td>Snapshot / model</td>${entries.map(e=>`<td>${escapeHTML(e.result.data.game_version)}<br>${escapeHTML(e.result.model_version)}</td>`).join('')}</tr><tr><td>Original firing duration</td>${entries.map(e=>`<td>${number(e.result.scenario.duration_seconds)} s</td>`).join('')}</tr>${keys.map(([k,label])=>`<tr><th>${label}</th>${entries.map(e=>`<td>${number(e.result.metrics[k],2)}</td>`).join('')}</tr>`).join('')}<tr><td>Exact equipment / power</td>${entries.map(e=>`<td>${Object.entries(e.result.equipment).map(([p,id])=>`${escapeHTML(p)}: ${escapeHTML(id)} · ${e.result.power.allocation[p] ?? '—'} pips`).join('<br>')}<br>Shared weapons: ${e.result.power.allocation.weapons ?? '—'} pips</td>`).join('')}</tr></tbody></table></div>`;
}
function timelineHTML(report, entries) {
  const final=report.results.map(r=>r.timeline.at(-1));
  return `<p>${escapeHTML(report.scope)} ${report.scenario.duration} s; assumed hit fraction ${report.scenario.hit_fraction}. Pilot guns only.</p>${report.target_defense ? `<p>Target ${escapeHTML(report.target_defense.ship.name)}: ${number(report.target_defense.shield_hp)} shield HP; ${number(report.target_defense.nominal_regen_per_second)} HP/s nominal regeneration. ${escapeHTML(report.target_defense.basis)}</p>` : ''}<div class="table-wrap"><table><thead><tr><th>Potential damage type</th>${entries.map(e=>`<th>${escapeHTML(e.name)}</th>`).join('')}</tr></thead><tbody>${['Physical','Energy','Thermal','Distortion'].map(t=>`<tr><th>${t}</th>${final.map(f=>`<td>${number(f.potential_damage[t])}</td>`).join('')}</tr>`).join('')}<tr><th>Ammo shots remaining</th>${final.map(f=>`<td>${Object.entries(f.ammunition_remaining).map(([p,v])=>`${escapeHTML(p)}: ${number(v,1)}`).join('<br>') || 'Energy weapons'}</td>`).join('')}</tr></tbody></table></div><p><strong>Disabled / destroyed time: unsupported.</strong></p>${report.unknowns.map(s=>`<p class="hint">${escapeHTML(s)}</p>`).join('')}<details><summary>Damage potential & ammunition timeline · continuous approximation</summary>${report.results.map((r,i)=>`<h3>${escapeHTML(entries[i].name)}</h3><div class="table-wrap"><table><thead><tr><th>Seconds</th><th>Physical</th><th>Energy</th><th>Thermal</th><th>Distortion</th><th>Ammo remaining</th></tr></thead><tbody>${r.timeline.map(t=>`<tr><td>${number(t.seconds,1)}</td>${Object.values(t.potential_damage).map(v=>`<td>${number(v)}</td>`).join('')}<td>${Object.values(t.ammunition_remaining).map(v=>number(v,1)).join(' / ') || '—'}</td></tr>`).join('')}</tbody></table></div>`).join('')}</details>`;
}
$('saved-builds').addEventListener('click', async event => {
  const button=event.target.closest('[data-library-action]');
  if (busy) return;
  try {
    const entries=BuildLibrary.read(localStorage);
    if (event.target.id === 'compare-saved') {
      const ids=new Set([...document.querySelectorAll('[data-compare-id]:checked')].map(i=>i.dataset.compareId));
      const selected=entries.filter(e=>ids.has(e.id));
      if (!selected.length || selected.length>4) throw new Error('Select one to four saved builds.');
      const panel=$('comparison'); panel.hidden=false;
      panel.innerHTML='<h3>Saved results side by side</h3>'+comparisonTable(selected);
      if (selected.some(e=>!BuildLibrary.current(e, options.data, options.model_version))) {
        panel.innerHTML+='<p>These original results may use different conditions or versions. Recalculate archived copies before a common-conditions test.</p>'; return;
      }
      if(options.local_api===false) {panel.innerHTML+='<p>Common-conditions tests require the local workbench. Original saved calculations are shown above.</p>'; return;}
      const target=entries.find(e=>e.id===$('comparison-target').value);
      setBusy(true);
      const report=await api('/api/compare', {builds:selected.map(BuildLibrary.spec), scenario:chosenBuild ? chosenScenario : selected[0].scenario,
        target:target ? BuildLibrary.spec(target) : null});
      panel.innerHTML+='<h3>Common-conditions test</h3>'+timelineHTML(report, selected);
      panel.scrollIntoView({block:'start',behavior:'smooth'}); return;
    }
    if (!button) return;
    const entry=entries.find(e=>e.id===button.dataset.id), action=button.dataset.libraryAction;
    if (action==='open') await openEntry(entry);
    if (action==='export') download(entry, entry.name+'.json');
    if (action==='share') await showShare(entry, $('library-share'));
    if (action==='duplicate') {const copy=BuildLibrary.duplicate(entry); BuildLibrary.save(localStorage, copy); renderLibrary(); await openEntry(copy);}
    if (action==='recalculate') {
      setBusy(true);
      const result=await api('/api/recalculate', BuildLibrary.spec(entry));
      const copy=BuildLibrary.create(entry.name+' · recalculated', result, entry.request, entry.locks, entry.scenario);
      copy.parent_id=entry.id; copy.previous_version={data:entry.result.data, model_version:entry.result.model_version};
      copy.differences=BuildLibrary.differences(entry.result, result);
      BuildLibrary.save(localStorage, copy); renderLibrary();
      $('comparison').hidden=false;
      $('comparison').innerHTML='<h3>Original and recalculated copy</h3>'+comparisonTable([entry,copy])+`<p>${copy.differences.length} changed values. The original is retained.</p><div class="table-wrap"><table><thead><tr><th>Changed value</th><th>Original</th><th>New</th></tr></thead><tbody>${copy.differences.map(d=>`<tr><td>${escapeHTML(d.section+'.'+d.key)}</td><td>${escapeHTML(d.before)}</td><td>${escapeHTML(d.after)}</td></tr>`).join('')}</tbody></table></div>`;
      libraryStatus('Recalculated copy saved; original retained.');
    }
  } catch(error) {libraryStatus(error.message);} finally {setBusy(false);}
});
$('import-build').addEventListener('change', async event => {
  try {
    const file=event.target.files[0]; if (!file) return;
    if (file.size>5000000) throw new Error('Build JSON exceeds 5 MB.');
    const entry=BuildLibrary.validate(JSON.parse(await file.text()));
    const copy=BuildLibrary.duplicate(entry, entry.name);
    BuildLibrary.save(localStorage, copy); renderLibrary(); libraryStatus('Imported as a new copy.');
  } catch(error) {libraryStatus(error.message);} finally {event.target.value='';}
});
function storePreferences() {
  const controls=Object.fromEntries([...document.querySelectorAll('#solver input[id], #solver select[id]')]
    .filter(el=>!el.closest('#selected-fit, .library-panel') && el.type!=='file')
    .map(el=>[el.id,el.type==='checkbox' ? el.checked : el.value]));
  try {localStorage.setItem('citizensolver-preferences',JSON.stringify({controls,scope:scope(),weights,ranking_version:1}));} catch(error) {libraryStatus('Preferences could not be saved: '+error.message);}
}
function restorePreferences() {
  try {
    const saved=JSON.parse(localStorage.getItem('citizensolver-preferences') || 'null'); if(!saved) return;
    for(const [id,value] of Object.entries(saved.controls)) {const el=$(id); if(!el) continue; if(el.type==='checkbox') el.checked=value; else el.value=value;}
    const radio=document.querySelector(`input[name="scope"][value="${saved.scope==='ship'?'ship':'class'}"]`); radio.checked=true;
    if(!saved.ranking_version) $('depth').value='precomputed';
    weights=makeWeights(saved.weights); updateWeights(); shipOptions(); updateScope();
  } catch(error) {libraryStatus('Preferences could not be restored: '+error.message);}
}
$('solver').addEventListener('change', event=>{if(!event.target.closest('#selected-fit, .library-panel')) storePreferences();});
$('priorities').addEventListener('input', storePreferences);
$('solver').addEventListener('submit', storePreferences);
renderLibrary();

async function showShare(entry, panel) {
  const link=await BuildLibrary.shareLink(entry, location.origin + '/');
  panel.hidden=false;
  panel.innerHTML='<label>Build share link<input type="text" readonly aria-label="Build share link"></label><p class="hint">Open with CitizenSolver using the same snapshot and model. Edited builds require the local workbench. On another port, paste this link into Open a build share link.</p><p role="status"></p>';
  const input=panel.querySelector('input'); input.value=link; input.select();
  try {await navigator.clipboard.writeText(link); panel.querySelector('[role="status"]').textContent='Link copied.';}
  catch {panel.querySelector('[role="status"]').textContent='Copy the selected link.';}
}
async function openSharedBuild(link) {
  if (busy) return;
  setBusy(true);
  try {
    const shared=await BuildLibrary.readShare(link.trim());
    let result;
    if(options.local_api===false) {
      const index=await loadBuildIndex(), entry=index.ships.find(e=>e.ship.id===shared.build.ship);
      if(!entry) throw Error('Exact ship is absent from this catalogue.');
      result=BuildRanking.replay(index,await loadShipDetail(index,entry),shared.build);
    } else result=await api('/api/replay', shared.build);
    const search={...shared.request.search, mounts:result.mounts, locks:shared.locks, seed_swaps:result.swaps};
    const entry=BuildLibrary.create(shared.name, result, {...shared.request,scope:'ship',ship:result.ship.id,search}, shared.locks, shared.scenario);
    await openEntry(entry);
    if (chosenBuild !== entry.result) throw new Error('Could not open this build. Previous build retained.');
    libraryStatus('Shared build opened and checked against your snapshot. Choose Save named copy to keep it.');
  } catch(error) {libraryStatus('Could not open share link: '+error.message);}
  finally {setBusy(false);}
}
$('open-share').addEventListener('click',()=>openSharedBuild($('share-link').value));
window.addEventListener('hashchange',()=>{if(location.hash.startsWith('#build=')) openSharedBuild(location.hash);});
