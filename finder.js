'use strict';

const {artHTML, escapeHTML} = ShipUI;
const {fitsAboard, QUESTIONS, shortName, maker} = SessionPicks;
const choices = new Map(QUESTIONS.companion[1]);
const form = document.querySelector('#solver');
const options = document.querySelector('#carry-options');
const solve = document.querySelector('#solve');
const reset = document.querySelector('#start-again');
const status = document.querySelector('#search-status');
const context = document.querySelector('#result-context');
const results = document.querySelector('#results');
const comparison = document.querySelector('#ship-comparison');
const selected = new Set();
const compared = new Set();
const previewCount = 5;
const index = {activities: {general: {goal: 'custom'}}, ships: []};
const currentMatches = new Map();
let searched = false;

const name = ship => escapeHTML(shortName(ship.name));
const sourceLinks = sources => sources.map(({label, url}) =>
  `<a href="${escapeHTML(url)}" target="_blank" rel="noopener noreferrer">${escapeHTML(label)}</a>`).join(' · ');
const fitText = fit => escapeHTML([fit.what, fit.where].filter(Boolean).join(' '));
const activityLabel = {mining:'Mining craft',salvage:'Salvage craft'};

function displayFits(fits, highlighted, evidence = true) {
  return `<ul class="public-fits">${fits.map(fit => `<li${highlighted.includes(fit) ? ' class="carry-match"' : ''}>${fitText(fit)}${
    activityLabel[fit.activity] ? ` <small class="fit-evidence">${activityLabel[fit.activity]}</small>` : ''}${
    evidence && fit.evidence.length ? ` <small class="fit-evidence">${sourceLinks(fit.evidence)}</small>` : ''}</li>`).join('')}</ul>`;
}

function matching({ship, carry_match: fits, carry_confidence: tier, rank}) {
  const configuration = selected.size > 1 && tier === 'confirmed' ? ship.profile.fits_together.find(group =>
    fits.every(fit => group.items.includes(fit.what))) : null;
  const label = tier === 'likely' ? 'Likely fit' : tier === 'possible' ? 'Possible fit' :
    configuration ? 'Recorded together' : 'Recorded fit';
  return {ship, fits, configuration, tier, rank, label};
}

function fitSummary({tier, fits, configuration}, evidence = true) {
  const list = displayFits(fits, fits, evidence && !configuration && tier !== 'likely');
  if (tier === 'likely') return list + '<p class="hint">Estimated from dimensions. Check ramps, turning space and access in game. <a href="https://starcitizenrehber.web.tr/en/sigar-mi" target="_blank" rel="noopener noreferrer">Bay measurements</a></p>';
  if (tier === 'possible') return list + '<p class="hint">Each craft has a separate fit record. Carrying both together is unverified.</p>';
  return list + configurationHTML(configuration);
}

function configurationHTML(group) {
  if (!group) return '';
  return [escapeHTML(group.note), sourceLinks(group.evidence)].filter(Boolean).map(text => `<p class="hint">${text}</p>`).join('');
}

function card(match) {
  const {ship, fits, label, tier, rank} = match;
  const summary = tier !== 'confirmed' || selected.size > 1 ? label : `${fits.length} matching ${fits.length === 1 ? 'example' : 'examples'}`;
  const others = fitsAboard(ship).filter(fit => !fits.includes(fit));
  const art = ship.art ? artHTML(ship, undefined, '(max-width: 1100px) 100vw, 320px') : '';
  return `<article data-rank="${rank}" data-tier="${tier}" class="ship-card public-ship${art ? ' has-art' : ''}" aria-labelledby="ship-${ship.id}">
    ${art ? `<div class="ship-art">${art}</div>` : ''}
    <div class="ship-body">
      <div><p class="kicker">#${rank} · ${summary}</p><h3 id="ship-${ship.id}" class="ship-title">${name(ship)}</h3><p class="ship-sub">${escapeHTML(maker(ship.name))}</p></div>
      <div class="ship-carry">
        <h4>${label}</h4>
        ${fitSummary(match)}
      </div>
      ${others.length ? `<details><summary>Other recorded fits</summary>${displayFits(others, [])}</details>` : ''}
      <div class="card-actions"><button type="button" class="btn btn-plain btn-small" aria-label="Compare ${name(ship)}" aria-pressed="${compared.has(ship.id)}" data-compare-ship="${ship.id}">Compare</button></div>
    </div>
  </article>`;
}

function renderComparison() {
  comparison.hidden = compared.size === 0;
  if (!compared.size) {
    comparison.replaceChildren();
    return;
  }
  const matches = [...compared].map(id => currentMatches.get(id) || {ship: index.ships.find(entry => entry.ship.id === id).ship});
  const row = (title, render) => `<tr><th scope="row">${title}</th>${matches.map(match => `<td>${render(match)}</td>`).join('')}</tr>`;
  comparison.innerHTML = `<div class="compare-head"><h3 tabindex="-1">Compare ships</h3><button type="button" class="link-btn" id="clear-ship-comparison">Clear comparison</button></div>
    <div class="table-wrap" tabindex="0" role="region" aria-label="Carrier comparison"><table class="compare-table">
    <thead><tr><th scope="col"><span class="sr-only">Fit</span></th>${matches.map(({ship}) => `<th scope="col">${name(ship)}</th>`).join('')}</tr></thead>
    <tbody>
      ${row('Current carry choice', match => match.fits ?
        `<strong>${match.label}</strong>${fitSummary(match, false)}` : 'No current match')}
      ${row('All recorded fits', ({ship}) => displayFits(fitsAboard(ship), [], false))}
    </tbody></table></div>`;
}

