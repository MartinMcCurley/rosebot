// Loads the Python golden fixtures (tests/fixtures/engine_{cases,expected}.json) and maps
// them onto the pure TheNext.Engine objects. ALL serialization lives here, never in the
// engine assembly.

using System.Collections.Generic;
using System.IO;
using System.Runtime.CompilerServices;
using System.Text.Json;
using TheNext.Engine;

namespace TheNext.Engine.Tests
{
    public sealed class CaseInput
    {
        public string Id = "";
        public string Description = "";
        public ScoringConfig Scoring = new ScoringConfig();
        public List<Player> Players = new List<Player>();
        public List<Legend> Legends = new List<Legend>();
    }

    public sealed class ExpectedContribution
    {
        public string Attribute { get; set; } = "";
        public double Support { get; set; }
        public double DistanceShare { get; set; }
    }

    public sealed class ExpectedMatch
    {
        public string LegendId { get; set; } = "";
        public double Similarity { get; set; }
        public int? Rank { get; set; }
        public double? Percentile { get; set; }
        public int PoolSize { get; set; }
        public double KnownWeightPct { get; set; }
        public int? AgeGap { get; set; }
        public List<ExpectedContribution> Contributions { get; set; } = new();
    }

    public sealed class ExpectedEval
    {
        public string Note { get; set; } = "";
        public bool AgeEligible { get; set; }
        public bool StrongMatch { get; set; }
        public double? SquadPercentile { get; set; }
        public bool ThinPool { get; set; }
        public string? Best { get; set; }
        public string? BestGroup { get; set; }
        public Dictionary<string, List<ExpectedMatch>> Groups { get; set; } = new();
    }

    public static class GoldenFixtures
    {
        private static readonly JsonSerializerOptions ExpectedOptions = new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
            PropertyNameCaseInsensitive = true,
        };

        public static string FixturesDir([CallerFilePath] string thisFile = "")
        {
            string dir = Path.GetDirectoryName(thisFile)!;                 // ...\TheNext.Engine.Tests
            string root = Path.GetFullPath(Path.Combine(dir, "..", "..")); // repo root (thenext)
            return Path.Combine(root, "tests", "fixtures");
        }

        public static (Dictionary<string, WeightVector> groupWeights, List<CaseInput> cases) LoadCases()
        {
            string path = Path.Combine(FixturesDir(), "engine_cases.json");
            using var doc = JsonDocument.Parse(File.ReadAllText(path));
            var root = doc.RootElement;

            var gw = new Dictionary<string, WeightVector>();
            foreach (var prop in root.GetProperty("group_weights").EnumerateObject())
            {
                var pairs = new List<KeyValuePair<string, double>>();
                foreach (var pair in prop.Value.EnumerateArray())
                    pairs.Add(new KeyValuePair<string, double>(pair[0].GetString()!, pair[1].GetDouble()));
                gw[prop.Name] = new WeightVector(pairs);
            }

            var cases = new List<CaseInput>();
            foreach (var c in root.GetProperty("cases").EnumerateArray())
            {
                var ci = new CaseInput
                {
                    Id = c.GetProperty("id").GetString()!,
                    Description = c.GetProperty("description").GetString()!,
                    Scoring = ParseScoring(c.GetProperty("scoring")),
                };
                foreach (var pe in c.GetProperty("players").EnumerateArray())
                    ci.Players.Add(ParsePlayer(pe));
                foreach (var le in c.GetProperty("legends").EnumerateArray())
                    ci.Legends.Add(ParseLegend(le));
                cases.Add(ci);
            }
            return (gw, cases);
        }

        public static Dictionary<string, Dictionary<string, ExpectedEval>> LoadExpected()
        {
            string path = Path.Combine(FixturesDir(), "engine_expected.json");
            return JsonSerializer.Deserialize<Dictionary<string, Dictionary<string, ExpectedEval>>>(
                File.ReadAllText(path), ExpectedOptions)!;
        }

        private static ScoringConfig ParseScoring(JsonElement e)
        {
            var er = e.GetProperty("effective_range");
            return new ScoringConfig
            {
                Metric = e.GetProperty("metric").GetString()!,
                Calibration = e.GetProperty("calibration").GetString()!,
                EffectiveRange = new EffectiveRange
                {
                    PerAttribute = er.GetProperty("per_attribute").GetBoolean(),
                    FallbackMin = er.GetProperty("fallback_min").GetDouble(),
                    FallbackMax = er.GetProperty("fallback_max").GetDouble(),
                    MinSpan = er.GetProperty("min_span").GetDouble(),
                },
                MinAge = e.GetProperty("min_age").GetInt32(),
                MaxAge = e.GetProperty("max_age").GetInt32(),
                MinSimilarity = e.GetProperty("min_similarity").GetDouble(),
                MinKnownWeightPct = e.GetProperty("min_known_weight_pct").GetDouble(),
                MinPoolForConfident = e.GetProperty("min_pool_for_confident").GetInt32(),
            };
        }

        private static Player ParsePlayer(JsonElement e)
        {
            var p = new Player
            {
                Name = e.GetProperty("name").GetString()!,
                PositionRaw = e.GetProperty("position_raw").GetString()!,
            };
            var age = e.GetProperty("age");
            p.Age = age.ValueKind == JsonValueKind.Null ? (int?)null : age.GetInt32();
            foreach (var g in e.GetProperty("groups").EnumerateArray())
                p.Groups.Add(g.GetString()!);
            foreach (var a in e.GetProperty("attributes").EnumerateObject())
                p.Attributes[a.Name] = a.Value.ValueKind == JsonValueKind.Null
                    ? (double?)null : a.Value.GetDouble();
            return p;
        }

        private static Legend ParseLegend(JsonElement e)
        {
            var lg = new Legend
            {
                Id = e.GetProperty("id").GetString()!,
                Name = e.GetProperty("name").GetString()!,
                PositionGroup = e.GetProperty("position_group").GetString()!,
            };
            var snap = e.GetProperty("snapshot_age");
            lg.SnapshotAge = snap.ValueKind == JsonValueKind.Null ? (int?)null : snap.GetInt32();
            foreach (var a in e.GetProperty("attributes").EnumerateObject())
                lg.Attributes[a.Name] = a.Value.GetDouble();
            return lg;
        }
    }
}
