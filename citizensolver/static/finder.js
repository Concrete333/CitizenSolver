'use strict';
// Finder questions and the results shared by all three views.
let answers = {};
const finderPrompt = 'Choose an activity, crew or load to see your ships.';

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
    '<div id="job-options"><label hidden>Minimum cargo (SCU)<input id="ship-load" type="number" min="0" placeholder="Any load"></label>'+
      '<label hidden>Crate size<select id="ship-crate"><option value="">Any size</option>'+S.CRATES.map(n=>'<option value="'+n+'">'+n+' SCU</option>').join('')+'</select></label>'+
      '<label class="check" hidden><input id="ship-overnight" type="checkbox">Require a bunk for each person</label>'+
      '<label class="check" hidden><input id="ship-pilot-tool" type="checkbox">Operate the tool from the pilot seat</label></div>'+
    block('focus',seg('focus',q.focus[1]))+
    block('companion',seg('companion',q.companion[1]),' <small>Select each type you want to carry together.</small>')+
    '<button type="button" id="start-again">Start again</button>';
  $('crew-jobs').oninput=()=>{answers.jobs=$('crew-jobs').value;};
  $('ship-load').oninput=()=>{answers.load=Number($('ship-load').value);};
  $('ship-crate').oninput=()=>{answers.crate=Number($('ship-crate').value);};
  $('ship-overnight').oninput=()=>{answers.overnight=$('ship-overnight').checked;};
  $('ship-pilot-tool').oninput=()=>{answers.pilotOnly=$('ship-pilot-tool').checked;};
  $('people').oninput=()=>{answers.people=Number($('people').value);storePreferences();};
  $('start-again').onclick=()=>{answers={};resetShipFilters();clearResults();setStatus(finderPrompt);showAnswers();storePreferences();};
}
function showAnswers() {
  const a=SessionPicks.normal(answers);
  document.querySelectorAll('#guided-start [data-answer]').forEach(button=>{
    const key=button.dataset.answer, value=button.dataset.value;
    button.setAttribute('aria-pressed',String(Array.isArray(a[key])?a[key].includes(value):a[key]===value));
  });
  $('ship-load').parentElement.hidden=!a.activities.includes('hauling');
  $('ship-load').value=a.load || '';
  $('ship-crate').parentElement.hidden=!a.activities.includes('hauling');
  $('ship-crate').value=a.crate || '';
  $('ship-overnight').parentElement.hidden=!a.activities.includes('exploration');
  $('ship-overnight').checked=!!a.overnight;
  $('ship-pilot-tool').parentElement.hidden=!a.activities.some(k=>['mining','salvage'].includes(k));
  $('ship-pilot-tool').checked=!!a.pilotOnly;
  $('job-options').hidden=![...$('job-options').children].some(el=>!el.hidden);
  $('crew-jobs').value=a.jobs || 'working';
  $('group-count').hidden=a.who!=='group';
  $('people').value=a.people || '';
  document.querySelector('[data-question="solo"]').hidden=!['friend','group'].includes(a.who);
}
function handleAnswer(event) {
  const button=event.target.closest('[data-answer]');
  if(!button || busy) return;
  const key=button.dataset.answer, value=button.dataset.value;
  if(key==='activities' || key==='companion') {
    const current=SessionPicks.normal(answers)[key];
    const selected=current.includes(value);
    if(key==='activities' && value!=='stealth' && current.filter(id=>id!=='stealth').length>=2 && !selected) {setStatus('Choose up to two activities. Deselect one to change it.');return;}
    if(key==='activities') delete answers.rankBy;
    answers[key]=selected?current.filter(id=>id!==value):[...current,value];
  } else answers[key]=answers[key]===value?null:value;
  showAnswers(); storePreferences(); markDirty();
}

