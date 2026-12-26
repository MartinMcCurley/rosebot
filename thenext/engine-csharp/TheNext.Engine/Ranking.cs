// Ranking within a pool -- a 1:1 port of rank_pool / _age_gap from engine.py.

using System;
using System.Collections.Generic;

namespace TheNext.Engine
{
    public static partial class Engine
    {
        public static List<MatchResult> RankPool(
            Player player, IList<Legend> pool, string group,
            WeightVector weights, Calibrator calibrator, ScoringConfig scoring)
        {
            var results = new List<MatchResult>();
            foreach (var lg in pool)
            {
                var sr = ScorePair(player.Attributes, lg.Attributes, weights, calibrator,
                                   scoring.Metric, scoring.MinKnownWeightPct);
                if (!sr.Sufficient)
                    continue;
                results.Add(new MatchResult
                {
                    LegendId = lg.Id,
                    LegendName = lg.Name,
                    Group = group,
                    Similarity = sr.Similarity,
                    KnownWeightPct = sr.KnownWeightPct,
                    AgeGap = AgeGap(player, lg),
                    SufficientData = true,
                    Contributions = sr.Contributions,
                });
            }

            int n = results.Count;
            // key = (-similarity, legend_id): similarity descending, then legend_id ascending
            // by ORDINAL code point (to match Python's string ordering). legend_ids are unique
            // within a pool, so this fully orders ties -- sort stability is irrelevant.
            results.Sort((x, y) =>
            {
                int c = y.Similarity.CompareTo(x.Similarity);
                if (c != 0) return c;
                return string.CompareOrdinal(x.LegendId, y.LegendId);
            });

            for (int i = 0; i < n; i++)
            {
                var r = results[i];
                r.Rank = i + 1;
                r.PoolSize = n;
                // Percentile within the pool; vacuous (null) for n<=1 (sole candidate).
                r.Percentile = n <= 1 ? (double?)null : Math.Round(100.0 * (n - (i + 1)) / (n - 1), 1);
            }
            return results;
        }

        private static int? AgeGap(Player player, Legend legend)
        {
            if (player.Age == null || legend.SnapshotAge == null)
                return null;
            return player.Age.Value - legend.SnapshotAge.Value;
        }
    }
}
