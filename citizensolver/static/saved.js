'use strict';
const PLAIN_METRICS = {reference_duration_dps:'Average damage per second across three target sizes', shield_hp:'Shield strength', shield_regen:'Shield recharge a second', em:'Power signature',
  ir:'Heat signature', signature:'Radar signature', cargo_scu:'Cargo (SCU)', max_speed:'Top speed (m/s)', scm_speed:'Combat speed (m/s)', hull_hp:'Hull strength', armor_hp:'Armor strength'};
const gameVersion = result => 'Star Citizen '+String(result.data?.game_version || '').split('-')[0];
function libraryStatus(message) {$('library-status').textContent=message;}
function savedDataLabel(result) {
  const compatibility=options && buildCompatibility(result);
  const power=BuildLibrary.isStealth(result) ? ' · Stealth mode' : '';
  if (compatibility==='gun_ownership') return power+' · gun controls changed';
  return power+(compatibility==='older_data' ? ' · older game data' : '');
}
function comparisonTargets(entries) {
  const ships=options?.local_api===false ? [] : (options?.ships || []).filter(s=>s.review_status==='player' || s.review_status==='variant');
  const counts=new Map();
  for (const ship of ships) counts.set(ship.name, (counts.get(ship.name) || 0)+1);
  ships.sort((a,b)=>a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  return `<option value="">No target</option>
    <optgroup label="Saved builds">${entries.map(e=>`<option value="saved:${escapeHTML(e.id)}">${escapeHTML(e.name)}</option>`).join('')}</optgroup>
    ${ships.length ? `<optgroup label="Stock ships">${ships.map(s=>`<option value="stock:${escapeHTML(s.id)}">${escapeHTML(counts.get(s.name)>1 ? `${s.name} (${s.id})` : s.name)}</option>`).join('')}</optgroup>` : ''}`;
}
function updateComparisonRanges() {
  $('comparison-ranges').hidden=!$('comparison-target').value.startsWith('stock:');
}
function renderLibrary() {
  try {
    const entries=BuildLibrary.read(localStorage);
    const checked=new Set([...document.querySelectorAll('[data-compare-id]:checked')].map(i=>i.dataset.compareId));
    const target=$('comparison-target')?.value;
    const duration=$('compare-duration')?.value ?? '120', hit=$('compare-hit')?.value ?? '1';
    const rangeOptions=selected=>(options?.fight_ranges_m || []).map(range=>`<option value="${range}" ${String(range)===selected?'selected':''}>${number(range)} m</option>`).join('');
    const near=$('comparison-range-near')?.value || '500', far=$('comparison-range-far')?.value || '1000';
    $('saved-builds').innerHTML = entries.length ? entries.map(e=>`<article class="saved-row"><label class="check"><input type="checkbox" data-compare-id="${escapeHTML(e.id)}" ${checked.has(e.id)?'checked':''}>${escapeHTML(e.name)}</label><p>${escapeHTML(e.result.ship.name || '')} · ${escapeHTML(gameVersion(e.result))}${savedDataLabel(e.result)}</p><div class="editor-actions">${['open','duplicate','export','share','recalculate','rename','remove'].map(a=>`<button type="button" class="quiet" data-library-action="${a}" ${a==='recalculate' && options?.local_api===false?'disabled title="Needs CitizenSolver open on your computer"':''} data-id="${escapeHTML(e.id)}">${{open:'Open',duplicate:'Duplicate',export:'Download',share:'Share link',recalculate:'Update to new game data',rename:'Rename',remove:'Remove'}[a]}</button>`).join('')}</div><div class="rename-build" hidden><label>Build name<input type="text" maxlength="120" value="${escapeHTML(e.name)}"></label><button type="button" class="quiet" data-library-action="save-name" data-id="${escapeHTML(e.id)}">Save name</button></div></article>`).join('') +
      `<div ${options?.local_api===false?'hidden':''}><p class="hint">The same calculation time and hit share apply to every selected build.</p>
      <label for="compare-duration">Calculation time (seconds)</label><input id="compare-duration" type="number" min="1" max="3600" value="${escapeHTML(duration)}">
      <label for="compare-hit">Assumed share of shots that hit (0 to 1)</label><input id="compare-hit" type="number" min="0" max="1" step="any" value="${escapeHTML(hit)}">
      <label for="comparison-target">Target ship (optional)</label><select id="comparison-target">${comparisonTargets(entries)}</select>
      <details id="comparison-ranges" hidden><summary>Comparison distances</summary><label for="comparison-range-near">First range</label><select id="comparison-range-near">${rangeOptions(near)}</select>
      <label for="comparison-range-far">Second range</label><select id="comparison-range-far">${rangeOptions(far)}</select></details></div>
      <div class="editor-actions"><button type="button" class="quiet" id="compare-saved">Compare the ticked builds</button></div>` : '<p class="hint">Saved builds show up here.</p>';
    const picker=$('comparison-target');
    if (picker && [...picker.options].some(option=>option.value===target)) {
      picker.value=target;
      updateComparisonRanges();
    }
  } catch(error) {libraryStatus(error.message);}
}
async function openEntry(entry) {
  switchView('owned',false);
  if(!await chooseFit(entry.result,entry.request,entry)) return false;
  restoreOwnedSettings(entry);
  if(lastResult && lastResult.request.ship!==entry.result.ship.id) {
    clearResults();
    setStatus('Saved build opened.');
  } else markDirty();
  if (entry.differences) $('save-status').textContent = `Updated copy. ${entry.differences.length} ${entry.differences.length===1?'change':'changes'} recorded.`;
  return true;
}
function fitDifferencesHTML(entries) {
  const rows=BuildLibrary.fitDifferences(entries);
  if (!rows.length) return '';
  const label=({kind,port,slot})=>{
    const name=ShipUI.portLabel(slot) || port;
    if (kind==='crew') return 'Crew aboard';
    if (kind==='power') return port==='weapons' ? 'Gun power' : `${name} power`;
    return kind==='station' ? `${name} firing station` : name;
  };
  const display=(value,kind)=>{
    if (value==null) return '—';
    if (kind==='station') return value ? 'Active' : 'Inactive';
    return kind==='power' ? `${number(value)} points` : value;
  };
  return `<h4>Recorded fit differences</h4><div class="table-wrap"><table aria-label="Recorded fit differences">
    <thead><tr><th scope="col">Slot or setting</th>${entries.map(e=>`<th scope="col">${escapeHTML(e.name)}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(row=>`<tr><th scope="row">${escapeHTML(label(row))}</th>
      ${row.values.map(value=>`<td>${escapeHTML(String(display(value,row.kind)))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
function comparisonTable(entries) {
  const builds=entries.map(e=>e.result);
  const modes=builds.some(BuildLibrary.isStealth) ? builds.map(build=>BuildLibrary.isStealth(build)?'Stealth mode':'Normal') : [];
  return `<div class="table-wrap"><table><thead><tr><th></th>${entries.map(e=>`<th scope="col">${escapeHTML(e.name)}<br><small>${escapeHTML(e.result.ship.name || '')}</small></th>`).join('')}</tr></thead><tbody>
    ${ShipUI.comparisonRows(builds,modes)}
    ${entries.some(e=>e.request.combat)?'<tr><th scope="row">Selected fight</th>'+entries.map(e=>'<td>'+escapeHTML(e.request.combat?[e.request.combat.opponent,e.request.combat.people+' aboard',e.request.combat.solo?'useful alone':'',ShipUI.combatSummary(e.result.combat_outcome)].filter(Boolean).join(' · '):'—')+'</td>').join('')+'</tr>':''}
    <tr><th scope="row">Saved damage settings</th>${entries.map(e=>`<td>${number(e.scenario.duration,2)} seconds, ${number(e.scenario.hit_fraction*100,2)}% of shots hit</td>`).join('')}</tr>
    <tr><th scope="row">Parts</th>${entries.map(e=>`<td>${(e.result.loadout || []).map(r=>escapeHTML(r.name)).join(', ') || '—'}</td>`).join('')}</tr></tbody></table></div>`;
}
function timelineHTML(report, entries) {
  const final=report.results.map(r=>r.timeline.at(-1));
  const types=[['Physical','Physical'],['Energy','Energy'],['Thermal','Heat'],['Distortion','Distortion']];
  const ammo=report.results.map((r,i)=>ShipUI.ammunitionColumns(final[i].ammunition_remaining,r.weapons,entries[i].result.loadout));
  return `<p>Every build uses ${number(report.scenario.duration,2)} seconds for this outgoing damage calculation, with ${number(report.scenario.hit_fraction*100,2)}% of shots hitting, from ${report.scenario.crew==='pilot guns only'?"the pilot's guns":"the guns on the selected stations"}.</p>
    ${report.target_defense ? `<p>The ${escapeHTML(report.target_defense.ship.name)} has ${number(report.target_defense.shield_hp)} shield strength and recharges ${number(report.target_defense.nominal_regen_per_second)} a second.</p>` : ''}
    <div class="table-wrap"><table><thead><tr><th>Damage over ${number(report.scenario.duration,2)} seconds</th>${entries.map(e=>`<th scope="col">${escapeHTML(e.name)}</th>`).join('')}</tr></thead><tbody>
    ${types.map(([t,label])=>`<tr><th scope="row">${label}</th>${final.map(f=>`<td>${number(f.potential_damage[t])}</td>`).join('')}</tr>`).join('')}
    <tr><th scope="row">Shots left</th>${final.map((f,i)=>`<td>${ammo[i].map(({port,label})=>`${escapeHTML(label)} · ${number(f.ammunition_remaining[port])}`).join('<br>') || 'No guns that run out'}</td>`).join('')}</tr></tbody></table></div>
    <details><summary>Damage over time</summary>${report.results.map((r,i)=>`<h3>${escapeHTML(entries[i].name)}</h3>
      <div class="table-wrap"><table><thead><tr><th>Seconds</th>${types.map(([,label])=>`<th scope="col">${label}</th>`).join('')}${ammo[i].map(({label})=>`<th scope="col">Shots left<br>${escapeHTML(label)}</th>`).join('')}</tr></thead><tbody>
      ${r.timeline.map(t=>`<tr><td>${number(t.seconds,1)}</td>${types.map(([key])=>`<td>${number(t.potential_damage[key])}</td>`).join('')}${ammo[i].map(({port})=>`<td>${number(t.ammunition_remaining[port])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`).join('')}</details>`;
}
function activeGuns(guns) {
  const groups=new Map();
  for (const gun of guns) {
    const group=groups.get(gun.id) || {name:gun.name, count:0};
    group.count++;
    groups.set(gun.id, group);
  }
  return [...groups.values()].map(({name,count})=>`${count>1 ? `${count} × ` : ''}${escapeHTML(name)}`).join(', ') || 'No active guns';
}
function namedRangeDetailsHTML(r) {
  const guns=[...new Map(r.saved_guns.map(g=>[g.id,g])).values()];
  const distances=r.ranges.map(row=>row.range_m);
  const cycles=guns.map(g=>{
    const firing=g.fire_seconds==null?'Fires until ammunition runs out':
      `${number(g.fire_seconds,1)} s firing, ${number(g.recovery_seconds,1)} s recovery`;
    return `<li><strong>${escapeHTML(g.name)}</strong> · ${firing}${g.ammunition==null?'':`, ${number(g.ammunition)} rounds`}</li>`;
  }).join('');
  const travel=guns.map(g=>{
    const spread=g.spread?.Minimum!=null && g.spread?.Maximum!=null
      ? `${number(g.spread.Minimum,3)}${g.spread.Minimum===g.spread.Maximum?'':`–${number(g.spread.Maximum,3)}`}` : 'Unavailable';
    const times=distances.map(range=>{
      const time=g.flight_seconds[range];
      if (time!=null) return `<td>${number(time,2)} s</td>`;
      return `<td>${g.reach_m!=null && range>g.reach_m?'Out of reach':'Unavailable'}</td>`;
    }).join('');
    const speed=g.projectile_speed_m_s==null?'Unavailable':`${number(g.projectile_speed_m_s)} m/s`;
    const reach=g.reach_m==null?'Unavailable':`${number(g.reach_m)} m`;
    return `<tr><th scope="row">${escapeHTML(g.name)}</th><td>${speed}</td><td>${reach}</td>${times}<td>${spread}</td></tr>`;
  }).join('');
  const radars=r.saved_radars.map(({name,aim_assist})=>{
    const max=aim_assist?.DistanceMaxAssignment, min=aim_assist?.DistanceMinAssignment;
    if (max==null) return `<p><strong>${escapeHTML(name)}</strong> · Lead-assignment distance unavailable.</p>`;
    const limits=min==null?`maximum ${number(max)} m`:`listed minimum ${number(min)} m, maximum ${number(max)} m`;
    const checks=distances.map(range=>`${number(range)} m is ${range<=max?'within':'beyond'} that maximum.`).join(' ');
    return `<p><strong>${escapeHTML(name)}</strong> · Lead assignment, ${limits}. ${checks}</p>`;
  }).join('');
  return `<details><summary>Fitted weapon cycles and targeting data</summary>
    ${guns.length?`<ul>${cycles}</ul>
      <div class="table-wrap"><table><caption>Projectile flight time at the selected ranges</caption><thead><tr>
      <th scope="col">Gun</th><th scope="col">Launch speed</th><th scope="col">Projectile reach</th>
      ${distances.map(range=>`<th scope="col">${number(range)} m</th>`).join('')}<th scope="col">Exported spread</th></tr></thead><tbody>${travel}</tbody></table></div>
      <p>Flight times use straight-line travel at launch speed. The export leaves the spread’s units, cone convention and shot pattern unspecified.
      This test uses your chosen hit share. A distance-based damage curve is unavailable in this test.</p>`:''}
    ${radars || '<p>No lead-assignment distance is listed for this fit.</p>'}</details>`;
}
function namedMatchupHTML(matchup, entries, targetLabel) {
  const seconds=(time,reason)=>reason ? `Timing unavailable. ${escapeHTML(reason)}`
    : time==null ? `No finish within ${number(matchup.time_limit_seconds,1)} seconds` : `${number(time,1)} s`;
  const outcome=row=>`<b>Time to target hull threshold</b> ${seconds(row.target_seconds,row.target_timing_reason)}
    <br><b>Time to this fit’s hull threshold from target guns</b> ${seconds(row.attacker_seconds,row.attacker_timing_reason)}${row.reason ? `<br><small>${escapeHTML(row.reason)}</small>` : ''}`;
  const builds=matchup.results.map((r,i)=>{
    const entry=entries[i], stock=escapeHTML(entry.result.ship.name);
    const crew=r.people==null ? '' : ` · ${number(r.people)} aboard`;
    const heading=`<h5>${escapeHTML(entry.name)}${crew}</h5>`;
    if (r.status==='missing_inputs') return `${heading}<p>Weapon timing unavailable. ${escapeHTML(r.reason)}</p>`;
    const rows=r.ranges.map(row=>{
      const cells=row.status==='missing_inputs' ? `<td colspan="3">Weapon timing unavailable. ${escapeHTML(row.reason)}</td>`
        : `<td>${outcome(row.saved)}</td><td>${outcome(row.stock)}</td><td>${escapeHTML(row.difference)}</td>`;
      return `<tr><th scope="row">${number(row.range_m)} m</th>${cells}</tr>`;
    });
    return `${heading}<p><strong>Active guns on saved build</strong> ${activeGuns(r.saved_guns)}<br><strong>Active guns on stock ${stock}</strong> ${activeGuns(r.stock_guns)}</p>
      <div class="table-wrap"><table><thead><tr><th scope="col">Range</th><th scope="col">Saved build</th><th scope="col">Stock ${stock}</th><th scope="col">Difference</th></tr></thead>
        <tbody>${rows.join('')}</tbody></table></div>
      ${namedRangeDetailsHTML(r)}`;
  });
  const targetGuns=matchup.target_guns==null ? 'Target gun timing unavailable.' : `<strong>Active guns</strong> ${activeGuns(matchup.target_guns)}`;
  return `<section aria-labelledby="named-stock-heading"><h4 id="named-stock-heading">Against stock ${escapeHTML(targetLabel)}</h4>
    <p>${number(matchup.target_people)} aboard the target. ${targetGuns}</p>
    <p>Time limit ${number(matchup.time_limit_seconds,1)} seconds. ${escapeHTML(matchup.firing)}</p>${builds.join('')}</section>`;
}
$('saved-builds').addEventListener('change',event=>{
  if (event.target.id==='comparison-target') updateComparisonRanges();
});
$('saved-builds').addEventListener('click', async event => {
  const button=event.target.closest('[data-library-action]');
  if (busy) return;
  try {
    const entries=BuildLibrary.read(localStorage);
    if (event.target.id === 'compare-saved') {
      libraryStatus('');
      const ids=new Set([...document.querySelectorAll('[data-compare-id]:checked')].map(i=>i.dataset.compareId));
      const selected=entries.filter(e=>ids.has(e.id));
      if (!selected.length || selected.length>4) throw new Error('Select one to four saved builds.');
      const panel=$('comparison'); panel.hidden=false;
      panel.innerHTML='<h3>Saved builds side by side</h3>'+fitDifferencesHTML(selected)+comparisonTable(selected);
      focusSection(panel.querySelector('h3'));
      const picker=$('comparison-target'), option=picker.selectedOptions[0];
      const target=entries.find(e=>`saved:${e.id}`===option.value);
      const tested=target ? [...selected,target] : selected;
      const problems=tested.map(e=>buildCompatibility(e.result));
      if (problems.includes('older_data')) panel.insertAdjacentHTML('beforeend','<p>Update older builds to the new game data before comparing weapons.</p>');
      if (problems.includes('gun_ownership')) panel.insertAdjacentHTML('beforeend','<p>Gun controls changed for one of these builds. Use Update to new game data to create an updated copy before comparing weapons.</p>');
      if (problems.some(Boolean)) return;
      if(tested.some(e=>BuildLibrary.isStealth(e.result))) {
        panel.insertAdjacentHTML('beforeend','<p>To calculate weapon damage, switch off Stealth mode and save a normal-power copy for comparison.</p>');
        return;
      }
      if(options.local_api===false) {panel.insertAdjacentHTML('beforeend','<p>To calculate weapon damage, open CitizenSolver on your computer.</p>'); return;}
      const stock_target=option.value.startsWith('stock:') ? option.value.slice('stock:'.length) : undefined;
      const ranges_m=stock_target ? ['comparison-range-near','comparison-range-far'].map(id=>Number($(id).value)) : undefined;
      if (ranges_m && (ranges_m.includes(0) || ranges_m[0]===ranges_m[1])) throw Error('Choose two different ranges for the stock matchup.');
      const duration=$('compare-duration').valueAsNumber, hit_fraction=$('compare-hit').valueAsNumber;
      if(!Number.isFinite(duration) || duration<1 || duration>3600 || !Number.isFinite(hit_fraction) || hit_fraction<0 || hit_fraction>1)
        throw Error('Enter a calculation time of 1 to 3,600 seconds and a share of hits from 0 to 1.');
      setBusy(true);
      const report=await api('/api/compare', {builds:selected.map(BuildLibrary.spec), scenario:{duration,hit_fraction},
        target:target ? BuildLibrary.spec(target) : null, ...(stock_target ? {stock_target,ranges_m} : {})});
      const named=report.named_matchup ? namedMatchupHTML(report.named_matchup, selected, option.textContent)+'<h4>Outgoing damage</h4>' : '';
      panel.insertAdjacentHTML('beforeend','<h3>Weapon calculation</h3>'+named+timelineHTML(report, selected));
      return;
    }
    if (!button) return;
    const entry=entries.find(e=>e.id===button.dataset.id), action=button.dataset.libraryAction;
    if(!entry) throw Error('This saved build is no longer in the library.');
    if(action==='rename') {
      const editor=button.closest('.saved-row').querySelector('.rename-build');
      editor.hidden=false; editor.querySelector('input').select(); return;
    }
    if(action==='save-name') {
      const input=button.closest('.rename-build').querySelector('input');
      const renamed=BuildLibrary.rename(localStorage,entry,input.value);
      if(chosenEntry?.id===entry.id) {chosenEntry=renamed; chosenName=$('build-name').value=renamed.name;}
      renderLibrary(); libraryStatus(`Renamed to “${renamed.name}”.`);
      [...$('saved-builds').querySelectorAll('[data-library-action="rename"]')].find(el=>el.dataset.id===entry.id).focus();
      return;
    }
    if(action==='remove') {
      BuildLibrary.remove(localStorage,entry.id);
      if(chosenEntry?.id===entry.id) chosenEntry=null;
      renderLibrary(); libraryStatus(`Removed “${entry.name}”.`);
      focusSection($('library-heading'));
      return;
    }
    if (action==='open') await openEntry(entry);
    if (action==='export') download(entry, entry.name+'.json');
    if (action==='share') await showShare(entry, $('library-share'));
    if (action==='duplicate') {const copy=BuildLibrary.duplicate(entry); BuildLibrary.save(localStorage, copy); renderLibrary(); await openEntry(copy);}
    if (action==='recalculate') {
      setBusy(true);
      const result=await api('/api/recalculate', BuildLibrary.spec(entry));
      const {normal_power,...scenario}=entry.scenario;
      if(BuildLibrary.isStealth(entry.result) && !BuildLibrary.isStealth(result))
        throw Error('Could not update this build in Stealth mode. The original is kept.');
      const copy=BuildLibrary.create(entry.name+' · updated', result, entry.request, entry.locks, scenario);
      copy.parent_id=entry.id; copy.previous_version={data:entry.result.data, model_version:entry.result.model_version,
        gun_ownership:entry.result.gun_ownership};
      copy.differences=BuildLibrary.differences(entry.result, result);
      BuildLibrary.save(localStorage, copy); renderLibrary();
      $('comparison').hidden=false;
      const changed=copy.differences.filter(d=>d.section==='metrics' && PLAIN_METRICS[d.key]), parts=copy.differences.filter(d=>d.section==='equipment').length;
      const shown=value=>value==null || value===''?'—':typeof value==='number'?ShipUI.round(value):escapeHTML(value);
      const oldGuns=entry.result.weapons?.length, newGuns=result.weapons?.length;
      const controlsChanged=!BuildLibrary.ownershipMatches(entry.result.gun_ownership,result.gun_ownership);
      const gunCount=oldGuns!=null && newGuns!=null && oldGuns!==newGuns ? ` Active guns went from ${number(oldGuns)} to ${number(newGuns)}.` : '';
      const controls=controlsChanged ? `<p>Gun controls were updated.${gunCount}</p>` : '';
      $('comparison').innerHTML='<h3>Before and after the update</h3>'+controls+comparisonTable([entry,copy])+(changed.length?`<div class="table-wrap"><table><thead><tr><th>What changed</th><th>Before</th><th>Now</th></tr></thead><tbody>${changed.map(d=>`<tr><td>${PLAIN_METRICS[d.key]}</td><td>${shown(d.before)}</td><td>${shown(d.after)}</td></tr>`).join('')}</tbody></table></div>`:'')+(parts?`<p>${parts} ${parts===1?'part is':'parts are'} different in the updated copy.</p>`:'')+'<p>The original is kept.</p>';
      libraryStatus('Updated copy saved. The original is kept.');
    }
  } catch(error) {libraryStatus(error.message);} finally {setBusy(false);}
});
$('import-build').addEventListener('change', async event => {
  try {
    const file=event.target.files[0]; if (!file) return;
    if (file.size>5000000) throw new Error('That build file is too big (over 5 MB).');
    const entry=BuildLibrary.validate(JSON.parse(await file.text()));
    const copy=BuildLibrary.duplicate(entry, entry.name);
    BuildLibrary.save(localStorage, copy); renderLibrary(); libraryStatus('Imported as a new copy.');
  } catch(error) {libraryStatus(error.message);} finally {event.target.value='';}
});
$('saved-builds').addEventListener('keydown',event=>{
  const editor=event.target.closest('.rename-build');
  if(!editor) return;
  if(event.key==='Enter') {event.preventDefault(); editor.querySelector('button').click();}
  if(event.key==='Escape') {
    editor.hidden=true;
    editor.closest('.saved-row').querySelector('[data-library-action="rename"]').focus();
  }
});
renderLibrary();

function showLocalBuild(fragment, panel) {
  const url=new URL('http://127.0.0.1:8765/');
  url.hash=fragment;
  panel.innerHTML=`<p>Start CitizenSolver on this computer, then open this build there.</p>
    <a href="${escapeHTML(url.href)}" target="_blank" rel="noopener">Open this build</a>`;
  panel.hidden=false; panel.querySelector('a').focus();
}
async function showShare(entry, panel) {
  const link=await BuildLibrary.shareLink(entry, location.origin + '/');
  panel.hidden=false;
  panel.innerHTML='<label>Build share link<input type="text" readonly aria-label="Build share link"></label><p class="hint">Whoever opens it needs CitizenSolver running on their computer.</p><p role="status"></p>';
  const input=panel.querySelector('input'); input.value=link; input.select();
  try {await navigator.clipboard.writeText(link); panel.querySelector('[role="status"]').textContent='Link copied.';}
  catch {panel.querySelector('[role="status"]').textContent='Copy the selected link.';}
}
async function openSharedBuild(link) {
  if (busy || !options) return;
  setBusy(true);
  try {
    const shared=await BuildLibrary.readShare(link.trim());
    let result;
    if(options.local_api===false) {
      const source=options, spec=shared.build;
      if(spec.profile===BuildLibrary.stealthProfile) {
        const fragment=link.trim().startsWith('#') ? link.trim() : new URL(link.trim()).hash;
        document.querySelector('.library-panel').hidden=false;
        showLocalBuild(fragment, $('library-share'));
        libraryStatus('Open this shared Stealth mode build on your computer.');
        return;
      }
      if (spec.revision===source.data.revision && spec.model_version===source.model_version &&
          !BuildLibrary.ownershipMatches(spec.gun_ownership,gunOwnership(spec.ship,source)))
        throw Error('Gun controls changed for this ship. If you have the original saved build, open CitizenSolver and use Update to new game data.');
      const index=await loadBuildIndex(), entry=index.ships.find(e=>e.ship.id===shared.build.ship);
      if(!entry) throw Error("This ship isn't in the current game data.");
      result=stampBankBuild(BuildRanking.replay(index,await loadShipDetail(index,entry),spec),source);
    } else result=await api('/api/replay', shared.build);
    if(shared.build.profile===BuildLibrary.stealthProfile && (!BuildLibrary.isStealth(result) ||
        !sameFitMap(result.power.allocation,shared.build.pips) || !sameFitMap(result.equipment,shared.build.equipment) ||
        !sameFitMap(result.mounts || {},shared.build.mounts || {}) ||
        JSON.stringify(result.fight_ports)!==JSON.stringify(shared.build.fight_ports)))
      throw Error('Could not restore this exact Stealth mode allocation.');
    const search={...shared.request.search, mounts:result.mounts, locks:shared.locks, seed_swaps:result.swaps};
    const entry=BuildLibrary.create(shared.name, result, {...shared.request,scope:'ship',ship:result.ship.id,search}, shared.locks, shared.scenario);
    if(!await openEntry(entry)) return;
    const message='Shared build opened. Press Save to keep it.';
    $('save-status').textContent=message; libraryStatus(message);
  } catch(error) {
    const message='Could not open share link: '+error.message;
    libraryStatus(message); setStatus(message,'error',()=>openSharedBuild(link));
    focusSection($('search-status'));
  }
  finally {setBusy(false);}
}
$('open-share').addEventListener('click',()=>openSharedBuild($('share-link').value));
window.addEventListener('hashchange',()=>{if(location.hash.startsWith('#build=')) openSharedBuild(location.hash);});
