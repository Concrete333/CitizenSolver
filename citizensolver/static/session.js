'use strict';
/* Find a ship from a player's session: who plays, for how long, doing what, one ship
   or a tool, and what comes along. Answers decide which ships qualify, the order of
   the shortlist and what each reason says. Scores come unchanged from ranking.js. */
const SessionPicks = (() => {
  const Ranking = typeof BuildRanking !== 'undefined' ? BuildRanking : require('./ranking.js');
  // The question's own words; Rescue keeps its activity name.
  const CHOICES = [
    ['combat','Fighting other ships','fighter'], ['ground','Missions on the ground','ground'], ['hauling','Moving cargo','hauler'],
    ['mining','Mining','mining'], ['salvage','Salvaging wrecks','salvage'], ['exploration','Wandering and living aboard','explorer'],
    ['racing','Racing',null], ['general','A bit of everything','capital'], ['medical','Rescue',null],
  ];
  const QUESTIONS = {
    who: ['Who plays with you?', [['alone','On my own'],['friend','One friend'],['group','A regular group of three or more']]],
    solo: ['When your friends are offline, should this ship still be useful to you alone?', [['yes','Yes'],['no','No']]],
    length: ['How long is a normal session?', [['hour','About an hour'],['few','Two or three hours'],['evening','A whole evening']]],
    activities: ['What do you want to spend it doing?', CHOICES.map(([id,label])=>[id,label])],
    fight: ['What do you want to fight?', [['players','Other players'],['small','Small AI ships'],['big','Big AI ships'],['any','A bit of everything']]],
    focus: ['One ship for everything, or the best tool for one job?', [['everything','One ship for everything'],['one_job','The best tool for one job']]],
    brings: ['What comes with you?', [['nothing','Nothing'],['vehicle','A ground vehicle'],['ship','A second small ship']]],
  };
  const WEIGHTS = {general:{cargo:40,shields:20,speed:20,handling:20}, hauling:{cargo:65,shields:15,speed:15,handling:5}};
  const COMBAT_WEIGHTS = {firepower:65,shields:25,handling:10};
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

  function shortName(name='') {
    const maker = MAKERS.find(m => name.startsWith(m+' '));
    return maker ? name.slice(maker.length+1) : name;
  }
  function maker(name='') {return MAKERS.find(m => name.startsWith(m+' ')) || '';}
  function normal(answers={}) {
    const pick = (value, allowed) => allowed.includes(value) ? value : null;
    const activities = [...new Set(Array.isArray(answers.activities) ? answers.activities : [])]
      .filter(id => CHOICES.some(([choice]) => choice===id)).slice(0,2);
    const who = pick(answers.who,['alone','friend','group']);
    return {who, ...(who && who!=='alone' && answers.jobs==='passengers'?{jobs:'passengers'}:{}), ...(who==='group' && Number.isInteger(answers.people) && answers.people>=3 ? {people:answers.people}:{}),
      ...(answers.item && ['vehicle','ship'].includes(answers.brings)?{item:answers.item}:{}), solo: who && who!=='alone' ? pick(answers.solo,['yes','no']) : null,
      length: pick(answers.length,['hour','few','evening']), activities,
      fight: activities.includes('combat') ? pick(answers.fight,['players','small','big','any']) : null,
      focus: pick(answers.focus,['everything','one_job']), brings: pick(answers.brings,['nothing','vehicle','ship'])};
  }
  const hasPreference = (a, base) => !!(a.activities.length || a.who || a.length || a.focus || a.brings ||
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
  function carry(row,a) {
    if(!['vehicle','ship'].includes(a.brings)) return 1;
    const facts=(profile(row).fits_inside || []).filter(f=>f.kind===a.brings && (!a.item || f.what===a.item));
    return facts.some(f=>f.fits!==false) ? 1 : facts.some(f=>f.fits===false && (a.item || f.all)) ? -1 : 0;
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
    return {...base, scope:'class', guided:true, role_first:true, activity, goal:index.activities[activity].goal,
      search:{...base.search, equipment_mode:'stock', duration:120, full_flight_power:true, allow_scatterguns:false, limit:50,
        weights:WEIGHTS[activity] || COMBAT_WEIGHTS}};
  }
  function passes(row, activity, a) {
    const p = profile(row);
    if(carry(row,a)<0) return false;
    if(friends(a) && a.activities.includes('exploration')) {
      const aboard=1+friends(a);
      if((p.travel_seats ?? p.seats ?? row.ship.crew ?? 0)<aboard) return false;
      if(a.length==='evening' && !(p.bunks>=aboard)) return false;
    }
    if(friends(a) && a.jobs==='passengers' && (p.seats ?? row.ship.crew ?? 0)<friends(a)+1) return false;
    if(friends(a) && a.jobs!=='passengers' && activity==='combat' && !jobs(row,activity)) return false;
    if(activity==='combat' && a.solo==='yes' && row.ship.fight && !fightFor(row,a)?.rows?.[0]) return false;
    if(friends(a) && a.jobs!=='passengers' && activity==='hauling' && !jobs(row,activity)) return false;
    return !alone(a) || soloJob(row, activity);
  }
  function key(row, a, index) {
    const activity=row.activities[0], p=profile(row), fight=activity==='combat' && fightRow(row,a);
    return [carry(row,a), a.activities.length>1 && a.focus!=='one_job' ? row.activities.length : 0,
      friends(a) && a.jobs!=='passengers' && ['combat','mining','salvage'].includes(activity) ? Math.min(jobs(row,activity),friends(a)):0,
      fight?.band ?? 0, fight && !friends(a) ? Number(!!fightFor(row,a).good):0, fight ? -fight.place:0,
      activity==='exploration' && friends(a) && a.length==='evening' ? p.quantum_range_km || 0 : 0,
      activity==='ground' && a.brings==='vehicle' ? Number(!!p.deploys):0,
      activity==='ground' && a.brings==='vehicle' && friends(a) ? Number(p.cargo>0):0,
      activity==='ground' && friends(a) ? Math.min(friends(a),p.medical?.beds || 0):0,
      activity==='hauling' && friends(a) ? p.cargo:0,
      activity==='mining' && !friends(a) ? Number(!!p.pilot_mines):0,
      a.length==='hour' ? Number(quick(row)) : 0,
      activity==='general' && a.length==='hour' ? Number((row.ship.role || '').startsWith('Starter')):0,
      a.focus==='everything' ? capabilities(row) : a.focus==='one_job' ? Number(row.activities.some(x=>builtFor(row,x,index))) : 0,
      a.activities.length>1 && a.focus!=='one_job' ? row.activities.length : 0,
      -row.position];
  }
  const ahead = (x, y) => {for(let i=0;i<x.length;i++) if(x[i]!==y[i]) return y[i]-x[i]; return 0;};
  // How it does in the fight the player picked, for the friends coming along; skipping counts as a bit of everything.
  const fightFor = (row, a) => row.ship.fight?.[a.fight || 'any'];
  const fightRow = (row, a) => fightFor(row, a)?.rows?.[Math.min(2,friends(a))] || null;
  const fightReady = index => index.fight_ready ?? index.ships.some(({ship}) => !!ship.fight);
  // For fighting, an alternative never sits more than one band below the ship it stands beside.
  const nearBand = (row, pick, activity, a) => activity!=='combat' || !fightRow(pick, a) || (fightRow(row, a)?.band ?? -1)>=fightRow(pick, a).band-1;
  function fightOrder(rows, a) {
    const listed = rows.filter(row => fightRow(row, a));
    const good = row => Number(!friends(a) && !!fightFor(row, a).good);
    return listed.sort((x,y) => fightRow(y,a).band-fightRow(x,a).band || good(y)-good(x) || fightRow(x,a).place-fightRow(y,a).place);
  }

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
    const others = rows.filter(row => row.ship.id!==pick.ship.id && row.activities.includes(activity) && nearBand(row, pick, activity, a));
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
    const fight_pending = a.activities.includes('combat') && !fightReady(index);
    const chosen = a.activities.length ? a.activities.filter(activity => activity!=='combat' || !fight_pending) : ['general'];
    const currency = base.max_usd!=null ? 'usd' : 'auec';
    const lists = {}, reports = [], requests = {};
    for(const activity of chosen) {
      const req=request(base,activity,index);
      req.session_gunners=activity==='combat'?Math.min(2,friends(a)):0;
      const report = Ranking.rank(index, req, false);
      reports.push(report); requests[activity] = report.request;
      let rows = [...report.ordered];
      if(activity==='combat') rows = fightOrder(rows, a);
      if(index.activities[activity].goal==='catalogue') {
        // Ships the game lists only for this job come before starter and mixed ships; then the lower price.
        rows.sort((x,y)=>Number(builtFor(y,activity,index))-Number(builtFor(x,activity,index))
          || (price(x,currency) ?? Infinity)-(price(y,currency) ?? Infinity));
      }
      lists[activity] = rows.filter(row => passes(row, activity, a));
    }
    const ships = new Map();
    for(const [activity, rows] of Object.entries(lists)) rows.forEach((row, position) => {
      const seen = ships.get(row.ship.id);
      if(seen) {seen.activities.push(activity); seen.position=Math.min(seen.position,position);}
      else ships.set(row.ship.id, {...row, activities:[activity], position});
    });
    const rows = [...ships.values()];
    for(const row of rows) row.fight_rating=row.activities.includes('combat')?fightRow(row,a):null;
    const keys = new Map(rows.map(row => [row, key(row,a,index)]));
    rows.sort((x,y)=>ahead(keys.get(x),keys.get(y)));
    const picks = [];
    if(chosen.length>1 && a.focus==='one_job' || fight_pending) {
      for(const activity of chosen) {
        const top = rows.find(row => row.activities.includes(activity) && !picks.includes(row));
        if(top) {top.pick_for=activity; top.pick='best'; picks.push(top);}
      }
    } else if(rows.length) {rows[0].pick='best'; picks.push(rows[0]);}
    for(const row of rows) row.other = otherChoice(row, rows, a, index, currency);
    const lead = picks[0];
    const knownSeats=r=>Math.min(1+friends(a),profile(r).seats ?? r.ship.crew ?? 0);
    const comparable=r=>(!friends(a) || lead.activities[0]!=='hauling' || knownSeats(r)>=knownSeats(lead)) && carry(r,a)>=carry(lead,a) && (a.focus==='one_job' || r.activities.length>=lead.activities.length) && (a.jobs==='passengers' || !friends(a) || !['combat','mining','salvage','hauling'].includes(lead.activities[0]) ||
      Math.min(friends(a),jobs(r,lead.activities[0]))>=Math.min(friends(a),jobs(lead,lead.activities[0])));
    const activity = lead?.pick_for || lead?.activities[0], hauling = activity==='hauling';
    const alternatives = rows.filter(r=>!picks.includes(r) && comparable(r) && nearBand(r,lead,activity,a));
    let other = lead?.other?.row && comparable(lead.other.row) ? lead.other.row : alternatives[0];
    const leadPrice = lead && price(lead,currency);
    const cheaperRows = leadPrice ? alternatives.filter(r => (hauling ? r.activities.includes('hauling') : r!==other)
      && (!lead.fight_rating || r.fight_rating?.band>=lead.fight_rating.band) && price(r,currency)!=null && price(r,currency)<=leadPrice*.9)
      .sort((x,y)=>(hauling && y.ship.cargo-x.ship.cargo) || price(x,currency)-price(y,currency)) : [];
    const tiers = row => keys.get(row).slice(0,3).join();
    const cheaper = (!hauling && cheaperRows.find(r=>tiers(r)===tiers(lead))) || cheaperRows[0];
    if(cheaper && other===cheaper) other=cheaperRows[1];
    if(other && !picks.includes(other) && picks.length<LIMIT-(hauling && cheaper ? 1 : 0)) {other.pick='other'; picks.push(other);}
    if(cheaper && picks.length<LIMIT) {cheaper.pick='cheaper'; picks.push(cheaper);}
    if(lead && other!==lead.other?.row) lead.other=null;
    const budgetPick=picks.find(r=>r.pick==='cheaper');
    if(budgetPick) lead.cheaper=budgetPick;
    const first = reports[0];
    let suggestion=null;
    if(suggest && !rows.length && base['max_'+currency]!=null) {
      const more=rankChoices(index,{...base,['max_'+currency]:null},a,false);
      const cheapest=[...more.results,...more.remaining].filter(r=>price(r,currency)!=null).sort((x,y)=>carry(y,a)-carry(x,a) || price(x,currency)-price(y,currency))[0];
      if(cheapest) {
        const amount=price(cheapest,currency), shown=rankChoices(index,{...base,['max_'+currency]:amount},a,false).results[0];
        if(shown) suggestion={ship:shown.ship.name,filter:'max_'+currency,amount,unchecked:carry(shown,a)===0};
      }
    }
    // Each row keeps the search it was ranked with, under the first activity it came from.
    return {...first, request:{...base, role_first:true, guided:true, activity:chosen[0], session:a}, requests, session:a, goal:'session',
      results:picks, remaining:rows.filter(row => !picks.includes(row)), ships_qualified:rows.length,
      fight_pending, suggestion, carrier:null, skipped:[]};
  }

  // ---------- Words ----------
  const WANT = {combat:a=>({players:'to fight other players', small:'to hunt small AI ships', big:'to take on big AI ships'}[a.fight] || 'to fight other ships')+(friends(a)?' together':''),
    ground:a=>friends(a)?'to fight on the ground together':'to run missions on the ground',
    hauling:()=>'to move cargo', mining:()=>'to mine', salvage:()=>'to salvage wrecks',
    exploration:()=>'to wander and live aboard', racing:()=>'to race', general:()=>'to do a bit of everything',
    medical:()=>'to rescue other players'};
  const HOUR = {combat:'the fight', ground:'the mission', hauling:'the run', mining:'the rocks', salvage:'the wrecks',
    racing:'the race', medical:'the rescue', exploration:'the trip', general:'playing'};
  function who(a) {
    const people = {alone:'You play alone', friend:'You play with a friend', group:'You play with a regular group'}[a.who];
    const time = {hour:'for about an hour', few:'for two or three hours', evening:'for a whole evening'}[a.length];
    const subject = [people || (time ? 'You play' : ''), time].filter(Boolean).join(' ');
    if(!a.activities.length) return subject ? subject+'.' : null;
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
  function fitsSentence(p, a, named) {
    const fits = (p.fits_inside || []).filter(f => f.kind!=='other' && f.fits!==false && (!a.item || f.what===a.item) && f!==named);
    const wanted = fits.filter(f => f.kind===(a.brings==='ship' ? 'ship' : 'vehicle'));
    if(!wanted.length) return null;
    const rest = fits.filter(f => f.kind!==wanted[0].kind && f.fits!==false).slice(0,1);
    const verb = what => /^(a|an|one|your) /i.test(what) ? 'fits' : 'fits'.slice(0,3);
    const words = f => f.what==='a ground vehicle' ? 'your ground vehicle' : f.what;
    const phrase = f => `${words(f)} ${verb(words(f))} ${f.where || 'inside'}`;
    return capital(join([phrase(wanted[0]), ...rest.map(phrase)]))+'.';
  }
  function doing(row, a, activity) {
    const p = profile(row), out = [];   // [sentence, sentence count, priority]
    const crew = friends(a), seats = p.jobs || {};
    const fight = activity==='combat' && fightRow(row, a);
    if(crew && a.jobs!=='passengers' && ['combat','mining','salvage'].includes(activity) && jobs(row,activity)<crew)
      out.push([jobs(row,activity) ? `Only ${count(jobs(row,activity))} of your ${count(crew)} friends ${jobs(row,activity)===1?'gets':'get'} a job.` : 'Your friends ride along.',1,-6]);
    if(fight) {
      // Players' own verdict first, then the four questions, the seconds, and what to fit.
      const say = fightFor(row, a).say;
      if(say && !crew) out.push([say, sentences(say), -4]);
      if(a.solo==='yes' && p.pilot_guns) out.push([`On your own, you can fire ${plural(p.pilot_guns,'gun','guns')} from the pilot seat.`,1,-5]);
      if(fight.why) out.push([fight.why, 1, -2]);
      if(fight.seconds) out.push([fight.seconds, sentences(fight.seconds), -3]);
      if(fight.fit) out.push([fight.fit, 1, -7]);
    }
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
    if(a.length==='hour' && quick(row)) {
      const goal = HOUR[activity];
      out.push([(p.size || 9)<=2 ? `This ship is small enough to land almost anywhere, so your hour goes on ${goal}.`
        : `It fits a ${hangar(row).toLowerCase()} hangar and a lost one is back in ${minutes(p.claim.minutes)}, so your hour goes on ${goal}.`, 1, 3]);
    }
    let rover = null;
    if(['ground','medical'].includes(activity)) {
      if(activity==='medical' && p.medical) out.push(['Its onboard medical facility can treat an injured player.',1,0]);
      else if(p.medical) {const [text, n]=beds(p, a); out.push([text, n, 0]);}
      else {
        rover = (p.fits_inside || []).find(f => f.medivac);
        if(rover) out.push([`${capital(rover.what)} fits ${rover.where || 'in the hold'}, so you wake up near the mission.`, 1, 0]);
      }
      if(activity!=='medical' && p.cargo>0) out.push([`It carries ${number(p.cargo)} SCU, room for the loot.`, 1, 1]);
    }
    if(['vehicle','ship'].includes(a.brings)) {const text = fitsSentence(p, a, rover); if(text) out.push([text, 1, -4]);}
    if(activity==='hauling') {
      out.push([`It carries ${number(p.cargo)} SCU.`, 1, 0]);
      if(p.loading) out.push([p.loading.text+'.', 1, 1]);
      else if(p.tractor) out.push(['A built-in tractor beam does the loading.', 1, 2]);
      else if(p.outside_racks) out.push(['Its cargo racks sit outside the hull.', 1, 2]);
    }
    if(activity==='salvage' && p.loading) out.push([p.loading.text+'.', 1, 1]);
    if(activity==='general' || a.focus==='everything') {
      const can = [p.pilot_guns>0 && 'fights', p.cargo>0 && `carries ${number(p.cargo)} SCU`,
        p.vehicle && `holds ${(p.fits_inside || []).find(f=>f.kind==='vehicle' && f.fits!==false).what}`].filter(Boolean);
      if(can.length>1) out.push([`It ${join(can)}.`, 1, 1]);
    }
    if(activity==='racing' && row.metrics?.max_speed) out.push([`Its top speed is ${number(row.metrics.max_speed)} m/s.`, 1, 0]);
    if(activity==='exploration' && crew && p.bunks) out.push([`It has ${plural(p.bunks,'bunk','bunks')}${p.quantum_range_km ? ' and can travel '+reach(p.quantum_range_km)+' on a full quantum tank' : ''}.`,1,0]);
    if(activity==='exploration' && p.cargo>0) out.push([`It carries ${number(p.cargo)} SCU of supplies and finds.`, 1, 2]);
    return out;
  }
  function giving(row, a, activity, other) {
    const p = profile(row), out = [];
    for(const fact of p.gives_up || []) {
      const applies = !fact.when || fact.when==='alone' && (alone(a) || !a.who) || fact.when==='ground' && activity==='ground' || fact.when==='ship' && a.brings==='ship';
      if(applies) out.push(a.length==='evening' && /^It is slow[,.]/.test(fact.text) ? fact.text.replace(/\.$/, ', so it suits a long evening.') : fact.text);
    }
    const light = p.pilot_guns===0 || p.gun_size!=null && p.gun_size<=2;
    if(p.cargo===0 && activity==='ground') out.push(`It has no cargo space${light ? ' and light guns' : ''}, so it gets you there and back and leaves the loot behind.`);
    else if(p.cargo===0 && ['general','hauling','exploration'].includes(activity)) out.push('It has no cargo space.');
    if(activity==='combat' && p.pilot_guns===0 && p.crew_guns>0) out.push('The pilot has no guns; its weapons need a crew.');
    else if(p.crew_guns>p.pilot_guns && other?.gains.includes('solo')!==true && (alone(a) || friends(a))) out.push('With just the pilot, most of its guns go unused.');
    if(friends(a) && a.jobs!=='passengers' && ['combat','mining','salvage'].includes(activity) && !jobs(row,activity)) out.push(a.who==='friend' ? 'Your friend gets no seat with a job, so they ride along.' : 'Your friends get no seat with a job, so they ride along.');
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
    if(gains.includes('price') && row.pick==='best' && !row.cheaper && other.row.pick==='other' && nearBand(other.row,row,activity,a) && (!row.fight_rating || other.row.fight_rating?.band>=row.fight_rating.band)) return `For a cheaper start, look at ${name}${cost ? `, which costs ${currency==='usd' ? '$'+number(cost) : number(cost)+' aUEC'}` : ''}.`;
    if(other.recorded) return `Players also weigh it against ${name}.`;
    return gains.includes('price') ? `${capital(name)} costs less at ${currency==='usd'?'$'+number(cost):number(cost)+' aUEC'}.` : null;
  }
  const sentences = text => (text.match(/[^.!?]+[.!?]+/g) || []).length;
  function reason(row, report) {
    const a = report.session || normal(), activity = row.pick_for || row.activities?.[0] || a.activities[0] || 'general';
    const currency = report.request?.max_usd!=null ? 'usd' : 'auec';
    const first = who(a) || (report.request?.['max_'+currency]!=null ? 'It fits your ship budget.' : null);
    const coverage = a.activities.length>1 && row.activities.length===1 ? 'This pick covers '+CHOICES.find(c=>c[0]===activity)[1].toLowerCase()+'.' : null;
    const last = row.cheaper ? 'For a cheaper start, look at the '+shortName(row.cheaper.ship.name)+' at '+(currency==='usd'?'$'+number(price(row.cheaper,currency)):number(price(row.cheaper,currency))+' aUEC')+'.' : otherSentence(row, a, activity, currency);
    const give = giving(row, a, activity, row.other).slice(0,2);
    let room = 6-[first,coverage,last].filter(Boolean).length;
    // A fighting ship's reason is its fight; what it gives up comes only if there is room.
    const loss = give.length && !(activity==='combat' && fightRow(row, a)) ? [give[0]] : [];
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
    const fits = (p.fits_inside || []).filter(f=>f.fits!==false && f.kind!=='other');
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
    if(row.pick_for) return 'Best for '+CHOICES.find(([id])=>id===row.pick_for)[1].toLowerCase();
    const lead = report?.results?.[0], currency = report?.request?.max_usd!=null ? 'usd' : 'auec';
    if(row.pick==='other' && (!lead.fight_rating || row.fight_rating?.band>=lead.fight_rating.band) && !report.results.some(r=>r.pick==='cheaper') && price(row,currency)!=null && price(lead,currency)!=null
      && price(row,currency)<=price(lead,currency)*.9) return 'A cheaper start';
    return {best:'Best fit', other:'The other choice', cheaper:'A cheaper start'}[row.pick] || 'Also fits';
  }
  return {CHOICES, QUESTIONS, normal, hasPreference, fightReady, rank, reason, three, seven, label, shortName, maker, quick, otherChoice};
})();
if(typeof module!=='undefined') module.exports=SessionPicks;
