// Per-attribute normaliser to [0, 1] -- a 1:1 port of the calibration block in
// engine.py (ROADMAP 4.5). full_range / effective_range / zscore.

using System;
using System.Collections.Generic;

namespace TheNext.Engine
{
    public sealed class Calibrator
    {
        public const double NormMax = 20.0; // FM attribute scale ceiling

        public readonly string Mode;
        public readonly bool PerAttribute;
        public readonly double FallbackMin;
        public readonly double FallbackMax;
        public readonly double MinSpan;
        public readonly Dictionary<string, AttrStats> Stats;
        public readonly AttrStats GlobalStats;
        public readonly double ZClamp;

        public Calibrator(string mode, bool perAttribute, double fallbackMin, double fallbackMax,
                          double minSpan, Dictionary<string, AttrStats> stats, AttrStats globalStats,
                          double zClamp = 3.0)
        {
            Mode = mode;
            PerAttribute = perAttribute;
            FallbackMin = fallbackMin;
            FallbackMax = fallbackMax;
            MinSpan = minSpan;
            Stats = stats;
            GlobalStats = globalStats;
            ZClamp = zClamp;
        }

        public double Normalize(string attribute, double value)
        {
            if (Mode == "full_range")
                return Engine.Clip01(value / NormMax);

            if (Mode == "zscore")
            {
                Stats.TryGetValue(attribute, out var stz);
                if (stz == null || stz.Std <= 1e-9)
                    return 0.5;
                double z = (value - stz.Mean) / stz.Std;
                return Engine.Clip01((z + ZClamp) / (2.0 * ZClamp));
            }

            // effective_range
            AttrStats st = PerAttribute
                ? (Stats.TryGetValue(attribute, out var sv) ? sv : null)
                : GlobalStats;
            Span(st, out double lo, out double hi);
            if (hi - lo <= 0.0)
                return 0.5;
            return Engine.Clip01((value - lo) / (hi - lo));
        }

        private void Span(AttrStats st, out double lo, out double hi)
        {
            if (st == null || (st.Hi - st.Lo) < MinSpan)
            {
                lo = FallbackMin; hi = FallbackMax;
            }
            else
            {
                lo = st.Lo; hi = st.Hi;
            }
        }

        /// <summary>Compute universe statistics from all loaded players + legends.</summary>
        public static Calibrator Build(ScoringConfig scoring, IList<Player> players, IList<Legend> legends)
        {
            var buckets = new Dictionary<string, List<double>>();
            foreach (var p in players)
                foreach (var kv in p.Attributes)
                    if (kv.Value.HasValue)
                        Bucket(buckets, kv.Key).Add(kv.Value.Value);
            foreach (var lg in legends)
                foreach (var kv in lg.Attributes)
                    Bucket(buckets, kv.Key).Add(kv.Value);

            var stats = new Dictionary<string, AttrStats>(buckets.Count);
            var pooled = new List<double>();
            foreach (var kv in buckets)
            {
                stats[kv.Key] = ComputeStats(kv.Value);
                pooled.AddRange(kv.Value);
            }
            AttrStats global = pooled.Count > 0 ? ComputeStats(pooled) : new AttrStats(1.0, 20.0, 10.0, 0.0);

            var er = scoring.EffectiveRange;
            return new Calibrator(scoring.Calibration, er.PerAttribute, er.FallbackMin,
                                  er.FallbackMax, er.MinSpan, stats, global);
        }

        private static List<double> Bucket(Dictionary<string, List<double>> buckets, string key)
        {
            if (!buckets.TryGetValue(key, out var list))
            {
                list = new List<double>();
                buckets[key] = list;
            }
            return list;
        }

        internal static AttrStats ComputeStats(List<double> vals)
        {
            int n = vals.Count;
            if (n == 0)
                return new AttrStats(1.0, 20.0, 10.0, 0.0);
            double lo = vals[0], hi = vals[0], sum = 0.0;
            for (int i = 0; i < n; i++)
            {
                double v = vals[i];
                if (v < lo) lo = v;
                if (v > hi) hi = v;
                sum += v;
            }
            double mean = sum / n;
            double varSum = 0.0;
            for (int i = 0; i < n; i++)
            {
                double d = vals[i] - mean; // square via multiplication, never Math.Pow
                varSum += d * d;
            }
            double variance = varSum / n; // population variance (divide by n)
            return new AttrStats(lo, hi, mean, Math.Sqrt(variance));
        }
    }
}
