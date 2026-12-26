// Eligible players can have different minutes, team contexts and time spent in
// the role. This table describes their individual rates with equal weight.
const RoleComparison = (() => {
  function summarize(candidates, samples, metrics, minimumMinutes = 450) {
    if (!Number.isInteger(minimumMinutes) || minimumMinutes < 0) {
      throw new RangeError('Minimum minutes must be a nonnegative whole number.');
    }
    const eligible = new Set(candidates.filter(player => player.eligible).map(player => player.key));
    const qualified = [];
    for (const key of eligible) {
      const sample = samples?.[key];
      if (Number.isFinite(sample?.minutes) && sample.minutes > 0 && sample.minutes >= minimumMinutes) {
        qualified.push(sample.metrics);
      }
    }
    const minimumPlayers = 3;
    const byMetric = {}, distributions = {};
    for (const key of metrics) {
      const values = qualified.map(row => row?.[key]).filter(Number.isFinite).sort((a, b) => a - b);
      const count = values.length;
      let median = null;
      if (count >= minimumPlayers) {
        const middle = Math.floor(count / 2);
        median = count % 2 ? values[middle] : (values[middle - 1] + values[middle]) / 2;
      }
      byMetric[key] = {count, median};
      distributions[key] = values;
    }
    return {minimumMinutes, minimumPlayers, eligibleCount: eligible.size,
      minutesQualifiedCount: qualified.length, byMetric, distributions};
  }

  function percentile(peers, sample, metric) {
    if (!peers || !Number.isFinite(sample?.minutes) || sample.minutes<=0 || sample.minutes<peers.minimumMinutes) return null;
    const values=peers.distributions[metric], observed=sample.metrics?.[metric];
    if (!Number.isFinite(observed) || !values || values.length<peers.minimumPlayers) return null;
    let below=0, equal=0;
    for (const value of values) {
      if (value===observed) equal++;
      else if (metric==='goals_conceded_p90' ? value>observed : value<observed) below++;
    }
    return Math.round(100*(below+equal/2)/values.length);
  }

  return {summarize,percentile};
})();

if (typeof module !== 'undefined' && module.exports) module.exports = RoleComparison;