function shipFilters() {
  const route=$('ship-sale').value;
  const amount=$('ship-price-limit').value;
  const code=route || $('ship-currency').value;
  return {max_auec:amount!=='' && code==='auec'?Number(amount):null,
    max_usd:amount!=='' && code==='usd'?Number(amount):null,
    require_ingame:route==='auec',require_pledge:route==='usd'};
}
function resetShipFilters() {
  $('ship-sale').value='';
  $('ship-price-limit').value='';
  $('ship-currency').value='auec';
  $('ship-currency').disabled=false;
}
function updateFinderList(event) {
  if(busy || view!=='guided' || !lastResult?.session) return;
  if(!$('ship-price-limit').reportValidity()) return;
  if(event?.target.id==='rank-by') answers.rankBy=$('rank-by').value;
  const report=SessionPicks.present(lastResult,shipFilters(),answers.rankBy);
  stockSources.set(report,stockSources.get(lastResult));
  if(expandedStockResults.has(lastResult)) expandedStockResults.add(report);
  showResults(report);
  storePreferences();
}
function displayFilters(report) {
  $('finder-tools').hidden=false;
  $('order-control').hidden=report.chosen.length<2;
  $('order-label').textContent=report.specialist?'Show specialists for':'Rank by';
  const names=report.chosen.map(k=>[k,report.specialist?options.activities[k].name:SessionPicks.SORTS[k]]);
  const select=$('rank-by');
  if(select.dataset.choices!==JSON.stringify(names)) {
    select.replaceChildren(...names.map(([k,label])=>new Option(label,k)));
    select.dataset.choices=JSON.stringify(names);
  }
  select.value=report.rank_by;
  if($('ship-sale').value) $('ship-currency').value=$('ship-sale').value;
  $('ship-currency').disabled=busy || !!$('ship-sale').value;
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
    ...shipFilters(), search:{}};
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

