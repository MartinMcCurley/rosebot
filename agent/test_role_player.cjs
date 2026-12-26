const assert = require('node:assert/strict');
const rolePlayer = require('../RoseAI/ui/role-player.js');
global.RoleProfiles = require('../RoseAI/ui/role-profiles.js');
const phases = [{role:'AWB', position:'WBL', familiarity:17}, {role:'FB', position:'DL', familiarity:16}];
const left = {slot:'WBL', phases, fit:75, pitch_potential_meta:81, eligible:true, score_basis:'role'};
const right = {slot:'WBR', phases:[{role:'WB', position:'WBR', familiarity:18}, {role:'PFB', position:'DR', familiarity:15}], fit:79, eligible:true};
const ineligible = {...left, slot:'DC', eligible:false, fit:99};
const player = {key:'target', name:'External recruit', slot_explanations:[ineligible, left, right],
  attributes:{Crossing:15, Finishing:1}, raw:{Crossing:75, Finishing:0}, team:'0x1', tactic:'config:t',
  snapshot:'15.5', role_performance:{available:true, game_date:'2027-03-24', players:{target:{minutes:855}}}};
const club = {snapshot_stamp:15.5, team:'0x1', tactic_index:'config:t', role_performance:{available:true,
  game_date:'2027-03-24', players:{incumbent:{minutes:900}, target:{minutes:200}}}, candidates:{WBR:[]},
  shape:[{slot:'WBR', in_poss:'WB', out_poss:'PFB', phase_positions:['WBR','DR']}]};
assert.equal(rolePlayer.initialSlot(player.slot_explanations), right);
assert.equal(rolePlayer.initialSlot(player.slot_explanations, 'WBL'), left);
assert.equal(rolePlayer.initialSlot(player.slot_explanations, 'DC'), ineligible);
assert.equal(rolePlayer.initialSlot(player.slot_explanations, 'unknown'), right);
assert.equal(rolePlayer.initialSlot([ineligible, {...right,eligible:false}]).slot, 'WBR');
assert.equal(rolePlayer.comparison(player, right, club).role_performance.players.target.minutes, 855);
for (const change of [{snapshot_stamp:16}, {team:'0x2'}, {tactic_index:'config:s'}, {shape:[]}]) {
  assert.equal(rolePlayer.comparison(player,right,{...club,...change}).candidates, undefined);
}
const missing = {...player, role_performance:{...player.role_performance, players:{}}};
assert.equal(rolePlayer.comparison(missing,right,club).role_performance.players.target, undefined);
assert.equal(club.role_performance.players.target.minutes, 200);

global.escapeText = String;
global.formatMeta = (value, missing) => Number.isFinite(value) ? value.toFixed(1) : missing;
const nodes = {slot:{value:'2'}, phase:{value:'ip'}, eligibility:{}, panel:{}, replace:{}};
const host = {querySelector:s => nodes[s.slice('[data-player-role-'.length,-1)]};
const calls = [];
global.RolePerformance = {
  panel(slot, phase, context) { calls.push({slot,phase,context}); return 'role comparison'; },
  bind(container, redraw) { assert.equal(container,nodes.panel); assert.equal(typeof redraw,'function'); },
};
rolePlayer.render(host,player,club);
assert.equal(calls[0].slot.slot,'WBR');
assert.equal(calls[0].slot.explanation, right);
assert.match(nodes.eligibility.textContent, /Role Meta 79.0/);
assert.deepEqual(calls[0].slot.choices[0].attribute_levels, {Crossing:15});
nodes.phase.value = 'op';
nodes.phase.onchange();
assert.equal(calls[1].phase,'op');
assert.match(nodes.eligibility.textContent,/PFB.*DR familiarity 15/);
nodes.slot.value = '1';
nodes.slot.onchange();
assert.equal(calls[2].slot.slot,'WBL');
assert.equal(nodes.replace.disabled,false);
global.Scouting = {forReplacement(p, slot) { assert.equal(p,player); assert.equal(slot,'WBL'); }};
nodes.replace.onclick();
assert.match(nodes.eligibility.textContent,/Role Meta 75.0 · Potential role Meta 81.0 \(AWB in possession\)/);
rolePlayer.render(host,player,club,'WBL');
assert.match(host.innerHTML,/value="1" selected>WBL · Advanced Wing-Back/);
nodes.slot.value = '0';
nodes.slot.onchange();
assert.match(nodes.eligibility.textContent,/Ineligible for this slot/);
assert.equal(nodes.replace.disabled,true);
assert.doesNotMatch(nodes.eligibility.textContent,/99\.0/);
rolePlayer.render(host,{...player,slot_explanations:[{...right,score_basis:'position'}]},club);
assert.match(nodes.eligibility.textContent,/WBR position model/);
assert.equal(calls[2].context.candidates,undefined);
console.log('Player role selection, phase, live evidence and cohort checks passed.');
