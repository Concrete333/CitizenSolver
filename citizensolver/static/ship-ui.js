'use strict';
// Presentation only: consume recorded scores and metrics without changing them.
const ShipUI = (() => {
  const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const number = (value, decimals=0) => value == null ? '—' : Number(value).toLocaleString(undefined,{maximumFractionDigits:decimals});
  const stats = {
    firepower:['reference_duration_dps','Average damage per second across three target sizes',''], shields:['shield_hp','Shield strength',''],
    stealth:['signature','Radar signature','',true], handling:['maneuverability_score','Handling','/ 100',false,100],
    speed:['max_speed','Top speed','m/s'], hull:['hull_hp','Hull strength',''],
    armor:['armor_hp','Armor strength',''], cargo:['cargo_scu','Cargo','SCU'],
  };
  const goals = {damage:['reference_sustained_dps','Steady damage per second',''],
    burst:['reference_burst_dps','Opening damage per second',''], alpha:['reference_alpha','Damage in one volley',''],
    shield_regen:['shield_regen','Shield recharge','a second'], scm_speed:['scm_speed','Combat speed','m/s']};
  const round = value => number(value, Math.abs(value) < 10 ? 1 : 0);
  const shown = (metrics,[key,,unit,,scale=1]) => metrics?.[key]==null ? null : round(metrics[key]*scale)+(unit?' '+unit:'');
  const sizeWord = size => !size ? '' : size<=2 ? 'small ship' : size<=4 ? 'medium ship' : 'large ship';
  const comparisonLimits = '';
  function comparisonMarket(build, options) {
    if(build.market!=null) return build.market;
    if(build.data?.revision===options.data.revision && build.model_version===options.model_version) {
      return options.market.ships[build.ship.id.toLowerCase()] || {};
    }
    return {};
  }
  function comparisonRows(builds) {
    const metrics=[
      ['reference_duration_dps','Average damage per second across three target sizes'],['duration_dps','Gun damage per second, before armor'],
      ['shield_hp','Shield strength'],['shield_regen','Shield recharge a second'],
      ['em','Power signature'],['ir','Heat signature'],['signature','Radar signature'],
      ['cargo_scu','Cargo (SCU)'],['max_speed','Top speed (m/s)'],['maneuverability_score','Handling (out of 100)',100],
    ];
    return metrics.filter(([key])=>builds.some(b=>b.metrics?.[key]!=null)).map(([key,label,scale=1])=>
      `<tr><th scope="row">${label}</th>${builds.map(b=>`<td>${b.metrics?.[key]==null?'—':round(b.metrics[key]*scale)}</td>`).join('')}</tr>`).join('');
  }
  const SLOT_WORDS = [[/\bpowerplant\b/g,'power plant'],[/\blifesupport\b/g,'life support'],[/\bcontroller flight\b/g,'flight controller'],
    [/\bquantumdrive\b/g,'quantum drive'],[/\bmissilerack\b/g,'missile rack'],[/\b0+(\d)/g,'$1'],[/\bs(\d+)\b/g,'size $1'],[/\b([a-z])\b/g,c=>c.toUpperCase()]];
  function portLabel(port) {
    const text=(port?.path?.length ? port.path : port?.hardpoint ? [port.hardpoint] : [])
      .map(part=>SLOT_WORDS.reduce((t,[pattern,word])=>t.replace(pattern,word),part.replace(/^hardpoint_/,'').replaceAll('_',' ').toLowerCase())).join(' › ');
    return text ? text[0].toUpperCase()+text.slice(1) : '';
  }
  const KINDS = {WeaponGun:'Gun', WeaponMining:'Mining laser', PowerPlant:'Power plant', LifeSupportGenerator:'Life support', FlightController:'Flight controller',
    QuantumDrive:'Quantum drive', QuantumInterdictionGenerator:'Quantum snare', MissileLauncher:'Missile rack', Turret:'Turret', TurretBase:'Turret'};
  const partKind = (type,size) => [KINDS[type] || String(type || '').replace(/([a-z])([A-Z])/g,'$1 $2').replace(/^./,c=>c.toUpperCase()).replace(/ (\w)/g,(m,c)=>' '+c.toLowerCase()),
    size!=null ? 'size '+size : ''].filter(Boolean).join(', ');
  const OFFERS = {'Best fight result among searched fits':'Best for this fight','Keep the starting fit':'Keep your parts', 'Lowest complete parts cost found at this score':'Cheapest way to get this', 'Lowest complete parts cost found for this benefit':'Cheapest way to get this',
    'No gain over stock found for this goal':'Already at its best', 'Meets the search requirements with no gain in this goal':'No better parts for this',
    'Optional extras at the same score':'Same result, more parts', 'Optional extras for the same main benefit':'Same result, more parts'};
  const TRADE_WORDS = [['Best preference match found','Best match'],['Close runner-up (within 10% of the best preference score)','Close behind the best match'],
    ['Lower purchase budget','Costs less'],['Recorded in-game purchase','Sold in game'],['reference ship price (USD)','pledge price'],['ship price (aUEC)','price'],
    ['reference hull damage','damage per second'],['signature proxy','radar signature'],['shield HP','shield strength'],['maneuverability score','handling'],
    ['reference sustained dps','steady damage per second'],['reference burst dps','opening damage per second'],['reference alpha','volley damage'],
    ['shield regen','shield recharge'],['max speed','top speed'],['scm speed','combat speed'],['cargo scu','cargo']];
  function plainAlternative(text) {
    return TRADE_WORDS.reduce((t,[from,to])=>t.replaceAll(from,to),String(text || ''))
      .replace(/; preference score ([\d.]+)% below best/,', scores $1% lower').replace(' · ',': ');
  }
  function ammunitionColumns(ammunition, weapons, loadout) {
    const ports=Object.keys(ammunition || {});
    const names=ports.map(port=>weapons?.find(w=>w.port===port)?.name || 'Pilot gun');
    return ports.map((port,i)=>{
      const name=names[i], repeated=names.filter(n=>n===name).length>1;
      const ordinal=names.slice(0,i+1).filter(n=>n===name).length;
      const mount=portLabel(loadout?.find(row=>row.port===port));
      return {port,label:[name,repeated?`Gun ${ordinal}`:'',mount].filter(Boolean).join(' · ')};
    });
  }
  function headlines(report) {
    if(report.goal==='fitted_combat') return [stats.shields];
    const keys=report.goal==='custom' ? Object.entries(report.request?.search?.weights || {}).filter(([,v])=>v>0).sort((a,b)=>b[1]-a[1]).map(([k])=>k) : [report.goal];
    const preferred=keys.map(k=>stats[k] || goals[k]).filter(Boolean);
    const defaults=report.goal==='cargo' ? [stats.cargo,stats.shields,stats.speed] : [stats.firepower,stats.shields,stats.stealth];
    return [...new Map([...preferred,...defaults].map(s=>[s[0],s])).values()].slice(0,3);
  }
  function reason(build,index,report) {
    if (index && build.alternative) return `${build.ship.name}: ${plainAlternative(build.alternative)}.`;
    const contributions=Object.entries(build.priority_scores || {}).map(([k,v])=>[k,v*(report.request?.search?.weights?.[k] || 0)/100]).filter(([,v])=>v>0).sort((a,b)=>b[1]-a[1]);
    const tuple=report.goal==='custom' && contributions.length ? stats[contributions[0][0]] : headlines(report)[0];
    const value=shown(build.metrics,tuple);
    if(value==null) return '';
    return report.goal==='custom' && contributions.length ? `Its strongest point for you: ${tuple[1].toLowerCase()}, ${value}.` : `${tuple[1]}: ${value}.`;
  }
  function metricHTML(metrics,[key,label,unit,lower,scale=1],baseline) {
    const value=metrics?.[key], base=baseline?.metrics[key];
    if(value==null) return '';
    let delta='';
    if (base!=null) {
      const difference=(value-base)*scale;
      delta=Math.abs(difference)<.005 ? '<span class="delta">Same as standard parts</span>' : `<span class="delta ${(lower?difference<0:difference>0)?'up':'down'}">${difference>0?'+':'−'}${round(Math.abs(difference))} vs standard parts</span>`;
    }
    return `<div class="metric"><label>${label}</label><strong>${round(value*scale)}<span class="unit">${unit}</span></strong>${delta}</div>`;
  }
  function combatSummary(combat) {
    if(!combat) return '';
    const starting=combat.baseline_stock ? 'its standard parts' : 'your starting fit';
    function facts(out) {
      const lines=[];
      if(out.trials) {
        let change='';
        if(out.baseline_wins!=null) {
          if(out.wins>out.baseline_wins) change=', up from '+out.baseline_wins+' with '+starting;
          else if(out.wins===out.baseline_wins && combat.alone) change=', the same as with '+starting;
          else if(out.wins<out.baseline_wins) change=' ('+out.baseline_wins+' with '+starting+')';
        }
        lines.push(`Wins ${out.wins} of ${out.trials} duels${change}.`);
      }
      return [...lines,out.small_summary,out.big_summary].filter(Boolean).join(' ');
    }
    if(!combat.alone) return facts(combat);
    function scoped(label,out) {
      const sentence=facts(out);
      if(!sentence) return '';
      const subject=/^(Wins|Finishes|Can't)\b/.test(sentence)?'it ':'';
      return label+', '+subject+sentence[0].toLowerCase()+sentence.slice(1);
    }
    return [scoped('With '+combat.people+' aboard',combat),scoped('Alone',combat.alone)].filter(Boolean).join(' ');
  }
  function fittedDamage(build, reference, baseline) {
    const fit=build.fitted_combat, target=reference?.target?.name;
    if(!fit || !target) return '';
    const dps=build.metrics.reference_medium_duration_dps;
    const before=baseline?.feasible===false?null:baseline?.metrics.reference_medium_duration_dps;
    const duration=reference.duration;
    const damage=number(dps*duration)+' gun damage in '+duration+' seconds against '+target+' armor';
    const delta=before==null ? '' : ' · '+number(before*duration)+' with starting parts';
    return `<p class="card-reason"><strong>${escapeHTML(damage)}</strong>${escapeHTML(delta)}.<br>${number(fit.guns)} fitted guns firing${fit.gunners?' with '+number(fit.gunners)+' '+(fit.gunners===1?'gunner':'gunners'):' from the pilot seat'}. All hits, shields down, full armor.</p>`;
  }
  function cardHTML(build,index,report,details) {
    const m=build.market || {}, cargo=build.kind==='ship';
    const baseline=build.stock_comparison?.result || (report.baseline?.ship.id===build.ship.id ? report.baseline:null);
    const goal=headlines(report)[0], label=goal[1];
    const owned=report.request?.upgrade, mixed=['custom','balanced','pve','pvp'].includes(report.goal);
    const fixedGoal=['speed','scm_speed','handling','cargo'].includes(report.goal);
    const sameGoal=build.upgrade_improves_stock===false;
    const changedPorts=build.shopping?.items?.reduce((n,r)=>n+r.quantity,0) ?? Object.keys(build.swaps || {}).length;
    const percent=report.goal==='custom'?100:1;
    const score=value=>value==null?null:number(value*percent,report.goal==='custom'?0:2);
    const before=mixed ? score(build.upgrade_baseline_score) : shown(baseline?.metrics,goal), after=mixed ? score(build.score) : shown(build.metrics,goal);
    const combat=build.combat_outcome, fitted=report.goal==='fitted_combat';
    const change=combat || fitted ? '' : owned ? (after==null || before===after ? '' : before!=null ? `${mixed?'Match':label}: ${before} with standard parts, ${after} with these.` : `${mixed?'Match':label}: ${after}.`)
      : (baseline && build.metrics.reference_duration_dps!=null ? `Damage per second: ${round(baseline.metrics.reference_duration_dps)} with standard parts, ${round(build.metrics.reference_duration_dps)} with these.` : '');
    let summary=combat ? combatSummary(combat) : reason(build,index,report);
    if(!combat && owned && sameGoal && build.shopping?.total===0) summary='The parts it comes with are already the best for this.';
    if(owned && cargo) summary=`${number(build.metrics.cargo_scu)} SCU of cargo. Parts can't add more, so look at another ship for more room.`;
    if(build.upgrade_offer && index) {
      const less=report.results[0], prices=build.shopping?.total, low=less.shopping?.total;
      const counts=new Map(less.shopping?.items.map(item=>[item.id,item.quantity]));
      const extra=build.shopping?.items.flatMap(item=>{
        const quantity=item.quantity-(counts.get(item.id) || 0);
        return quantity>0?[`${quantity} × ${item.name}`]:[];
      }).join(', ');
      if(extra && prices!=null && low!=null) summary=`Adds ${extra} for ${number(prices-low)} aUEC more, with the same ${mixed?'match':label.toLowerCase()}.`;
    }
    const fittedParts=fitted && build.shopping?.items.map(r=>r.quantity===1?r.name:r.quantity+' × '+r.name).join(', ');
    const parts=changedPorts ? `Parts to buy: ${fittedParts || changedPorts}${build.shopping?.total!=null?' · '+number(build.shopping.total)+' aUEC':''}` : 'Nothing to buy.';
    const targets=build.reference_damage?.targets || {};
    const strip=['small','medium','large'].filter(b=>targets[b]?.duration_dps!=null);
    const prices=[m.auec?number(m.auec)+' aUEC in game':'', m.usd?'$'+number(m.usd)+' pledge':'', m.rental_auec_per_day?'Rent for '+number(m.rental_auec_per_day)+' aUEC a day':''].filter(Boolean);
    const role=[build.ship.role, sizeWord(build.ship.size)].filter(Boolean).join(' · ');
    return `<article class="panel fit-card"><div class="fit-top"><div><p class="eyebrow">${escapeHTML(OFFERS[build.upgrade_offer] || build.upgrade_offer || (index?'Another option':'Best match'))}</p><h3>${escapeHTML(build.ship.name)}</h3>${role?`<div class="role">${escapeHTML(role)}</div>`:''}</div>${report.goal==='custom' && build.score!=null?`<div class="fit-score"><strong>${number(build.score*100)}</strong><span>MATCH / 100</span></div>`:''}</div>
      ${fitted?fittedDamage(build,report.fitted_reference,baseline):summary?`<p class="card-reason">${escapeHTML(summary)}</p>`:''}
      ${!cargo?`<p class="upgrade-cost">${change?`${escapeHTML(change)}<br>`:''}${escapeHTML(parts)}</p>`:''}
      <div class="metric-grid headline-metrics">${headlines(report).map(s=>metricHTML(build.metrics,s,baseline)).join('')}</div>
      ${strip.length && !fitted?`<div class="reference-strip" aria-label="Damage per second against ships"><span>Damage per second against</span>${strip.map(b=>`<span>${b[0].toUpperCase()+b.slice(1)} ships <strong>${round(targets[b].duration_dps)}</strong></span>`).join('')}</div>`:''}
      ${prices.length?`<div class="price-strip">${prices.map(p=>`<span>${escapeHTML(p)}</span>`).join('')}</div>`:''}
      <details class="card-details"><summary>${cargo?'Prices and facts':'Parts, prices and all numbers'}</summary>${details}</details>
      <div class="fit-actions">${cargo?'':`<button type="button" class="quiet" data-choose="${index}">Use this build</button>`}<button type="button" class="quiet" data-save="${index}">Save</button><button type="button" class="quiet" data-compare-ship="${index}">Compare</button>
      ${owned && fixedGoal && (sameGoal || cargo)?'<button type="button" class="quiet" data-find-ship>Find another ship</button>':''}</div></article>`;
  }
  async function responseJSON(response) {
    if(!response.ok) {
      let message;
      try {message=(await response.json()).error;} catch {}
      throw Error(message || `Could not load part of the page (error ${response.status}). Reload the page.`);
    }
    try {return await response.json();} catch {throw Error('Part of the page could not be read. Reload the page.');}
  }
  function miningNote(ship,roles) {
    if(!roles?.includes(ship?.role)) return '';
    const facts=ship.role_facts || [];
    return (facts.length?`It comes with ${facts.join(', ')}. `:'')+'You can change its shields, guns and power here; its mining parts stay as they are.';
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
        variant=s.id.split('_').slice(common).join(' ').replace(/([a-z])([A-Z])/g,'$1 $2') || 'standard';
      }
      const price=m.auec ? number(m.auec)+' aUEC' : m.usd ? '$'+number(m.usd)+' pledge' : '';
      return {id:s.id,name:s.name,status:s.review_status,available:s.review_status==='player' && !!(m.in_game_listing || m.pledge_on_sale),label:[s.name,variant,s.role,price].filter(Boolean).join(' · ')};
    }).sort((a,b)=>Number(b.available)-Number(a.available) || Number(b.status==='player')-Number(a.status==='player') || a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  }
  function imageURL(value) {
    try {const url=new URL(value); return url.protocol==='https:' && url.hostname==='api.fleetyards.net' && !url.username && !url.password ? url.href:null;} catch {return null;}
  }
  // Concrete Foundry's own ship pictures, by the slug the shop uses.
  const ART='https://theconcretefoundry.com/img/ships/';
  function artHTML(ship,market={},sizes='(max-width: 700px) 100vw, 420px',eager=false) {
    const name=escapeHTML(Session().shortName(ship.name));
    if(/^[a-z0-9-]+$/.test(ship.art || '')) {
      const base=ART+ship.art;
      return `<img class="ship-pic" src="${base}-800.webp" srcset="${base}-400.webp 400w, ${base}-800.webp 800w" sizes="${sizes}" width="800" height="400" alt="${name}" loading="${eager?'eager':'lazy'}" decoding="async">`;
    }
    const url=imageURL(market.image_url);
    if(url) return `<img class="ship-pic" src="${escapeHTML(url)}" alt="${name}" loading="lazy" referrerpolicy="no-referrer">`;
    return `<span class="ship-pic ship-pic-none" role="img" aria-label="${name}"><span>${name}</span></span>`;
  }
  function previewHTML(ship,market) {
    return `<figure class="ship-preview">${artHTML(ship,market,'320px')}</figure>`;
  }
  const Session=()=>typeof SessionPicks!=='undefined'?SessionPicks:require('./session.js');
  const ICONS={size:'size',fly:'crew',job:'guns',alone:'crew',friends:'turret',claim:'speed',medical:'shield',fits:'hull',hangar:'size',cargo:'cargo'};
  const icon=key=>`<img class="spec-ico" src="/brand/spec-${ICONS[key]}.webp" width="20" height="20" alt="">`;
  function money(market,request={}) {
    const m=market || {}, out=[];
    const pledge=m.usd?`$${number(m.usd)} pledge${m.pledge_on_sale===true?' · on sale now':''}`:null;
    const game=m.auec?`${number(m.auec)} aUEC in game`:null;
    if(request.max_usd!=null) {
      out.push(pledge);
      if(m.usd>0 && m.usd<=request.max_usd) out.push('leaves $'+number(request.max_usd-m.usd)+' of your budget');
    }
    else if(request.max_auec!=null) {
      out.push(game);
      if(m.auec>0 && m.auec<=request.max_auec) out.push(`leaves ${number(request.max_auec-m.auec)} aUEC of your budget`);
    } else out.push(...(game?[game,pledge]:[pledge,game]));
    return out.filter(Boolean);
  }
  // How big it is, whether one person can fly it and whether one person can do its job, kept apart.
  function apartHTML(ship,activities) {
    return `<ul class="apart">${Session().three(ship,activities).map(([key,text])=>`<li class="apart-${key}">${icon(key)}<span>${escapeHTML(text)}</span></li>`).join('')}</ul>`;
  }
  function sevenHTML(ship,market) {
    return `<dl class="facts">${Session().seven(ship,market).map(([key,label,text])=>`<div class="fact fact-${key}"><dt>${icon(key)}${escapeHTML(label)}</dt><dd>${escapeHTML(text)}</dd></div>`).join('')}</dl>`;
  }
  const factsHTML=(ship,market,activities)=>apartHTML(ship,activities)+sevenHTML(ship,market);
  function sessionCardHTML(row,index,report,activities) {
    const S=Session(), ship=row.ship, m=row.market || {};
    const prices=money(m,report.request).map((p,i)=>i?`<span>${escapeHTML(p)}</span>`:`<strong>${escapeHTML(p)}</strong>`).join('');
    const reason=S.reason(row,report).map(escapeHTML).join(' ');
    const combat=row.combat_fit;
    const lead=index===0?' ship-card-lead':'';
    return `<article class="ship-card${lead}" aria-labelledby="ship-${index}">
      <div class="ship-art">${artHTML(ship,m,undefined,index<3)}<span class="tag tag-pick">${escapeHTML(S.label(row,report))}</span></div>
      <div class="ship-body">
        <h3 id="ship-${index}" class="ship-title">${escapeHTML(S.shortName(ship.name))}</h3>
        <p class="ship-sub">${escapeHTML([S.maker(ship.name),ship.role].filter(Boolean).join(' · '))}</p>
        ${combat?fittedDamage(combat,report.fitted_reference):''}
        ${combat && combat.metrics.shield_hp!=null?`<p class="role">${number(combat.metrics.shield_hp)} fitted shield HP</p>`:''}
        ${apartHTML(ship,activities)}
        <p class="reason">${reason}</p>
        ${prices?`<p class="price-line">${prices}</p>`:''}
        <div class="card-actions"><button type="button" class="btn btn-primary btn-small" data-upgrade="${index}">Choose this ship</button><button type="button" class="btn btn-plain btn-small" data-compare-ship="${index}">Compare</button></div>
      </div>
      <details class="ship-facts"><summary>Ship facts</summary>${sevenHTML(ship,m)}</details></article>`;
  }
  function plainCompareHTML(rows,activities,reference) {
    const S=Session();
    const head=rows.map(row=>`<th scope="col">${escapeHTML(S.shortName(row.ship.name))}</th>`).join('');
    const labels=[['size','Size'],['fly','Flying'],['job','Its job alone'],['alone','Alone'],['friends','With friends'],['claim','Lost ship'],['medical','Medical bed'],['fits','Fits inside'],['hangar','Hangar'],['cargo','Cargo']];
    const cells=rows.map(row=>Object.fromEntries([...S.three(row.ship,activities).map(([k,t])=>[k,t]),...S.seven(row.ship,row.market).map(([k,,t])=>[k,t])]));
    if(reference?.target && rows.some(r=>r.combat_fit)) {
      labels.unshift(['damage',`Gun damage in ${reference.duration} s against ${reference.target.name} armor`],['shields','Fitted shield HP'],['guns','Guns firing']);
      rows.forEach((r,i)=>{
        if(!r.combat_fit) return;
        const fit=r.combat_fit;
        cells[i].damage=number(fit.metrics.reference_medium_duration_dps*reference.duration);
        cells[i].shields=number(fit.metrics.shield_hp);
        cells[i].guns=number(fit.fitted_combat.guns);
      });
    }
    if(rows.some(r=>r.activities?.includes('hauling'))) {
      labels.unshift(['loading','Loading access']);
      rows.forEach((r,i)=>{const p=r.ship.profile || {};cells[i].loading=p.loading?.text || (p.outside_racks?'External racks':p.tractor?'Tractor beam':null);});
    }
    const body=labels.filter(([key])=>cells.some(c=>c[key])).map(([key,label])=>`<tr><th scope="row">${icon(key)}${escapeHTML(label)}</th>${cells.map(c=>`<td>${escapeHTML(c[key] || '—')}</td>`).join('')}</tr>`).join('');
    const price=rows.map(row=>`<td>${money(row.market,{}).map(escapeHTML).join('<br>') || '—'}</td>`).join('');
    return `<div class="table-wrap"><table class="compare-table"><thead><tr><th scope="col"><span class="sr-only">Fact</span></th>${head}</tr></thead><tbody>${body}<tr><th scope="row">Price</th>${price}</tr></tbody></table></div>`;
  }
  return {combatSummary,escapeHTML,number,round,headlines,reason,metricHTML,cardHTML,miningNote,comparisonRows,comparisonLimits,comparisonMarket,portLabel,partKind,plainAlternative,ammunitionColumns,
    pickerRows,imageURL,artHTML,previewHTML,responseJSON,sessionCardHTML,plainCompareHTML,factsHTML,money};
})();
if (typeof module!=='undefined') module.exports=ShipUI;
