'use strict';
const $ = id => document.getElementById(id);
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const number = (value, decimals = 0) => value == null ? '—' : Number(value).toLocaleString(undefined, {maximumFractionDigits: decimals});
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
let options, lastResult, busy = false, weights = makeWeights(presets.pve.weights);
function makeWeights(values) { return Object.fromEntries(Object.keys(definitions).map(k => [k, values[k] || 0])); }
function scope() {return document.querySelector('input[name="scope"]:checked').value;}
function setStatus(text, kind = '') {$('search-status').textContent = text; $('search-status').className = 'status ' + kind;}
function markDirty() {if (lastResult && !busy) setStatus('Settings changed. Find my fits again to update the results below.', 'dirty');}
async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  const value = await response.json();
  if (!response.ok) throw new Error(value.error || 'Request failed');
  return value;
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
  updateGoal();
}
function shipOptions() {
  const selected = $('ship').value;
  const query = $('ship-filter').value.trim().toLowerCase();
  const rows = options.ships.filter(s => (s.name + ' ' + s.id).toLowerCase().includes(query));
  const groups = new Map();
  for (const s of rows) {if (!groups.has(s.name)) groups.set(s.name, []); groups.get(s.name).push(s);}
  $('ship').replaceChildren(...[...groups].map(([name, variants]) => {
    if (variants.length === 1) return new Option(name + ' · ' + variants[0].id, variants[0].id);
    const group = document.createElement('optgroup'); group.label = name + ' · exact variants';
    group.append(...variants.map(s => new Option(s.id, s.id))); return group;
  }));
  if (rows.some(s => s.id === selected)) $('ship').value = selected;
  shipFacts();
}
function shipFacts() {
  const ship = options.ships.find(s => s.id === $('ship').value);
  if (!ship) {$('ship-facts').textContent = 'No matching ship. Try another name.'; return;}
  const m = options.market.ships[ship.id.toLowerCase()] || {};
  $('ship-facts').textContent = `${ship.role || 'Role unknown'} · ${ship.size ? 'S'+ship.size : 'Size unknown'} · ${m.hangar ? m.hangar + ' hangar class' : 'Hangar fit unknown'} · ${m.usd ? '$' + number(m.usd) + ' reference' : 'USD price unknown'} · ${m.auec ? number(m.auec) + ' aUEC purchase · ' + (m.price_source || m.source || 'source unknown') : 'Purchase price unknown'} · ${m.rental_auec_per_day ? number(m.rental_auec_per_day) + ' aUEC / day rental' : 'Rental price unknown'}`;
}
function readRequest() {
  const numeric = id => $(id).value === '' ? null : Number($(id).value);
  const quick = $('depth').value === 'quick';
  return {revision:options.data.revision, guided:true, activity:$('activity').value, min_cargo:numeric('min-cargo') || 0,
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
      beam:quick ? 3 : 6, passes:quick ? 1 : 2, max_evaluations:quick ? 3000 : 15000, limit:3}};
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
  updateGoal();
}
async function runJob(path, body) {
  const job = await api(path, body);
  sessionStorage.setItem('citizensolver-job', JSON.stringify({id:job.id, path}));
  return await followJob(job.id, path);
}
async function followJob(id, path) {
  // Polling is confined to the UI; the server performs one search per job.
  for (;;) {
    const state = await api('/api/jobs/' + id);
    if (state.status === 'error') {sessionStorage.removeItem('citizensolver-job'); throw new Error(state.error);}
    if (state.status === 'complete') {sessionStorage.removeItem('citizensolver-job'); return state.result;}
    const p = state.progress;
    if (p.total) {$('progress').max = p.total; $('progress').value = p.done;}
    else $('progress').removeAttribute('value');
    setStatus(path.includes('refresh') ? 'Refreshing recorded shop data…' : `Searching ${p.ship} · ${p.done} of ${p.total || '…'} ships complete`);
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
function metricHTML(metrics, [key,label,unit,lower], baseline) {
  const value = metrics[key], base = baseline?.metrics[key];
  let delta = '';
  if (value != null && base != null) {
    const difference = value - base;
    delta = Math.abs(difference) < .005 ? '<span class="delta">Same as stock</span>' : `<span class="delta ${(lower ? difference<0 : difference>0) ? 'up' : 'down'}">${difference>0?'+':''}${number(difference,1)} vs stock</span>`;
  }
  return `<div class="metric"><label>${label}</label><strong>${number(value,1)}<span class="unit">${unit}</span></strong>${delta}</div>`;
}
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
function resultHTML(r, index, report) {
  const m = r.metrics, market = r.market || {}, cargoOnly = r.kind === 'ship';
  const scoreText = report.goal === 'custom' ? `${number(r.score*100,1)}` : report.goal === 'cargo' ? number(m.cargo_scu) : '';
  const scoreLabel = report.goal === 'custom' ? 'PREFERENCE SCORE / 100' : 'CARGO SCU';
  const baseline = r.stock_comparison?.result || (report.baseline?.ship.id === r.ship.id ? report.baseline : null);
  const pips = r.power?.allocation || {};
  const loadout = (r.loadout || []).map(i => `<tr><td>${escapeHTML((i.path || [i.hardpoint]).map(p=>p.replace(/^hardpoint_/,'').replaceAll('_',' ')).join(' › '))}</td><td class="${i.changed?'changed':''}">${escapeHTML(i.name)}${i.changed?' · changed':''}</td><td>${escapeHTML(i.type)} · S${i.size ?? '?'}</td><td>${pips[i.port] ?? (i.type==='WeaponGun'?'Shared':'—')}</td></tr>`).join('');
  const price = market.usd ? '$'+number(market.usd)+' reference' : 'USD price unknown';
  const auec = market.auec ? number(market.auec)+' aUEC purchase · '+escapeHTML(market.price_source || market.source || 'source unknown') : 'Purchase price unknown';
  const extraStats = [['duration_dps','Raw engagement damage','DPS'],['burst_dps','Burst damage','DPS'],['sustained_dps','Repeating damage¹','DPS'],['alpha','One gun volley, raw','damage'],['shield_regen','Shield regeneration','HP/s'],['scm_speed','SCM speed','m/s'],['roll','Roll','°/s'],['hull_hp','Total part HP','HP'],['armor_hp','Armor rating','HP']];
  return `<article class="panel fit-card"><div class="fit-top"><div><p class="eyebrow">FIT ${String(index+1).padStart(2,'0')} / ${index===0?'HIGHEST RANKED FOUND':'ALTERNATIVE'}</p><h3>${escapeHTML(r.ship.name)}</h3><div class="role">${escapeHTML(r.ship.role)} · ${cargoOnly?'Cargo comparison':'Optimized equipment · pilot guns'}</div></div>${scoreText?`<div class="fit-score"><strong>${scoreText}</strong><span>${scoreLabel}</span></div>`:''}</div>
    <div class="price-strip"><span>${r.ship.size ? 'S'+number(r.ship.size) : 'Size unknown'}</span><span>${price}</span><span>${auec}</span><span>${market.rental_auec_per_day ? number(market.rental_auec_per_day)+' aUEC / day rental' : 'Rental price unknown'}</span><span>${market.hangar ? escapeHTML(market.hangar)+' hangar class' : 'Hangar fit unknown'}</span></div>
    ${r.budget_unknown?.length ? `<p class="note">Purchase budget not verified: ${escapeHTML(r.budget_unknown.join(' / '))} price unknown. Included by your optional filter.</p>` : ''}
    ${shipMarketHTML(market,report.market_downloaded_at)}
    <div class="recommendation"><strong>${escapeHTML(r.alternative || 'Preference match')}</strong><p>${escapeHTML(r.explanation?.reason)}</p><p>Principal compromise: ${escapeHTML(r.explanation?.compromise)}</p><p>${escapeHTML(r.explanation?.acquisition)} Rated crew capacity: ${number(r.explanation?.crew.rated_capacity)}. Required crew / solo practicality: unknown.</p><p>${escapeHTML(r.explanation?.operating_assumptions)}</p>${r.stock_comparison?.unavailable_reason ? `<p>Stock comparison unavailable: ${escapeHTML(r.stock_comparison.unavailable_reason)}</p>` : ''}</div>
    <div class="metric-grid">${displayMetrics.map(d => metricHTML(m,d,baseline)).join('')}</div>
    ${referenceDamageHTML(r)}${missileHTML(r.missiles)}
    <details class="fit-details"><summary>Important limits on this recommendation</summary>${(r.explanation?.unknowns || []).map(s=>`<p>${escapeHTML(s)}</p>`).join('')}</details>
    ${cargoOnly ? '' : weaponReachHTML(r.weapons, report.request.search.min_range) + fittedSystemsHTML(r)}
    ${cargoOnly?'':`<details class="fit-details"><summary>Equipment & power allocation · ${Object.keys(r.swaps).length} changed ports</summary><p>Power: ${r.power.used} / ${r.power.available} pips · Cooling: ${number(r.cooling.demand,1)} / ${number(r.cooling.available,1)} modeled units. Priority percentages above are preferences, not these equipment pips.</p><div class="table-wrap"><table><thead><tr><th>Mount / port</th><th>Component</th><th>Type</th><th>Pips</th></tr></thead><tbody>${loadout}</tbody></table></div><div class="pip-list"><span class="pip-chip">Shared weapons: ${pips.weapons ?? 0} pips</span></div><p>Only supported powered components are listed. Other mounts stay stock. Choose this fit to see recorded sellers and report dates; listings are not live stock guarantees.</p></details><details class="fit-details"><summary>More stats & ranking breakdown</summary><div class="metric-grid">${extraStats.map(d=>metricHTML(m,d,baseline)).join('')}</div><p>¹ Repeating DPS before ballistic ammunition runs out. Engagement DPS accounts for the selected ${r.scenario.duration_seconds}-second duration. All damage assumes hits; distortion is reported separately in the saved build.</p>${r.priority_scores?`<div class="table-wrap"><table><thead><tr><th>Priority</th><th>Your weight</th><th>Stat score / 100</th><th>Points earned</th></tr></thead><tbody>${Object.entries(r.priority_scores).map(([k,v])=>`<tr><td>${definitions[k][0]}</td><td>${report.request.search.weights[k]}%</td><td>${number(v,1)}</td><td>${number(v*report.request.search.weights[k]/100,1)}</td></tr>`).join('')}</tbody></table></div>`:''}</details>`}
    <details class="fit-details"><summary>Assumptions & source details</summary>${(r.assumptions || []).map(s=>`<p>${escapeHTML(s)}</p>`).join('')}<p>Hull and armor ratings do not predict damage to destruction. Hangar fit: ${escapeHTML(market.hangar_basis || 'Not known')} USD prices are reference values, not a current purchase offer. In-game prices are cached shop listings.</p></details>
    <div class="fit-actions"><span>${cargoOnly?'Exported cargo capacity':'Best found in a bounded search · experimental'}</span>${cargoOnly?'':`<button type="button" class="quiet" data-choose="${index}">Choose & explore this fit ↗</button>`}<button type="button" class="quiet" data-save="${index}">↓ Save ${cargoOnly?'ship':'build'}</button></div></article>`;
}
function showResults(report) {
  $('selected-fit').hidden = true;
  lastResult = report; $('export').hidden = false;
  const names = Object.entries(report.request.search.weights).filter(([,v])=>v).map(([k,v])=>`${definitions[k][0]} ${v}%`).join(' · ');
  const coverage = report.price_coverage;
  setStatus(`${report.results.length} fits · ${report.ships_eligible} eligible / ${report.ships_considered} considered${report.goal==='custom'?' · '+names:''}${coverage ? ` · ${coverage.excluded_for_missing_budget_price} excluded for unknown purchase price · ${coverage.returned_with_unknown_budget_price} shown with budget unverified` : ''}`);
  $('results').innerHTML = report.results.length ? report.results.map((r,i)=>resultHTML(r,i,report)).join('') : '<div class="panel empty-state"><h3>No fit meets these limits.</h3><p>Try a wider budget, another class, or fewer constraints. See the exclusions below for specific reasons.</p></div>';
  $('exclusions').hidden = !report.skipped.length;
  $('exclusions').querySelector('summary').textContent = `${report.skipped.length} ships excluded · see why`;
  $('exclusions').querySelector('div').innerHTML = report.skipped.map(s=>`<p><strong>${escapeHTML(s.name || s.ship)}</strong> — ${escapeHTML(s.reason)}</p>`).join('');
}
async function loadOptions(initial = false) {
  options = await api('/api/options');
  $('equipment-cache').textContent = options.equipment.downloaded_at ? `${options.equipment.count} components with recorded sellers · downloaded ${options.equipment.downloaded_at.slice(0,10)}. Individual reports may be older.` : 'No shop reports yet: recorded-seller mode currently searches stock only. Refresh reports or choose unrestricted theorycrafting.';
  $('game-version').textContent = options.data.game_version;
  const markets = options.ships.map(s=>options.market.ships[s.id.toLowerCase()] || {});
  $('coverage').textContent = `${options.ships.length} ships · ${markets.filter(m=>m.auec>0).length} purchase prices · ${markets.filter(m=>m.rental_auec_per_day>0).length} rental prices`;
  $('source-info').textContent = `Game data: ${options.data.source} · Purchases / daily rentals: UEX · Pledge / dock and labeled purchase fallback: FleetYards · Market cache: ${options.market.downloaded_at?.slice(0,10) || 'not downloaded'}`;
  if (initial) {
    $('goal').replaceChildren(...options.objectives.filter(o=>!['pve','pvp'].includes(o.id)).map(o=>new Option(o.name,o.id)));
    $('role').append(...options.roles.map(r=>new Option(r,r)));
    $('role').value = '';
    $('goal').value = 'custom';
    shipOptions();
    const meteor = options.ships.find(s=>s.id.toLowerCase()==='rsi_meteor');
    if (meteor) $('ship').value = meteor.id;
    $('roadmap').innerHTML = options.roadmap.map(r=>`<article><h3>${escapeHTML(r.name)}</h3><p>${escapeHTML(r.detail)}</p></article>`).join('');
  }
  shipFacts(); updateScope();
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
  try {showResults(await runJob('/api/search', request));}
  catch(error) {setStatus(error.message, 'error');}
  finally {setBusy(false);}
}
renderPriorityControls();
$('solver').addEventListener('submit', submit);
$('solver').addEventListener('input', event => {if (event.target.name !== 'view' && !event.target.closest('#selected-fit')) markDirty();});
$('solver').addEventListener('change', event => {
  if (event.target.name === 'scope') updateScope();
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
    await loadOptions(true); restorePreferences(); $('solve').disabled = false; $('solve-priorities').disabled = false; setStatus('Choose an activity and optional requirements, then find your fits.');
    const pending = JSON.parse(sessionStorage.getItem('citizensolver-job') || 'null');
    if (pending) {
      setBusy(true);
      const result = await followJob(pending.id, pending.path);
      if (pending.path === '/api/search') showResults(result); else {await loadOptions(); setStatus('Market data refreshed.');}
      setBusy(false);
    }
  } catch(error) {sessionStorage.removeItem('citizensolver-job'); if(options) setBusy(false); setStatus('Unable to continue: '+error.message,'error');}
})();

$('activity').addEventListener('change', () => {
  weights = makeWeights(($('activity').value === 'hauling' ? presets.cargo : $('activity').value === 'general' ?
    {weights:{cargo:40, shields:20, speed:20, handling:20}} : presets.pve).weights);
  $('goal').value = 'custom'; updateWeights(); updateGoal(); markDirty();
});
$('check-updates').addEventListener('click', async () => {
  setBusy(true);
  try {await runJob('/api/updates/refresh', {}); await loadOptions(); setStatus('Update check finished. Existing results and saved builds are unchanged.');}
  catch(error) {setStatus(error.message,'error');} finally {setBusy(false);}
});
setInterval(async () => {
  if (busy || !options) return;
  try {const previous=options.data.revision; await loadOptions();
    if(previous!==options.data.revision) {shipOptions(); renderLibrary(); if(chosenBuild) renderChosen(); setStatus('A validated data update is active. Existing results are retained; search again or explicitly recalculate a saved copy.','dirty');}
  } catch(error) { $('update-status').textContent='Update status unavailable; displayed results are retained.'; }
},30000);
