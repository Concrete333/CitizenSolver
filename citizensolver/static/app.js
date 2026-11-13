'use strict';
const $ = id => document.getElementById(id);
const {escapeHTML, number, metricHTML} = ShipUI;
const reportDate = value => {const date=new Date(typeof value === 'number' ? value*1000 : value); return value && Number.isFinite(date.getTime()) ? date.toLocaleDateString() : 'date unknown';};
const definitions = {
  firepower: ['Firepower', 'Equal mean damage vs small / medium / large armor'],
  shields: ['Shielding', 'Total shield capacity'],
  stealth: ['Stealth', 'EM, IR and hull cross-section'],
  handling: ['Maneuverability', 'Turning, braking and acceleration'],
  speed: ['Straight-line speed', 'Maximum rated flight speed'],
  hull: ['Hull', 'Total part HP · fixed hull trait'],
  armor: ['Armor', 'Armor HP · fixed hull trait'],
  cargo: ['Cargo', 'Grid SCU · fixed hull trait'],
};
const presets = {
  balanced: {weights: {firepower:50, stealth:50}, text:'Equal importance to firepower and low signatures.'},
  pve: {weights: {firepower:65, shields:25, handling:10}, text:'Damage and shields first, with a small handling preference.'},
  pvp: {weights: {handling:75, firepower:20, shields:5}, text:'Handling dominates this starting point. Adjust for your flying style.'},
  cargo: {weights: {cargo:65, shields:15, speed:15, handling:5}, text:'Capacity first, then survivability and travel speed. Route profit is not modeled.'},
};
let options, lastResult, busy = false, guidedView = true, weights = makeWeights(presets.pve.weights);
const compareShips = [];
function makeWeights(values) { return Object.fromEntries(Object.keys(definitions).map(k => [k, values[k] || 0])); }
function scope() {return document.querySelector('input[name="scope"]:checked').value;}
function setStatus(text, kind = '') {$('search-status').textContent = text; $('search-status').className = 'status ' + kind;}
function markDirty() {if (lastResult && !busy) setStatus('Settings changed. Find my fits again to update the results below.', 'dirty');}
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
  $('total').innerHTML = `${Object.values(weights).reduce((a,b) => a+b,0)}<span>% allocated</span>`;
}
function updateGoal() {
  const custom = $('goal').value === 'custom';
  const objective = options.objectives.find(o => o.id === $('goal').value);
  $('goal-description').textContent = objective?.detail || '';
  $('damage-retention').hidden = !['balanced','stealth'].includes($('goal').value);
  for (const id of ['min-shield','min-range','duration']) $(id).disabled = busy || $('goal').value === 'cargo';
  document.querySelector('.priority-panel').classList.toggle('inactive', !custom);
  document.querySelectorAll('[data-weight]').forEach(el => {el.disabled = busy || !custom;});
  if (!custom) $('preset-description').textContent = 'Single goal active. Choose an activity preset to use the priority budget.';
  else $('preset-description').textContent = 'Your priorities determine the ranking. Every percentage point is shared.';
  $('fixed-traits').textContent = scope() === 'ship' ? 'Cargo, hull and armor are mostly hull choices. On one ship, their priorities cannot create extra capacity.' : 'Comparing ships lets cargo, hull and armor influence the ranking. Equipment is optimized for each eligible ship.';
}
function updateScope() {
  $('ship-fields').hidden = scope() !== 'ship'; $('class-fields').hidden = scope() !== 'class';
  const guided=guidedView && scope()==='class';
  $('guided-start').hidden=!guided;
  $('upgrade-controls').hidden=guided;
  $('browse-filters').hidden=scope()==='ship';
  document.querySelector('.priority-panel').hidden=guided;
  $('setup-heading').textContent=guided?'Find your next ship':scope()==='ship'?'Improve your ship':'Advanced search';
  $('results-heading').textContent=guided?'Ships with stock equipment':'Builds to compare';
  $('guided-view').setAttribute('aria-pressed',String(guided));
  $('advanced-view').setAttribute('aria-pressed',String(!guided));
  for(const id of ['solve','solve-priorities']) $(id).innerHTML=busy?'Searching… <span>◌</span>':guided?'Show ships <span>↗</span>':'Find fits <span>↗</span>';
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
function shipFacts() {
  const ship=options.ships.find(s=>s.id===$('ship').value);
  $('ship-preview').innerHTML=''; $('ship-record').textContent=''; $('ship-prices').textContent='';
  if (!ship) {$('ship-facts').textContent='No matching ship. Try another name or role.'; return;}
  const m=options.market.ships[ship.id.toLowerCase()] || {};
  $('ship-facts').textContent=`${ship.role || 'Role unknown'} · ${ship.size?'S'+ship.size:'Size unknown'} · rated capacity ${number(ship.crew)} · ${m.hangar?m.hangar+' inferred hangar':'Hangar fit unknown'}`;
  $('ship-prices').textContent=`${m.auec?number(m.auec)+' aUEC purchase':'Purchase price unknown'}${m.usd?' · $'+number(m.usd)+' pledge reference':''}${m.rental_auec_per_day?' · '+number(m.rental_auec_per_day)+' aUEC / day rental':''}`;
  $('ship-record').textContent=`${ship.id} · ${ {player:'Reviewed player ship',variant:'Exact variant',hidden:'Hidden from recommendations',unknown:'Identity unreviewed'}[ship.review_status] || 'Identity unreviewed'}`;
  $('ship-preview').innerHTML=ShipUI.previewHTML(ship,m);
  $('ship-preview').querySelector('img')?.addEventListener('error',event=>{
    event.target.hidden=true;
    $('ship-preview').querySelector('figcaption').textContent='Picture unavailable for this exact ship record.';
  },{once:true});
}
function readRequest() {
  const numeric = id => $(id).value === '' ? null : Number($(id).value);
  const quick = $('depth').value !== 'deep';
  if(guidedView && scope()==='class') return ShipUI.guidedRequest(options,$('activity').value,{
    max_crew:numeric('crew'),ship_size:$('ship-size').value || null,
    max_auec:$('budget-currency').value==='auec'?numeric('budget'):null,
    max_usd:$('budget-currency').value==='usd'?numeric('budget'):null});
  return {revision:options.data.revision, guided:false, activity:'custom', min_cargo:numeric('min-cargo') || 0,
    scope:scope(), ship:$('ship').value, role:$('role').value, goal:$('goal').value,
    max_crew:numeric('crew'), ship_size:scope()==='class' ? $('ship-size').value || null : null,
    include_unknown_prices:$('include-unknown-prices').checked,
    include_variants:$('include-variants').checked, max_usd:$('budget-currency').value==='usd' ? numeric('budget') : null,
    max_auec:$('budget-currency').value==='auec' ? numeric('budget') : null,
    require_ingame:$('ingame').checked, hangar:$('hangar').value || null,
    search:{equipment_mode:$('equipment-mode').value === 'shop' && !options.equipment.downloaded_at ? 'stock' : $('equipment-mode').value,
      full_flight_power:$('full-flight').checked, allow_scatterguns:$('allow-scatterguns').checked, weights:{...weights}, duration:$('goal').value === 'cargo' ? 120 : numeric('duration'), damage_floor:Number($('retention').value)/100,
      min_shield:$('goal').value === 'cargo' ? 0 : numeric('min-shield') || 0,
      min_range:$('goal').value === 'cargo' ? 0 : numeric('min-range') || 0,
      beam:quick ? 3 : 6, passes:quick ? 1 : 2, max_evaluations:quick ? 3000 : 15000, limit:5}};
}
function setBusy(value) {
  busy = value;
  document.querySelectorAll('#solver input, #solver select, #solver button:not([title]), #refresh-market').forEach(el => {el.disabled = value;});
  document.querySelector('[data-preset="cargo"]').disabled = value;
  // The unreleased mining preset has no data-preset attribute and stays disabled.
  for (const id of ['solve','solve-priorities']) $(id).innerHTML = value ? 'Searching… <span>◌</span>' : 'Find my fits <span>↗</span>';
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
  for(const id of ['refresh-market','refresh-equipment','check-updates','prepare-builds']) $(id).hidden=!local;
  for(const option of $('depth').options) option.disabled=!local && option.value!=='precomputed';
  if(!local) {
    $('depth').value='precomputed'; $('duration').value='120'; $('min-range').value=''; $('min-shield').value='0';
    $('full-flight').checked=true; $('allow-scatterguns').checked=false;
  }
  for(const id of ['duration','min-range','min-shield','allow-scatterguns','full-flight']) {
    const input=$(id), label=document.querySelector(`label[for="${id}"]`) || input.closest('label');
    const hidden=!local;
    if(label) label.hidden=hidden;
    input.hidden=hidden;
    const hint=input.nextElementSibling?.classList.contains('hint')?input.nextElementSibling:label?.nextElementSibling?.classList.contains('hint')?label.nextElementSibling:null;
    if(hint) hint.hidden=hidden;
  }
  if(!local) $('damage-retention').hidden=true;
}
let buildIndex, shipDetails=new Map();
async function loadBuildIndex() {
  const source=options.precomputed;
  if(!source?.ready) throw Error('Build catalogue is not ready. Prepare saved builds, or select a custom local search under Refine.');
  if(buildIndex?.generation===source.generation && buildIndex.market_version===source.version) return buildIndex;
  const index=await api(source.url);
  if(index.schema!==1 || index.generation!==source.generation || index.data.revision!==options.data.revision || index.model_version!==options.model_version)
    throw Error('Build catalogue differs from the active snapshot or model. Reload before ranking.');
  if(buildIndex?.generation!==index.generation) shipDetails=new Map();
  buildIndex=index; return index;
}
async function loadShipDetail(index,entry) {
  if(!shipDetails.has(entry.ship.id)) {
    const promise=api(`/precomputed/${index.generation}/${entry.file}`);
    shipDetails.set(entry.ship.id,promise);
    promise.catch(()=>shipDetails.delete(entry.ship.id));
  }
  return shipDetails.get(entry.ship.id);
}
async function rankBuilds(request) {
  const index=await loadBuildIndex(), started=performance.now();
  const report=BuildRanking.rank(index,request);
  report.precomputed.ranking_ms=performance.now()-started;
  const details=Object.fromEntries(await Promise.all([...new Set(report.results.filter(r=>r.id!=='facts').map(r=>r.ship.id))].map(async id=>{
    const entry=index.ships.find(e=>e.ship.id===id); return [id,await loadShipDetail(index,entry)];
  })));
  return BuildRanking.hydrate(index,report,details);
}
async function runJob(path, body) {
  const job = await api(path, body);
  sessionStorage.setItem('citizensolver-job', JSON.stringify({id:job.id, path}));
  return await followJob(job.id, path);
}
async function followJob(id, path) {
  // Polling is confined to the UI; the server performs one search per job.
  let available=false;
  for (;;) {
    const state = await api('/api/jobs/' + id);
    if (state.status === 'error') {sessionStorage.removeItem('citizensolver-job'); throw new Error(state.error);}
    if (state.status === 'complete') {sessionStorage.removeItem('citizensolver-job'); return state.result;}
    const p = state.progress;
    if(path!=='/api/search' && p.total && !available) {
      await loadOptions(); available=options.precomputed?.ready;
      if(available) setBusy(false);
    }
    if (p.total) {$('progress').max = p.total; $('progress').value = p.done;}
    else $('progress').removeAttribute('value');
    setStatus(path!=='/api/search' && p.total ? `Preparing saved builds · ${p.ship} · ${p.done} of ${p.total} ships complete` : path.includes('refresh') ? 'Refreshing source reports…' : `Searching ${p.ship} · ${p.done} of ${p.total || '…'} ships complete`);
    await new Promise(resolve => setTimeout(resolve, 800));
  }
}
function download(value, name) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value,null,2)], {type:'application/json'}));
  const link = document.createElement('a'); link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const displayMetrics = [
  ['reference_duration_dps','Mean reference damage','DPS'], ['shield_hp','Shield capacity','HP'],
  ['shield_regen','Shield regeneration','HP/s'], ['cargo_scu','Cargo grid','SCU'],
];
function weaponReachHTML(weapons, minimum) {
  if (!weapons?.length) return '';
  const groups = new Map();
  for (const weapon of weapons) {
    const group = groups.get(weapon.id) || {...weapon, count:0, burst:0, sustained:0};
    group.count++; group.burst += weapon.burst_dps; group.sustained += weapon.sustained_dps;
    groups.set(weapon.id, group);
  }
  const rows = [...groups.values()].map(w => `<tr><td>${w.count} × ${escapeHTML(w.name)}</td><td>${number(w.range_m)} m</td><td>${number(w.burst,1)}</td><td>${number(w.sustained,1)}</td><td>${number(w.pellets_per_shot)}</td></tr>`).join('');
  const spread = weapons.some(w => w.pellets_per_shot > 1);
  return `<section class="fit-details weapon-reach" aria-label="Damage and weapon reach"><strong>Damage & weapon reach</strong><p>${minimum ? `Every gun must reach at least ${number(minimum)} m.` : 'Any range allowed in this search.'} DPS below is the total for each weapon group, assuming all shots hit.</p><div class="table-wrap"><table><thead><tr><th>Weapons</th><th>Listed reach</th><th>Burst DPS</th><th>Repeating DPS</th><th>Pellets / shot</th></tr></thead><tbody>${rows}</tbody></table></div><p>${spread ? '<strong>Scattergun trade-off:</strong> full damage requires every pellet to hit. Spread can reduce damage well before the listed reach. ' : ''}Listed reach is a range limit, not a full-damage guarantee. Target size, spread and hit probability are not modeled.</p></section>`;
}
function referenceDamageHTML(build) {
  const ref = build.reference_damage, targets = ref?.targets || {};
  const bands = ['small','medium','large'];
  const cards = bands.map(band => `<div class="metric"><label>Vs ${band} reference</label><strong>${number(targets[band]?.duration_dps,1)}<span class="unit">DPS</span></strong></div>`).join('');
  const details = bands.map(band => {const row=targets[band], t=row?.target; return `<p><strong>${band[0].toUpperCase()+band.slice(1)}:</strong> ${t ? `${escapeHTML(t.name)} (S${t.size}); physical / energy deflection ${number(t.deflection.Physical,2)} / ${number(t.deflection.Energy,2)}; hull multipliers ${number(t.damage_multipliers.Physical,2)} / ${number(t.damage_multipliers.Energy,2)}.` : 'Reference unavailable.'} ${escapeHTML((row?.unknowns || []).join('; '))}</p>`;}).join('');
  return `<section class="fit-details reference-damage" aria-label="Damage against reference armor"><strong>Healthy-armor reference damage</strong><div class="metric-grid">${cards}</div><p>Firepower ranks the equal average of these three estimates. Shields down; all pellets hit. This is not damage through shields or a prediction of combat outcomes.</p><details><summary>Reference targets & limits</summary>${details}<p>${escapeHTML(ref?.scope || ref?.unavailable || 'Not recorded in this archived result.')}</p><p>Actual base ships nearest the median armor thresholds in data size bands 1–2, 3–4 and 5–6. These bands and reference choices are comparison assumptions.</p><p><a href="https://robertsspaceindustries.com/comm-link/Patch-Notes/21070-Star-Citizen-Alpha-47" target="_blank" rel="noopener">CIG armor threshold notes</a> · <a href="https://erkul.games/calculator" target="_blank" rel="noopener">Erkul per-pellet penetration interpretation</a></p></details></section>`;
}
function missileHTML(missiles) {
  if (!missiles) return '<p class="hint">Missile figures were not recorded in this archived result.</p>';
  const rows = missiles.groups.map(r=>`<tr><td>${r.count} × ${escapeHTML(r.name)}</td><td>${number(r.single_round_damage,1)}</td><td>${r.export_damage_per_round == null ? 'Unknown' : number(r.count*r.export_damage_per_round,1)}</td></tr>`).join('');
  return `<section class="fit-details missiles" aria-label="Missiles separate from gun DPS"><strong>Missiles, torpedoes & bombs · ${missiles.count} carried</strong><p>Nominal carried payload: ${number(missiles.carried_damage,1)} damage. Separate from gun DPS and firepower ranking.</p>${rows ? `<div class="table-wrap"><table><thead><tr><th>Stock ordnance</th><th>One-missile salvo / one-bomb drop damage</th><th>Carried payload damage</th></tr></thead><tbody>${rows}</tbody></table></div>` : ''}<p>${escapeHTML(missiles.scope)}</p></section>`;
}
function fittedSystemsHTML(build) {
  const shields = build.shield_configuration, turrets = build.pilot_controllable_turrets || [];
  const shieldRows = rows => rows.map(s=>`${escapeHTML(s.name)} (${escapeHTML(s.port)})`).join(', ') || 'None';
  return `${shields ? `<details class="fit-details"><summary>Active shields & spares</summary><p>Active: ${shieldRows(shields.active)}.</p><p>Spare: ${shieldRows(shields.spares)}.</p><p>${escapeHTML(shields.selection)} ${shields.hp_basis === 'all_fitted' ? 'HP follows Erkul and includes all fitted generators. Export ShieldHp includes active generators only; that source disagreement is retained.' : 'Shield HP uses the calculation saved with this build; see its model assumptions.'}</p></details>` : ''}
    ${turrets.length ? `<details class="fit-details"><summary>Pilot-controllable turrets · control unverified</summary>${turrets.map(t=>`<p>${escapeHTML(t.name)} (${escapeHTML(t.port)}) · ${t.guns.length} guns · ${number(t.export_burst_dps,1)} export nominal burst DPS.</p>`).join('')}<p>The export establishes bridge control, not firing from the pilot seat. These stock turrets are excluded from pilot scores and power allocation; their export totals have no capacitor or timing calibration.</p></details>` : ''}`;
}
function shipMarketHTML(market, downloaded) {
  const rows = (offers, mode) => offers.map(p=>`<tr><td>${mode}</td><td>${escapeHTML(p.name)}</td><td>${number(p.price)}${mode==='Rental'?' / day':''}</td><td>${escapeHTML(p.source || market.price_source || market.source || 'unknown')} · patch ${escapeHTML(p.game_version || 'unknown')} · ${escapeHTML(reportDate(p.updated_at))}</td></tr>`).join('');
  return `<details class="fit-details ship-prices"><summary>Ship purchase & rental reports</summary><p>Purchase budget checks use the lowest recorded purchase price. Rentals are informational; rental equipment restrictions are not modeled. Unknown prices are not free. Reports may be older than this build and do not guarantee live stock.</p><div class="table-wrap"><table><thead><tr><th>Use</th><th>Seller</th><th>aUEC</th><th>Source · patch · report date</th></tr></thead><tbody>${rows(market.locations || [],'Purchase')}${rows(market.rental_locations || [],'Rental')}</tbody></table></div><p>${market.auec ? '' : 'Purchase price unknown. '}${market.rental_auec_per_day ? '' : 'Rental price unknown. '}Pledge reference and dock class: FleetYards, updated ${escapeHTML(reportDate(market.updated_at))}. Cache downloaded ${escapeHTML(reportDate(downloaded))}.</p>${market.uex_identity ? `<p>UEX: ${escapeHTML(market.uex_identity.name)} · ${escapeHTML(market.uex_identity.basis)}.</p>` : ''}</details>`;
}
function resultHTML(r,index,report) {
  const m=r.metrics, market=r.market || {}, cargoOnly=r.kind==='ship';
  const baseline=r.stock_comparison?.result || (report.baseline?.ship.id===r.ship.id ? report.baseline:null);
  const pips=r.power?.allocation || {};
  const loadout=(r.loadout || []).map(i=>`<tr><td>${escapeHTML((i.path || [i.hardpoint]).map(p=>p.replace(/^hardpoint_/,'').replaceAll('_',' ')).join(' › '))}</td><td class="${i.changed?'changed':''}">${escapeHTML(i.name)}${i.changed?' · changed':''}</td><td>${escapeHTML(i.type)} · S${i.size ?? '?'}</td><td>${pips[i.port] ?? (i.type==='WeaponGun'?'Shared':'—')}</td></tr>`).join('');
  const extraStats=[...displayMetrics,['signature','Signature proxy','signal',true],['maneuverability_score','Rated handling','score'],['max_speed','Maximum speed','m/s'],['duration_dps','Raw engagement damage','DPS'],['burst_dps','Burst damage','DPS'],['sustained_dps','Repeating damage','DPS'],['alpha','One gun volley, raw','damage'],['scm_speed','SCM speed','m/s'],['roll','Roll','°/s'],['hull_hp','Total part HP','HP'],['armor_hp','Armor rating','HP']];
  const details=`<div class="fit-details"><p>Rated capacity: ${number(r.explanation?.crew.rated_capacity)}. ${escapeHTML(r.explanation?.acquisition)} ${escapeHTML(r.explanation?.operating_assumptions)}</p><p>Hangar fit: ${escapeHTML(market.hangar_basis || 'Unknown')}.</p>${r.stock_comparison?.unavailable_reason?`<p>Stock comparison unavailable: ${escapeHTML(r.stock_comparison.unavailable_reason)}</p>`:''}</div>
    ${shipMarketHTML(market,report.market_downloaded_at)}
    <div class="metric-grid">${extraStats.map(s=>metricHTML(m,s,baseline)).join('')}</div>
    ${referenceDamageHTML(r)}${missileHTML(r.missiles)}
    ${cargoOnly?'':weaponReachHTML(r.weapons,report.request.search.min_range)+fittedSystemsHTML(r)}
    ${cargoOnly?'':`<details class="fit-details"><summary>Equipment & power allocation · ${Object.keys(r.swaps).length} changed ports</summary><p>Power: ${r.power.used} / ${r.power.available} pips · Cooling: ${number(r.cooling.demand,1)} / ${number(r.cooling.available,1)} modeled units.</p><div class="table-wrap"><table><thead><tr><th>Mount / port</th><th>Component</th><th>Type</th><th>Pips</th></tr></thead><tbody>${loadout}</tbody></table></div><p>Shared weapons: ${pips.weapons ?? 0} pips. Other mounts stay stock.</p></details>
    <details class="fit-details"><summary>Ranking breakdown</summary><p>Repeating DPS is before ballistic ammunition runs out. Engagement damage covers ${r.scenario.duration_seconds} seconds. Distortion is separate in the saved build.</p>${r.priority_scores?`<div class="table-wrap"><table><thead><tr><th>Priority</th><th>Your weight</th><th>Stat score / 100</th><th>Points earned</th></tr></thead><tbody>${Object.entries(r.priority_scores).map(([k,v])=>`<tr><td>${definitions[k][0]}</td><td>${report.request.search.weights[k]}%</td><td>${number(v,1)}</td><td>${number(v*report.request.search.weights[k]/100,1)}</td></tr>`).join('')}</tbody></table></div>`:''}</details>`}
    <details class="fit-details"><summary>Calculation assumptions</summary>${(r.assumptions || []).map(s=>`<p>${escapeHTML(s)}</p>`).join('')}</details>`;
  return ShipUI.cardHTML(r,index,report,details);
}
function showResults(report) {
  $('selected-fit').hidden = true;
  lastResult = report; $('export').hidden = false;
  const names = Object.entries(report.request.search.weights).filter(([,v])=>v).map(([k,v])=>`${definitions[k][0]} ${v}%`).join(' · ');
  const coverage = report.price_coverage;
  setStatus(report.request.role_first ? `${report.results.length} ships · ${report.goal==='catalogue'?'Purchase-price order; activity performance is not modeled.':'Stock equipment, ranked with your activity preferences.'}${report.results.length<3?' Fewer than three close matches meet these filters.':''}` : `${report.results.length} fits · ${report.ships_eligible} eligible / ${report.ships_considered} considered${report.goal==='custom'?' · '+names:''}${coverage ? ` · ${coverage.excluded_for_missing_budget_price} excluded for unknown purchase price · ${coverage.returned_with_unknown_budget_price} shown with budget unverified` : ''}`);
  $('result-limits').hidden = !report.results.length;
  $('result-limits').innerHTML = ShipUI.limitsHTML(report);
  if(report.precomputed && !report.request.role_first) {
    $('result-limits').hidden=false;
    $('result-limits').insertAdjacentHTML('afterbegin',`<p><strong>Ranked from saved builds in your browser</strong> · ${number(report.precomputed.ranking_ms,1)} ms to rank. ${escapeHTML(report.precomputed.scope)} Custom equipment and firing conditions require the local workbench.</p>`);
  }
  $('results').innerHTML = report.results.length ? report.results.map((r,i)=>resultHTML(r,i,report)).join('') : `<div class="panel empty-state"><h3>${report.request.role_first?'No ships match these filters.':report.precomputed?'No saved fit meets these limits.':'No fit meets these limits.'}</h3><p>Try a wider budget, another size, or fewer limits. ${report.precomputed && !report.request.role_first && options.local_api!==false?'A custom local search may find builds outside this catalogue. ':''}See the exclusions below for specific reasons.</p></div>`;
  $('exclusions').hidden = !report.skipped.length;
  $('exclusions').querySelector('summary').textContent = `${report.skipped.length} ships excluded · see why`;
  const labels=new Map(ShipUI.pickerRows(options.ships,options.market).map(s=>[s.id,s.label]));
  $('exclusions').querySelector('div').innerHTML = report.skipped.map(s=>`<p><strong>${escapeHTML(labels.get(s.ship) || s.name || s.ship)}</strong> — ${escapeHTML(s.reason)}</p>`).join('');
  $('results').querySelectorAll('img').forEach(img=>img.addEventListener('error',()=>{img.hidden=true;img.nextElementSibling.textContent='Picture unavailable for this exact ship.';},{once:true}));
}
async function loadOptions(initial = false) {
  options = await api('/options.json');
  $('build-catalogue').textContent=options.precomputed?.ready ? options.precomputed.updating?'The previous complete bank remains available while new builds are prepared. Prices and seller checks are current.':'Saved builds ready. Rank and filter in your browser; scores use the same model.' : 'Saved builds are not ready for this snapshot/model. Prepare them once, or use a custom local search.';
  applyCapabilities();
  $('equipment-cache').textContent = options.equipment.downloaded_at ? `${options.equipment.count} components with recorded sellers · downloaded ${options.equipment.downloaded_at.slice(0,10)}. Individual reports may be older.` : 'No shop reports yet: recorded-seller mode currently searches stock only. Refresh reports or choose unrestricted theorycrafting.';
  $('game-version').textContent = options.data.game_version;
  const markets = options.ships.map(s=>options.market.ships[s.id.toLowerCase()] || {});
  $('coverage').textContent = `${options.ships.length} ships · ${markets.filter(m=>m.auec>0).length} purchase prices · ${markets.filter(m=>m.rental_auec_per_day>0).length} rental prices`;
  $('source-info').textContent = `Game data: ${options.data.source} · Purchases / daily rentals: UEX · Pledge / dock and labeled purchase fallback: FleetYards · Market cache: ${options.market.downloaded_at?.slice(0,10) || 'not downloaded'}`;
  if (initial) {
    $('activity').replaceChildren(...Object.entries(options.activities).map(([id,a])=>new Option(a.name,id)));
    $('activity-tiles').innerHTML=Object.entries(options.activities).map(([id,a])=>`<button type="button" class="activity-tile" data-activity="${id}" aria-pressed="${id==='combat'}">${escapeHTML(a.name)}</button>`).join('');
    $('goal').replaceChildren(...options.objectives.filter(o=>!['pve','pvp','catalogue'].includes(o.id)).map(o=>new Option(o.name,o.id)));
    $('role').append(...options.roles.map(r=>new Option(r,r)));
    $('role').value = '';
    $('goal').value = 'custom';
    shipOptions();
    const meteor = options.ships.find(s=>s.id.toLowerCase()==='rsi_meteor');
    if (meteor) $('ship').value = meteor.id;
    $('roadmap').innerHTML = options.roadmap.map(r=>`<article><h3>${escapeHTML(r.name)}</h3><p>${escapeHTML(r.detail)}</p></article>`).join('');
  }
  shipFacts(); updateScope();
  $('surface-label').textContent=options.local_api===false?'STATIC PREVIEW':'LOCAL SHIP FINDER';
  if (initial && typeof renderLibrary === 'function') renderLibrary();
  const validation=options.updates?.active_validation || options.data.validation;
  $('update-status').textContent = (options.updates?.message || 'Update status unavailable') +
    (validation ? ` Stock coverage: ${validation.supported_stock}/${validation.ships}; reference cases ${validation.calibration.passed}/${validation.calibration.applicable}. ${validation.calibration.status}.` : '') +
    (options.updates?.market_warning ? ' '+options.updates.market_warning : '');
  $('data-provenance').textContent = `Channel: ${options.data.channel || validation?.channel || 'not recorded'}. Source revision: ${options.data.source_revision || options.data.exporter_revision || 'not separately recorded'}. Snapshot: ${options.data.revision}. Model: ${options.model_version}. Source observation: ${options.data.observed_at || 'unknown'}. Download: ${options.data.downloaded_at || 'unknown'}. Software validation: ${validation?.checked_at || 'pending'}. Public serving permissions: unresolved. Reference-calculator checks are not in-game measurements.`;
}
async function submit(event) {
  event.preventDefault();
  if (busy) return;
  if (scope()==='ship' && !$('ship').value) {setStatus('Choose a ship to continue.', 'error'); return;}
  const request = readRequest();
  setBusy(true); setStatus('Preparing your search…');
  try {showResults(await ($('depth').value==='precomputed' ? rankBuilds(request) : runJob('/api/search', request)));}
  catch(error) {setStatus(error.message, 'error');}
  finally {setBusy(false);}
}
renderPriorityControls();
$('solver').addEventListener('submit', submit);
$('solver').addEventListener('input', event => {if (event.target.name !== 'view' && !event.target.closest('#selected-fit')) markDirty();});
$('solver').addEventListener('change', event => {
  if (event.target.name === 'scope') {if(guidedView) $('upgrade-controls').querySelector('details.advanced').open=false; updateScope();}
  if (event.target.name === 'view') $('priorities').className = 'priorities ' + event.target.value;
});
$('ship-filter').addEventListener('input', shipOptions); $('ship').addEventListener('change', shipFacts);
$('goal').addEventListener('change', updateGoal);
$('retention').addEventListener('input', () => {$('retention-value').textContent = $('retention').value + '%';});
document.querySelectorAll('[data-preset]').forEach(button => button.addEventListener('click', () => {
  $('activity').value = button.dataset.preset === 'cargo' ? 'hauling' : 'combat';
  const preset = presets[button.dataset.preset]; weights = makeWeights(preset.weights); $('goal').value = 'custom';
  document.querySelectorAll('[data-preset]').forEach(b=>b.classList.toggle('active',b===button));
  updateWeights(); updateGoal(); $('preset-description').textContent = preset.text; markDirty(); storePreferences();
}));
$('export').addEventListener('click', () => download(lastResult, 'citizensolver-results.json'));
$('results').addEventListener('click', event => {
  const upgrade=event.target.closest('[data-upgrade]');
  if(upgrade && !busy) {
    const build=lastResult.results[Number(upgrade.dataset.upgrade)];
    document.querySelector('input[name="scope"][value="ship"]').checked=true;
    $('ship-filter').value=''; shipOptions(); $('ship').value=build.ship.id; shipFacts();
    $('equipment-mode').value='shop';
    $('goal').value=['mining','salvage','exploration','medical'].includes(lastResult.request.activity)?'shields':lastResult.request.activity==='racing'?'speed':'custom';
    $('min-cargo').value=''; $('min-shield').value='0'; $('min-range').value=''; $('duration').value='120';
    $('budget').value=''; $('budget-band').value=''; $('role').value=''; $('full-flight').checked=true; $('allow-scatterguns').checked=false;
    $('upgrade-controls').querySelector('details.advanced').open=false; updateScope(); submit({preventDefault(){}});
  }
  const compare=event.target.closest('[data-compare-ship]');
  if(compare && !busy) {
    const build=lastResult.results[Number(compare.dataset.compareShip)];
    if(!compareShips.some(r=>r.ship.id===build.ship.id && JSON.stringify(r.equipment)===JSON.stringify(build.equipment))) {
      if(compareShips.length===4) compareShips.shift();
      compareShips.push(structuredClone(build));
    }
    renderShipComparison(); $('ship-comparison').scrollIntoView({behavior:'smooth',block:'start'});
  }
  const choose = event.target.closest('[data-choose]');
  if (choose && !busy) chooseFit(lastResult.results[Number(choose.dataset.choose)], lastResult.request);
  const save = event.target.closest('[data-save]');
  if (save && lastResult) {const build = lastResult.results[Number(save.dataset.save)]; if (build.kind === 'ship') download(build, build.ship.id+'-ship.json'); else chooseFit(build, lastResult.request).then(()=>{if(chosenBuild === build) $('build-name').focus();});}
});
$('refresh-equipment').addEventListener('click', async () => {
  setBusy(true);
  try {await runJob('/api/equipment/refresh', {}); await loadOptions(); setStatus('Component shop reports refreshed. Run a new search to apply them.');}
  catch(error) {setStatus(error.message, 'error');}
  finally {setBusy(false);}
});
$('refresh-market').addEventListener('click', async () => {
  setBusy(true);
  try {await runJob('/api/market/refresh', {}); await loadOptions(); setStatus('Prices and hangar data refreshed. Run a new search to apply them.');}
  catch(error) {setStatus(error.message, 'error');}
  finally {setBusy(false);}
});
(async () => {
  try {
    await loadOptions(true); restorePreferences();
    if($('budget').value) {$('budget-band').value='custom';$('custom-budget').hidden=false;}
    updateActivity(false); applyCapabilities(); $('solve').disabled = false; $('solve-priorities').disabled = false; setStatus('Choose an activity. Budget, size and capacity are optional.');
    if (location.hash.startsWith('#build=')) await openSharedBuild(location.hash);
    const pending = options.local_api===false ? null : JSON.parse(sessionStorage.getItem('citizensolver-job') || 'null');
    if (pending) {
      setBusy(true);
      const result = await followJob(pending.id, pending.path);
      if (pending.path === '/api/search') showResults(result); else {await loadOptions(); setStatus('Market data refreshed.');}
      setBusy(false);
    }
  } catch(error) {sessionStorage.removeItem('citizensolver-job'); if(options) setBusy(false); setStatus('Unable to continue: '+error.message,'error');}
})();

