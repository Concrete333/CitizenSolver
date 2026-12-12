'use strict';
// Requests, cached build files and background jobs shared by the workbench and editor.
const jobKey = 'citizensolver-job';
let buildIndex;
const shipDetails = new Map();

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  return ShipUI.responseJSON(response);
}

async function loadBuildIndex() {
  const source=options.precomputed;
  if(!source?.ready) throw Error("Ready-made builds aren't prepared yet. Press Prepare ready-made builds under Game data and prices, or choose a fresh search under More limits.");
  if(buildIndex?.generation===source.generation && buildIndex.market_version===source.version) return buildIndex;
  const index=BuildRanking.decode(await api(source.url));
  if(index.schema!==1 || index.generation!==source.generation || index.data.revision!==options.data.revision || index.model_version!==options.model_version)
    throw Error('The game data changed. Reload the page.');
  buildIndex=index; return index;
}
async function loadShipDetail(index,entry) {
  const key=index.generation+':'+entry.ship.id;
  if(!shipDetails.has(key)) {
    const path=index.dynamic ? '/api/stock-detail?'+new URLSearchParams({generation:index.generation,ship:entry.ship.id}) :
      `/precomputed/${index.generation}/${entry.file}`;
    const promise=api(path);
    shipDetails.set(key,promise);
    promise.catch(()=>shipDetails.delete(key));
  }
  return shipDetails.get(key);
}

function clearPendingJob() {
  sessionStorage.removeItem(jobKey);
}

async function runJob(path, body) {
  const job = await api(path, body);
  sessionStorage.setItem(jobKey, JSON.stringify({id:job.id, path}));
  return await followJob(job.id, path);
}
async function followJob(id, path) {
  // The server performs the work once; the UI follows its progress.
  const preparing=path==='/api/precompute';
  let available=false;
  for (;;) {
    const state = await api('/api/jobs/' + id);
    if (state.status==='error' || state.status==='complete') {
      if (!preparing) clearPendingJob();
      if (state.status==='error') throw new Error(state.error);
      return state.result;
    }
    const p = state.progress;
    if (preparing) {
      renderPreparation({...options.preparation,...p,state:'running'});
    } else {
      if(path!=='/api/search' && p.total && !available) {
        await loadOptions(); available=options.precomputed?.ready;
        if(available) setBusy(false);
      }
      if (p.total) {$('progress').max = p.total; $('progress').value = p.done;}
      else $('progress').removeAttribute('value');
      setStatus(path!=='/api/search' && p.total ? `Preparing saved builds · ${p.ship} · ${p.done} of ${p.total} ships complete` : path.includes('refresh') ? 'Refreshing source reports…' : `Searching ${p.ship} · ${p.done} of ${p.total || '…'} ships complete`);
    }
    await new Promise(resolve => setTimeout(resolve, 800));
  }
}

async function resumePendingJob() {
  const pending = options.local_api===false ? null : JSON.parse(sessionStorage.getItem(jobKey) || 'null');
  if (!pending) return;
  if (pending.path==='/api/precompute') {
    clearPendingJob();
    return;
  }
  setBusy(true);
  const result = await followJob(pending.id, pending.path);
  if (pending.path==='/api/search') showResults(result);
  else {
    await loadOptions();
    setStatus('Prices updated.');
  }
  setBusy(false);
}
