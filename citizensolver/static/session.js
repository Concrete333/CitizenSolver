'use strict';
/* Find a ship based on crew, activities, budget, and whether to specialize.
   Scores come unchanged from ranking.js. */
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
  const WEIGHTS = {general:{cargo:40,shields:20,speed:20,handling:20}, hauling:{cargo:65,shields:15,speed:15,handling:5}};
  const QUICK_MINUTES = 20, LIMIT = 3;
  const MAKERS = ['Consolidated Outland','Aegis','Anvil','Aopoa','Argo','Banu','C.O.','Crusader','Drake','Esperia','Gatac','Greycat',"Grey's",'Kruger','Mirai','MISC','Origin','RSI','Tumbril'];
  const WORDS = ['no','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve'];
  const TIMES = {1:'once',2:'twice'};

  const number = value => Number(value).toLocaleString('en-US',{maximumFractionDigits:0});
  const count = n => WORDS[n] ?? number(n);
  const capital = text => text[0].toUpperCase()+text.slice(1);
  const plural = (n, one, many) => `${n===1?'one':count(n)} ${n===1?one:many}`;
  const join = items => items.length<2 ? items.join('') : items.slice(0,-1).join(', ')+' and '+items.at(-1);
  const allGuns = n => n===1 ? 'its one gun' : n===2 ? 'both of its guns' : `all ${count(n)} of its guns`;
  // Cargo matters on these trips; a fighter's empty hold is no loss.
  const CARGO_MATTERS = ['ground','medical','general','hauling','exploration'];
  const INDUSTRIAL = ['mining','salvage'];

  function shortName(name='') {
    const maker = MAKERS.find(m => name.startsWith(m+' '));
    return maker ? name.slice(maker.length+1) : name;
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
      companion};
  }
  const hasPreference = (a, base) => !!(a.activities.length || a.who || a.focus || a.companion.length ||
    base.max_auec!=null || base.max_usd!=null);
  const friends = a => a.who==='friend' ? 1 : a.who==='group' ? (a.people || 3)-1 : 0;
  // A seat that needs a second person adds nothing when the ship must work alone.
  const alone = a => a.who==='alone' || a.solo==='yes';
  const profile = row => row.ship.profile || {};
  function jobs(row, activity) {
    const p=profile(row), seats=p.jobs || {};
    if(activity==='hauling') return p.cargo>0 && (p.loading || p.tractor || p.outside_racks || p.vehicle) ? 1:0;
    return seats[{combat:'gun',mining:'mining',salvage:'salvage'}[activity]] || 0;
  }
  const hangar = row => profile(row).hangar?.size || row.market?.hangar || null;
  const price = (row, currency='auec') => row.market?.[currency] > 0 ? row.market[currency] : null;
  function quick(row) {
    const minutes = profile(row).claim?.minutes;
    return ['Small','Medium'].includes(hangar(row)) && minutes!=null && minutes<=QUICK_MINUTES;
  }
  function soloJob(row, activity) {
    const p = profile(row);
    if(activity==='mining') return p.pilot_mines || p.jobs?.mining>0;
    if(activity==='salvage') return p.pilot_salvages || p.jobs?.salvage>0;
    if(activity==='combat') return p.pilot_guns>0;
    return true;
  }
  // Works alone at its main job: the pilot holds the tools, or most of the guns.
  function soloShip(row, activity) {
    const p = profile(row);
    if(['mining','salvage'].includes(activity)) return soloJob(row, activity);
    return p.pilot_guns>0 && p.pilot_guns>=(p.crew_guns || 0);
  }
  function builtFor(row, activity, index) {
    if(activity==='ground') return !!profile(row).medical || !!profile(row).deploys;
    if(activity==='general') return false;
    return (index.activities[activity]?.roles || []).includes(row.ship.role) && !(row.ship.role || '').includes('/');
  }
  const capabilities = row => {const p=profile(row); return [p.pilot_guns>0, p.cargo>0, !!p.vehicle].filter(Boolean).length;};

  function request(base, activity, index) {
    return {...base, scope:'class', guided:true, role_first:activity!=='stealth', activity, goal:index.activities[activity].goal,
      search:{...base.search, equipment_mode:'stock', duration:120, full_flight_power:true, allow_scatterguns:false, limit:50,
        ...(WEIGHTS[activity]?{weights:WEIGHTS[activity]}:{})}};
  }
  function passes(row, activity, a) {
    const p = profile(row);
    if(a.companion.length && !matchCarry(row.ship,a.companion).length) return false;
    if(friends(a) && a.activities.includes('exploration')) {
      const aboard=1+friends(a);
      if((p.travel_seats ?? p.seats ?? row.ship.crew ?? 0)<aboard) return false;
    }
    if(friends(a) && (a.jobs==='passengers' || activity==='stealth') && (p.seats ?? row.ship.crew ?? 0)<friends(a)+1) return false;
    if(friends(a) && a.jobs!=='passengers' && activity==='combat' && !row.fitted_combat?.gunners) return false;
    if(friends(a) && a.jobs!=='passengers' && activity==='hauling' && !jobs(row,activity)) return false;
    return !alone(a) || soloJob(row, activity);
  }
  function key(row, a, index) {
    const activity=row.activities[0], p=profile(row);
    return [a.activities.length>1 && a.focus!=='one_job' ? row.activities.length : 0,
      activity==='combat' ? row.score : 0,
      friends(a) && a.jobs!=='passengers' && ['mining','salvage'].includes(activity) ? Math.min(jobs(row,activity),friends(a)):0,
      activity==='ground' && friends(a) ? Math.min(friends(a),p.medical?.beds || 0):0,
      activity==='hauling' && friends(a) ? p.cargo:0,
      Number(!row.activity_craft?.[activity]),
      activity==='mining' && !friends(a) ? Number(!!p.pilot_mines):0,
      a.focus==='everything' ? capabilities(row) : a.focus==='one_job' ? Number(row.activities.some(x=>builtFor(row,x,index))) : 0,
      -row.position];
  }
  const ahead = (x, y) => {for(let i=0;i<x.length;i++) if(x[i]!==y[i]) return y[i]-x[i]; return 0;};

  // What a ship gives up, in the order a player notices it.
  function weaknesses(row, a, activity) {
    const p = profile(row), out = [];
    if(friends(a) && jobs(row,activity)<friends(a)) out.push('jobs');
    if(!soloShip(row, activity)) out.push('solo');
    if(p.cargo===0 && (CARGO_MATTERS.includes(activity) || a.focus==='everything')) out.push('cargo');
    if(p.pilot_guns===0 || p.gun_size!=null && p.gun_size<=2) out.push('guns');
    if(!quick(row)) out.push('size');
    out.push('price');
    return out;
  }
  function better(row, pick, gain, a, activity, currency) {
    const p = profile(row), q = profile(pick);
    return {
      jobs: () => friends(a) && jobs(row,activity)>jobs(pick,activity),
      solo: () => soloShip(row, activity) && !soloShip(pick, activity),
      cargo: () => (p.cargo || 0)>(q.cargo || 0),
      guns: () => p.pilot_guns>0 && (q.pilot_guns===0 || (p.gun_size || 0)>(q.gun_size || 0)),
      size: () => quick(row) && !quick(pick),
      price: () => price(row,currency)!=null && price(pick,currency)!=null && price(row,currency)<=price(pick,currency)*.9,
      medical: () => !!p.medical && !q.medical,
    }[gain]();
  }
  function otherChoice(pick, rows, a, index, currency) {
    const activity = pick.pick_for || pick.activities[0];
    const others = rows.filter(row => row.ship.id!==pick.ship.id && row.activities.includes(activity));
    if(activity==='combat' || pick.activity_craft?.[activity]) return null;
    const relevant = g => g==='guns' ? ['combat','general','ground'].includes(activity) : g==='solo' ? a.solo==='yes' : g==='medical' ? activity==='ground' : g==='cargo' ? CARGO_MATTERS.includes(activity) || a.focus==='everything' : true;
    const gains = row => ['solo','jobs','medical','cargo','guns','size','price'].filter(g=>relevant(g) && better(row,pick,g,a,activity,currency));
    for(const compared of profile(pick).compare || []) {
      const row = others.find(r => r.ship.id===compared.ship);
      if(row) return {row, gains:gains(row), recorded:true, why:compared.why};
    }
    for(const weakness of weaknesses(pick, a, activity)) {
      const row = others.find(r => better(r,pick,weakness,a,activity,currency));
      if(row) return {row, gains:gains(row)};
    }
    return null;
  }

  function rank(index, base, answers, suggest=true) {
    const a = normal(answers);
    if(!hasPreference(a,base)) return {request:base, session:a, needs_preference:true, results:[], remaining:[], ships_qualified:0};
    return rankChoices(index,base,a,suggest);
  }
  function rankChoices(index, base, a, suggest) {
    const chosen = a.activities.length ? a.activities : ['general'];
    const industrial = chosen.filter(activity=>INDUSTRIAL.includes(activity));
    const currency = base.max_usd!=null ? 'usd' : 'auec';
    const lists = {}, reports = [], requests = {};
    for(const activity of chosen) {
      const req=request(base,activity,index);
      if(a.companion.length && !a.activities.length) {
        req.role_first=false;
        req.goal='catalogue';
      }
      if(activity==='combat') req.people=a.jobs==='passengers'?1:1+friends(a);
      const report = Ranking.rank(index, req, false);
      reports.push(report); requests[activity] = report.request;
      let rows = [...report.ordered];
      if(activity==='combat' && a.solo==='yes') {
        const solo=Ranking.rank(index,{...req,people:1},false);
        const canGoAlone=new Set(solo.ordered.map(r=>r.ship.id));
        rows=rows.filter(r=>canGoAlone.has(r.ship.id));
      }
      if(index.activities[activity].goal==='catalogue' && activity!=='stealth') {
        // Ships the game lists only for this job come before starter and mixed ships; then the lower price.
        rows.sort((x,y)=>Number(builtFor(y,activity,index))-Number(builtFor(x,activity,index))
          || (price(x,currency) ?? Infinity)-(price(y,currency) ?? Infinity));
      }
      lists[activity] = rows.filter(row => passes(row, activity, a));
    }
    const ships = new Map();
    for(const [activity, rows] of Object.entries(lists)) rows.forEach((row, position) => {
      const seen = ships.get(row.ship.id);
      if(seen) {
        seen.activities.push(activity); seen.position=Math.min(seen.position,position);
        if(activity==='combat') seen.combat_fit=row;
        if(activity==='stealth') seen.quiet=row.quiet;
      } else ships.set(row.ship.id, {...row, activities:[activity], position, ...(activity==='combat'?{combat_fit:row}:{})});
    });
    if(industrial.length) {
      const carrierShips = index.ships.filter(({ship})=>!ships.has(ship.id) && fitsAboard(ship).some(f=>industrial.includes(f.activity)));
      if(carrierShips.length) {
        const req = {...request(base,industrial[0],index), role_first:false, goal:'catalogue'};
        const carriers = Ranking.rank({...index,ships:carrierShips},req,false).ordered;
        carriers.forEach((row,position)=>{
          if(passes(row,'general',a)) ships.set(row.ship.id,{...row,activities:[],position});
        });
      }
      for(const [id,row] of ships) {
        const needs = industrial.filter(activity=>!row.activities.includes(activity));
        const plan = needs.length && industrialPlan(row.ship,a.companion,needs);
        if(plan) {
          Object.assign(row,plan);
          row.activities.push(...Object.keys(plan.activity_craft));
        }
        if(!row.activities.length) ships.delete(id);
      }
    }
    const rows = [...ships.values()];
    if(chosen.length>1 || chosen.includes('stealth')) assignCategoryRanks(rows,chosen,lists,index);
    if(chosen.includes('stealth') && chosen.includes('combat')) {
      const holds=new Map(index.ships.filter(entry=>entry.combat_hold).map(entry=>[entry.ship.id,entry.combat_hold]));
      for(const row of rows) if(!row.combat_fit) row.combat_note=holds.get(row.ship.id);
    }
    const picks=chosen.includes('stealth') ? stealthPicks(rows,chosen,a,index)
      : usualPicks(rows,chosen,industrial,a,index,currency);
    const first = reports[0];
    let suggestion=null;
    if(suggest && !rows.length && base['max_'+currency]!=null) {
      const more=rankChoices(index,{...base,['max_'+currency]:null},a,false);
      const cheapest=[...more.results,...more.remaining].filter(r=>price(r,currency)!=null).sort((x,y)=>price(x,currency)-price(y,currency))[0];
      if(cheapest) {
        const amount=price(cheapest,currency), shown=rankChoices(index,{...base,['max_'+currency]:amount},a,false).results[0];
        if(shown) suggestion={ship:shown.ship.name,filter:'max_'+currency,amount};
      }
    }
    // Each row keeps the search it was ranked with, under the first activity it came from.
    return {...first, request:{...base, role_first:first.request.role_first, guided:true, activity:chosen[0], session:a}, requests, session:a, goal:'session',
      results:picks, remaining:rows.filter(row => !picks.includes(row)), ships_qualified:rows.length,
      fitted_reference:index.fitted_reference, suggestion, carrier:null,
      skipped:chosen.includes('stealth') ? reports[chosen.indexOf('stealth')].skipped.filter(s=>!ships.has(s.ship))
        : chosen.includes('combat') ? reports[chosen.indexOf('combat')].skipped : []};
  }

  function assignCategoryRanks(rows,chosen,lists,index) {
    const byId=new Map(rows.map(row=>[row.ship.id,row]));
    for(const row of rows) row.category_fit={};
    for(const activity of chosen) {
      const list=lists[activity];
      const carriers=rows.filter(row=>row.activity_craft?.[activity]);
      const total=list.length+carriers.length;
      let previous, rank=0;
      list.forEach((candidate,i)=>{
        const score=activity!=='stealth' && index.activities[activity].goal==='catalogue'
          ? Number(builtFor(candidate,activity,index)) : candidate.score;
        if(score!==previous || i===0) rank=i+1;
        previous=score;
        byId.get(candidate.ship.id).category_fit[activity]={rank,total,
          strength:total===1 ? 1 : (total-rank)/(total-1)};
      });
      for(const carrier of carriers) carrier.category_fit[activity]={rank:list.length+1,total,
        strength:total===1 ? 1 : (total-list.length-1)/(total-1)};
    }
  }
  function stealthPicks(rows,chosen,a,index) {
    const quality=row=>{
      const fits=Object.values(row.category_fit);
      return [fits.length, fits.reduce((sum,fit)=>sum+fit.strength,0), Math.min(...fits.map(f=>f.strength))];
    };
    rows.sort((x,y)=>ahead(quality(x),quality(y)) || x.ship.name.localeCompare(y.ship.name) || x.ship.id.localeCompare(y.ship.id));
    const picks=[];
    function add(row,label) {
      if(row && !picks.includes(row) && picks.length<LIMIT) {row.stealth_label=label; picks.push(row);}
    }
    if(a.focus!=='one_job' || chosen.length===1) {
      const all=rows[0] && Object.keys(rows[0].category_fit).length===chosen.length;
      add(rows[0],chosen.length===1?'Stealthiest fit':all?'Best combined fit':'Best partial fit');
    }
    if(chosen.length>1) {
      const dual=rows.filter(row=>Object.keys(row.category_fit).length===chosen.length);
      const specialists=a.focus==='everything' && dual.length ? dual : rows;
      for(const activity of chosen) {
        const order=(x,y)=>(x.category_fit[activity]?.rank ?? Infinity)-(y.category_fit[activity]?.rank ?? Infinity);
        const best=specialists.filter(row=>row.category_fit[activity]).sort(order)[0];
        add(best,activity==='stealth'?'Stealth pick':activity==='combat'?'Combat pick':index.activities[activity].name+' pick');
      }
      if(picks.length<LIMIT && dual.length) {
        for(const activity of chosen) {
          const best=[...dual].sort((x,y)=>x.category_fit[activity].rank-y.category_fit[activity].rank)[0];
          add(best,activity==='stealth'?'Quietest across your choices':'Strongest '+index.activities[activity].name.toLowerCase()+' across your choices');
        }
      }
    }
    for(const row of rows) add(row,Object.keys(row.category_fit).length===chosen.length?'Also fits':'Partial fit');
    return picks;
  }
  function usualPicks(rows,chosen,industrial,a,index,currency) {
    const keys = new Map(rows.map(row => [row, key(row,a,index)]));
    rows.sort((x,y)=>ahead(keys.get(x),keys.get(y)));
    const picks = [];
    if(chosen.length>1 && a.focus==='one_job') {
      for(const activity of chosen) {
        const pool=activity==='combat'?[...rows].sort((x,y)=>(y.combat_fit?.score ?? 0)-(x.combat_fit?.score ?? 0))
          :INDUSTRIAL.includes(activity)?[...rows].sort((x,y)=>Number(!!x.activity_craft?.[activity])-Number(!!y.activity_craft?.[activity])):rows;
        const top = pool.find(row => row.activities.includes(activity) && !picks.includes(row));
        if(top) {top.pick_for=activity; top.pick='best'; picks.push(top);}
      }
    } else if(rows.length) {rows[0].pick='best'; picks.push(rows[0]);}
    for(const row of rows) row.other = otherChoice(row, rows, a, index, currency);
    const lead = picks[0];
    const knownSeats=r=>Math.min(1+friends(a),profile(r).seats ?? r.ship.crew ?? 0);
    const comparable=r=>(!friends(a) || lead.activities[0]!=='hauling' || knownSeats(r)>=knownSeats(lead)) && (a.focus==='one_job' || r.activities.length>=lead.activities.length) && (a.jobs==='passengers' || !friends(a) || !['combat','mining','salvage','hauling'].includes(lead.activities[0]) ||
      Math.min(friends(a),jobs(r,lead.activities[0]))>=Math.min(friends(a),jobs(lead,lead.activities[0])));
    const activity = lead?.pick_for || lead?.activities[0], hauling = activity==='hauling';
    const alternatives = rows.filter(r=>!picks.includes(r) && comparable(r) && (activity!=='combat' || r.combat_fit));
    let other = lead?.other?.row && comparable(lead.other.row) ? lead.other.row : alternatives[0];
    const leadPrice = lead && price(lead,currency);
    const cheaperRows = leadPrice ? alternatives.filter(r => (hauling ? r.activities.includes('hauling') : r!==other)
      && price(r,currency)!=null && price(r,currency)<=leadPrice*.9)
      .sort((x,y)=>(hauling && y.ship.cargo-x.ship.cargo) || price(x,currency)-price(y,currency)) : [];
    const tiers = row => [0,2].map(i=>keys.get(row)[i]).join();
    const cheaper = (!hauling && cheaperRows.find(r=>tiers(r)===tiers(lead))) || cheaperRows[0];
    if(cheaper && other===cheaper) other=cheaperRows[1];
    const secondary = industrial.length && chosen.find(job=>job!==activity);
    if(lead && secondary && a.focus!=='one_job' && (!lead.activities.includes(secondary) || !other && !cheaper)) {
      const options = rows.filter(row=>row!==lead && row.activities.includes(secondary));
      const specialist = options.find(row=>!row.activity_craft?.[secondary]) || options[0];
      if(specialist) {
        specialist.pick='other'; specialist.pick_for=secondary; picks.push(specialist);
      }
    }
    if(other && !picks.includes(other) && picks.length<LIMIT-(hauling && cheaper ? 1 : 0)) {other.pick='other'; picks.push(other);}
    if(cheaper && !picks.includes(cheaper) && picks.length<LIMIT) {cheaper.pick='cheaper'; picks.push(cheaper);}
    if(lead && other!==lead.other?.row) lead.other=null;
    const budgetPick=picks.find(r=>r.pick==='cheaper');
    if(budgetPick) lead.cheaper=budgetPick;
    return picks;
  }

  // ---------- Words ----------
  const WANT = {combat:a=>'to fight other ships'+(friends(a)?' together':''),
    ground:a=>friends(a)?'to fight on the ground together':'to run missions on the ground',
    hauling:()=>'to move cargo', mining:()=>'to mine', salvage:()=>'to salvage wrecks',
    exploration:()=>'to wander and live aboard', racing:()=>'to race', general:()=>'to do a bit of everything',
    medical:()=>'to rescue other players', stealth:()=>'to stay hidden'};
  function who(a) {
    const subject = {alone:'You play alone', friend:'You play with a friend', group:'You play with a regular group'}[a.who];
    if(!a.activities.length) return subject ? subject+'.' : null;
    if(a.activities.length>2) return (subject || 'You')+(subject?' and want ':' want ')+join(a.activities.map(x=>WANT[x](a)))+'.';
    let [one, two] = a.activities.map(x=>WANT[x](a));
    if(two?.endsWith(' together')) one = one.replace(/ together$/, '');
    const wants = 'want '+one+(two ? (one.includes(' and ') ? ', and ' : ' and ')+two : '');
    return (subject ? `${subject} and ${wants}` : `You ${wants}`)+(a.focus==='everything' ? ' in one ship.' : '.');
  }
  const reach = km => km>=1e6 ? `${number(km/1e6)} million km` : `${number(km)} km`;
  const minutes = m => m<1 ? 'under a minute' : Math.round(m)===1 ? '1 minute' : `${number(m)} minutes`;
  const returns = n => TIMES[n] || `${count(n)} times`;
  function beds(p, a) {
    const m = p.medical;
    if(m.beds>1 && friends(a)) return [`${capital(count(m.beds))} medical beds are built in, so the squad wakes up on board and keeps the cargo space free.`, 1];
    const has = m.beds>1 ? `It has ${count(m.beds)} medical beds.` : 'It has a medical bed.';
    return [`${has} If you die within ${reach(m.reach_km)}, you wake up on board, ${returns(m.returns)} per refill.`, 2];
  }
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
  function documentedLoads(ship, fits) {
    return (ship.profile?.fits_together || []).map(load=>load.items.map(name=>fits.find(f=>f.what===name)))
      .filter(items=>items.every(Boolean));
  }
  function industrialPlan(ship, choices, needs) {
    const fits=fitsAboard(ship);
    if(!fits.some(f=>needs.includes(f.activity))) return null;
    const loads=documentedLoads(ship,fits);
    if(choices.length<2) loads.push(...fits.map(f=>[f]));
    let best=null, high=0;
    for(const items of loads) {
      const ordered=[...items].sort((x,y)=>Number(needs.includes(y.activity))-Number(needs.includes(x.activity)));
      const carry=assignCarry(choices,ordered);
      if(!carry) continue;
      const used=[...carry,...ordered];
      const activityCraft=Object.fromEntries(needs.map(activity=>[activity,used.find(item=>item.activity===activity)])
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
  function doing(row, a, activity) {
    if(row.activity_craft?.[activity]) return [];
    const p = profile(row), out = [];   // [sentence, sentence count, priority]
    const crew = friends(a), seats = p.jobs || {};
    if(crew && a.jobs!=='passengers' && ['combat','mining','salvage'].includes(activity) && jobs(row,activity)<crew)
      out.push([jobs(row,activity) ? `Only ${count(jobs(row,activity))} of your ${count(crew)} friends ${jobs(row,activity)===1?'gets':'get'} a job.` : 'Your friends ride along.',1,-6]);
    if(activity==='hauling' && crew && p.seats!=null && p.seats<crew+1) out.push([`It seats ${count(p.seats)} of your group of ${count(crew+1)}.`,1,-6]);
    if(activity==='hauling' && crew && jobs(row,activity)) out.push(['Your crew can help load and unload crates.',1,0]);
    else if(crew && a.jobs!=='passengers' && jobs(row,activity)>=crew) {
      const tool = activity==='mining' ? ['a mining laser','the mining lasers'] : activity==='salvage' ? ['a salvage beam','the salvage beams'] : ['a gun turret','the gun turrets'];
      out.push([a.who==='group' && !a.people ? 'One of you flies and up to '+count(jobs(row,activity))+' others can work '+tool[1]+'.' : a.who==='group' ? `Everyone gets a job: one of you flies and the others take ${tool[1]}.` : `Your friend gets a job: you fly and they take ${tool[0]}.`, 1, 0]);
    } else if(!crew) {
      if(activity==='mining' && !p.pilot_mines && seats.mining) out.push(['You must leave the pilot seat to operate a mining laser.',1,0]);
      if(activity==='mining' && p.pilot_mines) out.push(['You mine from the pilot seat.', 1, 1]);
      else if(activity==='salvage' && p.pilot_salvages) out.push(['You salvage from the pilot seat.', 1, 1]);
      else if(['combat','general'].includes(activity) && p.pilot_guns>0)
        out.push([`You fly it and fire ${p.crew_guns ? `its ${p.pilot_guns===1 ? 'main gun' : count(p.pilot_guns)+' main guns'}` : allGuns(p.pilot_guns)} yourself.`, 1, 1]);
    }
    if(['ground','medical'].includes(activity)) {
      if(activity==='medical' && p.medical) out.push(['Its onboard medical facility can treat an injured player.',1,0]);
      else if(p.medical) {const [text, n]=beds(p, a); out.push([text, n, 0]);}
      else {
        const rover = fitsAboard(row.ship).find(f=>f.medivac);
        if(rover) out.push(['You can bring a medical rover for a respawn point near the mission.', 1, 0]);
      }
      if(activity!=='medical' && p.cargo>0) out.push([`It carries ${number(p.cargo)} SCU, room for the loot.`, 1, 1]);
    }
    if(activity==='hauling') {
      out.push([`It carries ${number(p.cargo)} SCU.`, 1, 0]);
      if(p.loading) out.push([p.loading.text+'.', 1, 1]);
      else if(p.tractor) out.push(['A built-in tractor beam does the loading.', 1, 2]);
      else if(p.outside_racks) out.push(['Its cargo racks sit outside the hull.', 1, 2]);
    }
    if(activity==='salvage' && p.loading) out.push([p.loading.text+'.', 1, 1]);
    if(activity==='general' || a.focus==='everything') {
      const can = [p.pilot_guns>0 && 'fights', p.cargo>0 && `carries ${number(p.cargo)} SCU`,
        p.vehicle && 'can carry a ground vehicle'].filter(Boolean);
      if(can.length>1) out.push([`It ${join(can)}.`, 1, 1]);
    }
    if(activity==='racing' && row.metrics?.max_speed) out.push([`Its top speed is ${number(row.metrics.max_speed)} m/s.`, 1, 0]);
    if(activity==='exploration' && (p.bunks || p.quantum_range_km)) {
      const travel = [p.bunks && `has ${plural(p.bunks,'bunk','bunks')}`,
        p.quantum_range_km && `can travel ${reach(p.quantum_range_km)} on a full quantum tank`].filter(Boolean);
      out.push([`It ${join(travel)}.`,1,0]);
    }
    if(activity==='exploration' && p.cargo>0) out.push([`It carries ${number(p.cargo)} SCU of supplies and finds.`, 1, 2]);
    return out;
  }
  function giving(row, a, activity, other) {
    const p = profile(row), out = [];
    for(const fact of p.gives_up || []) {
      const applies = !fact.when || fact.when==='alone' && (alone(a) || !a.who) || fact.when==='ground' && activity==='ground';
      if(applies) out.push(fact.text);
    }
    const light = p.pilot_guns===0 || p.gun_size!=null && p.gun_size<=2;
    if(p.cargo===0 && activity==='ground') out.push(`It has no cargo space${light ? ' and light guns' : ''}, so it gets you there and back and leaves the loot behind.`);
    else if(p.cargo===0 && ['general','hauling','exploration'].includes(activity)) out.push('It has no cargo space.');
    if(activity==='combat' && p.pilot_guns===0 && p.crew_guns>0) out.push('The pilot has no guns; its weapons need a crew.');
    else if(p.crew_guns>p.pilot_guns && other?.gains.includes('solo')!==true && (alone(a) || friends(a))) out.push('With just the pilot, most of its guns go unused.');
    if(friends(a) && a.jobs!=='passengers' && ['combat','mining','salvage'].includes(activity) && !row.activity_craft?.[activity] && !jobs(row,activity)) out.push(a.who==='friend' ? 'Your friend gets no seat with a job, so they ride along.' : 'Your friends get no seat with a job, so they ride along.');
    if(['Large','Extra Large'].includes(hangar(row)) && p.claim) out.push(`It needs ${hangar(row)==='Large' ? 'a large' : 'an extra-large'} hangar, and a lost one takes ${minutes(p.claim.minutes)} to come back.`);
    return out;
  }
  function otherSentence(row, a, activity, currency) {
    const other = row.other;
    if(!other) return null;
    const name = 'the '+shortName(other.row.ship.name), p = profile(other.row);
    const gains = other.gains;
    if(a.solo==='yes' && gains.includes('solo')) {
      const how = activity==='mining' ? 'you mine from the pilot seat' : activity==='salvage' ? 'you salvage from the pilot seat'
        : `its pilot fires ${p.crew_guns ? `${count(p.pilot_guns)} of its guns` : allGuns(p.pilot_guns)}`;
      return `For nights alone, look at ${name}: ${how}.`;
    }
    // Players' own reason for weighing the two comes after what this player's answers ask for.
    if(other.why && !gains.includes('jobs')) return `For ${other.why}, look at ${name}.`;
    const words = {jobs:a.who==='friend' ? 'a seat your friend can work' : 'seats your friends can work', medical:'a medical bed aboard',
      cargo:activity==='ground' ? 'loot room' : 'more cargo room', guns:profile(row).pilot_guns===0?'pilot-controlled guns':'larger pilot guns',
      size:p.claim ? 'a claim time of '+minutes(p.claim.minutes) : null};
    const reasons = gains.filter(g => words[g]).slice(0,2).map(g => words[g]);
    if(reasons.length) return `For ${join(reasons)}, look at ${name}.`;
    const cost = price(other.row, currency);
    if(gains.includes('price') && row.pick==='best' && !row.cheaper && other.row.pick==='other') return `For a cheaper start, look at ${name}${cost ? `, which costs ${currency==='usd' ? '$'+number(cost) : number(cost)+' aUEC'}` : ''}.`;
    if(other.recorded) return `Players also weigh it against ${name}.`;
    return gains.includes('price') ? `${capital(name)} costs less at ${currency==='usd'?'$'+number(cost):number(cost)+' aUEC'}.` : null;
  }
  const sentences = text => (text.match(/[^.!?]+[.!?]+/g) || []).length;
  function reason(row, report) {
    const a = report.session || normal(), activity = row.pick_for || row.activities?.find(id=>id!=='stealth') || row.activities?.[0] || a.activities[0] || 'general';
    if(a.activities.includes('stealth') && a.activities.includes('combat')) {
      if(!row.combat_fit) return [row.combat_note || 'There is no verified armed gun-damage rating for this ship in your crew configuration.'];
      if(!row.quiet) return ['A qualifying Stealth mode fit has not been established for this ship.'];
      return ['Gun damage uses the ship’s armed fit. Stealth uses its quiet power allocation.'];
    }
    if(activity==='stealth' && row.quiet) {
      const fit=row.quiet;
      if(!fit.parts.length) return ['Standard parts gave the shortest average detection range found for this ship.'];
      if(fit.stock_ranges_m) return [`With standard parts, the S2 radar can pick it up at about ${number(fit.stock_ranges_m[1])} m.`];
      return ['The standard fit did not qualify under the same power and cooling conditions.'];
    }
    const currency = report.request?.max_usd!=null ? 'usd' : 'auec';
    const first = who(a) || (report.request?.['max_'+currency]!=null ? 'It fits your ship budget.' : null);
    const coverage = a.activities.length>1 && row.activities.length===1 ? 'This pick covers '+CHOICES.find(c=>c[0]===activity)[1].toLowerCase()+'.' : null;
    const last = row.cheaper ? 'For a cheaper start, look at the '+shortName(row.cheaper.ship.name)+' at '+(currency==='usd'?'$'+number(price(row.cheaper,currency)):number(price(row.cheaper,currency))+' aUEC')+'.' : otherSentence(row, a, activity, currency);
    const give = giving(row, a, activity, row.other).slice(0,2);
    let room = 6-[first,coverage,last].filter(Boolean).length;
    // A fighting ship's reason is its fight; what it gives up comes only if there is room.
    const loss = give.length && activity!=='combat' ? [give[0]] : [];
    room -= loss.length;
    const chosen = [];
    for(const item of doing(row, a, activity).sort((x,y)=>x[2]-y[2])) {
      if(chosen.some(c=>c[0]===item[0]) || item[1]>room) continue;
      chosen.push(item); room -= item[1];
    }
    if(room>0 && give[loss.length]) {loss.push(give[loss.length]); room--;}
    const order = new Map(doing(row, a, activity).map((item,i)=>[item[0],i]));
    chosen.sort((x,y)=>order.get(x[0])-order.get(y[0]));
    const parts = [first, coverage, ...chosen.map(c=>c[0]), ...loss, last].filter(Boolean);
    const p = profile(row);
    while(parts.reduce((n,text)=>n+sentences(text),0)<4) {
      const extra = p.claim && !parts.some(t=>/minute/.test(t)) ? `A lost one is back in ${minutes(p.claim.minutes)}.`
        : p.cargo>0 && !parts.some(t=>t.includes('SCU')) ? `It carries ${number(p.cargo)} SCU.` : null;
      if(!extra) break;
      parts.splice(parts.length-(last ? 1 : 0), 0, extra);
    }
    return parts;
  }

  // ---------- Card facts ----------
  function three(ship, activities) {
    const p = ship.profile || {}, out = [];
    if(p.size) out.push(['size', p.size<=2 ? 'Small ship' : p.size<=4 ? 'Medium ship' : 'Large ship']);
    out.push(['fly', 'One person can fly it']);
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
    const alone = p.pilot_guns>0 && !p.crew_guns && !crewed ? ['Everything works from the pilot seat'] :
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
  function label(row, report) {
    if(row.stealth_label) return row.stealth_label;
    if(row.pick_for) return 'Best for '+CHOICES.find(([id])=>id===row.pick_for)[1].toLowerCase();
    const lead = report?.results?.[0], currency = report?.request?.max_usd!=null ? 'usd' : 'auec';
    if(row.pick==='other' && !report.results.some(r=>r.pick==='cheaper') && price(row,currency)!=null && price(lead,currency)!=null
      && price(row,currency)<=price(lead,currency)*.9) return 'A cheaper start';
    return {best:'Best fit', other:'The other choice', cheaper:'A cheaper start'}[row.pick] || 'Also fits';
  }
  return {CHOICES, QUESTIONS, normal, hasPreference, rank, reason, three, seven, fitsAboard, matchCarry, label, shortName, maker, otherChoice};
})();
if(typeof module!=='undefined') module.exports=SessionPicks;