// Keep each report tied to the catalogue that produced it.
let stockIndex;
const stockSources=new WeakMap();
const expandedStockResults=new WeakSet();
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
  const report=request.guided && view==='guided' ? SessionPicks.rank(stockIndex,request,answers) : BuildRanking.rank(stockIndex,request);
  stockSources.set(report,stockIndex);
  return report;
}
async function stockBuild(report,row) {
  const activity=row.combat_fit?'combat':row.rank_by || row.activities?.[0];
  if(activity==='combat' && row.combat_fit) row=row.combat_fit;
  const index=stockSources.get(report), entry=index.ships.find(e=>e.ship.id===row.ship.id);
  const details=row.id==='facts'?{}:{[row.ship.id]:await loadShipDetail(index,entry)};
  const request=report.requests?.[activity] || report.request;
  const build=BuildRanking.hydrate(index,{...report,request,results:[row]},details).results[0];
  return stampBankBuild(build,index.sourceOptions);
}
async function quietBuild(request,quiet) {
  const build=options.local_api===false ? await api('/'+quiet.file) : await api('/api/evaluate',{
    ship:request.ship,revision:request.revision,model_version:request.model_version,
    swaps:quiet.swaps,pips:quiet.pips,profile:'stealth_mode'});
  if(build.ship.id!==request.ship || build.data.revision!==request.revision || build.model_version!==request.model_version ||
      !build.feasible || !BuildLibrary.isStealth(build) || !sameFitMap(build.power.allocation,quiet.pips) ||
      !sameFitMap(build.swaps,quiet.swaps) || build.metrics.em!==quiet.em || build.metrics.ir!==quiet.ir)
    throw Error('The rated Stealth fit changed. Search again for the current fit.');
  return build;
}
async function openStock(report, row) {
  const request=readRequest('ship');
  if(!request.ship || (row && request.ship!==row.ship.id)) {setStatus('Choose a ship from the current catalogue.','error'); return;}
  setBusy(true); setStatus('Opening its standard parts…');
  try {
    let build;
    if(row?.quiet && !row.combat_fit) build=await quietBuild(request,row.quiet);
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
    if(row?.quiet) request.stock_quiet_range=row.quiet.ranges_m[1];
    if(!await chooseFit(build,request)) return;
    if(lastResult && lastResult.request.ship!==request.ship) clearResults();
    if(report) {setBusy(false);focusSection($('goal'));}
    setStatus(row?.quiet && !row.combat_fit?'Standard parts opened in quiet mode.':'Standard parts opened. Change a part, or choose what to improve.');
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

// Build details are also used by the equipment editor.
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

function clearResults() {
  views[view].report=lastResult=null;
  views[view].dirty=false;
  for(const id of ['result-limits','exclusions','export','finder-tools']) $(id).hidden=true;
  $('results').replaceChildren();
  $('result-context').textContent='';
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
  if(report.session) {
    const filtered=report.hidden_by_filters, carry=report.session.companion.length;
    const heading=filtered?'No ships match these filters':carry?'No carriers match your search':'No ship meets every requirement';
    const help=filtered?'Clear the price and availability filters to see the full ranking.':carry>1?'Try fewer craft or check the exclusions for missing fit information.':'Open the exclusions below to see which requirements could not be verified.';
    return `<div class="empty has-art"><img class="empty-art" src="/brand/empty-search.webp" width="170" height="170" alt=""><div><h3>${heading}</h3>
      <p>${help}</p>${!filtered && carry?'<button type="button" class="btn btn-plain btn-small" data-clear-companion>Clear carry choices</button>':''}</div></div>`;
  }
  return `<div class="empty has-art"><img class="empty-art" src="/brand/empty-search.webp" width="170" height="170" alt=""><div><h3>No fit meets these limits</h3><p>${report.skipped.length?'The list below says why each ship was left out. ':''}Try loosening a limit${report.precomputed && options.local_api!==false?', or choose a new search under More limits':''}.</p></div></div>`;
}
function sessionContext(report) {
  const a=report.session, q=SessionPicks.QUESTIONS, amount=report.request.max_usd ?? report.request.max_auec;
  const word=(key,value)=>q[key][1].find(([id])=>id===value)?.[1];
  return [a.people?a.people+' people aboard':word('who',a.who), a.solo==='yes'?'Useful alone too':a.solo==='no'?'Crew outings only':null,
    a.who && a.who!=='alone' && (a.jobs==='passengers'?'Passengers allowed':'Jobs for everyone'),
    ...(report.specialist?[word('activities',report.rank_by)]:a.activities.map(id=>word('activities',id))), word('focus',a.focus),
    a.load && 'At least '+number(a.load)+' SCU',a.crate && a.crate+' SCU crates',a.overnight && 'Bunks for all',a.pilotOnly && 'Pilot-operated tool', ...a.companion.map(id=>word('companion',id)),
    amount!=null&&(report.request.max_usd!=null?'Up to $'+number(amount):'Up to '+number(amount)+' aUEC')].filter(Boolean).join(' · ');
}
// Why a ship was left out, in the words a player would use.
const SKIP_WORDS=[[/^Over the (AUEC|USD) budget$/,'Costs more than your budget'],[/^No recorded AUEC price$/,'No in-game price'],[/^No recorded USD price$/,'No pledge price'],
  [/^No recorded in-game shop listing$/,'Not sold in game'],[/^Hangar fit is not known$/,'Hangar size not known'],[/^Requires a larger hangar$/,'Needs a bigger hangar'],
  [/^No recorded acquisition route/,"Can't be bought in game or on the pledge store"],[/^Ship identity unreviewed/,'Ship identity needs review for this build'],
  [/^Needs a carrier ship/,'Has no quantum drive, so it needs a carrier ship'],[/^Hidden by ship review: Mission copy/,'A mission-only copy'],
  [/^Hidden by ship review: Superseded export duplicate/,'A duplicate of another ship'],[/^Hidden by ship review: Non-player/,"Players can't own it"],
  [/^Hidden by ship review/,'Not a ship players can buy'],[/^Ship size unknown$/,'Size not known'],[/^Outside selected ship size band$/,'Not the size you chose'],
  [/^Hauling requires positive known cargo-grid capacity$/,'No cargo space'],[/^Cargo capacity (unknown|is not known)$/,'Cargo space not known'],
  [/^Cargo capacity is below your minimum$/,'Less cargo than you asked for'],[/^No precomputed fit meets these limits/,'No ready-made build meets your limits'],
  [/^No modeled feasible build satisfies/,'No build meets your limits']];
const plainSkip=reason=>SKIP_WORDS.find(([pattern])=>pattern.test(reason || ''))?.[1] || reason;
function showResults(report) {
  const sameExclusions=lastResult?.skipped===report.skipped;
  $('selected-fit').hidden = true;
  views[view].report = report;
  lastResult = report; $('export').hidden = !!report.session;
  if(report.session) {
    $('result-context').textContent=sessionContext(report);
    displayFilters(report);
    const n=report.ships_qualified, hidden=report.hidden_by_filters;
    const unknown=report.skipped.filter(s=>s.unknown).length;
    const tied=report.results[1]?.rank===1 ? report.results.concat(report.remaining).filter(r=>r.rank===1).length:0;
    setStatus([`${number(n)} ${n===1?'ship':'ships'} · standard equipment`,
      tied && number(tied)+' tied for first',hidden && number(hidden)+' hidden by filters',unknown && number(unknown)+' unverified'].filter(Boolean).join(' · '));
    $('result-limits').hidden=!n;
    $('result-limits').textContent=SessionPicks.orderNote(report)+(report.session.crate && report.lists[report.rank_by].rows[0]?.activities.includes('hauling')?
      ' The grid estimate allows rotating a uniform stack. Check door clearance and destination access.':'');
    if(report.results.length) renderResultCards($('results'),report,report.results);
    else $('results').innerHTML=emptyResults(report);
    moreShips(report);
    if(!sameExclusions) showExclusions(report);
    return;
  }
  $('finder-tools').hidden=true;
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
  $('exclusions').querySelector('div').innerHTML = report.skipped.map(s=>`<p><strong>${escapeHTML(labels.get(s.ship) || s.name || s.ship)}</strong> — ${s.unknown?'Unverified · ':''}${escapeHTML(plainSkip(s.reason))}</p>`).join('');
}
function moreShips(report) {
  if(!report.remaining?.length) return;
  const remaining=report.remaining.length, count=report.results.length;
  $('results').insertAdjacentHTML('beforeend','<section class="remaining-ships"><button type="button" class="btn btn-plain" aria-controls="more-stock-ships"></button><div id="more-stock-ships"></div></section>');
  const button=$('results').querySelector('.remaining-ships button'), more=$('more-stock-ships');
  const update=()=>{
    const expanded=expandedStockResults.has(report);
    const qualification=report.session?.companion.length ? '' : report.session ? ` that ${remaining===1?'fits':'fit'}` : ' that qualify';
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

function handleResultClick(event) {
  if(event.target.closest('[data-find-ship]') && !busy) {switchView('guided'); return;}
  if(event.target.closest('[data-clear-companion]') && !busy) {
    answers.companion=[];
    showAnswers(); storePreferences();
    submit({preventDefault(){}});
    return;
  }
  const upgrade=event.target.closest('[data-upgrade]');
  if(upgrade && !busy) {
    const report=lastResult, build=resultRow(report,Number(upgrade.dataset.upgrade));
    if(build.stock_error) {
      const facts=upgrade.closest('.ship-card').querySelector('details.ship-facts');
      facts.open=true;
      focusSection(facts.querySelector('summary'));
      return;
    }
    switchView('owned',false);
    $('selected-fit').hidden=true;
    selectShip(build.ship.id);
    const a=report.session;
    if(a) {
      const combat=build.activities?.includes('combat');
      $('goal').value=combat?'fitted_combat':'shields';
      $('fight-people').value=Math.min(3,build.combat_fit?.fitted_combat.people || 1);
      $('full-flight').checked=true;
      $('duration').value='120';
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
}
