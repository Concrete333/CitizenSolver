'use strict';
const BuildLibrary = (() => {
  const key = 'citizensolver-builds-v1';
  const clone = value => JSON.parse(JSON.stringify(value));
  const stealthProfile = 'stealth_mode';
  const isStealth = build => build?.scenario?.power_profile === stealthProfile;
  const validAllocation = pips => pips && typeof pips==='object' && !Array.isArray(pips) &&
    Object.values(pips).every(v=>Number.isInteger(v) && v>=0);
  const validNormalPower = power => power && ['damage','balanced','stealth'].includes(power.profile) &&
    validAllocation(power.allocation);
  const validGunOwnership=value=>value==null || (typeof value==='string' && /^[0-9a-f]+$/i.test(value));
  const ownershipMatches=(saved,expected)=>(saved ?? null)===(expected ?? null);
  function validate(entry) {
    const b = entry?.result;
    if (entry?.schema !== 1 || typeof entry.id !== 'string' || typeof entry.name !== 'string' ||
        !b?.ship?.id || !b.data?.revision || !b.model_version || !b.power?.allocation ||
        !b.equipment || !b.metrics || !entry.request?.search || !entry.locks || !entry.scenario)
      throw new Error('This is not a complete CitizenSolver saved build (schema 1).');
    const numeric=value=>typeof value==='number' && Number.isFinite(value);
    if (!Object.values(b.metrics).every(v=>v===null || numeric(v)) ||
        !validGunOwnership(b.gun_ownership) ||
        !Object.values(b.equipment).every(v=>typeof v==='string') ||
        !validAllocation(b.power.allocation) ||
        (entry.scenario.normal_power!=null && (!isStealth(b) || !validNormalPower(entry.scenario.normal_power))) ||
        !numeric(entry.scenario.duration) || entry.scenario.duration<1 || entry.scenario.duration>3600 ||
        !numeric(entry.scenario.hit_fraction) || entry.scenario.hit_fraction<0 || entry.scenario.hit_fraction>1)
      throw new Error('Saved build values or scenario settings are invalid.');
    return entry;
  }
  function create(name, result, request, locks = {}, scenario = {}, id = globalThis.crypto.randomUUID()) {
    if (!name.trim()) throw new Error('Give the build a name.');
    return validate(clone({schema:1, id, name:name.trim().slice(0,120), saved_at:new Date().toISOString(),
      result, request, locks, scenario:{duration:result.scenario?.duration_seconds, hit_fraction:1, ...scenario}}));
  }
  function read(storage) {
    const entries = JSON.parse(storage.getItem(key) || '[]');
    if (!Array.isArray(entries)) throw new Error('Saved library is unreadable. Export browser storage before resetting it.');
    return entries.map(validate);
  }
  function availableName(name, entries) {
    const names = new Set(entries.map(entry=>entry.name));
    if (!names.has(name)) return name;
    let revision = 1, candidate;
    do {
      const suffix = revision===1 ? ' · revision' : ` · revision ${revision}`;
      candidate = name.slice(0,120-suffix.length).trimEnd() + suffix;
      revision++;
    } while (names.has(candidate));
    return candidate;
  }
  function save(storage, entry, {distinctName = false} = {}) {
    validate(entry);
    const entries = read(storage), at = entries.findIndex(e => e.id === entry.id);
    if (at < 0) {
      if (distinctName) entry = {...entry, name:availableName(entry.name, entries)};
      entries.push(clone(entry));
    } else entries[at] = clone(entry);
    storage.setItem(key, JSON.stringify(entries));
    return entry;
  }
  function duplicate(entry, name, id = globalThis.crypto.randomUUID()) {
    return {...clone(validate(entry)), id, name:name || entry.name + ' · copy', saved_at:new Date().toISOString(), parent_id:entry.id};
  }
  function rename(storage, entry, name) {
    if (!name.trim()) throw new Error('Give the build a name.');
    return save(storage, {...entry, name:name.trim().slice(0,120)});
  }
  function remove(storage, id) {
    storage.setItem(key, JSON.stringify(read(storage).filter(entry=>entry.id!==id)));
  }
  function compatibility(result, data, model, gunOwnership) {
    if (result.data.revision!==data.revision || result.model_version!==model) return 'older_data';
    return ownershipMatches(result.gun_ownership,gunOwnership) ? null : 'gun_ownership';
  }
  function current(entry, data, model, gunOwnership) {return compatibility(entry.result,data,model,gunOwnership)===null;}
  function spec(entry) {
    const b = entry.result;
    if(!b.scenario?.duration_seconds) throw Error('This saved result is missing its original firing duration. You can still view and export it.');
    return {...(entry.request.combat?{combat:entry.request.combat}:{}),...(Number.isInteger(entry.request.people)?{people:entry.request.people}:{}),
      ...(b.fight_ports?{fight_ports:b.fight_ports}:{}),ship:b.ship.id, equipment:b.equipment, pips:b.power.allocation, duration:b.scenario.duration_seconds,
      profile:b.scenario.power_profile, revision:b.data.revision, model_version:b.model_version, mounts:b.mounts || {},
      ...(b.gun_ownership===undefined ? {} : {gun_ownership:b.gun_ownership})};
  }
  function fitIdentity(build, scenario = {}) {
    const ordered=value=>Object.entries(value || {}).sort(([a],[b])=>a.localeCompare(b));
    const duration=build.scenario?.duration_seconds;
    return JSON.stringify([build.ship.id,build.data?.revision,build.model_version,build.gun_ownership ?? null,build.equipment?null:build.kind || build.id,
      ordered(build.equipment),build.fight_ports || null,ordered(build.mounts),ordered(build.power?.allocation),isStealth(build),
      duration,scenario.duration ?? duration,scenario.hit_fraction ?? 1, ordered(scenario.combat || build.combat_outcome)]);
  }
  const shareLimit = 65536;
  function validateShare(value) {
    const map = (v, check) => v && typeof v === 'object' && !Array.isArray(v) && Object.values(v).every(check);
    const string = v => typeof v === 'string' && v.length > 0;
    const s = value?.build, scenario = value?.scenario;
    if (value?.schema !== 1 || !string(value.name) || value.name.length > 120 ||
        !s || ![s.ship,s.revision,s.model_version].every(string) || !validGunOwnership(s.gun_ownership) ||
        !map(s.equipment,string) || !map(s.pips,v=>Number.isInteger(v) && v>=0) ||
        (s.fight_ports!=null && !(Array.isArray(s.fight_ports) && s.fight_ports.every(string))) || !map(s.mounts || {},v=>v==='fixed') || !map(value.locks,string) ||
        !map(value.request,()=>true) || !map(value.request.search,()=>true) ||
        !scenario || !Number.isFinite(scenario.duration) || scenario.duration<1 || scenario.duration>3600 ||
        !Number.isFinite(scenario.hit_fraction) || scenario.hit_fraction<0 || scenario.hit_fraction>1 ||
        (scenario.normal_power!=null && (s.profile!==stealthProfile || !validNormalPower(scenario.normal_power))) ||
        Object.entries(value.locks).some(([p,id])=>s.equipment[p]!==id))
      throw new Error('Incomplete or invalid CitizenSolver share link.');
    return value;
  }
  async function shareLink(entry, base) {
    validate(entry);
    const value = validateShare({schema:1, name:entry.name, build:spec(entry), request:entry.request,
      locks:entry.locks, scenario:entry.scenario});
    const bytes = new TextEncoder().encode(JSON.stringify(value));
    if (bytes.length > shareLimit) throw new Error("This build is too big for a link. Use Download instead.");
    const compressed = new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer());
    const url = new URL(base); url.search='';
    url.hash = 'build=v1.' + btoa(String.fromCharCode(...compressed)).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
    return url.href;
  }
  async function readShare(link) {
    const fragment = link.startsWith('#') ? link : new URL(link).hash;
    if (fragment.length > shareLimit || !/^#build=v1\.[A-Za-z0-9_-]+$/.test(fragment))
      throw new Error('Invalid or unsupported CitizenSolver share link.');
    const bytes = Uint8Array.from(atob(fragment.slice(10).replaceAll('-','+').replaceAll('_','/')), c=>c.charCodeAt(0));
    const reader = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
    const chunks=[]; let size=0;
    try {
      for (;;) {
        const {value,done}=await reader.read(); if(done) break;
        size+=value.length;
        if(size>shareLimit) throw new Error('Share link exceeds the build size limit.');
        chunks.push(value);
      }
    } finally {await reader.cancel();}
    const decoded = new Uint8Array(size); let at=0;
    for (const chunk of chunks) {decoded.set(chunk,at); at+=chunk.length;}
    return validateShare(JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(decoded), (key,value)=>{
      if (['__proto__','prototype','constructor'].includes(key)) throw new Error('Invalid share field.');
      return value;
    }));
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
  function fitDifferences(entries) {
    if (entries.length < 2) return [];
    const builds=entries.map(e=>e.result);
    // Port IDs belong to one exact ship layout in one catalogue revision.
    const layout=b=>JSON.stringify([b.ship.id,b.data.revision,Object.keys(b.equipment).sort(),
      Object.entries(b.mounts || {}).sort()]);
    const firstLayout=layout(builds[0]);
    if (!Object.keys(builds[0].equipment).length || builds.some(b=>layout(b)!==firstLayout)) return [];

    const loadouts=builds.map(b=>new Map((b.loadout || []).map(part=>[part.port,part])));
    const slot=port=>loadouts.map(parts=>parts.get(port)).find(part=>Array.isArray(part?.path) && part.path.length ||
      typeof part?.hardpoint==='string' && part.hardpoint);
    const differs=values=>new Set(values.filter(value=>value!=null)).size>1;
    const rows=[];
    for (const port of Object.keys(builds[0].equipment)) {
      const ids=builds.map(b=>b.equipment[port]);
      if (!differs(ids)) continue;
      const names=ids.map((id,i)=>{
        const part=loadouts[i].get(port);
        return part?.id===id ? part.name || id : id;
      });
      const values=names.map((name,i)=>names.some((other,j)=>other===name && ids[i]!==ids[j])
        ? `${name} (${ids[i]})` : name);
      rows.push({kind:'part',port,slot:slot(port),values});
    }
    const powerPorts=new Set(builds.flatMap(b=>Object.keys(b.power.allocation)));
    for (const port of powerPorts) {
      const values=builds.map(b=>b.power.allocation[port]);
      if (new Set(values).size>1) rows.push({kind:'power',port,slot:slot(port),values});
    }
    const crew=entries.map(({request,result})=>{
      const people=request.combat?.people ?? request.people ?? (result.scenario?.crew==='pilot only' ? 1 : null);
      return Number.isInteger(people) && people>0 ? people : null;
    });
    if (differs(crew)) rows.push({kind:'crew',values:crew});
    const active=builds.map(b=>{
      const ports=Array.isArray(b.fight_ports) ? b.fight_ports : Array.isArray(b.weapons) ? b.weapons.map(w=>w?.port) : null;
      return ports?.every(p=>typeof p==='string' && Object.hasOwn(b.equipment,p)) ? new Set(ports) : null;
    });
    for (const port of Object.keys(builds[0].equipment)) {
      const values=active.map(ports=>ports?.has(port));
      if (differs(values)) rows.push({kind:'station',port,slot:slot(port),values});
    }
    return rows;
  }
  return {create, read, save, rename, remove, duplicate, validate, current, compatibility, ownershipMatches, spec, fitIdentity, differences, fitDifferences, clone, shareLink, readShare,
    stealthProfile, isStealth};
})();
if (typeof module !== 'undefined') module.exports = BuildLibrary;
