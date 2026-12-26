// Single-pair scoring -- a 1:1 port of score_pair / _weighted_euclidean /
// _weighted_cosine / _contributions / _clip01 from engine.py (ROADMAP 4.2, 4.4).

using System;
using System.Collections.Generic;

namespace TheNext.Engine
{
    public struct ScoreResult
    {
        public double Similarity;
        public double KnownWeightPct;
        public bool Sufficient;
        public List<AttributeContribution> Contributions;
    }

    public static partial class Engine
    {
        public static ScoreResult ScorePair(
            Dictionary<string, double?> playerAttrs,
            Dictionary<string, double> legendAttrs,
            WeightVector weights,
            Calibrator calibrator,
            string metric,
            double minKnownWeightPct)
        {
            double totalWeight = weights.TotalWeight;

            // Known dimensions: present (non-null) on BOTH sides. Iterate in pinned order.
            var known = new List<string>();
            double knownWeight = 0.0;
            foreach (var a in weights.Attrs)
            {
                if (playerAttrs.TryGetValue(a, out var pv) && pv.HasValue && legendAttrs.ContainsKey(a))
                {
                    known.Add(a);
                    knownWeight += weights.WeightOf(a);
                }
            }
            double knownPct = totalWeight > 0.0 ? knownWeight / totalWeight : 0.0;

            if (known.Count == 0 || knownPct < minKnownWeightPct)
                return new ScoreResult { Similarity = 0.0, KnownWeightPct = knownPct,
                                         Sufficient = false, Contributions = new List<AttributeContribution>() };

            var pvn = new Dictionary<string, double>(known.Count);
            var lvn = new Dictionary<string, double>(known.Count);
            foreach (var a in known)
            {
                pvn[a] = calibrator.Normalize(a, playerAttrs[a].Value);
                lvn[a] = calibrator.Normalize(a, legendAttrs[a]);
            }

            double similarity = metric == "weighted_cosine"
                ? WeightedCosine(pvn, lvn, weights, known)
                : WeightedEuclidean(pvn, lvn, weights, known);

            var contributions = Contributions(playerAttrs, legendAttrs, pvn, lvn, weights, known);
            return new ScoreResult { Similarity = similarity, KnownWeightPct = knownPct,
                                     Sufficient = true, Contributions = contributions };
        }

        private static double WeightedEuclidean(Dictionary<string, double> pv, Dictionary<string, double> lv,
                                                WeightVector weights, List<string> known)
        {
            double sq = 0.0, maxSq = 0.0;
            foreach (var a in known)
            {
                double w = weights.WeightOf(a);
                double d = pv[a] - lv[a];
                sq += w * (d * d);
                maxSq += w; // per-attr max diff is 1 (values in [0,1])
            }
            if (maxSq <= 0.0)
                return 0.0;
            double distance = Math.Sqrt(sq);
            double maxDistance = Math.Sqrt(maxSq);
            return Clip01(1.0 - distance / maxDistance);
        }

        private static double WeightedCosine(Dictionary<string, double> pv, Dictionary<string, double> lv,
                                             WeightVector weights, List<string> known)
        {
            double dot = 0.0, sumP = 0.0, sumL = 0.0;
            foreach (var a in known)
            {
                double w = weights.WeightOf(a);
                dot += w * pv[a] * lv[a];
                sumP += w * (pv[a] * pv[a]);
                sumL += w * (lv[a] * lv[a]);
            }
            double np = Math.Sqrt(sumP);
            double nl = Math.Sqrt(sumL);
            // Guard a zero/degenerate norm: 0/0 -> NaN, and NaN sorts differently across
            // runtimes. Mirrors the Python guard exactly (returns 0.0).
            if (np <= 1e-12 || nl <= 1e-12)
                return 0.0;
            return Clip01(dot / (np * nl));
        }

        private static List<AttributeContribution> Contributions(
            Dictionary<string, double?> playerAttrs, Dictionary<string, double> legendAttrs,
            Dictionary<string, double> pv, Dictionary<string, double> lv,
            WeightVector weights, List<string> known)
        {
            double sqTotal = 0.0;
            foreach (var a in known)
            {
                double d = pv[a] - lv[a];
                sqTotal += weights.WeightOf(a) * (d * d);
            }

            var outList = new List<AttributeContribution>(known.Count);
            foreach (var a in known)
            {
                double w = weights.WeightOf(a);
                double diff = Math.Abs(pv[a] - lv[a]);
                double sq = w * (diff * diff);
                outList.Add(new AttributeContribution
                {
                    Attribute = a,
                    PlayerValue = playerAttrs[a].Value,
                    LegendValue = legendAttrs[a],
                    Weight = w,
                    Support = w * (1.0 - diff),
                    DistanceShare = sqTotal > 0.0 ? sq / sqTotal : 0.0,
                });
            }
            return outList;
        }

        public static double Clip01(double x) => x < 0.0 ? 0.0 : (x > 1.0 ? 1.0 : x);
    }
}
