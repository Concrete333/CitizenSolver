/* Scores and guided ordering mirror optimizer.py and workbench.py using measured candidates. */
'use strict';
const BuildRanking = (() => {
  const priorities = {firepower:['reference_duration_dps',1500],shields:['shield_hp',10000],stealth:['signature',10000],handling:['maneuverability_score',1],speed:['max_speed',1000],hull:['hull_hp',20000],armor:['armor_hp',10000],cargo:['cargo_scu',100]};
  const defaults = {duration:120,full_flight_power:true,allow_scatterguns:false,equipment_mode:'best',weights:{firepower:50,stealth:50},limit:5,damage_floor:.9,min_shield:0,min_dps:0,min_pitch:0,min_yaw:0,min_range:0,min_velocity:0,max_em:null,max_ir:null};
  const positive = v => typeof v==='number' && Number.isFinite(v) && v>0;
  const canonical = value => JSON.stringify(value, Object.keys(value).sort());
  const fittedMetric='reference_medium_duration_dps', fittedVersion=1;
  function decode(index) {
    if(index.encoding==null) return index; // Existing banks remain usable during preparation.
    if(index.encoding!=='metric-palettes-v1') throw Error('Unsupported catalogue encoding. Reload the app.');
    for(const entry of index.ships) {
      if(!entry.metric_columns) continue;
      const keys=entry.metric_columns, values=entry.metric_values;
      if(values.length!==keys.length) throw Error('The ready-made builds could not be read. Prepare them again.');
      for(const row of entry.candidates) {
        if(!Array.isArray(row.metrics) || row.metrics.length!==keys.length || row.metrics.some((v,i)=>!Number.isInteger(v) || v<0 || v>=values[i].length))
          throw Error('The ready-made builds could not be read. Prepare them again.');
        row.metrics={...entry.metric_defaults,...Object.fromEntries(keys.map((key,i)=>[key,values[i][row.metrics[i]]]))};
      }
      delete entry.metric_defaults; delete entry.metric_columns; delete entry.metric_values;
    }
    delete index.encoding;
    return index;
  }
  function utility(m,key) {
    const [metric,scale]=priorities[key], value=m[metric];
    if(value==null || value<0) return 0;
    return key==='handling' ? value : key==='stealth' ? scale/(scale+value) : value/(scale+value);
  }
  function score(m,goal,weights={}) {
    if(goal==='fitted_combat') return m[fittedMetric] || 0;
    const d=m.reference_duration_dps || 0, s=m.signature ?? Infinity;
    if(goal==='custom') return Object.entries(weights).reduce((n,[k,w])=>n+(w ? w/100*utility(m,k):0),0);
    if(goal==='damage') return m.reference_sustained_dps || 0;
    if(goal==='burst') return m.reference_burst_dps || 0;
    if(goal==='alpha') return m.reference_alpha || 0;
    if(goal==='stealth') return -s;
    if(goal==='shields') return m.shield_hp;
    if(goal==='shield_regen') return m.shield_regen;
    if(goal==='handling') return m.maneuverability_score || 0;
    if(goal==='speed' || goal==='scm_speed') return m[goal==='speed'?'max_speed':'scm_speed'] || 0;
    if(goal==='cargo') return m.cargo_scu;
    if(goal==='pvp') return .75*(m.maneuverability_score || 0)+.20*(d/(d+1500))+.05*(m.shield_hp/(m.shield_hp+5000));
    if(goal==='pve') return .7*d/1000+.25*m.shield_hp/10000+.05*(m.maneuverability_score || 0);
    return d/(1+s/10000);
  }
  function meets(m,s) {
    const dps=m[s.damageMetric || 'reference_duration_dps'];
    return m.shield_hp>=s.min_shield && (!s.min_dps || dps!=null && dps>=s.min_dps)
      && (m.pitch || 0)>=s.min_pitch && (m.yaw || 0)>=s.min_yaw
      && (!s.min_range || m.minimum_weapon_range!=null && m.minimum_weapon_range>=s.min_range)
      && (!s.min_velocity || m.minimum_projectile_speed!=null && m.minimum_projectile_speed>=s.min_velocity)
      && (s.max_em==null || m.em!=null && m.em<=s.max_em) && (s.max_ir==null || m.ir!=null && m.ir<=s.max_ir);
  }
  function dominates(a,b) {
    const vector=m=>[m.reference_duration_dps || 0,-(m.em ?? Infinity),-(m.ir ?? Infinity),m.shield_hp];
    const x=vector(a),y=vector(b);
    return x.every((v,i)=>v>=y[i]) && x.some((v,i)=>v>y[i]);
  }
  function settings(index,body) {
    if(!['ship','class'].includes(body.scope) || !index.objectives.some(g=>g.id===body.goal)) throw Error('Unknown search scope or objective');
    const s={...defaults,...body.search}, weights=s.weights;
    const nonnegative=v=>typeof v==='number' && Number.isFinite(v) && v>=0;
    if(!weights || Array.isArray(weights) || !Object.keys(weights).length || Object.entries(weights).some(([k,v])=>!priorities[k] || !nonnegative(v) || v>100)
      || Math.abs(Object.values(weights).reduce((a,b)=>a+b,0)-100)>1e-6) throw Error('Priority percentages must total 100');
    for(const k of ['duration','damage_floor','min_shield','min_dps','min_pitch','min_yaw','min_range','min_velocity']) if(!nonnegative(s[k])) throw Error(k+' must be finite and nonnegative');
    if(s.duration<1 || s.duration>3600 || s.damage_floor>1 || !Number.isInteger(s.limit) || s.limit<1 || s.limit>50) throw Error('Invalid duration, damage floor or result limit');
    for(const k of ['max_em','max_ir']) if(s[k]!=null && !nonnegative(s[k])) throw Error(k+' must be finite and nonnegative');
    for(const k of ['max_usd','max_auec','min_cargo']) if(body[k]!=null && !nonnegative(body[k])) throw Error('Budgets and minimum cargo must be finite and nonnegative');
    for(const k of ['include_variants','include_unknown_prices','require_ingame']) if(body[k]!=null && typeof body[k]!=='boolean') throw Error(k+' must be a boolean');
    for(const k of ['full_flight_power','allow_scatterguns']) if(typeof s[k]!=='boolean') throw Error(k+' must be a boolean');
    if(!['best','shop','stock'].includes(s.equipment_mode)) throw Error('Unknown equipment mode');
    if(body.hangar && !index.hangars.includes(body.hangar)) throw Error('Unknown hangar size');
    if(body.ship_size && !index.size_bands[body.ship_size]) throw Error('Unknown ship size band');
    if(body.scope==='class' && body.max_crew!=null && (!Number.isInteger(body.max_crew) || body.max_crew<1)) throw Error('Crew limit must be a positive integer');
    if(body.revision && body.revision!==index.data.revision || body.model_version && body.model_version!==index.model_version) throw Error('Build catalogue version differs. Reload before ranking.');
    if(['locks','seed_swaps','mounts'].some(k=>s[k] && Object.keys(s[k]).length)) throw Error('To search from these applied parts, locks or mounts, choose Open on my computer and run Find upgrades in the calculation preview.');
    if(!['cargo','catalogue'].includes(body.goal) && (s.duration!==index.conditions.duration || s.full_flight_power!==index.conditions.full_flight_power || s.allow_scatterguns!==index.conditions.allow_scatterguns))
      throw Error('Saved candidates use 120 seconds, full flight power and no scatterguns. Select a custom local search in the local workbench for other conditions.');
    if(['cargo','catalogue'].includes(body.goal) && (['min_shield','min_dps','min_pitch','min_yaw','min_range','min_velocity'].some(k=>s[k]) || s.max_em!=null || s.max_ir!=null)) throw Error('Cargo capacity compares stock cargo grids. Use My priorities to combine cargo with combat constraints.');
    if(s.equipment_mode==='shop' && body.goal!=='cargo' && !index.equipment_downloaded_at) throw Error('Refresh component shops before choosing shop-listed upgrades');
    const combat=!['cargo','catalogue'].includes(body.goal) && (body.activity==='combat' || ['damage','burst','alpha','pve','pvp','balanced','fitted_combat'].includes(body.goal) || body.goal==='custom' && weights.firepower>0);
    if(body.goal==='fitted_combat') s.damageMetric=fittedMetric;
    else if(combat) s.min_dps=Math.max(s.min_dps,1e-9);
    s.uses_combat=combat || body.goal==='stealth' || s.min_dps>0 || s.min_range>0 || s.min_velocity>0;
    return s;
  }
  function marketExclusion(record,body,hangars) {
    for(const currency of ['usd','auec']) {
      const ceiling=body['max_'+currency];
      if(ceiling==null) continue;
      if(!positive(record[currency])) {if(body.include_unknown_prices) continue; return 'No recorded '+currency.toUpperCase()+' price';}
      if(record[currency]>ceiling) return 'Over the '+currency.toUpperCase()+' budget';
    }
    if(body.require_ingame && !record.in_game_listing) return 'No recorded in-game shop listing';
    if(body.hangar && !hangars.includes(record.hangar)) return 'Hangar fit is not known';
    if(body.hangar && hangars.indexOf(record.hangar)>hangars.indexOf(body.hangar)) return 'Requires a larger hangar';
    return null;
  }
  const fightVersion=4;
  const combatKey=f=>f.opponent+'/'+Math.min(2,(f.people || 1)-1)+(f.solo && f.people>1?'+solo':'');
  function rank(index,body,explainEmpty=true,discovery=false) {
    if(body.scope==='ship' && (body.upgrade || body.combat) && ['pvp','pve'].includes(body.goal)) {
      const {combat,...request}=body;
      body={...request,goal:'fitted_combat',people:combat?.people ?? 1};
    }
    const fitted=body.goal==='fitted_combat', people=body.people ?? 1;
    if(fitted && index.fitted_reference?.version!==fittedVersion) throw Error('Prepare new builds to compare fitted gun damage.');
    if(fitted && (!Number.isInteger(people) || people<1)) throw Error('People aboard must be an integer including the pilot.');
    if(fitted && (body.search?.duration ?? index.fitted_reference.duration)!==index.fitted_reference.duration) throw Error('Fitted gun damage uses a shared 120-second window.');
    const s=settings(index,body), goal=body.goal, skipped=[], searches=[], results=[];
    const shieldOwner=body.scope==='ship' && body.upgrade && ['shields','shield_regen'].includes(goal);
    let shieldCoverage=shieldOwner ? (index.shield_choices_version===1?'broader':'legacy') : null;
    const fittedKey=fitted && s.equipment_mode+':'+Math.min(3,people);
    let entries=index.ships;
    const activity=body.role_first && !discovery ? index.activities?.[body.activity]:null;
    if(body.role_first && !discovery && !activity) throw Error('Unknown activity');
    if(body.scope==='ship') {entries=entries.filter(e=>e.ship.id===body.ship); if(!entries.length) throw Error('Exact ship is absent from this catalogue');}
    else entries=entries.filter(e=>(!body.role || (e.ship.role || '').toLowerCase()===body.role.toLowerCase()) && (body.max_crew==null || typeof e.ship.crew==='number' && e.ship.crew<=body.max_crew)
      && (!activity || activity.roles.includes(e.ship.role) || activity.qualify && e.ship.profile?.[activity.qualify]===true));
    const considered=entries.length; let eligible=0, priceExclusions=0;
    for(const entry of entries) {
      const ship=entry.ship, market=index.market.ships[ship.id.toLowerCase()] || {};
      let reason=body.ship_size && !index.size_bands[body.ship_size].includes(ship.size) ? ship.size==null?'Ship size unknown':'Outside selected ship size band' : null;
      reason ||= discovery && Object.hasOwn(entry,'discovery_exclusion') ? entry.discovery_exclusion :
        body.scope==='class' ? entry.roster_exclusions[body.include_variants?1:0] : null;
      if(!reason && s.uses_combat) reason=entry.combat_hold;
      if(!reason && body.scope==='class' && entry.quantum_drive===false) reason='Needs a carrier ship: no fitted quantum drive';
      if(!reason && !discovery) {reason=marketExclusion(market,body,index.hangars); if(reason?.startsWith('No recorded ') && reason.endsWith(' price')) priceExclusions++;}
      if(!reason && (body.activity==='hauling' || goal==='cargo') && !positive(ship.cargo)) reason='Hauling requires positive known cargo-grid capacity';
      if(!reason && body.min_cargo && (ship.cargo==null || ship.cargo<body.min_cargo)) reason=ship.cargo==null?'Cargo capacity unknown':'Cargo capacity is below your minimum';
      if(reason) {skipped.push({ship:ship.id,name:ship.name,reason}); continue;}
      eligible++;
      let selected, missingOwnerSignature;
      if(goal==='catalogue' && body.activity==='stealth') {
        const quiet=index.stealth?.ships[ship.id];
        if(!quiet?.ranges_m) {
          skipped.push({ship:ship.id,name:ship.name,reason:quiet?.reason || 'Stealth fit unavailable'});
          continue;
        }
        selected=[{id:'stealth',quiet,metrics:{em:quiet.em,ir:quiet.ir},score:-quiet.ranges_m.reduce((sum,r)=>sum+r,0)/3}];
      }
      else if(goal==='catalogue') selected=entry.facts?[{id:'facts',metrics:entry.facts.metrics,score:0}]:[];
      else if(goal==='cargo') selected=entry.cargo?[{id:'cargo',metrics:entry.cargo.metrics,score:entry.cargo.metrics.cargo_scu}]:[];
      else {
        const required={handling:'maneuverability_score',pvp:'maneuverability_score',speed:'max_speed',scm_speed:'scm_speed',stealth:'signature',balanced:'signature'}[goal];
        const listed=c=>s.equipment_mode!=='shop' || !index.component_prices || (c.changed_items || []).every(id=>index.component_prices[id]?.length);
        const isolated=shieldCoverage==='broader' && goal==='shields' && !s.min_dps && !s.min_pitch && !s.min_yaw &&
          !s.min_range && !s.min_velocity && s.max_em==null && s.max_ir==null &&
          entry.candidates.some(c=>c.shield_choices?.includes(s.equipment_mode) && c.metrics.shield_hp>=s.min_shield && listed(c));
        if(isolated) shieldCoverage='isolated';
        let feasible=entry.candidates.filter(c=>(!isolated || c.shield_choices?.includes(s.equipment_mode)) &&
          (fitted ? c.fitted?.[fittedKey] && positive(c.metrics[fittedMetric]) : c.modes.includes(s.equipment_mode))
          && !c.scatterguns && meets(c.metrics,s)
          && listed(c)
          && (goal!=='custom' || Object.entries(s.weights).every(([k,w])=>!w || c.metrics[priorities[k][0]]!=null))
          && (!required || c.metrics[required]!=null && (goal!=='handling' || c.metrics.yaw!=null))
          && (!['damage','burst','alpha','pve','pvp','balanced','stealth'].includes(goal) || c.metrics.reference_duration_dps!=null));
        if(!feasible.length && body.scope==='ship' && body.upgrade &&
          (['stealth','balanced'].includes(goal) || goal==='custom' && s.weights.stealth)) {
          const measured=entry.candidates.filter(c=>c.modes.includes(s.equipment_mode) && !c.scatterguns && listed(c) && meets(c.metrics,s));
          if(measured.length && measured.every(c=>c.metrics.signature==null)) {
            missingOwnerSignature=measured.some(c=>c.metrics.em!=null && c.metrics.ir!=null)
              ? 'The signature proxy needs hull cross-section on all three axes. A passive estimate may be available in Finder.'
              : 'The signature proxy needs modeled EM and IR. At least one emission input is missing.';
          }
        }
        const bestDamage=Math.max(0,...feasible.map(c=>c.metrics.reference_duration_dps || 0));
        if(['stealth','balanced'].includes(goal)) feasible=feasible.filter(c=>c.metrics.reference_duration_dps>=s.damage_floor*bestDamage-1e-8);
        const ranked=feasible.map(c=>({...c,score:score(c.metrics,goal,s.weights),
          ...(fitted?{fitted_combat:{...c.fitted[fittedKey],people}}:{})}))
          .sort((a,b)=>b.score-a.score || (fitted?0:(b.metrics.reference_duration_dps || 0)-(a.metrics.reference_duration_dps || 0)));
        const seen=new Set(); selected=[];
        for(const candidate of ranked) {
          if(body.upgrade && body.scope==='ship' && !isolated && Math.abs(candidate.score-ranked[0].score)>1e-8) break;
          if(!body.upgrade && seen.has(candidate.metric_key)) continue;
          seen.add(candidate.metric_key);
          candidate.nondominated_in_searched_candidates=!feasible.some(c=>dominates(c.metrics,candidate.metrics));
          if(goal==='custom') candidate.priority_scores=Object.fromEntries(Object.entries(s.weights).filter(([,w])=>w).map(([k])=>[k,utility(candidate.metrics,k)*100]));
          selected.push(candidate); if(!body.upgrade && selected.length===(body.scope==='ship'?s.limit:1)) break;
        }
        searches.push({ship:ship.id,algorithm:'Browser ranking of precomputed candidates',evaluations:0,candidates:entry.candidates.length,globally_optimal:false,
          ...(body.scope==='ship' && body.upgrade && ['stealth','balanced'].includes(goal) ? {
            best_feasible_reference_duration_dps_found:bestDamage,reference_duration_dps_floor:s.damage_floor*bestDamage}: {})});
      }
      if(!selected.length) skipped.push({ship:ship.id,name:ship.name,reason:missingOwnerSignature || (fitted && entry.fitted_errors?.[fittedKey]) || (s.min_dps>0 && entry.combat_unavailable) || entry.errors[s.equipment_mode] || 'No precomputed fit meets these limits. A custom local search may find other builds.'});
      for(const c of selected) results.push({...c,ship,market,file:entry.file,budget_unknown:['usd','auec'].filter(k=>body['max_'+k]!=null && !positive(market[k])).map(k=>k.toUpperCase())});
    }
    if(discovery) return {ordered:results};
    results.sort((a,b)=>b.score-a.score || (body.guided ? (a.ship.id>b.ship.id)-(a.ship.id<b.ship.id) : 0));
    const currency=body.max_usd!=null?'usd':'auec';
    if(!body.guided && goal==='catalogue' && body.activity!=='stealth')
      results.sort((a,b)=>(a.market[currency] || Infinity)-(b.market[currency] || Infinity));
    const selected=goal==='catalogue' || body.guided ? results.slice(0,Math.min(5,s.limit)) :
      body.upgrade && body.scope==='ship'?results:results.slice(0,s.limit);
    let carrier;
    if(body.role_first && !selected.length && explainEmpty) {
      const carrierExcluded=skipped.find(r=>{
        const price=index.market.ships[r.ship.toLowerCase()]?.[currency];
        return r.reason.startsWith('Needs a carrier') && body[`max_${currency}`]!=null && positive(price) && price<=body[`max_${currency}`];
      });
      if(carrierExcluded) carrier={name:carrierExcluded.name,price:index.market.ships[carrierExcluded.ship.toLowerCase()][currency]};
    }
    return {scope:body.scope,goal,results:selected,baseline:null,request:body,ships_considered:considered,ships_eligible:eligible,
      ...(fitted?{fitted_reference:index.fitted_reference}:{}),
      ...(body.role_first || body.guided?{remaining:results.slice(selected.length),ordered:results}:{}),
      ships_qualified:results.length,carrier,skipped,searches,market_downloaded_at:index.market.downloaded_at,data:index.data,
      price_coverage:{excluded_for_missing_budget_price:priceExclusions,returned_with_unknown_budget_price:selected.filter(r=>r.budget_unknown.length).length},globally_optimal:goal==='cargo'?null:false,
      precomputed:{generation:index.generation,created_at:index.created_at,scope:index.scope,
        ...(shieldCoverage?{shield_choices:shieldCoverage}:{})}};
  }
  function hydrate(index,report,details) {
    const clone=v=>JSON.parse(JSON.stringify(v));
    report.results=report.results.map(row=>{
      const detail=details[row.ship.id];
      if(row.id!=='facts' && (detail?.generation!==index.generation || detail?.ship!==row.ship.id)) throw Error('Build detail belongs to another catalogue');
      const source=row.id==='facts'?index.ships.find(e=>e.ship.id===row.ship.id).facts:row.id==='cargo'?detail.cargo:detail.builds[row.id];
      if(!source || canonical(source.metrics)!==canonical(row.metrics)) throw Error('Build detail does not match the ranking index');
      const build=clone(source);
      reprice(index,build);
      Object.assign(build,{data:index.data,market:row.market,score:row.score,ship:{...build.ship,size:row.ship.size},budget_unknown:row.budget_unknown});
      for(const key of ['priority_scores','nondominated_in_searched_candidates','alternative','fitted_combat']) if(row[key]!=null) build[key]=row[key];
      if(!['cargo','facts'].includes(row.id)) {
        const sourceBaseline=row.fitted_combat?detail.builds[row.fitted_combat.baseline_id]:detail.baseline;
        const baseline=sourceBaseline ? {...clone(sourceBaseline),data:index.data}:null;
        build.stock_comparison={result:baseline,unavailable_reason:detail.baseline_error};
        if(report.scope==='ship') report.baseline=baseline;
      }
      const leaders=Object.keys(row.priority_scores || {}).sort((a,b)=>row.priority_scores[b]*report.request.search.weights[b]-row.priority_scores[a]*report.request.search.weights[a]);
      const unknowns=['Required crew and solo practicality are unknown. Rated crew capacity is not a minimum crew requirement.'];
      if(build.kind!=='ship') unknowns.push('Damage assumes every projectile/pellet hits; scatterguns benefit from this assumption.',
        'Shield capacity and regeneration are separate trade-offs; recovery during incoming fire is unverified.',
        'Handling is a source rating, not a power-dependent flight prediction. Hull/armor health is not effective survivability.',
        (build.fight_ports?'The selected gun stations contribute to firepower.':'Only verified pilot guns contribute to firepower.')+' Missile single-shot damage and carried payload are shown separately.');
      if(row.budget_unknown.length) unknowns.push('Budget cannot be checked: no recorded '+row.budget_unknown.join(' / ')+' purchase price.');
      const catalogueReason=report.request.guided ? 'Catalogue eligibility uses recorded roles and ship facts. Activity performance is unmodeled.' :
        'Matched by game role and listed by purchase price; activity performance is not modeled.';
      build.explanation={reason:report.goal==='catalogue'?catalogueReason:build.kind==='ship'?'Cargo-grid capacity is the selected measure; loading time and hauling profit are unknown.':leaders.length?'Largest preference contributions: '+leaders.slice(0,2).join(', ')+'.':'Ranked by your selected objective and constraints.',
        activity:report.request.activity || 'custom',crew:{rated_capacity:row.ship.crew,required:null,solo_practicality:'unknown'},
        acquisition:build.shopping?.total==null?'Changed-part costs incomplete.':`Reported changed-part subtotal: ${build.shopping.total.toLocaleString('en-US')} aUEC.`,
        operating_assumptions:'SCM, undamaged, '+(build.fight_ports?'selected gun stations':'pilot guns only')+', all hits; '+(report.request.search.full_flight_power?'full flight-controller pips required by this search.':'power-dependent flight unmodeled.'),unknowns};
      return build;
    });
    if(report.request.upgrade && report.results.length && report.goal!=='cargo') {
      const best=report.results[0], costs=r=>r.shopping?.total ?? Infinity;
      const shieldMetric={shields:'shield_regen',shield_regen:'shield_hp'}[report.goal];
      const ties=shieldMetric ? report.results.filter(r=>Math.abs(r.score-best.score)<=1e-8) : report.results;
      const fewerChanges=r=>Object.keys(r.swaps || {}).length;
      const lowest=ties.reduce((a,b)=>costs(a)<costs(b) || costs(a)===costs(b) && fewerChanges(a)<=fewerChanges(b)?a:b);
      const baseline=best.combat_outcome?.baseline_score ?? (report.baseline?.feasible?score(report.baseline.metrics,report.goal,report.request.search.weights):null);
      const improves=baseline==null || best.score>baseline+(best.combat_outcome?1e-10:1e-8);
      const mixed=['custom','balanced','pve','pvp'].includes(report.goal);
      if(Number.isFinite(costs(lowest))) {
        lowest.upgrade_offer=improves?(mixed?'Lowest complete parts cost found at this score':'Lowest complete parts cost found for this benefit'):
          costs(lowest)===0?'No gain over stock found for this goal':'Meets the search requirements with no gain in this goal';
        const candidates=report.results;
        report.results=[lowest];
        const limit=report.request.search.limit ?? defaults.limit;
        if(shieldMetric && improves && limit>1) {
          const extra=ties.filter(r=>Number.isFinite(costs(r)) && r.metrics[shieldMetric]>lowest.metrics[shieldMetric]+1e-8)
            .sort((a,b)=>b.metrics[shieldMetric]-a.metrics[shieldMetric] || costs(a)-costs(b) || fewerChanges(a)-fewerChanges(b))[0];
          if(extra) {
            extra.upgrade_offer=report.goal==='shields'?'Same shield strength, faster recharge':'Same shield recharge, more shield strength';
            report.results.push(extra);
          }
          const step=baseline!=null && candidates.filter(r=>costs(r)<costs(lowest) && r.score>baseline+1e-8 && r.score<best.score-1e-8)
            .sort((a,b)=>b.score-a.score || costs(a)-costs(b) || fewerChanges(a)-fewerChanges(b))[0];
          if(step && report.results.length<limit) {
            step.upgrade_offer='Lower-cost shield improvement';
            report.results.push(step);
          }
        } else if(!shieldMetric && !best.combat_outcome && improves && best!==lowest && canonical(best.metrics)!==canonical(lowest.metrics)) {
          best.upgrade_offer=mixed?'Optional extras at the same score':'Optional extras for the same main benefit';
          report.results.push(best);
        }
      } else report.results=[lowest];
      for(const build of report.results) {
        build.upgrade_improves_stock=improves;
        if(Number.isFinite(baseline)) build.upgrade_baseline_score=baseline;
      }
    }
    return report;
  }
  function replay(index,detail,spec) {
    if(spec.revision!==index.data.revision || spec.model_version!==index.model_version) throw Error('Shared build needs its original snapshot and model.');
    if(detail.generation!==index.generation || detail.ship!==spec.ship) throw Error('Shared ship is absent from this catalogue.');
    const found=Object.values(detail.builds).find(b=>b.scenario.duration_seconds===spec.duration && canonical(b.equipment)===canonical(spec.equipment)
      && canonical(b.power.allocation)===canonical(spec.pips) && canonical(b.mounts || {})===canonical(spec.mounts || {}) && JSON.stringify(b.fight_ports)===JSON.stringify(spec.fight_ports));
    if(!found) throw Error('This exact edited build is not precomputed. Open it in the local workbench with the same snapshot and model.');
    const build=reprice(index,{...JSON.parse(JSON.stringify(found)),data:index.data});
    if(spec.combat) {
      const row=index.ships.find(e=>e.ship.id===spec.ship)?.candidates.find(c=>detail.builds[c.id]===found);
      const outcome=row?.combat?.[combatKey(spec.combat)];
      if(outcome?.version===fightVersion) build.combat_outcome={...outcome,...spec.combat};
    }
    return build;
  }
  function reprice(index,build,partIds=null) {
    if(!index.component_prices) return build;
    const UI=typeof ShipUI!=='undefined' ? ShipUI : require('./ship-ui.js');
    const needed=UI.partsToBuy(build);
    const groups=new Map();
    for(const row of build.loadout || []) {
      const offers=index.component_prices[row.id] || [];
      if(!partIds || partIds.includes(row.id)) row.purchase={status:!row.changed?'stock':offers.length?'listed':'unknown',offers};
      if(needed.has(row.id) && !groups.has(row.id)) {
        const prices=offers.filter(UI.usableQuote).map(o=>o.price);
        groups.set(row.id,{id:row.id,name:row.name,quantity:needed.get(row.id),offers,unit_price:prices.length?Math.min(...prices):null});
      }
      if(groups.has(row.id) && row.component_class) groups.get(row.id).component_class=row.component_class;
    }
    const items=[...groups.values()].map(r=>({...r,subtotal:r.unit_price==null?null:r.unit_price*r.quantity}));
    const complete=items.every(r=>r.subtotal!=null), known=items.reduce((n,r)=>n+(r.subtotal || 0),0);
    build.shopping={items,known_subtotal:known,total:complete?known:null,complete,currency:'aUEC',basis:'Reported NPC prices; excludes ship, travel, tax and live availability.'};
    const patch=value=>String(value ?? '').match(/^(\d+)\.(\d+)\.(\d+)(?=$|[-. ])/)?.slice(1).map(Number);
    const active=patch(index.data?.game_version);
    if(active && items.length) {
      const activeName=active.join('.');
      const earlier=value=>{
        if(!value) return false;
        const firstDifference=value.findIndex((n,i)=>n!==active[i]);
        return firstDifference!==-1 && value[firstDifference]<active[firstDifference];
      };
      let total=0, older=false, other=false;
      for(const row of items) {
        const offers=row.offers.filter(UI.usableQuote);
        const matching=Math.min(...offers.filter(o=>patch(o.game_version)?.join('.')===activeName).map(o=>o.price));
        if(!Number.isFinite(matching)) total=null;
        else if(total!=null) total+=matching*row.quantity;
        if(row.unit_price!=null && row.unit_price<matching) {
          if(offers.some(o=>o.price===row.unit_price && earlier(patch(o.game_version)))) older=true;
          else other=true;
        }
      }
      build.shopping.quote_patch={active_patch:activeName,matching_patch_total:total,needs_earlier_patch:older,needs_other_patch:other};
    }
    build.equipment_source=index.equipment_source;
    return build;
  }
  return {decode,priorities,utility,score,meets,dominates,rank,hydrate,replay,reprice};
})();
if(typeof module!=='undefined') module.exports=BuildRanking;
