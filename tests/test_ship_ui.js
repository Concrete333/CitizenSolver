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
assert.match(ui.reason(build,0,report),/39 of its 60 preference points/);
assert.match(ui.reason({...build,alternative:'12% less damage; 40% cheaper'},1,report),/12% less damage; 40% cheaper/);
const html=ui.cardHTML(build,0,report,'<p>Full equipment evidence</p>');
assert.equal((html.match(/class="metric"/g)||[]).length,3);
for(const value of ['Small <strong>300','Medium <strong>69','Large <strong>0','Full equipment evidence','50 aUEC / day rental','Purchase price unknown','Purchase budget not verified']) assert.ok(html.includes(value),value);
assert.ok(html.includes('Test &lt;ship&gt;'));
assert.ok(!html.includes('All hits'));
assert.ok(!html.includes('class="card-details" open'));
assert.equal(JSON.stringify(build),original,'Presentation must not mutate scores, metrics or the saved build');
report.results=[build,{...build,explanation:{unknowns:['All hits','Crew unknown','Budget cannot be checked: AUEC']}}];
const limits=ui.limitsHTML(report);
assert.equal((limits.match(/All hits/g)||[]).length,1);
assert.equal((limits.match(/Crew unknown/g)||[]).length,1);
assert.ok(!limits.includes('Budget cannot be checked:'));
assert.ok(ui.cardHTML({...build,reference_damage:undefined},0,report,'').includes('Small <strong>—'));
const ships=[{id:'RSI_Meteor_TEMP_LaserRepeater',name:'RSI Meteor',role:'Medium Fighter',review_status:'unknown'},
  {id:'RSI_Meteor',name:'RSI Meteor',role:'Medium Fighter',review_status:'player'},
  {id:'ANVL_Hornet',name:'Hornet',role:'Fighter',review_status:'player'}];
const market={ships:{rsi_meteor:{auec:1234567}}};
const rows=ui.pickerRows(ships,market,'medium fighter');
assert.deepEqual(rows.map(s=>s.id),['RSI_Meteor','RSI_Meteor_TEMP_LaserRepeater']);
assert.match(rows[0].label,/RSI Meteor.*Medium Fighter.*1,234,567 aUEC/);
assert.ok(!rows[0].label.includes('RSI_Meteor'));
assert.match(rows[1].label,/TEMP Laser Repeater.*Price unknown/);
assert.equal(ui.pickerRows(ships,market,'RSI_Meteor_TEMP')[0].id,ships[0].id);
assert.equal(ui.pickerRows(ships,market,'no such ship').length,0);
for(const url of ['javascript:alert(1)','https://evil.example/image.jpg','http://api.fleetyards.net/x','https://user:pass@api.fleetyards.net/x']) assert.equal(ui.imageURL(url),null);
assert.match(ui.previewHTML(ships[1],{}),/Picture unavailable/);
assert.match(ui.previewHTML(ships[1],{image_url:'https://api.fleetyards.net/picture.webp'}),/alt="RSI Meteor".*referrerpolicy="no-referrer"/);
const page=fs.readFileSync(path.join(__dirname,'../citizensolver/static/index.html'),'utf8');
assert.ok(page.indexOf('class="panel library-panel"')>page.indexOf('id="results"'));
assert.ok(page.indexOf('/ship-ui.js')<page.indexOf('/app.js'));
console.log('Ship UI: compact cards, unchanged values, shared caveats, exact picker identities, missing/unsafe images and library order passed.');

const activities={combat:{goal:'custom'},mining:{goal:'catalogue'}};
const guided=ui.guidedRequest({data:{revision:'r'},model_version:'m',activities},'combat',{max_auec:5000000,ship_size:'small'});
assert.equal(guided.search.equipment_mode,'stock');
assert.equal(guided.search.limit,5);
assert.equal(guided.role_first,true);
assert.equal(ui.guidedRequest({data:{revision:'r'},activities},'mining').goal,'catalogue');
const stockHTML=ui.cardHTML({...build,explanation:{crew:{rated_capacity:1}},market:{image_url:'https://api.fleetyards.net/ship.png',auec:5000}},0,{...report,request:guided},'Stock details');
assert.match(stockHTML,/STOCK EQUIPMENT/);
assert.match(stockHTML,/Choose ship &amp; see upgrades|Choose ship & see upgrades/);
assert.match(stockHTML,/rated capacity 1/);
assert.ok(!stockHTML.includes('Rated handling'));
assert.match(stockHTML,/img .*alt="Test &lt;ship&gt;"/);
const mixed=ui.pickerRows([{id:'mission',name:'A Cutlass mission',role:'Military',review_status:'unknown'},
  {id:'player',name:'Z Cutlass',role:'Freight',review_status:'player'}],{ships:{player:{auec:100,in_game_listing:true}}},'cutlass');
assert.equal(mixed[0].id,'player','Reviewed purchasable records sort first across different display names');
(async()=>{
  await assert.rejects(()=>ui.responseJSON({ok:false,status:404,json:async()=>{throw SyntaxError('HTML');}}),/HTTP 404/);
  await assert.rejects(()=>ui.responseJSON({ok:true,json:async()=>{throw SyntaxError('HTML');}}),/unreadable/);
  await assert.rejects(()=>ui.responseJSON({ok:false,status:409,json:async()=>({error:'A search is running'})}),/A search is running/);
  console.log('Guided stock requests, role browsing, plain cards, global picker priority and file-error messages passed.');
})().catch(error=>{console.error(error);process.exitCode=1;});
