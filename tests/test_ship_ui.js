'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const ui=require('../citizensolver/static/ship-ui.js');
const request={search:{weights:{firepower:65,shields:25,handling:10}}};
const report={goal:'custom',request,results:[]};
const build={ship:{id:'EXACT',name:'Test <ship>',role:'Fighter',size:2},score:.6,
  metrics:{reference_duration_dps:123,shield_hp:1000,maneuverability_score:.5},
  priority_scores:{firepower:60,shields:70,handling:50},
  reference_damage:{targets:{small:{duration_dps:300},medium:{duration_dps:69},large:{duration_dps:0}}},
  market:{rental_auec_per_day:50},budget_unknown:['AUEC'],explanation:{unknowns:['All hits','Crew unknown']}};
const original=JSON.stringify(build);
assert.equal(ui.headlines(report).length,3);
assert.deepEqual(ui.headlines(report).map(s=>s[0]),['reference_duration_dps','shield_hp','maneuverability_score']);
assert.equal(ui.headlines({goal:'shield_regen'})[0][0],'shield_regen');
assert.deepEqual(ui.headlines({goal:'cargo'}).map(s=>s[0]),['cargo_scu','shield_hp','max_speed']);
assert.equal(ui.reason(build,0,report),'Its strongest point for you: average damage per second across three target sizes, 123.');
assert.match(ui.reason({...build,alternative:'12% less damage; 40% cheaper'},1,report),/12% less damage; 40% cheaper/);
const html=ui.cardHTML(build,0,report,'<p>Full equipment evidence</p>');
assert.equal((html.match(/class="metric"/g)||[]).length,3);
for(const value of ['Small ships <strong>300','Medium ships <strong>69','Large ships <strong>0','Full equipment evidence','Rent for 50 aUEC a day','MATCH / 100','No equipment changes.','Ship price unknown in AUEC.']) assert.ok(html.includes(value),value);
const words=html.replace(/<[^>]+>/g,' ');
assert.doesNotMatch(words,/\b(DPS|HP|SCM|preference|reference|stock|unverified|modell?ed|recorded|pips?)\b/i,'Cards use plain words and leave missing facts out');
assert.ok(html.includes('Test &lt;ship&gt;'));
assert.ok(!html.includes('All hits'));
assert.ok(!html.includes('class="card-details" open'));
assert.equal(JSON.stringify(build),original,'Presentation must not mutate scores, metrics or the saved build');
assert.ok(!ui.cardHTML({...build,reference_damage:undefined},0,report,'').includes('Damage per second against'),'No ship-size damage, no line');
const upgrade={...report,request:{...request,upgrade:true}};
const fightCard=ui.cardHTML({...build,combat_outcome:{opponent:'players',wins:45,trials:54,baseline_wins:31,baseline_stock:true},shopping:{items:[{quantity:4}],total:null}},0,upgrade,'');
assert.match(fightCard,/Wins 45 of 54 duels, up from 31 with its standard parts\./);
assert.doesNotMatch(fightCard,/fight score|price incomplete|price isn't known/i);
const crewSummary=ui.combatSummary({people:2,baseline_stock:true,wins:42,trials:54,baseline_wins:42,
  alone:{wins:36,trials:54,baseline_wins:30}});
assert.equal(crewSummary,'With 2 aboard, it wins 42 of 54 duels, the same as with its standard parts. Alone, it wins 36 of 54 duels, up from 30 with its standard parts.');
const stock={metrics:{...build.metrics,reference_duration_dps:100}};
const better=ui.cardHTML({...build,stock_comparison:{result:stock},upgrade_baseline_score:.5,swaps:{a:'x'},shopping:{total:2500,items:[{id:'x',quantity:1}]},upgrade_offer:'Lowest complete parts cost found at this score'},0,upgrade,'');
assert.match(better,/Lowest cost found for this result/);
assert.match(better,/Match: 50 with standard parts, 60 with these\./);
assert.match(better,/Parts to buy: 1 · 2,500 aUEC/);
assert.match(better,/\+23 vs standard parts/);
const peak={...build,score:6000,metrics:{...build.metrics,shield_hp:6000},shopping:{total:30000,items:[{name:'Max',quantity:2}]}};
const step={...build,score:5160,metrics:{...build.metrics,shield_hp:5160},shopping:{total:15000,items:[{name:'Step',quantity:1}]},upgrade_offer:'Lower-cost shield improvement'};
const cheaper=ui.cardHTML(step,1,{...upgrade,goal:'shields',results:[peak,step]},'');
assert.match(cheaper,/15,000 aUEC less.*shield HP 6,000 → 5,160/);
assert.doesNotMatch(cheaper,/same shield strength|aUEC more/);
const noGain={...build,upgrade_improves_stock:false,upgrade_offer:'No gain over stock found for this goal',shopping:{items:[],total:0}};
const capped={...upgrade,goal:'shields',request:{...upgrade.request,max_parts_auec:0}};
const cappedCard=ui.cardHTML(noGain,0,capped,'');
assert.match(cappedCard,/No improvement found within this parts budget\./);
assert.match(cappedCard,/Nothing to buy\./);
assert.doesNotMatch(cappedCard,/already (at its|the) best/i);
assert.match(ui.cardHTML(noGain,0,{...capped,request:upgrade.request},''),/match the best result found/i);
assert.match(ui.cardHTML(noGain,0,{...capped,goal:'fitted_combat'},''),/No improvement found within this parts budget\./);
const offer=(shop,price,extra={})=>({shop,price,system:'Stanton',reported_at:1793019134,...extra});
const part=(id,quantity,offers)=>({id,name:id,quantity,offers});
const tarantula=part('Tarantula GT-870 Mark 3 Cannon',6,[
  offer('Ship Weapons - Crusader Showroom - Orison',60115),
  offer('Ship Weapons - HUR-L5',60115,{reported_at:1789210173})]);
let plan=ui.shoppingPlans([tarantula]);
assert.equal(plan.cheapest.total,360690);
assert.equal(plan.cheapest.stops.length,1);
assert.equal(plan.fewer,null);
const singleHTML=ui.shoppingHTML({shopping:{items:[tarantula]}});
assert.match(singleHTML,/360,690 aUEC/);
assert.match(singleHTML,/6 × Tarantula GT-870 Mark 3 Cannon/);
assert.match(singleHTML,/Ship Weapons - Crusader Showroom - Orison/);
assert.match(singleHTML,/Stanton/);
assert.match(singleHTML,/26 Oct 2026/);
assert.doesNotMatch(singleHTML,/Fewest seller stops/);
const mixedBasket=[{...tarantula,quantity:5},part('Quarreler Cannon',1,[
  offer('Ship Weapons - Pyro Gateway (Stanton)',78903),
  offer('Ship Weapons - HUR-L5',83055)])];
plan=ui.shoppingPlans(mixedBasket);
assert.deepEqual([plan.cheapest.total,plan.cheapest.stops.length,plan.fewer.total,plan.fewer.stops.length],[379478,2,383630,1]);
assert.equal(plan.fewer.stops[0].shop,'Ship Weapons - HUR-L5');
assert.match(ui.shoppingHTML({shopping:{items:mixedBasket}}),/Fewest seller stops/);
const differentLocations=[part('A',1,[offer('Store',10,{location:['Moon A']})]),
  part('B',1,[offer('Store',10,{location:['Moon B']})])];
assert.equal(ui.shoppingPlans(differentLocations).cheapest.stops.length,2);
const sameTerminal=[part('A',1,[offer('Shop north',10,{terminal_id:21,location:['Area 18'],source_id:1})]),
  part('B',1,[offer('Shop North',10,{terminal_id:21,location:['Area 18'],source_id:2})])];
assert.equal(ui.shoppingPlans(sameTerminal).cheapest.stops.length,1,'Group by the terminal rather than the quote ID or display capitalization');
const tied=[part('A',1,[offer('West',10),offer('Center',10)]),part('B',1,[offer('East',10),offer('Center',10)])];
plan=ui.shoppingPlans(tied);
assert.equal(plan.cheapest.stops.length,1,'Consolidate equally cheap quotes before showing another route');
assert.equal(plan.fewer,null);
const incomplete=ui.shoppingHTML({shopping:{total:800,items:[tarantula,
  part('<Cooler>',1,[offer('Seller <unknown>',null)]),part('Shield',2,[offer('',220)]),part('Radar',1,[])]}},true);
for(const expected of ['Total incomplete','Known subtotal','No price recorded at Seller &lt;unknown&gt;',
  'No seller recorded for the price','No seller or price recorded','Quotes kept with this build']) assert.ok(incomplete.includes(expected),expected);
assert.doesNotMatch(incomplete,/Fewest seller stops|Cheapest basket|800 aUEC|<Cooler>/);
assert.equal(ui.portLabel({path:['hardpoint_shield_generator_A']}),'Shield generator A');
assert.equal(ui.portLabel({path:['hardpoint_powerplant_02']}),'Power plant 2');
const starting={ship:{id:'EXACT'},data:{revision:'patch'},model_version:'model',
  equipment:{left:'rhada',right:'bulwark',rear:'gun'},
  loadout:[{port:'left',id:'rhada',name:'Rhada'},{port:'right',id:'bulwark',name:'Bulwark'}]};
const installation={...starting,equipment:{left:'bulwark',right:'rhada',rear:'gun'},loadout:[
  {port:'left',id:'bulwark',name:'Bulwark',changed:false,path:['hardpoint_shield_generator_left']},
  {port:'right',id:'rhada',name:'Rhada',changed:true,path:['hardpoint_shield_generator_right']},
  {port:'rear',id:'gun',name:'Rear gun',changed:false,path:['hardpoint_rear_turret','hardpoint_weapon_01']}],
  shopping:{items:[]}};
const moveHTML=ui.installationHTML({...installation,parts_owned:starting.equipment,stock_comparison:{result:starting}});
assert.match(moveHTML,/data-port="left"><strong>Shield generator left<\/strong> · Rhada → Bulwark/);
assert.match(moveHTML,/data-port="right"><strong>Shield generator right<\/strong> · Bulwark → Rhada/);
assert.doesNotMatch(moveHTML,/Rear gun/);
assert.match(ui.shoppingHTML(installation),/Nothing to buy/);
assert.equal(ui.installationHTML({...installation,parts_owned:installation.equipment}),'');
const factoryHTML=ui.installationHTML(installation,[{port:'right',stock:'bulwark',choices:installation.loadout}]);
assert.match(factoryHTML,/From the ship’s standard parts/);
assert.match(factoryHTML,/data-port="right"><strong>Shield generator right<\/strong> · Bulwark → Rhada/);
assert.doesNotMatch(factoryHTML,/data-port="left"/);
const archiveHTML=ui.installationHTML({...installation,stock_comparison:{result:{...starting,data:{revision:'other'}}}});
assert.match(archiveHTML,/Shield generator right<\/strong> · Starting part not recorded → Rhada/);
assert.doesNotMatch(archiveHTML,/Bulwark/);
assert.match(ui.installationHTML({...installation,loadout:undefined}),/Starting parts are missing from this save/);
assert.equal(ui.partKind('WeaponGun',3),'Gun, size 3');
assert.equal(ui.plainAlternative('Lower purchase budget · 30% less ship price (aUEC) (10 → 7); preference score 5.1% below best'),'Costs less: 30% less price (10 → 7), scores 5.1% lower');
const ships=[{id:'RSI_Meteor_TEMP_LaserRepeater',name:'RSI Meteor',role:'Medium Fighter',review_status:'unknown'},
  {id:'RSI_Meteor',name:'RSI Meteor',role:'Medium Fighter',review_status:'player'},
  {id:'ANVL_Hornet',name:'Hornet',role:'Fighter',review_status:'player'}];
const market={ships:{rsi_meteor:{auec:1234567}}};
const rows=ui.pickerRows(ships,market,'medium fighter');
assert.deepEqual(rows.map(s=>s.id),['RSI_Meteor','RSI_Meteor_TEMP_LaserRepeater']);
assert.match(rows[0].label,/RSI Meteor.*Medium Fighter.*1,234,567 aUEC/);
assert.ok(!rows[0].label.includes('RSI_Meteor'));
assert.match(rows[1].label,/TEMP Laser Repeater · Medium Fighter$/,'A missing price is left out');
assert.equal(ui.pickerRows(ships,market,'RSI_Meteor_TEMP')[0].id,ships[0].id);
assert.equal(ui.pickerRows(ships,market,'no such ship').length,0);
for(const url of ['javascript:alert(1)','https://evil.example/image.jpg','http://api.fleetyards.net/x','https://user:pass@api.fleetyards.net/x']) assert.equal(ui.imageURL(url),null);
assert.match(ui.previewHTML(ships[1],{}),/ship-pic-none.*<span>Meteor<\/span>/);
assert.match(ui.previewHTML(ships[1],{image_url:'https://api.fleetyards.net/picture.webp'}),/alt="Meteor".*referrerpolicy="no-referrer"/);
const art=ui.previewHTML({...ships[1],art:'meteor'},{image_url:'https://api.fleetyards.net/picture.webp'});
assert.match(art,/src="https:\/\/theconcretefoundry\.com\/img\/ships\/meteor-800\.webp"/,'The shop\'s own picture comes first');
assert.match(art,/meteor-400\.webp 400w/);
assert.doesNotMatch(ui.previewHTML({...ships[1],art:'"><script>'},{}),/<script>/,'Only plain slugs become picture addresses');
const page=fs.readFileSync(path.join(__dirname,'../citizensolver/static/index.html'),'utf8');
assert.ok(page.indexOf('class="panel library-panel"')>page.indexOf('id="results"'));
const scripts=Array.from(page.matchAll(/<script defer src="\/(.+?\.js)"><\/script>/g),match=>match[1]);
assert.equal(new Set(scripts).size,scripts.length,'Each script loads once');
for(const name of ['ship-ui.js','api.js','preferences.js','finder.js','comparison.js']) {
  assert.ok(scripts.includes(name) && scripts.indexOf(name)<scripts.indexOf('app.js'),name+' loads before app.js');
}
console.log('Ship UI: plain cards, unchanged values, exact picker identities, missing/unsafe images and library order passed.');

const miningNote=ui.miningNote({role:'Light Mining',role_facts:['Pitman Mining Laser','Drake Ore Pod']},['Light Mining']);
assert.match(miningNote,/Pitman Mining Laser.*Drake Ore Pod/);
assert.match(miningNote,/mining parts stay as they are/);
const stats=ui.comparisonRows([{metrics:{duration_dps:200,reference_duration_dps:150,em:1200,ir:900,signature:1400}}]);
assert.match(stats,/Gun damage per second, before armor<\/th><td>200/);
assert.match(stats,/>Average damage per second across three target sizes<\/th><td>150/);
assert.match(stats,/Power signature<\/th><td>1,200/);
assert.match(stats,/Heat signature<\/th><td>900/);
assert.match(stats,/Radar signature<\/th><td>1,400/);
assert.doesNotMatch(stats,/Shield strength/,'Numbers no build has are left out');
const coolingUsed=(demand,available=100)=>new Map(ui.operatingRows({cooling:{demand,available}})).get('Cooling used');
assert.equal(coolingUsed(99.8),'99.8% · 99.8 of 100');
assert.equal(coolingUsed(99.999),'Just under 100%');
assert.equal(coolingUsed(100),'100% · At capacity · 100 of 100');
assert.equal(coolingUsed(100.001),'Just over 100%');
assert.equal(coolingUsed(100.2),'100.2% · 100.2 of 100');
assert.equal(coolingUsed(5,0),'5 of 0');
assert.equal(ui.comparisonLimits,'');
const comparisonOptions={data:{revision:'current'},model_version:'model',market:{ships:{exact:{auec:4309200,usd:90}}}};
const openedStock={...build,market:undefined,data:comparisonOptions.data,model_version:'model'};
assert.deepEqual(ui.comparisonMarket(openedStock,comparisonOptions),{auec:4309200,usd:90});
assert.deepEqual(ui.comparisonMarket({...openedStock,data:{revision:'archived'}},comparisonOptions),{});
assert.deepEqual(ui.comparisonMarket({...openedStock,market:{auec:null,usd:null}},comparisonOptions),{auec:null,usd:null});
assert.deepEqual(ui.comparisonMarket({...openedStock,market:{auec:1000,usd:25}},comparisonOptions),{auec:1000,usd:25});
const mounts=['loadout.38.loadout.0','loadout.39.loadout.0'];
assert.deepEqual(ui.ammunitionColumns(Object.fromEntries(mounts.map(port=>[port,12])),
  mounts.map(port=>({port,name:'Mantis GT-220'})),
  [{port:mounts[0],path:['hardpoint_left_wing']},{port:mounts[1],path:['hardpoint_right_wing']}]),[
  {port:mounts[0],label:'Mantis GT-220 · Gun 1 · Left wing'},
  {port:mounts[1],label:'Mantis GT-220 · Gun 2 · Right wing'},
]);
const mixed=ui.pickerRows([{id:'mission',name:'A Cutlass mission',role:'Military',review_status:'unknown'},
  {id:'player',name:'Z Cutlass',role:'Freight',review_status:'player'}],{ships:{player:{auec:100,in_game_listing:true}}},'cutlass');
assert.equal(mixed[0].id,'player','Reviewed purchasable records sort first across different display names');
(async()=>{
  await assert.rejects(()=>ui.responseJSON({ok:false,status:404,json:async()=>{throw SyntaxError('HTML');}}),/error 404/);
  await assert.rejects(()=>ui.responseJSON({ok:true,json:async()=>{throw SyntaxError('HTML');}}),/could not be read/);
  await assert.rejects(()=>ui.responseJSON({ok:false,status:409,json:async()=>({error:'A search is running'})}),/A search is running/);
  console.log('Plain cards, slot names, global picker priority and file-error messages passed.');
})().catch(error=>{console.error(error);process.exitCode=1;});
