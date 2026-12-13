'use strict';
// Produce only display names and placements. The private stock document stays local.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const S = require('../citizensolver/static/session.js');
const [stockPath, namesPath] = process.argv.slice(2);
const stock = JSON.parse(fs.readFileSync(stockPath, 'utf8'));
assert.equal(stock.data.game_version, '4.10.3-LIVE.13165946');
const names = new Map(fs.readFileSync(namesPath, 'utf8').trim().split(/\r?\n/).map(line => line.split('\t')));
const entries = stock.ships.filter(({ship}) => names.has(ship.id) && ship.profile.carry_bays?.length);
assert.ok(entries.length, 'No reviewed bay measurements in this stock document');
const index = {activities: stock.activities, ships: entries.map(({ship}) => ({ship}))};
const choices = S.QUESTIONS.companion[1].map(([id]) => id);
const estimates = {};
for (let mask = 1; mask < 2 ** choices.length; mask++) {
  const companion = choices.filter((_,i) => mask & (1 << i));
  const ranked = S.rank(index, {}, {companion});
  for (const row of ranked.results.concat(ranked.remaining)) {
    if (row.carry_confidence !== 'likely') continue;
    const loads = estimates[names.get(row.ship.id)] ??= {};
    loads[companion.slice().sort().join('+')] = row.carry_match.map(({what, bay}) => {
      const group = row.carry_match.filter(item => item.bay === bay);
      const layout = group.length < 2 ? '' :
        group.reduce((n,item) => n + item.size_m[0], 0) < bay.size_m[0] ? ' · end to end' : ' · side by side';
      return {what, where: 'in the ' + bay.name + layout};
    });
  }
}
process.stdout.write(JSON.stringify(estimates));
