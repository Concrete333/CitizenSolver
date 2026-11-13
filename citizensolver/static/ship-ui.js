'use strict';
// Presentation only: consume recorded scores and metrics without changing them.
const ShipUI = (() => {
  const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const number = (value, decimals=0) => value == null ? '—' : Number(value).toLocaleString(undefined,{maximumFractionDigits:decimals});
  const stats = {
    firepower:['reference_duration_dps','Mean reference damage','DPS'], shields:['shield_hp','Shield capacity','HP'],
    stealth:['signature','Signature proxy','signal',true], handling:['maneuverability_score','Rated handling','score'],
    speed:['max_speed','Maximum speed','m/s'], hull:['hull_hp','Total part HP','HP'],
    armor:['armor_hp','Armor rating','HP'], cargo:['cargo_scu','Cargo grid','SCU'],
  };
  const goals = {damage:['reference_sustained_dps','Repeating reference damage','DPS'],
    burst:['reference_burst_dps','Burst reference damage','DPS'], alpha:['reference_alpha','Reference gun volley','damage'],
    shield_regen:['shield_regen','Shield regeneration','HP/s'], scm_speed:['scm_speed','Combat speed','m/s']};
  function headlines(report) {
    const keys=report.goal==='custom' ? Object.entries(report.request?.search?.weights || {}).filter(([,v])=>v>0).sort((a,b)=>b[1]-a[1]).map(([k])=>k) : [report.goal];
    const preferred=keys.map(k=>stats[k] || goals[k]).filter(Boolean);
    const defaults=report.goal==='cargo' ? [stats.cargo,stats.shields,stats.speed] : [stats.firepower,stats.shields,stats.stealth];
    return [...new Map([...preferred,...defaults].map(s=>[s[0],s])).values()].slice(0,3);
  }
  function reason(build,index,report) {
    if (index && build.alternative) return `${build.ship.name}: ${build.alternative}.`;
    const contributions=Object.entries(build.priority_scores || {}).map(([k,v])=>[k,v*(report.request?.search?.weights?.[k] || 0)/100]).filter(([,v])=>v>0).sort((a,b)=>b[1]-a[1]);
    if (report.goal==='custom' && contributions.length) {
      const [key,points]=contributions[0], [metric,label,unit]=stats[key];
      return `${build.ship.name}'s ${label.toLowerCase()} (${number(build.metrics[metric],1)} ${unit}) contributes ${number(points,1)} of its ${number(build.score*100,1)} preference points.`;
    }
    const [key,label,unit]=headlines(report)[0];
    return `${build.ship.name} offers ${number(build.metrics[key],1)} ${unit} of ${label.toLowerCase()}.`;
  }
  function metricHTML(metrics,[key,label,unit,lower],baseline) {
    const value=metrics[key], base=baseline?.metrics[key];
    let delta='';
    if (value!=null && base!=null) {
      const difference=value-base;
      delta=Math.abs(difference)<.005 ? '<span class="delta">Same as stock</span>' : `<span class="delta ${(lower?difference<0:difference>0)?'up':'down'}">${difference>0?'+':''}${number(difference,1)} vs stock</span>`;
    }
    return `<div class="metric"><label>${label}</label><strong>${number(value,1)}<span class="unit">${unit}</span></strong>${delta}</div>`;
  }
  function cardHTML(build,index,report,details) {
    const m=build.market || {}, cargo=build.kind==='ship';
    const baseline=build.stock_comparison?.result || (report.baseline?.ship.id===build.ship.id ? report.baseline:null);
    if(report.request?.role_first) return stockCardHTML(build,index,report,details);
    return `<article class="panel fit-card"><div class="fit-top"><div><p class="eyebrow">FIT ${String(index+1).padStart(2,'0')} / ${index?'ALTERNATIVE':'HIGHEST RANKED FOUND'}</p><h3>${escapeHTML(build.ship.name)}</h3><div class="role">${escapeHTML(build.ship.role || 'Role unknown')} · ${build.ship.size?'S'+number(build.ship.size):'Size unknown'}</div></div>${report.goal==='custom'?`<div class="fit-score"><strong>${number(build.score*100,1)}</strong><span>PREFERENCE SCORE / 100</span></div>`:''}</div>
      <p class="card-reason">${escapeHTML(reason(build,index,report))}</p>
      ${!cargo?`<p class="upgrade-cost">Stock: ${number(baseline?.metrics.reference_duration_dps,1)} mean DPS · This fit: ${number(build.metrics.reference_duration_dps,1)} mean DPS<br>Changed parts: ${build.shopping?.total==null?'cost incomplete':number(build.shopping.total)+' aUEC'} · ${Object.keys(build.swaps || {}).length} changed ports</p>`:''}
      <div class="metric-grid headline-metrics">${headlines(report).map(s=>metricHTML(build.metrics,s,baseline)).join('')}</div>
      <div class="reference-strip" aria-label="Damage against reference armor"><span>Reference hull DPS</span>${['small','medium','large'].map(b=>`<span>${b[0].toUpperCase()+b.slice(1)} <strong>${number(build.reference_damage?.targets?.[b]?.duration_dps,1)}</strong></span>`).join('')}</div>
      <div class="price-strip"><span>${m.auec ? number(m.auec)+' aUEC purchase · '+escapeHTML(m.price_source || m.source || 'source unknown') : 'Purchase price unknown'}</span>${m.usd?`<span>$${number(m.usd)} pledge reference</span>`:''}${m.rental_auec_per_day?`<span>${number(m.rental_auec_per_day)} aUEC / day rental</span>`:''}</div>
      ${build.budget_unknown?.length?`<p class="note">Purchase budget not verified: ${escapeHTML(build.budget_unknown.join(' / '))} price unknown. Included by your optional filter.</p>`:''}
      <details class="card-details"><summary>${cargo?'Ship facts, prices & sources':'Equipment, prices & all stats'}</summary>${details}</details>
      <div class="fit-actions">${cargo?'':`<button type="button" class="quiet" data-choose="${index}">Choose & explore this fit ↗</button>`}<button type="button" class="quiet" data-save="${index}">↓ Save ${cargo?'ship':'build'}</button><button type="button" class="quiet" data-compare-ship="${index}">Compare</button></div></article>`;
  }
  function stockCardHTML(build,index,report,details) {
    const m=build.market || {}, activity=report.request.activity;
    const values=activity==='combat' ? [['reference_duration_dps','Pilot gun damage','DPS'],['shield_hp','Shields','HP'],['pitch','Rated turning','°/s']] : [['cargo_scu','Cargo grid','SCU'],['shield_hp','Shields','HP'],['max_speed','Rated speed','m/s']];
    const caveat={combat:'Pilot guns only; turret crew and actual hit rates are not modeled.',hauling:'Cargo capacity is known; loading time and route profit are not modeled.',mining:'Listed by purchase price. Mining performance is not modeled; cargo grid SCU is not ore capacity.',racing:'Ordered by rated top speed; lap times and atmospheric handling are not modeled.',general:'A mixed-role ship; required crew and solo practicality are unknown.'}[activity] || 'Listed by purchase price. Performance in this activity is not modeled.';
    return `<article class="panel fit-card stock-card">${previewHTML(build.ship,m)}<div class="fit-top"><div><p class="eyebrow">${String(index+1).padStart(2,'0')} / STOCK EQUIPMENT</p><h3>${escapeHTML(build.ship.name)}</h3><div class="role">${escapeHTML(build.ship.role || 'Role unknown')} · ${build.ship.size?'S'+number(build.ship.size):'Size unknown'} · rated capacity ${number(build.explanation?.crew.rated_capacity)}</div></div></div>
      <p class="card-reason">${escapeHTML(build.ship.role || 'Role unknown')} role in the game data. ${escapeHTML(caveat)}</p>
      ${build.alternative && index?`<p class="runner-up">${escapeHTML(build.alternative)}</p>`:''}
      <div class="price-strip"><strong>${m.auec?number(m.auec)+' aUEC purchase':m.usd?'$'+number(m.usd)+' pledge reference · in-game price unknown':'Purchase price unknown'}</strong>${m.rental_auec_per_day?`<span>${number(m.rental_auec_per_day)} aUEC / day rental</span>`:''}</div>
      <div class="metric-grid headline-metrics">${values.map(s=>metricHTML(build.metrics,s)).join('')}</div>
      <details class="card-details"><summary>Stock facts, damage estimates & sellers</summary>${details}</details>
      <div class="fit-actions"><button type="button" class="quiet" data-upgrade="${index}">Choose ship & see upgrades ↗</button><button type="button" class="quiet" data-compare-ship="${index}">Compare</button></div></article>`;
  }
  function guidedRequest(options,activity,filters={}) {
    const selection=options.activities[activity];
    if(!selection) throw Error('Choose an activity');
    return {revision:options.data.revision,model_version:options.model_version,scope:'class',guided:true,role_first:true,
      activity,goal:selection.goal,...filters,search:{equipment_mode:'stock',duration:120,full_flight_power:true,
        allow_scatterguns:false,limit:5,weights:activity==='general'?{cargo:40,shields:20,speed:20,handling:20}:activity==='hauling'?{cargo:65,shields:15,speed:15,handling:5}:{firepower:65,shields:25,handling:10}}};
  }
  async function responseJSON(response) {
    if(!response.ok) {
      let message;
      try {message=(await response.json()).error;} catch {}
      throw Error(message || `Could not load the requested file (HTTP ${response.status}). Reload the page; the saved catalogue may have changed.`);
    }
    try {return await response.json();} catch {throw Error('The requested catalogue file is unreadable. Reload the page or prepare the saved builds again.');}
  }
  function limitsHTML(report) {
    if(report.request?.role_first) return '<p>Stock equipment · dated purchase reports · ships with a fitted quantum drive. Capacity is informational. Damage estimates average three armor references equally; all shots are assumed to hit.</p>';
    const warnings=[...new Set(report.results.flatMap(r=>r.explanation?.unknowns || []))].filter(s=>!s.startsWith('Budget cannot be checked:'));
    return `<p>Estimates use full armor, shields down and all hits. Firepower averages the three references equally; missiles are separate. Prices are dated reports.</p><details><summary>Shared assumptions & limits</summary>${warnings.map(s=>`<p>${escapeHTML(s)}</p>`).join('')}<p>Hangar classes are inferred. Rental equipment restrictions and live stock are unverified. Cargo grids do not establish hauling profit.</p></details>`;
  }
  function pickerRows(ships,market,query='') {
    const groups=new Map();
    for (const ship of ships) {if(!groups.has(ship.name)) groups.set(ship.name,[]); groups.get(ship.name).push(ship);}
    return ships.filter(s=>(s.name+' '+s.role+' '+s.id).toLowerCase().includes(query.trim().toLowerCase())).map(s=>{
      const peers=groups.get(s.name), m=market.ships[s.id.toLowerCase()] || {};
      let variant='';
      if (peers.length>1) {
        const parts=peers.map(p=>p.id.split('_')); let common=0;
        while(parts.every(p=>p[common]!==undefined && p[common]===parts[0][common])) common++;
        variant=s.id.split('_').slice(common).join(' ').replace(/([a-z])([A-Z])/g,'$1 $2') || 'Base record';
      }
      const price=m.auec ? number(m.auec)+' aUEC' : m.usd ? '$'+number(m.usd)+' reference · aUEC unknown':'Price unknown';
      return {id:s.id,name:s.name,status:s.review_status,available:s.review_status==='player' && !!(m.in_game_listing || m.pledge_on_sale),label:`${s.name}${variant?' · '+variant:''} · ${s.role || 'Role unknown'} · ${price}`};
    }).sort((a,b)=>Number(b.available)-Number(a.available) || Number(b.status==='player')-Number(a.status==='player') || a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  }
  function imageURL(value) {
    try {const url=new URL(value); return url.protocol==='https:' && url.hostname==='api.fleetyards.net' && !url.username && !url.password ? url.href:null;} catch {return null;}
  }
  function previewHTML(ship,market) {
    const url=imageURL(market.image_url);
    return `<figure class="ship-preview">${url?`<img src="${escapeHTML(url)}" alt="${escapeHTML(ship.name)}" referrerpolicy="no-referrer">`:''}<figcaption>${url?'<a href="https://fleetyards.net" target="_blank" rel="noopener">Picture: FleetYards</a>':'Picture unavailable for this exact ship record.'}</figcaption></figure>`;
  }
  return {escapeHTML,number,headlines,reason,metricHTML,cardHTML,limitsHTML,pickerRows,imageURL,previewHTML,guidedRequest,responseJSON};
})();
if (typeof module!=='undefined') module.exports=ShipUI;
