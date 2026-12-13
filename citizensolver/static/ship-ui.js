'use strict';
// Presentation only: consume recorded scores and metrics without changing them.
const ShipUI = (() => {
  const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const number = (value, decimals=0) => value == null ? '—' : Number(value).toLocaleString(undefined,{maximumFractionDigits:decimals});
  function detectionDistance(range) {
    return number(range)+' m';
  }
  const text = value => typeof value==='string' ? value.trim() : '';
  const usableQuote = offer => text(offer?.shop) && Number.isFinite(offer.price) && offer.price>0;
  function partsToBuy(build) {
    const quantities=new Map();
    const parts=build.parts_owned ? Object.values(build.equipment) : (build.loadout || []).filter(row=>row.changed).map(row=>row.id);
    for(const id of parts) quantities.set(id,(quantities.get(id) || 0)+1);
    for(const id of Object.values(build.parts_owned || {})) {
      if(quantities.get(id)>1) quantities.set(id,quantities.get(id)-1);
      else quantities.delete(id);
    }
    return quantities;
  }
  const quoteDate = new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
  function quoteTime(value) {
    const time = typeof value==='number' || /^\d+$/.test(text(value)) ? Number(value)*1000 : Date.parse(value);
    return Number.isFinite(time) && time>0 && time<=8.64e15 ? time : 0;
  }
  function seller(offer, item) {
    const shop=text(offer.shop), system=text(offer.system);
    const places=Array.isArray(offer.location) ? offer.location.map(text).filter(Boolean) : [];
    const terminal=/^[1-9]\d*$/.test(String(offer.terminal_id)) ? String(offer.terminal_id) : null;
    // Older quotes retain the exact terminal label and system. A chain name alone cannot join stops.
    const key = terminal ? ['terminal',terminal,system,places] :
      system || places.length ? ['label',shop,system,places] : ['unlocated',item,shop];
    const location=[...new Set([...places,system].filter(p=>p && !shop.toLowerCase().includes(p.toLowerCase())))].join(' · ');
    return {key:JSON.stringify(key),shop,location,unlocated:!system && !places.length};
  }
  function basket(rows, selected) {
    const stops=new Map();
    let total=0;
    for(const choices of rows) {
      const quote=choices.find(c=>selected.has(c.seller.key));
      const {seller, part, offer}=quote;
      const subtotal=part.quantity*offer.price;
      total+=subtotal;
      if(!stops.has(seller.key)) stops.set(seller.key,{...seller,lines:[]});
      stops.get(seller.key).lines.push({part,offer,subtotal});
    }
    return {total,stops:[...stops.values()]};
  }
  function fewestStops(rows) {
    let best=basket(rows,new Set(rows.map(choices=>choices[0].seller.key)));
    const cheapest=best.total, visited=new Set();
    function search(selected) {
      const key=JSON.stringify([...selected].sort());
      if(visited.has(key)) return;
      visited.add(key);
      const uncovered=rows.filter(choices=>!choices.some(c=>selected.has(c.seller.key)));
      if(!uncovered.length) {
        const fit=basket(rows,selected);
        if(fit.stops.length<best.stops.length || fit.stops.length===best.stops.length && fit.total<best.total) best=fit;
        return;
      }
      const coverage=new Map();
      for(const choices of uncovered) for(const c of choices) {
        const sellerKey=c.seller.key;
        coverage.set(sellerKey,(coverage.get(sellerKey) || 0)+1);
      }
      const lowerBound=selected.size+Math.ceil(uncovered.length/Math.max(...coverage.values()));
      if(lowerBound>best.stops.length || lowerBound===best.stops.length && cheapest===best.total) return;
      const next=uncovered.reduce((a,b)=>a.length<=b.length?a:b);
      const sellers=next.map(c=>c.seller.key).sort((a,b)=>coverage.get(b)-coverage.get(a));
      for(const stop of sellers) search(new Set([...selected,stop]));
    }
    search(new Set());
    return best;
  }
  function shoppingPlans(items) {
    const priced=[], missing=[];
    for(const part of items) {
      const bySeller=new Map(), offers=Array.isArray(part.offers) ? part.offers : [];
      for(const offer of offers) {
        if(!usableQuote(offer)) continue;
        const stop=seller(offer,part.id ?? part.name), previous=bySeller.get(stop.key)?.offer;
        if(!previous || offer.price<previous.price || offer.price===previous.price && quoteTime(offer.reported_at)>quoteTime(previous.reported_at)) {
          bySeller.set(stop.key,{seller:stop,offer,part});
        }
      }
      const choices=[...bySeller.values()].sort((a,b)=>a.offer.price-b.offer.price ||
        quoteTime(b.offer.reported_at)-quoteTime(a.offer.reported_at) || a.seller.key.localeCompare(b.seller.key));
      if(choices.length && Number.isInteger(part.quantity) && part.quantity>0) priced.push(choices);
      else missing.push({part,sellers:[...new Set(offers.map(o=>text(o?.shop)).filter(Boolean))],
        missingQuantity:choices.length>0, hasPrice:offers.some(o=>Number.isFinite(o?.price) && o.price>0)});
    }
    const cheapest=priced.length ? fewestStops(priced.map(choices=>choices.filter(c=>c.offer.price===choices[0].offer.price))) : null;
    const fewer=!missing.length && cheapest?.stops.length>1 ? fewestStops(priced) : null;
    return {cheapest,fewer:fewer && fewer.stops.length<cheapest.stops.length ? fewer : null,missing};
  }
  function shoppingHTML(build, savedQuotes=false) {
    const items=build.shopping?.items;
    if(!Array.isArray(items)) return '<p>No shopping list was recorded for this build.</p>';
    if(!items.length) return build.parts_owned ? '<p>Nothing to buy from your starting fit.</p>' : '<p>Nothing to buy for this fit.</p>';
    const {cheapest,fewer,missing}=shoppingPlans(items);
    const money=value=>number(value,2)+' aUEC';
    function missingReason({sellers,hasPrice,missingQuantity}) {
      if(missingQuantity) return 'Quantity not recorded';
      if(sellers.length===1) return 'No price recorded at '+sellers[0];
      if(sellers.length) return 'No price recorded at '+number(sellers.length)+' listed sellers';
      return hasPrice ? 'No seller recorded for the price' : 'No seller or price recorded';
    }
    const route=(name,plan)=>plan ? `<section class="shopping-route"><h4>${name}</h4>
      <p><strong>${money(plan.total)}</strong> · ${number(plan.stops.length)} seller ${plan.stops.length===1?'stop':'stops'}</p>
      ${plan.stops.map(stop=>`<h5>${escapeHTML(stop.shop)}</h5>${stop.location || stop.unlocated?`<p class="hint">${escapeHTML(stop.location || 'Location not recorded')}</p>`:''}
        <div class="table-wrap"><table><thead><tr><th scope="col">Part</th><th scope="col">Each</th><th scope="col">Subtotal</th><th scope="col">Quote date</th></tr></thead>
        <tbody>${stop.lines.map(({part,offer,subtotal})=>`<tr><td>${number(part.quantity)} × ${escapeHTML(part.name)}</td><td>${money(offer.price)}</td><td>${money(subtotal)}</td>
          <td>${quoteTime(offer.reported_at)?quoteDate.format(quoteTime(offer.reported_at)):'Date not recorded'}${offer.game_version?`<br><small>Patch ${escapeHTML(offer.game_version)}</small>`:''}</td></tr>`).join('')}</tbody></table></div>`).join('')}</section>` : '';
    return `<div class="shopping-list">${savedQuotes?'<p class="hint">Quotes kept with this build.</p>':''}
      <p class="hint">${build.parts_owned?'Parts needed from your starting fit.':'Parts needed from the standard fit.'}</p>
      ${missing.length?`<p><strong>Total incomplete.</strong></p><ul>${missing.map(row=>`
        <li>${row.missingQuantity?'':number(row.part.quantity)+' × '}${escapeHTML(row.part.name)} · ${escapeHTML(missingReason(row))}</li>`).join('')}</ul>`:''}
      ${route(missing.length?'Known subtotal':'Cheapest basket',cheapest)}${route('Fewest seller stops',fewer)}
      <p class="hint">Recorded NPC quotes. Stops count sellers at the listed locations. Live stock and travel times are unknown.</p></div>`;
  }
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
  function coolingUsed({demand,available}={}) {
    if (!Number.isFinite(demand) || !Number.isFinite(available)) return null;
    const used=number(demand,1), capacity=number(available,1);
    if (available<=0) return `${used} of ${capacity}`;
    if (demand===available) return `100% · At capacity · ${used} of ${capacity}`;
    const percent=number(demand/available*100,2);
    const share=percent===number(100,2) ? (demand<available?'Just under 100%':'Just over 100%') : percent+'%';
    return used===capacity ? share : `${share} · ${used} of ${capacity}`;
  }
  function operatingRows(build) {
    const power=build.power?.allocation || {};
    const state=points=>points==null ? null : points===0 ? 'Off' : `On (${number(points)} power)`;
    const systems=type=>(build.loadout || []).filter(row=>row.type===type && Object.hasOwn(power,row.port));
    const fitted=type=>systems(type).map(row=>`${row.name} · ${state(power[row.port])}`).join(', ') || null;
    const powered=type=>{
      const parts=systems(type);
      const spares=type==='Shield' ? build.shield_configuration?.spares?.length || 0 : 0;
      return parts.length ? `${parts.filter(row=>power[row.port]>0).length} of ${parts.length+spares} on` : null;
    };
    return [['Guns',state(power.weapons)],['Radar',fitted('Radar')],['Scanner',fitted('Scanner')],
      ['Life support',fitted('LifeSupportGenerator')],['Engines',fitted('FlightController')],
      ['Shields',powered('Shield')],['Shield strength',number(build.metrics?.shield_hp)],
      ['Shield recharge a second',number(build.metrics?.shield_regen,1)],
      ['Coolers',powered('Cooler')],['Cooling used',coolingUsed(build.cooling || undefined)],
      ['Power signature (EM)',number(build.metrics?.em,1)],['Heat signature (IR)',number(build.metrics?.ir,1)],
      ...['X','Y','Z'].map(axis=>[`Radar cross-section (${axis})`,number(build.stealth?.axes?.[axis],1)])];
  }
  function comparisonRows(builds, modes = []) {
    const metrics=[
      ['reference_duration_dps','Average damage per second across three target sizes'],['duration_dps','Gun damage per second, before armor'],
      ['shield_hp','Shield strength'],['shield_regen','Shield recharge a second'],
      ['em','Power signature'],['ir','Heat signature'],['signature','Radar signature'],
      ['cargo_scu','Cargo (SCU)'],['max_speed','Top speed (m/s)'],['maneuverability_score','Handling (out of 100)',100],
    ];
    const figures=metrics.filter(([key])=>!(modes.length && ['em','ir','shield_hp','shield_regen'].includes(key)) && builds.some(b=>b.metrics?.[key]!=null))
      .map(([key,label,scale=1])=>`<tr><th scope="row">${label}</th>${builds.map(b=>`<td>${b.metrics?.[key]==null?'—':round(b.metrics[key]*scale)}</td>`).join('')}</tr>`).join('');
    if (!modes.length) return figures;
    const operating=builds.map(build=>new Map(operatingRows(build)));
    const rows=[['Power mode',modes],...Array.from(operating[0].keys(),label=>[label,operating.map(values=>values.get(label))])];
    return rows.filter(([,cells])=>cells.some(cell=>cell!=null && cell!=='—')).map(([label,cells])=>
      `<tr><th scope="row">${label}</th>${cells.map(value=>`<td>${escapeHTML(value ?? '—')}</td>`).join('')}</tr>`).join('')+figures;
  }
  const SLOT_WORDS = [[/\bpowerplant\b/g,'power plant'],[/\blifesupport\b/g,'life support'],[/\bcontroller flight\b/g,'flight controller'],
    [/\bquantumdrive\b/g,'quantum drive'],[/\bmissilerack\b/g,'missile rack'],[/\b0+(\d)/g,'$1'],[/\bs(\d+)\b/g,'size $1'],[/\b([a-z])\b/g,c=>c.toUpperCase()]];
  function portLabel(port) {
    const text=(port?.path?.length ? port.path : port?.hardpoint ? [port.hardpoint] : [])
      .map(part=>SLOT_WORDS.reduce((t,[pattern,word])=>t.replace(pattern,word),part.replace(/^hardpoint_/,'').replaceAll('_',' ').toLowerCase())).join(' › ');
    return text ? text[0].toUpperCase()+text.slice(1) : '';
  }
  function installationHTML(build, factoryPorts=[]) {
    const recorded=build.stock_comparison?.result;
    const baseline=recorded?.ship?.id===build.ship.id && recorded?.data?.revision===build.data?.revision &&
      recorded?.model_version===build.model_version ? recorded : null;
    const fitted=new Map((build.loadout || []).map(row=>[row.port,row]));
    const previous=new Map((baseline?.loadout || []).map(row=>[row.port,row]));
    const factory=new Map(factoryPorts.map(row=>[row.port,row.stock]));
    const names=new Map([
      ...factoryPorts.flatMap(port=>port.choices.map(row=>[row.id,row.name])),
      ...(build.shopping?.items || []).map(row=>[row.id,row.name]),
      ...[...previous.values(),...fitted.values()].map(row=>[row.id,row.name])
    ].filter(([,name])=>name));
    const changes=[];
    let incomplete=!build.parts_owned && !baseline?.equipment && !build.swaps &&
      (!fitted.size || [...fitted.values()].some(row=>typeof row.changed!=='boolean' && !factory.has(row.port)));
    for(const [port,id] of Object.entries(build.equipment || {})) {
      const row=fitted.get(port);
      const before=build.parts_owned ? build.parts_owned[port] :
        baseline?.equipment?.[port] ?? previous.get(port)?.id ?? factory.get(port);
      if(before==null) {
        if(build.parts_owned) incomplete=true;
        if(build.parts_owned || !(row?.changed || Object.hasOwn(build.swaps || {},port))) continue;
      } else if(before===id) continue;
      const slot=portLabel(row) || portLabel(previous.get(port)) || port;
      const oldName=names.get(before) || (before ? 'Starting part name not recorded' : 'Starting part not recorded');
      const newName=names.get(id) || 'Fitted part name not recorded';
      changes.push(`<li data-port="${escapeHTML(port)}"><strong>${escapeHTML(slot)}</strong> · ${escapeHTML(oldName)} → ${escapeHTML(newName)}</li>`);
    }
    if(!changes.length && !incomplete) return '';
    return `<section class="installation-changes" aria-label="Slots to change"><h4>Slots to change</h4>
      ${changes.length?`<p class="hint">${build.parts_owned?'From the recorded starting fit.':'From the ship’s standard parts.'}</p><ul>${changes.join('')}</ul>`:''}
      ${incomplete?'<p>Starting parts are missing from this save. Some slot changes can’t be determined.</p>':''}</section>`;
  }
  const KINDS = {WeaponGun:'Gun', WeaponMining:'Mining laser', PowerPlant:'Power plant', LifeSupportGenerator:'Life support', FlightController:'Flight controller',
    QuantumDrive:'Quantum drive', QuantumInterdictionGenerator:'Quantum snare', MissileLauncher:'Missile rack', Turret:'Turret', TurretBase:'Turret'};
  const partKind = (type,size) => [KINDS[type] || String(type || '').replace(/([a-z])([A-Z])/g,'$1 $2').replace(/^./,c=>c.toUpperCase()).replace(/ (\w)/g,(m,c)=>' '+c.toLowerCase()),
    size!=null ? 'size '+size : ''].filter(Boolean).join(', ');
  const OFFERS = {'Best fight result among searched fits':'Best for this fight','Keep the starting fit':'Keep your parts', 'Lowest complete parts cost found at this score':'Lowest cost found for this result', 'Lowest complete parts cost found for this benefit':'Lowest cost found for this result',
    'No gain over stock found for this goal':'No improvement found', 'Meets the search requirements with no gain in this goal':'No better parts for this',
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
  function metricHTML(metrics,[key,label,unit,lower,scale=1],baseline,starting='standard parts') {
    const value=metrics?.[key], base=baseline?.metrics[key];
    if(value==null) return '';
    let delta='';
    if (base!=null) {
      const difference=(value-base)*scale;
      delta=Math.abs(difference)<.005 ? `<span class="delta">Same as ${starting}</span>` : `<span class="delta ${(lower?difference<0:difference>0)?'up':'down'}">${difference>0?'+':'−'}${round(Math.abs(difference))} vs ${starting}</span>`;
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
    const delta=before==null ? '' : ' · '+number(before*duration)+' with '+(build.parts_owned?'your starting fit':'standard parts');
    return `<p class="card-reason"><strong>${escapeHTML(damage)}</strong>${escapeHTML(delta)}.<br>${number(fit.guns)} fitted guns firing${fit.gunners?' with '+number(fit.gunners)+' '+(fit.gunners===1?'gunner':'gunners'):' from the pilot seat'}. All hits, shields down, full armor.</p>`;
  }
  function cardHTML(build,index,report,details) {
    const m=build.market || {}, cargo=build.kind==='ship';
    const baseline=build.stock_comparison?.result || (report.baseline?.ship.id===build.ship.id ? report.baseline:null);
    const goal=headlines(report)[0], label=goal[1];
    const owned=report.request?.upgrade, mixed=['custom','balanced','pve','pvp'].includes(report.goal);
    const starting=build.parts_owned?'your starting fit':'standard parts';
    const fixedGoal=['speed','scm_speed','handling','cargo'].includes(report.goal);
    const sameGoal=build.upgrade_improves_stock===false;
    const budgetNoGain=owned && sameGoal && report.request.max_parts_auec!=null;
    const changedPorts=build.shopping?.items?.reduce((n,r)=>n+r.quantity,0) ?? Object.keys(build.swaps || {}).length;
    const percent=report.goal==='custom'?100:1;
    const score=value=>value==null?null:number(value*percent,report.goal==='custom'?0:2);
    const before=mixed ? score(build.upgrade_baseline_score) : shown(baseline?.metrics,goal), after=mixed ? score(build.score) : shown(build.metrics,goal);
    const combat=build.combat_outcome, fitted=report.goal==='fitted_combat';
    const change=combat || fitted ? '' : owned ? (after==null || before===after ? '' : before!=null ? `${mixed?'Match':label}: ${before} with ${starting}, ${after} with these.` : `${mixed?'Match':label}: ${after}.`)
      : (baseline && build.metrics.reference_duration_dps!=null ? `Damage per second: ${round(baseline.metrics.reference_duration_dps)} with standard parts, ${round(build.metrics.reference_duration_dps)} with these.` : '');
    let summary=combat ? combatSummary(combat) : reason(build,index,report);
    if(budgetNoGain) summary='No improvement found within this parts budget.';
    else if(!combat && owned && sameGoal && build.shopping?.total===0)
      summary=build.parts_owned?'Your starting fit already reaches the best result found.':'The standard parts match the best result found.';
    if(owned && cargo) summary=`${number(build.metrics.cargo_scu)} SCU of cargo. Parts can't add more, so look at another ship for more room.`;
    const deltas=[];
    if(owned && index>0 && report.results[0]?.shopping?.total!=null && build.shopping?.total!=null) {
      const cost=build.shopping.total-report.results[0].shopping.total;
      deltas.push(cost===0?'same parts cost':number(Math.abs(cost))+' aUEC '+(cost>0?'more':'less'));
    }
    if(owned && index>0) {
      const first=report.results[0]?.metrics ?? {};
      for(const [key,label] of [['shield_hp','shield HP'],['shield_regen','recharge HP/s'],['reference_duration_dps','damage per second across three target sizes'],['signature','signature']]) {
        const value=build.metrics[key], before=first[key];
        if(value!=null && before!=null && Math.abs(value-before)>=.01) deltas.push(label+' '+round(before)+' → '+round(value));
      }
    }
    const namedParts=(fitted || owned) && build.shopping?.items.filter(r=>r.name).map(r=>(r.quantity===1?'':r.quantity+' × ')+r.name+(r.component_class?' ('+r.component_class+')':'')).join(', ');
    const patch=build.shopping?.quote_patch, search=report.searches?.[0];
    const cautions=[
      build.budget_unknown?.length && 'Ship price unknown in '+build.budget_unknown.join(' / ')+'. The ship price limit cannot be verified.',
      patch?.needs_other_patch && 'Includes quotes outside patch '+patch.active_patch+'.'+(patch.matching_patch_total!=null?' Same-patch parts total '+number(patch.matching_patch_total)+' aUEC.':''),
      search?.reference_duration_dps_floor!=null && 'Damage floor '+round(search.reference_duration_dps_floor)+' damage per second, based on the best found here at '+round(search.best_feasible_reference_duration_dps_found)+' per second.',
      report.precomputed?.shield_choices==='legacy' && 'Older prepared builds can omit a cheaper shield-only fit.',
      deltas.length && 'Compared with the first fit · '+deltas.join(' · ')
    ].filter(Boolean);
    const parts=changedPorts ? `Parts to buy: ${namedParts || changedPorts}${build.shopping?.total!=null?' · '+number(build.shopping.total)+' aUEC':' · total incomplete'}` : owned?'Nothing to buy.':'No equipment changes.';
    const targets=build.reference_damage?.targets || {};
    const strip=['small','medium','large'].filter(b=>targets[b]?.duration_dps!=null);
    const prices=[m.auec?number(m.auec)+' aUEC in game':'', m.usd?'$'+number(m.usd)+' pledge':'', m.rental_auec_per_day?'Rent for '+number(m.rental_auec_per_day)+' aUEC a day':''].filter(Boolean);
    const role=[build.ship.role, sizeWord(build.ship.size)].filter(Boolean).join(' · ');
    const keepParts=sameGoal && build.shopping?.total===0 && (build.parts_owned || budgetNoGain);
    const offer=keepParts ? 'Keep your parts' : budgetNoGain ? 'Meets your limits' :
      OFFERS[build.upgrade_offer] || build.upgrade_offer || (index?'Another option':'Best match');
    return `<article class="panel fit-card"><div class="fit-top"><div><p class="eyebrow">${escapeHTML(offer)}</p><h3>${escapeHTML(build.ship.name)}</h3>${role?`<div class="role">${escapeHTML(role)}</div>`:''}</div>${report.goal==='custom' && build.score!=null?`<div class="fit-score"><strong>${number(build.score*100)}</strong><span>MATCH / 100</span></div>`:''}</div>
      ${fitted?fittedDamage(build,report.fitted_reference,baseline):''}
      ${summary && (!fitted || budgetNoGain)?`<p class="card-reason">${escapeHTML(summary)}</p>`:''}
      ${cautions.map(text=>`<p class="hint">${escapeHTML(text)}</p>`).join('')}
      ${!cargo?`<p class="upgrade-cost">${change?`${escapeHTML(change)}<br>`:''}${escapeHTML(parts)}</p>`:''}
      <div class="metric-grid headline-metrics">${headlines(report).map(s=>metricHTML(build.metrics,s,baseline,starting)).join('')}</div>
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
  const icon=key=>!ICONS[key]?'':`<img class="spec-ico" src="/brand/spec-${ICONS[key]}.webp" width="20" height="20" alt="">`;
  function money(market) {
    const m=market || {};
    return [m.auec>0 && number(m.auec)+' aUEC'+(m.in_game_listing?' in game':' · listing unverified'),
      m.usd>0 && '$'+number(m.usd)+' pledge'+(m.pledge_on_sale===true?' · recorded sale':' · reference only')].filter(Boolean);
  }
  // How big it is, whether one person can fly it and whether one person can do its job, kept apart.
  function apartHTML(ship,activities) {
    return `<ul class="apart">${Session().three(ship,activities).map(([key,text])=>`<li class="apart-${key}">${icon(key)}<span>${escapeHTML(text)}</span></li>`).join('')}</ul>`;
  }
  function sevenHTML(facts) {
    return `<dl class="facts">${facts.map(([key,label,text])=>`<div class="fact fact-${key}"><dt>${icon(key)}${escapeHTML(label)}</dt><dd>${escapeHTML(text)}</dd></div>`).join('')}</dl>`;
  }
  const factsHTML=(ship,market,activities)=>apartHTML(ship,activities)+sevenHTML(Session().seven(ship,market));
  const carryLabel={confirmed:'Confirmed fit',likely:'Likely fit',possible:'Possible fit'};
  function estimatedLoadHTML(carry) {
    const bays=[...new Set(carry.map(f=>f.bay))];
    return bays.map(bay=>{
      const items=carry.filter(f=>f.bay===bay);
      const layout=items.length<2?'':items.reduce((sum,f)=>sum+f.size_m[0],0)<bay.size_m[0]?' end to end':' side by side';
      return `<p><strong class="carry-match">${escapeHTML(items.map(f=>f.what).join(' + '))}</strong>${layout} in the ${escapeHTML(bay.name)}.</p>
        <details><summary>Check dimensions</summary>
        <p>Bay · ${escapeHTML(bay.size_m.join(' × '))} m<br>Opening · ${escapeHTML(bay.door_m.join(' × '))} m</p>
        ${items.map(f=>`<p>${escapeHTML(f.what)} · ${escapeHTML(f.size_m.join(' × '))} m</p>`).join('')}
        <p>Length × width × height. The opening uses width × height. Check access, ramps and turning space.</p>
        <p><a href="https://starcitizenrehber.web.tr/en/sigar-mi" target="_blank" rel="noopener noreferrer">Bay measurements</a> · Craft dimensions come from the active game catalogue.</p></details>`;
    }).join('');
  }
  function fitsAboardHTML(row, choices=[]) {
    const {ship}=row;
    const fits=Session().fitsAboard(ship);
    const activityCraft=Object.entries(row.activity_craft || {});
    const carry=row.carry_match ?? Session().matchCarry(ship,choices);
    if(!fits.length && !carry.length) return '';
    const matched=new Set([...carry,...activityCraft.map(([,fit])=>fit)]);
    const together=matched.size>1 && (activityCraft.length ? row.carry_match!=null : choices.length>1);
    let status='';
    if(row.carry_confidence==='likely')
      status='<p class="carry-status"><strong>Likely fit</strong> · Estimated from dimensions.</p>'+estimatedLoadHTML(carry);
    else if(row.carry_confidence==='possible')
      status='<p class="carry-status"><strong>Possible fit</strong> · Each highlighted craft fits separately. Space for both together is unverified.</p>';
    else if(matched.size)
      status=`<p class="carry-status">${together?'Confirmed fit · The highlighted craft have been carried together.':'Fit confirmed for the highlighted craft.'}</p>`;
    const deployments=activityCraft.map(([activity,fit])=>`<p class="carry-activity">Deploys <strong>${escapeHTML(fit.what)}</strong> for ${escapeHTML(activity)}.</p>`).join('');
    const groups=[['vehicle','Ground vehicles'],['ship','Ships and snub craft']].map(([kind,label])=>{
      const items=fits.filter(f=>f.kind===kind).map(f=>`<li${matched.has(f)?' class="carry-match"':''}>${escapeHTML([f.what,f.where].filter(Boolean).join(' '))}</li>`);
      return items.length?`<div class="fact"><dt>${label}</dt><dd><ul>${items.join('')}</ul></dd></div>`:'';
    });
    const notes=[...fits,...carry].some(f=>f.kind==='ship') ? (ship.profile.gives_up || []).filter(f=>f.when==='ship') : [];
    const recorded=fits.length && row.carry_confidence==='likely'?'<p>Recorded examples</p>':'';
    return `<div class="ship-carry"><h4>Fits aboard</h4>${deployments}${status}${recorded}<dl class="facts">${groups.join('')}</dl>${notes.map(f=>`<p>${escapeHTML(f.text)}</p>`).join('')}</div>`;
  }
  function sessionCardHTML(row,index,report,activities) {
    const S=Session(), ship=row.ship, m=row.market || {};
    const prices=money(m,report.request).map((p,i)=>i?`<span>${escapeHTML(p)}</span>`:`<strong>${escapeHTML(p)}</strong>`).join('');
    const reason=S.reason(row,report).map(escapeHTML).join(' ');
    const combat=row.combat_fit;
    const quiet=row.quiet;
    const thermal=quiet ? coolingUsed(quiet.cooling) : '';
    const lead=row.rank===1?' ship-card-lead':'';
    return `<article class="ship-card${lead}" aria-labelledby="ship-${index}">
      <div class="ship-art">${artHTML(ship,m,undefined,index<3)}<span class="tag tag-pick">${escapeHTML(S.label(row,report))}</span></div>
      <div class="ship-body">
        <h3 id="ship-${index}" class="ship-title">${escapeHTML(S.shortName(ship.name))}</h3>
        <p class="ship-sub">${escapeHTML([S.maker(ship.name),ship.role].filter(Boolean).join(' · '))}</p>
        <p class="category-fit">${row.stock_error?'Ship facts':'Standard equipment'} · ${escapeHTML(S.SORTS[row.rank_by])}</p>
        ${row.activities.some(k=>k==='mining' || k==='salvage') && ship.role_facts?.length?'<p>'+escapeHTML(ship.role_facts.join(' · '))+'</p>':''}
        ${quiet?`<p><strong>Passive detection in quiet space</strong><br>${quiet.ranges_m.map((r,i)=>'S'+(i+1)+' '+detectionDistance(r)).join(' · ')}<br>
        Military Grade A radars · ${row.rank_by==='stealth'?'ranked on S2 · ':''}guns off · ${escapeHTML(thermal.split(' · ')[0])} cooling used.</p>
`:''}
        ${combat?fittedDamage(combat,report.fitted_reference):''}
        ${combat && combat.metrics.reference_small_duration_dps!=null && combat.metrics.reference_large_duration_dps!=null ?
          `<p class="hint">Damage per second against armor · Small ${round(combat.metrics.reference_small_duration_dps)} · Medium ${round(combat.metrics.reference_medium_duration_dps)} · Large ${round(combat.metrics.reference_large_duration_dps)}</p>`:''}
        ${combat && combat.metrics.shield_hp!=null?`<p class="role">${number(combat.metrics.shield_hp)} fitted shield HP</p>`:''}
        ${apartHTML(ship,activities)}
        <p class="reason">${reason}</p>

        ${fitsAboardHTML(row,report.session?.companion)}
        <div class="card-actions"><button type="button" class="btn btn-primary btn-small" data-upgrade="${index}">${row.stock_error?'View ship facts':'Choose this ship'}</button><button type="button" class="btn btn-plain btn-small" data-compare-ship="${index}">Compare</button></div>
      </div>
      <details class="ship-facts"><summary>Ship facts and prices</summary><p class="hint">${escapeHTML(ship.id)}${row.stock_error?' · '+escapeHTML(row.stock_error):''}</p><p class="price-line">${prices || 'No recorded purchase price'}</p>${sevenHTML(S.seven(ship,m).filter(([key])=>key!=='fits'))}</details></article>`;
  }
  function plainCompareHTML(rows,activities,reference) {
    const S=Session();
    const head=rows.map(row=>`<th scope="col">${escapeHTML(S.shortName(row.ship.name))}${rows.some(r=>r!==row && r.ship.name===row.ship.name)?'<br>'+escapeHTML(row.ship.id):''}</th>`).join('');
    const labels=[['size','Size'],['fly','Flying'],['job','Its job alone'],['alone','Alone'],['friends','With friends'],['claim','Lost ship'],['medical','Medical bed'],['fits','Fits inside'],['hangar','Hangar'],['cargo','Cargo']];
    const cells=rows.map(row=>Object.fromEntries([...S.three(row.ship,activities).map(([k,t])=>[k,t]),...S.seven(row.ship,row.market).map(([k,,t])=>[k,t])]));
    if(rows.some(row=>row.carry_match?.length)) {
      labels.unshift(['load','Requested load']);
      rows.forEach((r,i)=>{
        if(!r.carry_match?.length) return;
        const separator=r.carry_alternatives || r.carry_confidence==='possible'?' / ':' + ';
        cells[i].load=carryLabel[r.carry_confidence]+' · '+r.carry_match.map(f=>f.what).join(separator);
      });
    }
    if(rows.some(r=>r.activities?.some(k=>['mining','salvage','exploration','racing','general'].includes(k)))) {
      labels.unshift(['tools','Equipment'],['bunks','Bunks'],['range','Quantum range'],['speed','Rated top speed']);
      rows.forEach((r,i)=>{
        const p=r.ship.profile || {};
        Object.assign(cells[i],{tools:r.ship.role_facts?.join(', '),bunks:p.bunks!=null?number(p.bunks):null,
          range:p.quantum_range_km>0?number(p.quantum_range_km)+' km':null,speed:r.race_speed?number(r.race_speed)+' m/s':null});
      });
    }
    if(rows.some(row=>row.quiet)) {
      for(const size of [1,2,3]) {
        labels.push(['stealth'+size,'Passive detection · Military Grade A S'+size]);
        rows.forEach((row,i)=>{if(row.quiet) cells[i]['stealth'+size]=detectionDistance(row.quiet.ranges_m[size-1]);});
      }
    }
    if(reference?.target && rows.some(r=>r.combat_fit)) {
      labels.unshift(['damage',`Gun damage in ${reference.duration} s against ${reference.target.name} armor`],['shields','Fitted shield HP'],['guns','Guns firing'],['staffed','Staffed gunners']);
      rows.forEach((r,i)=>{
        if(!r.combat_fit) return;
        const fit=r.combat_fit;
        cells[i].damage=number(fit.metrics.reference_medium_duration_dps*reference.duration);
        cells[i].shields=fit.metrics.shield_hp==null?null:number(fit.metrics.shield_hp);
        cells[i].guns=number(fit.fitted_combat.guns);
        cells[i].staffed=number(fit.fitted_combat.gunners);
      });
    }
    if(rows.some(r=>r.activities?.includes('hauling'))) {
      labels.unshift(['loading','Loading access']);
      if(rows.some(r=>r.crate)) {
        labels.unshift(['packing','Grid estimate']);
        rows.forEach((r,i)=>{if(r.crate) cells[i].packing=number(r.usable_scu/r.crate)+' × '+r.crate+' SCU';});
      }
      rows.forEach((r,i)=>{const p=r.ship.profile || {};cells[i].loading=p.loading?.text || (p.outside_racks?'External racks':p.tractor?'Tractor beam':null);});
    }
    const body=labels.filter(([key])=>cells.some(c=>c[key])).map(([key,label])=>`<tr><th scope="row">${icon(key)}${escapeHTML(label)}</th>${cells.map(c=>`<td>${escapeHTML(c[key] || '—')}</td>`).join('')}</tr>`).join('');
    const price=rows.map(row=>`<td>${money(row.market,{}).map(escapeHTML).join('<br>') || '—'}</td>`).join('');
    return `<div class="table-wrap"><table class="compare-table"><thead><tr><th scope="col"><span class="sr-only">Fact</span></th>${head}</tr></thead><tbody>${body}<tr><th scope="row">Price</th>${price}</tr></tbody></table></div>`;
  }
  return {combatSummary,escapeHTML,number,round,detectionDistance,headlines,reason,metricHTML,cardHTML,miningNote,comparisonRows,operatingRows,comparisonLimits,comparisonMarket,portLabel,partKind,plainAlternative,ammunitionColumns,
    partsToBuy,usableQuote,shoppingPlans,shoppingHTML,installationHTML,
    pickerRows,imageURL,artHTML,previewHTML,responseJSON,sessionCardHTML,plainCompareHTML,factsHTML,money};
})();
if (typeof module!=='undefined') module.exports=ShipUI;