function search() {
  currentMatches.clear();
  context.textContent = [...selected].map(id => choices.get(id)).join(' · ');
  if (!selected.size) {
    searched = false;
    results.innerHTML = '<div class="empty"><h3>Choose what you want to carry</h3><p>Pick at least one category to see recorded fits and estimates.</p></div>';
    status.textContent = '';
    renderComparison();
    return;
  }
  searched = true;
  const ranked = SessionPicks.rank(index, {}, {companion: [...selected]});
  const matches = ranked.results.concat(ranked.remaining).map(matching);
  for (const match of matches) currentMatches.set(match.ship.id, match);
  const extra = matches.length - previewCount;
  status.textContent = matches.length ? `${matches.length} ${matches.length === 1 ? 'ship matches' : 'ships match'} your carry choices.` : '';
  if (matches.length) {
    const counts = ['confirmed', 'likely', 'possible'].flatMap(tier => {
      const count = matches.filter(match => match.tier === tier).length;
      return count ? [count + ' ' + tier] : [];
    });
    status.textContent += ' ' + counts.join(' · ') + '.';
    if (selected.size === 1) status.textContent += ' More recorded examples rank higher.';
  }
  const empty = 'No carriers match all your choices.';
  results.innerHTML = matches.length ? matches.slice(0, previewCount).map(card).join('') :
    `<div class="empty"><h3>${empty}</h3><p>Try fewer categories to check individual fits.</p></div>`;
  if (extra > 0) {
    results.insertAdjacentHTML('beforeend', `<div class="remaining-ships"><button type="button" class="btn btn-plain" id="show-more" aria-expanded="false" aria-controls="more-stock-ships">Show ${extra} more ${extra === 1 ? 'ship' : 'ships'}</button><div id="more-stock-ships" hidden>${matches.slice(previewCount).map(card).join('')}</div></div>`);
  }
  renderComparison();
}

function clearSelection() {
  selected.clear();
  options.querySelectorAll('button').forEach(button => button.setAttribute('aria-pressed', 'false'));
  reset.hidden = true;
  search();
  options.querySelector('button').focus();
}

options.addEventListener('click', event => {
  const button = event.target.closest('[data-answer="companion"]');
  if (!button) return;
  const {value} = button.dataset;
  if (selected.has(value)) selected.delete(value);
  else selected.add(value);
  button.setAttribute('aria-pressed', String(selected.has(value)));
  reset.hidden = !selected.size;
  if (searched) search();
});

form.addEventListener('submit', event => {
  event.preventDefault();
  search();
  document.querySelector('#results-heading').focus();
});
reset.addEventListener('click', clearSelection);

results.addEventListener('click', event => {
  if (event.target.id === 'show-more') {
    const button = event.target;
    const rest = document.querySelector('#more-stock-ships');
    rest.hidden = !rest.hidden;
    button.textContent = button.textContent.replace(/^(Show|Hide)/, rest.hidden ? 'Show' : 'Hide');
    button.setAttribute('aria-expanded', String(!rest.hidden));
  }
  const button = event.target.closest('[data-compare-ship]');
  if (!button) return;
  const id = button.dataset.compareShip;
  if (compared.has(id)) compared.delete(id);
  else if (compared.size === 3) {
    status.textContent = 'Clear the comparison or remove a ship to add another. You can compare up to three ships.';
    return;
  } else compared.add(id);
  button.setAttribute('aria-pressed', String(compared.has(id)));
  renderComparison();
  comparison.querySelector('h3')?.focus();
});

comparison.addEventListener('click', event => {
  if (event.target.id !== 'clear-ship-comparison') return;
  compared.clear();
  results.querySelectorAll('[data-compare-ship][aria-pressed="true"]').forEach(button => button.setAttribute('aria-pressed', 'false'));
  renderComparison();
  document.querySelector('#results-heading').focus();
});

async function initialise() {
  try {
    const response = await fetch('./carry.json?v=carry-20261213', {cache:'no-cache'});
    if (!response.ok || typeof SessionPicks.rank !== 'function') throw Error('Could not load the carry catalogue.');
    const catalogue = await response.json();
    index.ships = catalogue.ships.map(ship => ({ship}));
    document.querySelector('#coverage').textContent = `Star Citizen Alpha ${catalogue.patch}. ${index.ships.length} carriers reviewed.`;
    options.innerHTML = [...choices].map(([value, label]) => `<button type="button" data-answer="companion" data-value="${escapeHTML(value)}" aria-pressed="false">${escapeHTML(label)}</button>`).join('');
    solve.disabled = false;
    search();
  } catch (error) {
    status.textContent = 'The carry catalogue could not load. Reload this page to try again.';
  }
}

initialise();
