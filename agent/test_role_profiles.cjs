const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {forRole, labels, slotLabel, weightedGroups} = require('../RoseAI/ui/role-profiles.js');

const root = path.join(__dirname, '..');
const scanner = fs.readFileSync(path.join(root, 'RoseAI/src/rose_scanner/fm26.py'), 'utf8');
const attributes = new Set([...scanner.match(/^ATTRIBUTES = \[([^\]]*)\]/m)[1].matchAll(/"(\w+)"/g)].map(match => match[1]));

const presets = ['fm27_rangers', 'fm27_rangers_2413', 'fm27_rangers_22213', 'fm27_rangers_3331', 'fm27_billericay', 'fm27_billericay_2413'];
for (const name of presets) {
  const tactic = JSON.parse(fs.readFileSync(path.join(root, 'tactics', name + '.json'), 'utf8'));
  for (const slot of tactic.slots) {
    for (const phase of ['ip', 'oop']) {
      const {role, position} = slot[phase];
      const profile = forRole(role, position, phase);
      assert.equal(profile, forRole(role, '', phase), role + ' needs its own profile');
      assert(profile.focus);
      assert(profile.metrics.length >= 3 && profile.metrics.length <= 4, role);
      assert.equal(new Set(profile.metrics).size, profile.metrics.length);
      for (const metric of profile.metrics) assert(labels[metric], metric);
      assert(profile.attributes.length >= 2 && profile.attributes.length <= 3, role);
      for (const attribute of profile.attributes) assert(attributes.has(attribute), attribute);
    }
  }
}

assert(forRole(' awb ', 'WBL').metrics.includes('crosses_p90'));
assert.equal(slotLabel('DML', 'DM'), 'DML · Defensive Midfielder');
assert.equal(slotLabel('DMR', 'DLP'), 'DMR · Deep-Lying Playmaker');
assert.equal(slotLabel('STL', 'DLF'), 'STL · Deep-Lying Forward');
assert.equal(slotLabel('DMR', 'Custom role'), 'DMR · Custom role');
assert.equal(forRole('  ADVANCED   Wing-back ', 'WBL'), forRole('AWB', 'WBL'));
assert.equal(forRole('Ball–playing centre back', 'DC'), forRole('BCB', 'DC'));
assert.equal(forRole('Tracking Centre Forward', 'ST', 'op'), forRole('TCF', 'ST', 'op'));
assert.equal(forRole('Inside Wing‑Back', 'DL'), forRole('IWB', 'DL'));
assert.equal(forRole('Playmaking Wingback', 'WBR'), forRole('PWB', 'WBR'));
assert(forRole('IWB', 'WBL').metrics.includes('pass_accuracy_pct'));
assert(forRole('PWB', 'WBR').metrics.includes('key_passes_p90'));
assert(!forRole('IWB', 'WBL').metrics.includes('crosses_p90'));
assert(!forRole('PWB', 'WBR').metrics.includes('crosses_p90'));
assert(forRole('WB', 'WBL', 'ip').metrics.includes('crosses_completed_p90'));
assert(forRole('WB', 'WBL', 'oop').metrics.includes('tackles_won_p90'));
assert.equal(forRole('WB', 'WBL', 'op'), forRole('WB', 'WBL', 'oop'));
assert(forRole('Custom role', 'WBR', 'ip').metrics.includes('crosses_p90'));
assert(forRole('Custom role', 'GK').metrics.includes('save_pct'));
assert.deepEqual(forRole(null, null).metrics, []);
const groups = weightedGroups({attributes:['Flair'], preferred_attributes:['Agility','Acceleration'],
  research_weights:{Acceleration:1,JumpingReach:1,Pace:1}});
assert.deepEqual(groups.map(group=>group.attributes), [['Flair'],['Acceleration','JumpingReach','Pace'],['Agility']]);
console.log('Role profiles passed for both phases of all bundled tactic presets.');
