'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const Ranking=require('../citizensolver/static/ranking.js');
const input=JSON.parse(fs.readFileSync(0,'utf8'));
if(input.encoded) {
  const decoded=Ranking.decode(input.encoded);
  assert.deepEqual(decoded,input.index);
  input.index=decoded;
}
const project=r=>({ships_considered:r.ships_considered,ships_eligible:r.ships_eligible,price_coverage:r.price_coverage,skipped:r.skipped.map(s=>s.ship).sort(),
  results:r.results.map(b=>({ship:b.ship.id,equipment:b.equipment || null,pips:b.power?.allocation || null,metrics:b.metrics,score:b.score,priority_scores:b.priority_scores || null,nondominated:b.nondominated_in_searched_candidates ?? null,budget_unknown:b.budget_unknown}))});
function equal(actual,expected,path='') {
  if(typeof expected==='number') {assert.ok(typeof actual==='number' && Math.abs(actual-expected)<=1e-11*Math.max(1,Math.abs(expected)),`${path}: ${actual} != ${expected}`); return;}
  if(expected && typeof expected==='object') {
    assert.deepEqual(Object.keys(actual).sort(),Object.keys(expected).sort(),path);
    for(const key of Object.keys(expected)) equal(actual[key],expected[key],path+'.'+key);
  } else assert.equal(actual,expected,path);
}
const times=[];
for(const [i,row] of input.cases.entries()) {
  const started=performance.now(), report=Ranking.rank(input.index,row.body);
  times.push(performance.now()-started);
  Ranking.hydrate(input.index,report,input.details);
  equal(project(report),row.expected,'case '+i+' '+row.body.goal);
}
process.stdout.write(JSON.stringify({cases:input.cases.length,ranking_ms:times,results:'Python/browser parity passed'}));
