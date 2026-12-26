// Cross-language regression (ROADMAP M9): run the ported C# engine over the same prepared
// inputs the Python engine saw, and assert it reproduces the Python outputs EXACTLY --
// strings/ints exact, floats within 1e-9. One test per case in the branch matrix.

using System.Collections.Generic;
using System.Linq;
using TheNext.Engine;
using Xunit;

namespace TheNext.Engine.Tests
{
    public class RegressionTests
    {
        private const double Tol = 1e-9;

        private static readonly (Dictionary<string, WeightVector> gw, List<CaseInput> cases) Loaded
            = GoldenFixtures.LoadCases();
        private static readonly Dictionary<string, Dictionary<string, ExpectedEval>> Expected
            = GoldenFixtures.LoadExpected();

        public static IEnumerable<object[]> CaseIds()
            => Loaded.cases.Select(c => new object[] { c.Id });

        [Theory]
        [MemberData(nameof(CaseIds))]
        public void Engine_reproduces_python(string caseId)
        {
            var ci = Loaded.cases.First(c => c.Id == caseId);
            var evals = Engine.EvaluateAll(ci.Players, ci.Legends, Loaded.gw, ci.Scoring);
            var exp = Expected[caseId];

            Assert.Equal(exp.Count, evals.Count);
            foreach (var ev in evals)
            {
                Assert.True(exp.TryGetValue(ev.Player.Name, out var e),
                    $"[{caseId}] no expected entry for player '{ev.Player.Name}'");
                CompareEval(caseId, ev, e!);
            }
        }

        private static void CompareEval(string caseId, PlayerEvaluation ev, ExpectedEval e)
        {
            string who = $"[{caseId}] {ev.Player.Name}";
            Assert.Equal(e.Note, ev.Note);
            Assert.Equal(e.AgeEligible, ev.AgeEligible);
            Assert.Equal(e.StrongMatch, ev.StrongMatch);
            Assert.Equal(e.ThinPool, ev.ThinPool);
            Assert.Equal(e.Best, ev.Best?.LegendId);
            Assert.Equal(e.BestGroup, ev.Best?.Group);
            NearEq(ev.SquadPercentile, e.SquadPercentile, $"{who}.squad_percentile");

            Assert.Equal(e.Groups.Count, ev.GroupResults.Count);
            foreach (var kv in e.Groups)
            {
                Assert.True(ev.GroupResults.TryGetValue(kv.Key, out var got),
                    $"{who}: missing group '{kv.Key}'");
                var expList = kv.Value;
                Assert.Equal(expList.Count, got!.Count);
                for (int i = 0; i < expList.Count; i++)
                    CompareMatch($"{who}.{kv.Key}[{i}]", got[i], expList[i]);
            }
        }

        private static void CompareMatch(string where, MatchResult got, ExpectedMatch exp)
        {
            Assert.Equal(exp.LegendId, got.LegendId);
            Assert.Equal(exp.Rank, got.Rank);
            Assert.Equal(exp.PoolSize, got.PoolSize);
            Assert.Equal(exp.AgeGap, got.AgeGap);
            NearEq(got.Similarity, exp.Similarity, $"{where}.similarity");
            NearEq(got.Percentile, exp.Percentile, $"{where}.percentile");
            NearEq(got.KnownWeightPct, exp.KnownWeightPct, $"{where}.known_weight_pct");

            Assert.Equal(exp.Contributions.Count, got.Contributions.Count);
            for (int i = 0; i < exp.Contributions.Count; i++)
            {
                var c = got.Contributions[i];
                var ec = exp.Contributions[i];
                Assert.Equal(ec.Attribute, c.Attribute);
                NearEq(c.Support, ec.Support, $"{where}.contrib[{i}={ec.Attribute}].support");
                NearEq(c.DistanceShare, ec.DistanceShare, $"{where}.contrib[{i}={ec.Attribute}].distance_share");
            }
        }

        private static void NearEq(double a, double b, string msg)
            => Assert.True(System.Math.Abs(a - b) <= Tol, $"{msg}: {a} vs {b}");

        private static void NearEq(double? a, double? b, string msg)
        {
            if (a == null || b == null)
                Assert.True(a == null && b == null, $"{msg}: {a?.ToString() ?? "null"} vs {b?.ToString() ?? "null"}");
            else
                NearEq(a.Value, b.Value, msg);
        }
    }
}
