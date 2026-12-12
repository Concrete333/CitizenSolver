'use strict';
// Guided picks and detailed builds keep separate comparison lists.
const compareShips = [];
const plainCompare=[];
function renderPlainCompare(moveFocus=true) {
  const section=$('ship-comparison'); section.hidden=!plainCompare.length;
  if(!plainCompare.length) return;
  section.innerHTML=`<div class="compare-head"><h3>Compare ships</h3><button type="button" class="link-btn" id="clear-ship-comparison">Clear</button></div>${ShipUI.plainCompareHTML(plainCompare,options.activities,options.fitted_reference)}`;
  $('clear-ship-comparison').onclick=()=>{plainCompare.length=0;section.hidden=true;};
  if(moveFocus) focusSection(section.querySelector('h3'));
}
async function compareResult(report,row) {
  if(report.session) {
    const position=plainCompare.findIndex(r=>r.ship.id===row.ship.id);
    if(position>=0) plainCompare[position]=row;
    else {if(plainCompare.length===3) plainCompare.shift(); plainCompare.push(row);}
    renderPlainCompare(); return;
  }
  if(!stockSources.has(report)) {addComparison(row); return;}
  setBusy(true);
  try {
    addComparison(await stockBuild(report,row));
    if(retryAction) setStatus('Added to comparison.');
  } catch(error) {
    setStatus(error.message,'error',()=>compareResult(report,row));
    focusSection($('search-status'));
  } finally {setBusy(false);}
}
function addComparison(build,name=build.ship.name,scenario={}) {
  const identity=BuildLibrary.fitIdentity(build,scenario);
  if(!compareShips.some(row=>row.identity===identity)) {
    if(compareShips.length===4) compareShips.shift();
    compareShips.push({build:structuredClone(build),market:structuredClone(ShipUI.comparisonMarket(build,options)),name,identity,scenario:{...scenario}});
  }
  renderShipComparison();
  focusSection($('ship-comparison').querySelector('h3'));
}
function renderShipComparison() {
  if(view==='guided') return renderPlainCompare(false);
  const section=$('ship-comparison'); section.hidden=!compareShips.length;
  const builds=compareShips.map(({build})=>build);
  const modes=builds.some(BuildLibrary.isStealth) ? builds.map(build=>BuildLibrary.isStealth(build)?'Stealth mode':'Normal') : [];
  const row=(label,cells)=>cells.some(c=>c!=null && c!=='')?`<tr><th scope="row">${label}</th>${cells.map(c=>`<td>${c==null || c===''?'—':c}</td>`).join('')}</tr>`:'';
  section.innerHTML=`<h3>Compare</h3><p class="hint">Add up to four builds.</p><div class="table-wrap"><table><thead><tr><th></th>${compareShips.map(({build,name})=>`<th scope="col">${escapeHTML(name)}<br><small>${Object.keys(build.swaps || {}).length?'New parts':'Standard parts'}</small></th>`).join('')}</tr></thead><tbody>
    ${ShipUI.comparisonRows(builds,modes)}
    ${row('Ship price in game (aUEC)',compareShips.map(({market})=>market.auec?number(market.auec):null))}
    ${row('Pledge price ($)',compareShips.map(({market})=>market.usd?number(market.usd):null))}
    ${row('Parts to buy (aUEC)',compareShips.map(({build})=>build.shopping?.total!=null?number(build.shopping.total):null))}
    ${row('Selected fight',compareShips.map(({build,scenario})=>{const f=build.combat_outcome || scenario.combat;return f?escapeHTML([f.opponent,number(f.people)+' aboard',ShipUI.combatSummary(f)].filter(Boolean).join(' · ')):null;}))}
    ${row('Weapon calculation',compareShips.map(({scenario})=>scenario.duration!=null?`${number(scenario.duration)} seconds, ${number(scenario.hit_fraction*100)}% of shots hit`:null))}</tbody></table></div>
    <button type="button" class="quiet" id="clear-ship-comparison">Clear comparison</button>`;
  $('clear-ship-comparison').onclick=()=>{compareShips.length=0;renderShipComparison();};
}
