const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const RoleProfiles = require('../RoseAI/ui/role-profiles.js');
const RoleComparison = require('../RoseAI/ui/role-comparison.js');
const file = path.join(__dirname, '../RoseAI/ui/role-performance.js');
const escapeText = text => String(text ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;');
const view = vm.runInNewContext(fs.readFileSync(file, 'utf8') + '\nRolePerformance', {
  escapeText, RoleProfiles, RoleComparison, playerLink: player => escapeText(player.name)
});
const first = {key:'one', addr:'0x1', name:'First & only', attribute_levels:{Crossing:14}, eligible:true};
const other = {key:'two', addr:'0x2', name:'Second', eligible:true};
const slot = {slot:'WBL', phase_positions:['WBL','DL'], in_poss:'AWB', out_poss:'FB',
  choices:[first, other, null]};
const analysis = {club_squad:[first,other], candidates:{WBL:[first,other]},
  role_performance:{available:true, scope:'Competitive matches', game_date:'2027-03-24',
    players:{one:{minutes:600, metrics:{crosses_p90:0, crosses_completed_p90:0, tackles_won_p90:2.12345}}}}};
const attacking = view.panel(slot,'ip',analysis);
assert.match(attacking, /Crosses attempted \/90<\/th><td>0.00<\/td><td>—<\/td>/);
assert.match(attacking, /Crossing<\/th><td>14<\/td><td>—<\/td>/);
assert.match(attacking, /First &amp; only/);
assert.match(attacking, /2027-03-24/);
assert.match(attacking, /Squad median \(n\)/);
assert.match(attacking, /— <small>\(1\)<\/small>/);
assert.doesNotMatch(attacking, /Positional research and match indicators/);
slot.explanation = {role_breakdown:{attributes:['Crossing','Dribbling','Technique','WorkRate'],preferred_attributes:['Agility','Passing'],preferred_weight:.5}};
const scored = view.panel(slot,'ip',analysis);
assert.match(scored, /Key attributes \(full weight\)/);
assert.match(scored, /Technique<\/th>/);
assert.match(scored, /Work Rate<\/th>/);
assert.match(scored, /Preferred-only attributes \(half weight\).*?Agility<\/th>.*?Passing<\/th>/s);
assert.doesNotMatch(scored, /Acceleration<\/th>/);
const emptySlot = view.panel({...slot, choices:[]}, 'ip', analysis);
assert.match(emptySlot, /Preferred-only attributes \(half weight\)<\/b> · Agility, Passing/);
const outOfPossession = view.panel(slot,'op',analysis);
assert.match(outOfPossession, /Attributes to review/);
assert.doesNotMatch(outOfPossession, /Technique<\/th>/);
assert.doesNotMatch(outOfPossession, /Preferred-only attributes/);
const defending = view.candidates(slot,'op',analysis);
assert.match(defending, /data-column-view="role-output-op-FB"/);
assert.match(defending, /data-column-key="tackles_won_p90"/);
assert.doesNotMatch(defending, /Crosses attempted/);
assert.match(defending, /Tackles won \/90/);
assert.match(defending, /data-sort-value="2.12345">2.12/);
assert.match(defending, /data-sort-value="">—/);
analysis.role_performance = {available:false, message:'Build unavailable.'};
assert.match(view.panel(slot,'op',analysis), /Build unavailable/);
assert.equal(view.candidates(slot,'ip',analysis), '');
console.log('Role comparisons preserve units, missing values and the selected phase.');
