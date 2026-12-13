'use strict';
/* Assess standard equipment once and keep market filters separate from job rankings. */
const SessionPicks = (() => {
  const Ranking = typeof BuildRanking !== 'undefined' ? BuildRanking : require('./ranking.js');
  // The question's own words; Rescue keeps its activity name.
  const CHOICES = [
    ['combat','Fighting other ships','fighter'], ['ground','Missions on the ground','ground'], ['hauling','Moving cargo','hauler'],
    ['mining','Mining','mining'], ['salvage','Salvaging wrecks','salvage'], ['exploration','Wandering and living aboard','explorer'],
    ['racing','Racing',null], ['general','A bit of everything','capital'], ['medical','Rescue',null],
    ['stealth','Stealth',null],
  ];
  const QUESTIONS = {
    who: ['Who plays with you?', [['alone','On my own'],['friend','One friend'],['group','A regular group of three or more']]],
    solo: ['When your friends are offline, should this ship still be useful to you alone?', [['yes','Yes'],['no','No']]],
    activities: ['What do you want to do with your ship?', CHOICES.map(([id,label])=>[id,label])],
    focus: ['One ship for everything, or the best tool for one job?', [['everything','One ship for everything'],['one_job','The best tool for one job']]],
    companion: ['What would you like to carry aboard?', [
      ['small_vehicle','Small ground vehicle / hoverbike'], ['medium_vehicle','Medium ground vehicle'], ['large_vehicle','Large ground vehicle'],
      ['snub','Small snub craft'], ['small_fighter','Small fighter'], ['medium_fighter','Medium fighter / utility ship'], ['larger_ship','Larger fighter / utility ship'],
    ]],
  };
  const LIMIT = 3;
  const CRATES = [1,2,4,8,16,24,32];
  const MAKERS = ['Consolidated Outland','Aegis','Anvil','Aopoa','Argo','Banu','C.O.','Crusader','Drake','Esperia','Gatac','Greycat',"Grey's",'Kruger','Mirai','MISC','Origin','RSI','Tumbril'];
  const WORDS = ['no','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve'];
  const TIMES = {1:'once',2:'twice'};

  const number = value => Number(value).toLocaleString('en-US',{maximumFractionDigits:0});
  const count = n => WORDS[n] ?? number(n);
  const capital = text => text[0].toUpperCase()+text.slice(1);
  const plural = (n, one, many) => `${n===1?'one':count(n)} ${n===1?one:many}`;
  const join = items => items.length<2 ? items.join('') : items.slice(0,-1).join(', ')+' and '+items.at(-1);
  const INDUSTRIAL = ['mining','salvage'];

  function shortName(name='') {
    const prefix = maker(name);
    return prefix ? name.slice(prefix.length+1) : name;
  }
  function maker(name='') {return MAKERS.find(m => name.startsWith(m+' ')) || '';}
  function normal(answers={}) {
    const pick = (value, allowed) => allowed.includes(value) ? value : null;
    const selected = [...new Set(Array.isArray(answers.activities) ? answers.activities : [])]
      .filter(id => CHOICES.some(([choice]) => choice===id));
    const jobs = selected.filter(id=>id!=='stealth').slice(0,2);
    const activities = selected.filter(id=>id==='stealth' || jobs.includes(id));
    const carry = Array.isArray(answers.companion) ? answers.companion : [answers.companion];
    const companion = [...new Set(carry)].filter(id=>QUESTIONS.companion[1].some(([choice])=>choice===id));
    const who = pick(answers.who,['alone','friend','group']);
    return {who, ...(who && who!=='alone' && answers.jobs==='passengers'?{jobs:'passengers'}:{}), ...(who==='group' && Number.isInteger(answers.people) && answers.people>=3 ? {people:answers.people}:{}),
      solo: who && who!=='alone' ? pick(answers.solo,['yes','no']) : null,
      activities, focus: pick(answers.focus,['everything','one_job']),
      ...(activities.includes('hauling') && answers.load>0 ? {load:Number(answers.load)}:{}),
      ...(activities.includes('hauling') && CRATES.includes(answers.crate)?{crate:answers.crate}:{}),
      ...(activities.includes('exploration') && answers.overnight ? {overnight:true}:{}),
      ...(activities.some(k=>INDUSTRIAL.includes(k)) && answers.pilotOnly ? {pilotOnly:true}:{}),
      ...(activities.includes(answers.rankBy)?{rankBy:answers.rankBy}:{}),companion};
  }
  const hasPreference = a => !!(a.activities.length || a.who || a.companion.length);
  const friends = a => a.who==='friend' ? 1 : a.who==='group' ? (a.people || 3)-1 : 0;
  const profile = row => row.ship.profile || {};
  const pilotTool = (p,job) => job==='mining' ? p.pilot_mines : p.pilot_salvages;
  function jobs(row, activity) {
    const p=profile(row);
    if(activity==='combat') return row.combat_fit?.fitted_combat.gunners || 0;
    if(activity==='hauling') return p.cargo>0 && (p.loading || p.tractor || p.outside_racks || p.vehicle) ? 1:0;
    if(activity==='medical' || activity==='ground') return p.medical || row.activity_craft?.medical || p.vehicle ? 1:0;
    if(activity==='general') return Math.max(p.jobs?.gun || 0,jobs(row,'hauling'));
    return p.jobs?.[activity] || 0;
  }
  function request(base, activity, index, people) {
    const goal=index.activities[activity].goal;
    return {revision:base.revision,model_version:base.model_version,scope:'class',guided:true,role_first:true,activity,goal,
      ...(activity==='combat'?{people}:{}),
      search:{equipment_mode:'stock',duration:120,full_flight_power:true,allow_scatterguns:false}};
  }
  const SORTS={combat:'Armed output',stealth:'Quiet approach',hauling:'Cargo capacity',
    mining:'Mining access',salvage:'Salvage access',exploration:'Living aboard and range',
    ground:'Ground support',medical:'Medical facilities',racing:'Rated top speed',
    general:'Everyday uses',carry:'Carrying capacity'};
  function orderNote(report) {
    const rule=jobOrder(report);
    if(!report.session.companion.length || !report.ships_qualified) return rule;
    const rows=report.results.concat(report.remaining);
    const groups=['confirmed','likely','possible'].flatMap(tier=>{
      const count=rows.filter(row=>row.carry_confidence===tier).length;
      return count ? [count+' '+tier] : [];
    });
    return groups.join(' · ')+'. '+(groups.length>1?'Fit confidence comes first. ':'')+rule;
  }
  function jobOrder({rank_by:job,session:a,fitted_reference:reference}) {
    switch(job) {
      case 'combat': return 'Highest gun damage over '+reference.duration+' seconds against '+reference.target.name+' armor, with up to two gunners. Assumes all hits and shields down.';
      case 'stealth': return 'Shortest estimated passive contact range against a Military Grade A S2 radar. Guns are off.'+
        (a.activities.includes('combat') && a.focus!=='one_job'?' Choose a ship to open its armed setup on the same parts.':'');
      case 'hauling': return a.load ? 'Among ships that fit the load, a tractor beam and external racks take priority over extra capacity.'
        : 'Largest cargo grid first. A tractor beam and external racks break ties.';
      case 'mining': case 'salvage': return 'Onboard tools first, then '+(friends(a)?'more working stations':'direct pilot control')+
        '. Shorter claim time breaks ties. Material yield is unknown.';
      case 'exploration': return 'Bunks for everyone come first, then nominal range on a full quantum tank.';
      case 'racing': return 'Highest rated flight speed first. Course times are unknown.';
      case 'ground': return 'Onboard medical support first, then ground deployment, vehicle space, cargo and shorter claim time.';
      case 'medical': return 'More treatment beds first, then medical range and shorter claim time. Carried medical rovers follow onboard treatment.';
      case 'carry': return a.companion.length>1 ? 'Shorter claim times lead within each evidence group.' :
        'More recorded examples lead, then shorter claim times.';
      case 'general': return 'Each everyday use counts once. Pilot guns, cargo, vehicle space and medical support count equally. Bunks and claim time break ties.';
    }
  }
  const capabilityCount=p=>[p.pilot_guns>0,p.cargo>0,!!p.vehicle,!!p.medical].filter(Boolean).length;

  // Every key depends only on the job and this exact candidate. Higher is better.
  function measure(row, job, a) {
    const p=profile(row), aboard=1+friends(a);
    const claim=Number.isFinite(p.claim?.minutes)?-Math.round(p.claim.minutes):-Infinity;
    const beds=p.medical?.beds || 0;
    switch(job) {
      case 'combat': return [Math.round(row.combat_fit.score*row.duration)];
      case 'stealth': return [-Math.round(row.quiet.ranges_m[1])];
      case 'hauling': {
        const access=[Number(!!p.tractor),Number(!!p.outside_racks)];
        return a.load ? [...access,row.usable_scu] : [row.usable_scu,...access];
      }
      case 'mining': case 'salvage':
        return [Number(!row.activity_craft?.[job]),friends(a)?jobs(row,job):Number(!!pilotTool(p,job)),claim];
      case 'exploration': return [Number(p.bunks>=aboard),Math.round(p.quantum_range_km/1e6)];
      case 'racing': return [Math.round(row.race_speed)];
      case 'medical': return [beds,p.medical?.reach_km || 0,claim];
      case 'ground': return [Number(!!beds),Number(!!p.deploys),Number(!!p.vehicle),Number(p.cargo>0),claim];
      case 'carry': return [row.carry_match.length,claim];
      case 'general': return [capabilityCount(p),Number(p.bunks>=aboard),claim];
    }
  }
  function compareKeys(a,b) {
    for(let i=0;i<a.length;i++) if(a[i]!==b[i]) return a[i]>b[i]?-1:1;
    return 0;
  }
  function assess(entry, a, chosen, index, armed, pilot) {
    const ship=entry.ship, p=ship.profile || {}, crew=friends(a), aboard=1+crew;
    const carry=carryPlan(ship,a.companion);
    if(!carry) {
      const snub=a.companion.includes('small_fighter') && !matchCarry(ship,['small_fighter']).length &&
        matchCarry(ship,['snub']).length;
      return {reason:snub?'Snub fit recorded. Try “Small snub craft” in place of “Small fighter”.':
        'No recorded fit or sufficient clearance data for the requested load',unknown:true};
    }
    const row={id:'facts',ship,metrics:entry.facts?.metrics || {},budget_unknown:[],activities:chosen,...carry};
    if(entry.errors?.stock) row.stock_error=entry.errors.stock;
    const missing=chosen.filter(k=>INDUSTRIAL.includes(k) && !pilotTool(p,k) && !p.jobs?.[k]);
    if(chosen.includes('medical') && !p.medical) missing.push('medical');
    if(missing.length) {
      const plan=deploymentPlan(ship,a.companion,missing);
      if(plan) Object.assign(row,plan);
    }
    if(chosen.includes('combat')) {
      row.combat_fit=armed.get(ship.id);
      row.duration=index.fitted_reference.duration;
    }
    const places=Object.hasOwn(p,'crew_places') ? p.crew_places : p.travel_seats ?? p.seats ?? ship.crew;
    if(crew && (places==null || places<aboard))
      return {reason:p.crew_places_reason || (places==null?'Crew capacity unverified':'Too few verified places aboard'),unknown:places==null || !!p.crew_places_reason};
    const problems=[];
    for(const job of chosen) {
      const role=index.activities[job]?.roles?.includes(ship.role);
      switch(job) {
        case 'combat':
          if(!row.combat_fit) {
            const failure=entry.combat_hold || entry.fitted_errors?.['stock:'+Math.min(3,aboard)];
            const small=!crew && !entry.combat_hold && entry.candidates?.find(c=>c.modes.includes('stock')
              && c.metrics.reference_medium_duration_dps===0 && c.metrics.reference_small_duration_dps>0);
            problems.push(small ? 'Zero against medium armor. Standard parts deliver '+number(small.metrics.reference_small_duration_dps)+' DPS against small armor. Try a named target in the saved comparison.'
              : failure || 'No verified armed fit for this crew');
          }
          else if(a.solo==='yes' && !pilot.has(ship.id)) problems.push('No verified solo combat setup');
          break;
        case 'stealth': {
          const q=entry.stock_quiet;
          if(!q || !Number.isFinite(q.ranges_m?.[1]) || !q.swaps || Object.keys(q.swaps).length || q.pips?.weapons!==0)
            problems.push(q?.reason || 'Stock quiet mode unverified');
          else row.quiet=q;
          break;
        }
        case 'hauling':
          if(a.crate) row.crate=a.crate;
          row.usable_scu=a.crate ? p.crate_scu?.[a.crate] : p.cargo;
          if(!(p.cargo>0)) problems.push(p.cargo==null?'Cargo grid unknown':'No cargo grid');
          else if(row.usable_scu==null) problems.push('Crate dimensions unverified for this grid');
          else if(a.crate && row.usable_scu<(a.load || a.crate)) problems.push('No verified grid layout for this load in '+a.crate+' SCU crates');
          else if(a.load && p.cargo<a.load) problems.push('Too little cargo space for this load');
          break;
        case 'exploration':
          if(!(p.quantum_range_km>0)) problems.push('Travel range unknown');
          else if(!role && !p.bunks) problems.push('No verified living space or exploration role');
          if(a.overnight && !(p.bunks>=aboard)) problems.push('Too few verified bunks');
          break;
        case 'mining': case 'salvage':
          if(!pilotTool(p,job) && !p.jobs?.[job] && !row.activity_craft?.[job]) problems.push('No verified '+job+' equipment or deployable craft');
          else if((!crew || a.solo==='yes') && !pilotTool(p,job) && !row.activity_craft?.[job] && p['solo_'+job]!=='seat_change') problems.push('Solo '+job+' operation unverified');
          else if(a.pilotOnly && !pilotTool(p,job)) problems.push('Requires changing seats or deploying another craft');
          break;
        case 'ground':
          if(!(p.ground || p.deploys || p.vehicle || p.medical || (p.cargo>0 && !p.outside_racks))) problems.push('No recorded ground mission support');
          break;
        case 'medical':
          if(!p.medical && !row.activity_craft?.medical) problems.push('No verified medical facility or medical rover in this load');
          break;
        case 'racing':
          if(!role) problems.push('Outside the racing class');
          else {
            const speed=p.max_speed ?? row.metrics.max_speed ?? entry.candidates?.find(c=>c.modes.includes('stock'))?.metrics.max_speed;
            if(!(speed>0)) problems.push('Top speed unknown');
            else row.race_speed=speed;
          }
          break;
        case 'general':
          if(capabilityCount(p)<2 && !p.general && !role) problems.push('Too few verified everyday uses');
          break;
      }
    }
    if(crew && a.jobs!=='passengers' && Math.max(...chosen.map(k=>jobs(row,k)))<crew)
      problems.push(crew>2 && chosen.includes('combat')?'Crew coverage unverified beyond two gunners':'Too few verified simultaneous jobs for this crew');
    if(problems.length) return {reason:problems.join('. '),unknown:!!entry.combat_hold && chosen.includes('combat') || /unverified|unknown|missing|no verified|too few verified|unresolved|unavailable/i.test(problems.join(' '))};
    if(row.combat_fit) Object.assign(row,row.combat_fit);
    if(row.quiet || row.combat_fit) delete row.stock_error;
    row.keys=Object.fromEntries(chosen.map(k=>[k,measure(row,k,a)]));
    if(a.companion.length) {
      const priority={confirmed:3,likely:2,possible:1}[row.carry_confidence];
      for(const key of Object.values(row.keys)) key.unshift(priority);
    }
    return row;
  }

  function rank(index, base, answers) {
    const a=normal(answers);
    if(!hasPreference(a)) return {request:base,session:a,needs_preference:true,results:[],remaining:[],ships_qualified:0};
    const chosen=a.activities.length ? CHOICES.map(([id])=>id).filter(k=>a.activities.includes(k))
      : [a.companion.length?'carry':'general'];
    const people=1+friends(a);
    const requests=Object.fromEntries(chosen.map(k=>[k,request(base,k==='carry'?'general':k,index,people)]));
    const combat=n=>new Map(Ranking.rank(index,{...requests.combat,people:n},false,true).ordered.map(r=>[r.ship.id,r]));
    const armed=requests.combat && combat(people);
    const pilot=armed && a.solo==='yes' && combat(1);
    const specialist=a.focus==='one_job' && chosen.length>1;
    const groups=specialist ? chosen.map(k=>[k]) : [chosen];
    const lists={};
    for(const group of groups) {
      const rows=[], skipped=[];
      for(const entry of index.ships) {
        const {ship}=entry;
        const excluded=Object.hasOwn(entry,'discovery_exclusion') ? entry.discovery_exclusion : entry.roster_exclusions?.[0];
        if(excluded || entry.quantum_drive===false) {
          skipped.push({ship:ship.id,name:ship.name,reason:excluded || 'Needs a carrier ship'});
          continue;
        }
        const row=assess(entry,a,group,index,armed,pilot);
        if(row.reason) skipped.push({ship:ship.id,name:ship.name,...row});
        else {
          row.market=index.market?.ships?.[ship.id.toLowerCase()] || {};
          rows.push(row);
        }
      }
      for(const k of group) lists[k]={rows:[...rows].sort((x,y)=>compareKeys(x.keys[k],y.keys[k]) || (x.ship.id>y.ship.id)-(x.ship.id<y.ship.id)),skipped};
    }
    return present({session:a,requests,chosen,lists,specialist,fitted_reference:index.fitted_reference,request:base},base,a.rankBy);
  }

  // Refilter and switch measured job without evaluating any equipment or rebuilding the lists.
  function present(report,filters={},rankBy=report.rank_by) {
    const active=report.chosen.includes(rankBy)?rankBy:report.chosen[0];
    const list=report.lists[active], {max_auec=null,max_usd=null,require_ingame=false,require_pledge=false}=filters;
    for(const v of [max_auec,max_usd]) if(v!=null && (!Number.isFinite(v) || v<0)) throw Error('Price limits must be finite and nonnegative');
    const filtered=list.rows.filter(row=>{
      const m=row.market;
      if((require_ingame || max_auec!=null) && (!Number.isFinite(m.auec) || !(m.auec>0) || m.in_game_listing!==true)) return false;
      if((require_pledge || max_usd!=null) && (!Number.isFinite(m.usd) || !(m.usd>0) || m.pledge_on_sale!==true)) return false;
      return (max_auec==null || m.auec<=max_auec) && (max_usd==null || m.usd<=max_usd);
    });
    let rank=0;
    const ordered=filtered.map((row,i)=>{
      if(!i || compareKeys(filtered[i-1].keys[active],row.keys[active])) rank=i+1;
      return {...row,rank,rank_by:active};
    });
    return {...report,rank_by:active,request:{...report.requests[active],max_auec,max_usd,require_ingame,require_pledge,session:report.session},
      goal:'session',results:ordered.slice(0,LIMIT),remaining:ordered.slice(LIMIT),ships_qualified:ordered.length,
      hidden_by_filters:list.rows.length-ordered.length,skipped:list.skipped};
  }

  const reach = km => km>=1e6 ? `${number(km/1e6)} million km` : `${number(km)} km`;
  const minutes = m => m<1 ? 'under a minute' : Math.round(m)===1 ? '1 minute' : `${number(m)} minutes`;
  const returns = n => TIMES[n] || `${count(n)} times`;
  const fitsAboard = ship => (ship.profile?.fits_inside || []).filter(f=>f.fits!==false && ['vehicle','ship'].includes(f.kind));
  function assignCarry([choice,...rest], fits) {
    if(!choice) return [];
    for(const fit of fits) {
      if(!fit.categories?.includes(choice)) continue;
      const assigned = assignCarry(rest,fits.filter(item=>item!==fit));
      if(assigned) return [fit,...assigned];
    }
    return null;
  }
  function matchCarry(ship, choices=[]) {
    if(!choices.length) return [];
    const fits=fitsAboard(ship);
    if(choices.length===1) return fits.filter(f=>f.categories?.includes(choices[0]));
    for(const items of documentedLoads(ship,fits)) {
      const match=assignCarry(choices,items);
      if(match) return match;
    }
    return [];
  }
  // Test one straight row per bay, either end-to-end or side by side. The
  // catalogue already checked each example against its opening and height.
  function dimensionLoad(bays, [choice,...rest], placed=[]) {
    if(!choice) return placed;
    for(const bay of bays) {
      const here=placed.filter(f=>f.bay===bay);
      for(const example of bay.examples) {
        if(example.category!==choice) continue;
        const room=[0,1].some(axis=>here.reduce((used,f)=>used+f.size_m[axis],example.size_m[axis]) < bay.size_m[axis]);
        if(!room) continue;
        const load=dimensionLoad(bays,rest,[...placed,{...example,bay}]);
        if(load) return load;
      }
    }
    return null;
  }
  function carryPlan(ship,choices) {
    const confirmed=matchCarry(ship,choices);
    if(!choices.length) return {carry_match:[]};
    if(confirmed.length) return {carry_match:confirmed,carry_confidence:'confirmed',carry_alternatives:choices.length===1};
    // The public catalogue contains only the named outcomes of this calculation.
    const ordered=[...choices].sort();
    const estimate=ship.profile?.estimated_loads?.[ordered.join('+')] || dimensionLoad(ship.profile?.carry_bays || [],ordered);
    if(estimate) return {carry_match:estimate,carry_confidence:'likely'};
    // Individual sightings make a pair worth checking. Do not assemble a
    // whole fleet from unrelated records.
    const separate=choices.length===2 && assignCarry(ordered,fitsAboard(ship));
    return separate ? {carry_match:separate,carry_confidence:'possible'} : null;
  }
  function documentedLoads(ship, fits) {
    return (ship.profile?.fits_together || []).map(load=>load.items.map(name=>fits.find(f=>f.what===name)))
      .filter(items=>items.every(Boolean));
  }
  function deploymentPlan(ship, choices, needs) {
    const jobOf=f=>f.medivac?'medical':f.activity;
    const fits=fitsAboard(ship);
    if(!fits.some(f=>needs.includes(jobOf(f)))) return null;
    const loads=documentedLoads(ship,fits);
    if(choices.length<2) loads.push(...fits.map(f=>[f]));
    let best=null, high=0;
    for(const items of loads) {
      const ordered=[...items].sort((x,y)=>Number(needs.includes(jobOf(y)))-Number(needs.includes(jobOf(x))));
      const carry=assignCarry(choices,ordered);
      if(!carry) continue;
      const used=[...carry,...ordered];
      const activityCraft=Object.fromEntries(needs.map(activity=>[activity,used.find(item=>jobOf(item)===activity)])
        .filter(([,craft])=>craft));
      const craft=Object.values(activityCraft);
      const priority=(needs.length+1)*craft.length+craft.filter(item=>carry.includes(item)).length;
      if(priority>high) {
        high=priority;
        best={carry_match:carry,activity_craft:activityCraft};
      }
    }
    return best;
  }
  function reason(row,report) {
    const p=profile(row), a=report.session, crew=friends(a);
    const out=[];
    for(const job of [row.rank_by,...row.activities.filter(k=>k!==row.rank_by)]) {
      const craft=row.activity_craft?.[job];
      if(craft) {out.push('Deploy '+craft.what+' for '+(job==='medical'?'medical support':job)+'.');continue;}
      switch(job) {
        case 'combat':
          if(row.combat_fit.fitted_combat.unresolved_guns) out.push('Guns without a verified operator are excluded.');
          if(row.combat_fit.fitted_combat.gunners) out.push('The armed result includes '+plural(row.combat_fit.fitted_combat.gunners,'gunner','gunners')+'.');
          if(a.solo==='yes') out.push('Pilot-only output was checked separately.');
          if(crew>2) out.push('The calculation covers at most two gunners.');
          break;
        case 'stealth': out.push('Quiet mode uses standard parts with the guns off.'); break;
        case 'hauling':
          out.push('It carries '+number(p.cargo)+' SCU.');
          if(a.crate) out.push('The grid estimate fits '+number(row.usable_scu/a.crate)+' × '+a.crate+' SCU ('+number(row.usable_scu)+' SCU) in uniform stacks.');
          else if(p.crate_scu?.[1]===0 && p.crate_scu?.[32]>0) out.push('The recorded grids take 32 SCU crates and exclude 1 SCU boxes.');
          if(p.loading) out.push(p.loading.text.replace(/\.?$/,'.'));
          if(p.tractor) out.push('It has a tractor beam for loading.');
          if(p.outside_racks) out.push('The racks are outside the hull.');
          if(!p.loading) out.push('Check crate sizes and destination access for your route.');
          break;
        case 'mining': case 'salvage': {
          const tool=job==='mining'?'mining laser':'salvage beam';
          if(pilotTool(p,job)) out.push(job==='mining'?'You mine from the pilot seat.':'You salvage from the pilot seat.');
          else if(!crew || a.solo==='yes') out.push('Alone, you leave the pilot seat to use the '+tool+'.');
          if(crew && jobs(row,job)) out.push('One pilot and up to '+plural(jobs(row,job),tool+' operator',tool+' operators')+'.');
          if(job==='mining' && p.ore_pods) out.push('Ore pods are separate from the cargo grid.');
          if(job==='salvage' && p.loading) out.push(p.loading.text.replace(/\.?$/,'.'));
          break;
        }
        case 'exploration':
          out.push((p.bunks?capital(plural(p.bunks,'bunk','bunks')):'No verified bunk')+' and '+reach(p.quantum_range_km)+' of nominal quantum range.');
          if(!p.cargo) out.push('No recorded cargo grid for supplies.');
          break;
        case 'ground': case 'medical':
          if(p.medical) out.push('It has '+plural(p.medical.beds,'medical bed','medical beds')+'.');
          else if(!a.companion.length && fitsAboard(row.ship).some(f=>f.medivac)) out.push('Medical support requires a carried medical rover.');
          else if(p.deploys) out.push('It can deploy a ground team.');
          else if(p.vehicle) out.push('It carries a ground vehicle.');
          if(job==='ground') out.push(p.cargo>0?number(p.cargo)+' SCU for loot.':'No recorded cargo grid for loot.');
          break;
        case 'general': {
          const can=[p.pilot_guns>0 && 'pilot guns',p.cargo>0 && number(p.cargo)+' SCU',p.vehicle && 'vehicle space',p.medical && 'a medical bed'].filter(Boolean);
          if(can.length) out.push('It offers '+join(can)+'.');
          break;
        }
        case 'racing': out.push('Rated top speed is '+number(row.race_speed)+' m/s. Course times are unknown.'); break;
        case 'carry':
          if(row.carry_confidence==='confirmed')
            out.push((a.companion.length>1?'One documented load includes ':'A verified example is ')+join(row.carry_match.slice(0,a.companion.length).map(f=>f.what))+'.');
          break;
      }
    }
    if(row.stock_error) out.push('Ship facts only. A complete power setup could not be verified.');
    const trade=(p.gives_up || []).find(f=>!f.when || f.when==='alone' && (!crew || a.solo==='yes') || f.when==='ground' && row.activities.includes('ground'));
    if(trade) out.push(trade.text);
    if(p.claim) out.push('Standard claim time is '+minutes(p.claim.minutes)+'.');
    return [...new Set(out)];
  }
  // ---------- Card facts ----------
  function three(ship, activities) {
    const p = ship.profile || {}, out = [];
    if(p.size) out.push(['size', p.size<=2 ? 'Small ship' : p.size<=4 ? 'Medium ship' : 'Large ship']);
    if(p.crew_places>0) out.push(['fly',plural(p.crew_places,'verified place','verified places')+' aboard']);
    const role = ship.role || '', is = id => activities?.[id]?.roles?.includes(role);
    let job = null;
    if(is('mining') && (p.pilot_mines || p.jobs?.mining)) job = p.pilot_mines ? 'One person can mine with it' : 'Mining means leaving the pilot seat';
    else if(is('salvage') && (p.pilot_salvages || p.jobs?.salvage)) job = p.pilot_salvages ? 'One person can salvage with it' : 'Salvage means leaving the pilot seat';
    else if(is('hauling') && p.cargo>0) job='One person can haul with it';
    else if(p.pilot_guns===0) job = p.crew_guns ? 'The pilot has no guns; its weapons need a crew' : 'It has no guns';
    else if(p.pilot_guns>0 && p.crew_guns>p.pilot_guns) job = `The pilot fires ${count(p.pilot_guns)} guns; the rest need a crew`;
    else if(p.pilot_guns>0) job = is('combat') ? 'One person can fight with it' : is('hauling') ? 'One person can haul with it'
      : is('medical') && p.medical ? 'One person can use its medical bed' : is('racing') ? 'One person can race it'
      : p.crew_guns ? 'The pilot fires most of its guns' : 'The pilot fires all its guns';
    if(job) out.push(['job', job]);
    return out;
  }
  function seven(ship, market={}) {
    const p = ship.profile || {}, out = [], seats = p.jobs || {};
    const crewed = (seats.gun || 0)+(seats.mining || 0)+(seats.salvage || 0);
    const alone = p.pilot_guns>0 && !p.crew_guns && !crewed ? ['The pilot controls the fitted guns'] :
      [p.turret_control || (p.pilot_guns>0 ? `The pilot fires ${plural(p.pilot_guns,'gun','guns')}` : p.pilot_guns===0 ? 'The pilot has no guns' : null),
        p.pilot_mines && 'mines from the pilot seat', p.pilot_salvages && 'salvages from the pilot seat',
        (crewed>(p.shared_gun_stations || 0)) && `${plural(crewed-(p.shared_gun_stations || 0),'seat needs','seats need')} someone else`].filter(Boolean);
    if(p.auto_guns) alone.push(`${plural(p.auto_guns,'automatic gun fires','automatic guns fire')} on ${p.auto_guns===1 ? 'its' : 'their'} own`);
    if(alone.length) out.push(['alone', 'Alone', alone.map(t=>capital(t).replace(/\.?$/,'.')).join(' ')]);
    const friendSeats = [seats.gun && plural(seats.gun,'weapon seat','weapon seats'), seats.mining && plural(seats.mining,'mining laser seat','mining laser seats'),
      seats.salvage && plural(seats.salvage,'salvage beam seat','salvage beam seats')].filter(Boolean);
    if(friendSeats.length) out.push(['friends', 'With friends', capital(join(friendSeats))+'.']);
    if(p.claim) out.push(['claim', 'Lost ship', `Back in ${minutes(p.claim.minutes)}${p.claim.fee ? `, or ${minutes(p.claim.fast_minutes)} for ${number(p.claim.fee)} aUEC` : ''}.`]);
    if(p.medical) out.push(['medical', 'Medical bed', `${capital(plural(p.medical.beds,'bed','beds'))}. You wake up on board within ${reach(p.medical.reach_km)}, ${returns(p.medical.returns)} per refill.`]);
    const fits = fitsAboard(ship);
    if(fits.length) out.push(['fits', 'Fits inside', capital(fits.map(f=>f.where ? `${f.what} ${f.where}` : f.what).join('; '))+'.']);
    const size = p.hangar?.size || market.hangar;
    if(size) out.push(['hangar', 'Hangar', `Needs ${size==='Extra Large' ? 'an extra-large' : 'a '+size.toLowerCase()} hangar.`]);
    if(p.cargo!=null && (p.cargo || !(p.pilot_mines || p.jobs?.mining))) {
      const how = p.loading ? p.loading.text : p.tractor ? 'A built-in tractor beam loads it' : p.outside_racks ? 'Cargo racks sit outside the hull' : null;
      out.push(['cargo', 'Cargo', p.cargo>0 ? `${number(p.cargo)} SCU${how ? '. '+how : ''}.` : 'No cargo space.']);
    }
    return out;
  }
  function label(row) {return '#'+row.rank+' · '+SORTS[row.rank_by];}
  return {CHOICES, QUESTIONS, CRATES, SORTS, normal, hasPreference, rank, present, orderNote, reason, three, seven, fitsAboard, matchCarry, label, shortName, maker};
})();
if(typeof module!=='undefined') module.exports=SessionPicks;