function updateActivity(resetWeights=true) {
  if(!options.activities[$('activity').value]) $('activity').value='combat';
  document.querySelectorAll('[data-activity]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.activity===$('activity').value)));
  $('activity-note').textContent=options.activities[$('activity').value].goal==='catalogue'?'Ships matched to their game role. Compare known facts and prices; activity performance is not modeled.':'Ships matched to their game role, with stock equipment. You can explore upgrades after choosing one.';
  if(resetWeights) weights = makeWeights(($('activity').value === 'hauling' ? presets.cargo : $('activity').value === 'general' ?
    {weights:{cargo:40, shields:20, speed:20, handling:20}} : presets.pve).weights);
  if(resetWeights) $('goal').value = 'custom';
  updateWeights(); updateGoal(); markDirty();
}
$('activity').addEventListener('change',updateActivity);
$('activity-tiles').addEventListener('click',event=>{
  const button=event.target.closest('[data-activity]');
  if(button) {$('activity').value=button.dataset.activity; updateActivity();}
});
$('budget-band').addEventListener('change',()=>{
  $('custom-budget').hidden=$('budget-band').value!=='custom';
  if($('budget-band').value!=='custom') {$('budget-currency').value='auec'; $('budget').value=$('budget-band').value;}
});
$('guided-view').addEventListener('click',()=>{
  guidedView=true; document.querySelector('input[name="scope"][value="class"]').checked=true;
  document.querySelector('.library-panel').hidden=true; $('upgrade-controls').querySelector('details.advanced').open=false; updateScope();
});
$('advanced-view').addEventListener('click',()=>{guidedView=false; $('upgrade-controls').querySelector('details.advanced').open=true; updateScope();});
$('library-view').addEventListener('click',()=>{document.querySelector('.library-panel').hidden=false; document.querySelector('.library-panel').scrollIntoView({behavior:'smooth'});});
function renderShipComparison() {
  const section=$('ship-comparison'); section.hidden=!compareShips.length;
  const rows=[['reference_duration_dps','Pilot damage · mean DPS'],['shield_hp','Shield HP'],['cargo_scu','Cargo grid · SCU'],['max_speed','Rated maximum speed · m/s']];
  section.innerHTML=`<h3>Compare ships</h3><p class="hint">Choose Compare on another card to add it. Up to four ships or builds; damage assumptions must match for a useful comparison.</p><div class="table-wrap"><table><thead><tr><th>Recorded fact</th>${compareShips.map(r=>`<th>${escapeHTML(r.ship.name)}<br>${Object.keys(r.swaps || {}).length?'Upgraded':'Stock equipment'}</th>`).join('')}</tr></thead><tbody>
    <tr><th>Purchase · aUEC</th>${compareShips.map(r=>`<td>${number(r.market?.auec)}</td>`).join('')}</tr><tr><th>Changed parts · aUEC</th>${compareShips.map(r=>`<td>${number(r.shopping?.total)}</td>`).join('')}</tr>
    ${rows.map(([key,label])=>`<tr><th>${label}</th>${compareShips.map(r=>`<td>${number(r.metrics[key],1)}</td>`).join('')}</tr>`).join('')}<tr><th>Firing duration · seconds</th>${compareShips.map(r=>`<td>${number(r.scenario?.duration_seconds || 120)}</td>`).join('')}</tr></tbody></table></div><button type="button" class="quiet" id="clear-ship-comparison">Clear comparison</button>`;
  $('clear-ship-comparison').onclick=()=>{compareShips.length=0;renderShipComparison();};
}
$('check-updates').addEventListener('click', async () => {
  setBusy(true);
  try {await runJob('/api/updates/refresh', {}); await loadOptions(); setStatus('Update check finished. Existing results and saved builds are unchanged.');}
  catch(error) {setStatus(error.message,'error');} finally {setBusy(false);}
});
setInterval(async () => {
  if (busy || !options || options.local_api===false) return;
  try {const previous=options.data.revision; await loadOptions();
    if(previous!==options.data.revision) {shipOptions(); renderLibrary(); if(chosenBuild) renderChosen(); setStatus('A validated data update is active. Existing results are retained; search again or explicitly recalculate a saved copy.','dirty');}
  } catch(error) { $('update-status').textContent='Update status unavailable; displayed results are retained.'; }
},30000);

$('prepare-builds').addEventListener('click',async()=>{
  setBusy(true);
  try {await runJob('/api/precompute',{}); await loadOptions(); setStatus('Saved builds ready. Find your fits to rank them in this browser.');}
  catch(error) {setStatus(error.message,'error');} finally {setBusy(false);}
});
