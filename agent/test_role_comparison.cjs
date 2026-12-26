const assert = require('node:assert/strict');
const test = require('node:test');
const {summarize,percentile} = require('../RoseAI/ui/role-comparison.js');

const candidates = ['a', 'b', 'c', 'd', 'e', 'f'].map(key => ({key, eligible: true}));
const samples = {
  a: {minutes: 1800, metrics: {crosses: 7, passPct: 80}},
  b: {minutes: 450, metrics: {crosses: 0, passPct: 85}},
  c: {minutes: 600, metrics: {crosses: 12, passPct: null}},
  d: {minutes: 800, metrics: {crosses: 4}},
  e: {minutes: 449, metrics: {crosses: 350}},
  f: {minutes: 0, metrics: {crosses: 0}},
};

test('equals the middle of eligible player rates with the inclusive minutes floor', () => {
  const pool = [...candidates, {key: 'a', eligible: true}, {key: 'another', eligible: false}];
  const result = summarize(pool, samples, ['crosses', 'passPct']);
  assert.equal(result.eligibleCount, 6);
  assert.equal(result.minutesQualifiedCount, 4);
  assert.deepEqual(result.byMetric.crosses, {count: 4, median: 5.5});
  assert.deepEqual(result.byMetric.passPct, {count: 2, median: null});
  assert.deepEqual(summarize(pool, samples, ['crosses'], 600).byMetric.crosses, {count: 3, median: 7});
});

test('uses the supplied squad, counts observed zeros and requires minutes even without a floor', () => {
  const subset = candidates.filter(p => p.key !== 'a');
  const result = summarize(subset, samples, ['crosses'], 0);
  assert.equal(result.minutesQualifiedCount, 4);
  assert.deepEqual(result.byMetric.crosses, {count: 4, median: 8});
  assert.deepEqual(summarize(candidates, {}, ['crosses']).byMetric.crosses, {count: 0, median: null});
});

test('omits unavailable and nonfinite observations per metric', () => {
  const values = {...samples, a: {minutes: 500, metrics: {crosses: NaN}},
    b: {minutes: 500, metrics: {crosses: Infinity}}};
  assert.deepEqual(summarize(candidates, values, ['crosses']).byMetric.crosses, {count: 2, median: null});
  assert.throws(() => summarize(candidates, samples, ['crosses'], -2), RangeError);
});

test('percentiles account for ties, small cohorts, minutes and conceded goals',()=>{
  const peers=summarize(candidates,samples,['crosses','passPct']);
  assert.equal(percentile(peers,samples.b,'crosses'),13);
  assert.equal(percentile(peers,samples.e,'crosses'),null);
  assert.equal(percentile(peers,samples.b,'passPct'),null);
  const tied={a:{minutes:800,metrics:{goals_conceded_p90:1}},b:{minutes:950,metrics:{goals_conceded_p90:1}},c:{minutes:600,metrics:{goals_conceded_p90:3}}};
  assert.equal(percentile(summarize(candidates,tied,['goals_conceded_p90']),tied.a,'goals_conceded_p90'),67);
});
