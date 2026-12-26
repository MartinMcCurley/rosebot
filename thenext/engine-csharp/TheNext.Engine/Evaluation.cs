// Whole-player evaluation -- a 1:1 port of ScoringConfig / PlayerEvaluation /
// is_age_eligible / evaluate_player / evaluate_all from engine.py + config.py.
//
// Weight vectors are config output (not engine), so they are supplied as data: a
// group -> WeightVector map, exactly the vectors Phase-1's config produced. This keeps
// the engine assembly free of config/CSV/JSON loaders.

using System;
using System.Collections.Generic;

namespace TheNext.Engine
{
    public sealed class EffectiveRange
    {
        public bool PerAttribute = true;
        public double FallbackMin = 1.0;
        public double FallbackMax = 20.0;
        public double MinSpan = 2.0;
    }

    public sealed class ScoringConfig
    {
        public string Metric = "weighted_euclidean";
        public string Calibration = "effective_range";
        public EffectiveRange EffectiveRange = new EffectiveRange();
        public int MinAge = 15;
        public int MaxAge = 20;
        public double MinSimilarity = 0.80;
        public double MinKnownWeightPct = 0.70;
        public int MinPoolForConfident = 3;
    }

    public sealed class PlayerEvaluation
    {
        public Player Player;
        public bool AgeEligible;
        public string Note = "";
        public MatchResult Best;
        public bool StrongMatch;
        public Dictionary<string, List<MatchResult>> GroupResults = new Dictionary<string, List<MatchResult>>();
        public double? SquadPercentile;
        public int MinPool = 3;

        public bool ThinPool => Best != null && Best.PoolSize < MinPool;
    }

    public static partial class Engine
    {
        public static bool IsAgeEligible(Player player, ScoringConfig scoring)
        {
            if (player.Age == null)
                return true; // no age column -> don't exclude
            return scoring.MinAge <= player.Age.Value && player.Age.Value <= scoring.MaxAge;
        }

        public static PlayerEvaluation EvaluatePlayer(
            Player player, IList<Legend> legends,
            IReadOnlyDictionary<string, WeightVector> groupWeights,
            ScoringConfig scoring, Calibrator calibrator)
        {
            if (!IsAgeEligible(player, scoring))
                return new PlayerEvaluation { Player = player, AgeEligible = false,
                                              Note = "filtered: age outside window" };
            if (player.Groups == null || player.Groups.Count == 0)
                return new PlayerEvaluation { Player = player, AgeEligible = true,
                                              Note = "position unmapped" };

            var groupResults = new Dictionary<string, List<MatchResult>>();
            bool hadPool = false;
            foreach (var group in player.Groups)
            {
                var pool = new List<Legend>();
                foreach (var lg in legends)
                    if (lg.PositionGroup == group)
                        pool.Add(lg);
                if (pool.Count == 0)
                    continue;
                hadPool = true;
                var weights = groupWeights[group];
                var ranked = RankPool(player, pool, group, weights, calibrator, scoring);
                if (ranked.Count > 0)
                    groupResults[group] = ranked;
            }

            var ev = new PlayerEvaluation
            {
                Player = player,
                AgeEligible = true,
                GroupResults = groupResults,
                MinPool = scoring.MinPoolForConfident,
            };

            // tops = first match of each scored group, in player.Groups order.
            MatchResult best = null;
            foreach (var group in player.Groups)
            {
                if (groupResults.TryGetValue(group, out var res))
                {
                    var top = res[0];
                    // strict '>' keeps the FIRST max on ties (matches Python max()).
                    if (best == null || top.Similarity > best.Similarity)
                        best = top;
                }
            }

            if (best == null)
            {
                ev.Note = hadPool ? "insufficient data" : "no legends in position group";
                return ev;
            }

            ev.Best = best;
            ev.StrongMatch = best.Similarity >= scoring.MinSimilarity;
            ev.Note = ev.StrongMatch ? "" : "no strong comparison";
            return ev;
        }

        public static List<PlayerEvaluation> EvaluateAll(
            IList<Player> players, IList<Legend> legends,
            IReadOnlyDictionary<string, WeightVector> groupWeights, ScoringConfig scoring)
        {
            var calibrator = Calibrator.Build(scoring, players, legends);
            var evals = new List<PlayerEvaluation>(players.Count);
            foreach (var p in players)
                evals.Add(EvaluatePlayer(p, legends, groupWeights, scoring, calibrator));

            var scored = new List<PlayerEvaluation>();
            foreach (var e in evals)
                if (e.Best != null)
                    scored.Add(e);

            var sims = new List<double>(scored.Count);
            foreach (var e in scored)
                sims.Add(e.Best.Similarity);
            sims.Sort();
            int m = sims.Count;
            if (m > 1)
            {
                foreach (var e in scored)
                {
                    int below = 0;
                    foreach (var s in sims)
                        if (s < e.Best.Similarity)
                            below++;
                    e.SquadPercentile = Math.Round(100.0 * below / (m - 1), 1);
                }
            }
            else if (m == 1)
            {
                scored[0].SquadPercentile = null;
            }
            return evals;
        }
    }
}
