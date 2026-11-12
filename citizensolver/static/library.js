'use strict';
const BuildLibrary = (() => {
  const key = 'citizensolver-builds-v1';
  const clone = value => JSON.parse(JSON.stringify(value));
  function validate(entry) {
    const b = entry?.result;
    if (entry?.schema !== 1 || typeof entry.id !== 'string' || typeof entry.name !== 'string' ||
        !b?.ship?.id || !b.data?.revision || !b.model_version || !b.power?.allocation ||
        !b.equipment || !b.metrics || !entry.request?.search || !entry.locks || !entry.scenario)
      throw new Error('This is not a complete CitizenSolver saved build (schema 1).');
    const numeric=value=>typeof value==='number' && Number.isFinite(value);
    if (!Object.values(b.metrics).every(v=>v===null || numeric(v)) ||
        !Object.values(b.equipment).every(v=>typeof v==='string') ||
        !Object.values(b.power.allocation).every(v=>Number.isInteger(v) && v>=0) ||
        !numeric(entry.scenario.duration) || entry.scenario.duration<1 || entry.scenario.duration>3600 ||
        !numeric(entry.scenario.hit_fraction) || entry.scenario.hit_fraction<0 || entry.scenario.hit_fraction>1)
      throw new Error('Saved build values or scenario settings are invalid.');
    return entry;
  }
  function create(name, result, request, locks = {}, scenario = {}, id = globalThis.crypto.randomUUID()) {
    if (!name.trim()) throw new Error('Give the build a name.');
    return validate(clone({schema:1, id, name:name.trim().slice(0,120), saved_at:new Date().toISOString(),
      result, request, locks, scenario:{duration:result.scenario.duration_seconds, hit_fraction:1, ...scenario}}));
  }
  function read(storage) {
    const entries = JSON.parse(storage.getItem(key) || '[]');
    if (!Array.isArray(entries)) throw new Error('Saved library is unreadable. Export browser storage before resetting it.');
    return entries.map(validate);
  }
  function save(storage, entry) {
    validate(entry);
    const entries = read(storage), at = entries.findIndex(e => e.id === entry.id);
    if (at < 0) entries.push(clone(entry)); else entries[at] = clone(entry);
    storage.setItem(key, JSON.stringify(entries));
    return entry;
  }
  function duplicate(entry, name, id = globalThis.crypto.randomUUID()) {
    return {...clone(validate(entry)), id, name:name || entry.name + ' · experiment', saved_at:new Date().toISOString(), parent_id:entry.id};
  }
  function current(entry, data, model) {return entry.result.data.revision === data.revision && entry.result.model_version === model;}
  function spec(entry) {
    const b = entry.result;
    return {ship:b.ship.id, equipment:b.equipment, pips:b.power.allocation, duration:b.scenario.duration_seconds,
      profile:b.scenario.power_profile, revision:b.data.revision, model_version:b.model_version};
  }
  function differences(before, after) {
    const changes = [];
    for (const section of ['metrics','equipment']) {
      for (const key of new Set([...Object.keys(before[section] || {}), ...Object.keys(after[section] || {})])) {
        const a = before[section]?.[key], b = after[section]?.[key];
        if (a !== b) changes.push({section, key, before:a ?? null, after:b ?? null});
      }
    }
    return changes;
  }
  return {create, read, save, duplicate, validate, current, spec, differences, clone};
})();
if (typeof module !== 'undefined') module.exports = BuildLibrary;
