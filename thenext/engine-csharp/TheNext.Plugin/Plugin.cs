// ROADMAP M7 -- the first BepInEx 6 (IL2CPP) plugin for Football Manager 2026.
//
// Two jobs, both proven by log lines:
//   1. Load() logs a banner            -> proves BepInEx discovered + ran our [BepInPlugin].
//   2. RunEngineSmokeTest() runs one    -> proves the netstandard2.0 engine actually
//      Engine.EvaluateAll in-code          executes inside FM26's IL2CPP-hosted CoreCLR
//                                          runtime (Dictionary, Math.Sqrt, List.Sort with a
//                                          comparator). This pulls M9's single biggest unknown
//                                          forward to M7 for ~30 lines and zero JSON.
//
// The smoke test is try/catch-wrapped and logs at Error on failure, so it can never block the
// banner -- the two log lines are independent gates.

using System;
using System.Collections.Generic;
using BepInEx;
using BepInEx.Unity.IL2CPP;
using TheNext.Engine;
// 'Engine' (the static API class) collides with the 'TheNext.Engine' namespace tail, so
// bare 'Engine.EvaluateAll' resolves to the namespace. Alias to disambiguate.
using EngineApi = TheNext.Engine.Engine;

namespace TheNext.Plugin
{
    [BepInPlugin(MyPluginInfo.PLUGIN_GUID, MyPluginInfo.PLUGIN_NAME, MyPluginInfo.PLUGIN_VERSION)]
    public sealed class TheNextPlugin : BasePlugin
    {
        public override void Load()
        {
            Log.LogInfo(MyPluginInfo.PLUGIN_NAME + " v" + MyPluginInfo.PLUGIN_VERSION + " loaded.");
            RunEngineSmokeTest();
        }

        // Builds a tiny universe in code (NO JSON -- the engine has no parser by design) and runs
        // one real evaluation, so a green log line means the engine is live under IL2CPP.
        private void RunEngineSmokeTest()
        {
            try
            {
                var player = new Player
                {
                    Name = "Smoke Test CB",
                    Age = 18,
                    PositionRaw = "D (C)",
                    Groups = new List<string> { "DC" },
                    Attributes = new Dictionary<string, double?>
                    {
                        { "Marking", 14 }, { "Tackling", 13 }, { "Positioning", 13 },
                        { "Anticipation", 12 }, { "Heading", 14 }, { "Jumping Reach", 15 },
                        { "Composure", 12 }, { "Strength", 14 }, { "Pace", 15 },
                    },
                };

                var maldini = new Legend
                {
                    Id = "maldini_paolo",
                    Name = "Paolo Maldini",
                    PositionGroup = "DC",
                    SnapshotAge = 18,
                    Attributes = new Dictionary<string, double>
                    {
                        { "Marking", 16 }, { "Tackling", 15 }, { "Positioning", 15 },
                        { "Anticipation", 15 }, { "Heading", 13 }, { "Jumping Reach", 14 },
                        { "Composure", 14 }, { "Strength", 13 }, { "Pace", 15 },
                    },
                };

                // DC weight profile, mirroring config/weights.json. Order is pinned so the
                // weighted-Euclidean summation order matches the Python engine bit-for-bit.
                var dc = new WeightVector(new List<KeyValuePair<string, double>>
                {
                    new KeyValuePair<string, double>("Marking", 2.0),
                    new KeyValuePair<string, double>("Tackling", 2.0),
                    new KeyValuePair<string, double>("Positioning", 1.8),
                    new KeyValuePair<string, double>("Anticipation", 1.6),
                    new KeyValuePair<string, double>("Heading", 1.6),
                    new KeyValuePair<string, double>("Jumping Reach", 1.4),
                    new KeyValuePair<string, double>("Composure", 1.4),
                    new KeyValuePair<string, double>("Strength", 1.3),
                    new KeyValuePair<string, double>("Pace", 1.2),
                });
                var weights = new Dictionary<string, WeightVector> { { "DC", dc } };

                var evals = EngineApi.EvaluateAll(
                    new List<Player> { player },
                    new List<Legend> { maldini },
                    weights,
                    new ScoringConfig());

                var best = evals[0].Best;
                if (best != null)
                {
                    Log.LogInfo(string.Format(
                        "Engine OK: {0} -> Next {1} (similarity {2:F3}, pool {3}).",
                        player.Name, best.LegendName, best.Similarity, best.PoolSize));
                }
                else
                {
                    Log.LogWarning("Engine ran but produced no match (" + evals[0].Note + ").");
                }
            }
            catch (Exception ex)
            {
                Log.LogError("Engine smoke test threw under IL2CPP CoreCLR: " + ex);
            }
        }
    }
}
