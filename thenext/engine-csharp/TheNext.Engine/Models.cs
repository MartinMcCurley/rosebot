// Core data models for the similarity engine -- a faithful 1:1 port of
// src/next_mod/models.py + the engine's plain inputs. Pure data, no serialization:
// this assembly stays dependency-free so the future BepInEx/IL2CPP plugin can reference
// it verbatim (reflection-based JSON is exactly what IL2CPP AOT chokes on, so the JSON
// loader lives in the test project instead).

using System.Collections.Generic;

namespace TheNext.Engine
{
    /// <summary>Per-attribute universe statistics (port of engine.py AttrStats).</summary>
    public sealed class AttrStats
    {
        public readonly double Lo;
        public readonly double Hi;
        public readonly double Mean;
        public readonly double Std;

        public AttrStats(double lo, double hi, double mean, double std)
        {
            Lo = lo; Hi = hi; Mean = mean; Std = std;
        }
    }

    /// <summary>A young player read from a Player Export (port of models.py Player).</summary>
    public sealed class Player
    {
        public string Name;
        public int? Age;
        public string PositionRaw;
        public List<string> Groups = new List<string>();
        // Canonical attribute name -> value, or null when missing (never zero-filled).
        public Dictionary<string, double?> Attributes = new Dictionary<string, double?>();
    }

    /// <summary>A reference legend at a young snapshot age (port of models.py Legend).</summary>
    public sealed class Legend
    {
        public string Id;
        public string Name;
        public string PositionGroup;
        public int? SnapshotAge;
        public Dictionary<string, double> Attributes = new Dictionary<string, double>();
    }

    /// <summary>How a single attribute drove a comparison (port of AttributeContribution).</summary>
    public sealed class AttributeContribution
    {
        public string Attribute;
        public double PlayerValue;
        public double LegendValue;
        public double Weight;
        public double Support;
        public double DistanceShare;
    }

    /// <summary>One player-vs-legend comparison outcome (port of models.py MatchResult).</summary>
    public sealed class MatchResult
    {
        public string LegendId;
        public string LegendName;
        public string Group;
        public double Similarity;
        public int? Rank;
        public double? Percentile;
        public int PoolSize;
        public double KnownWeightPct = 1.0;
        public int? AgeGap;
        public bool SufficientData = true;
        public List<AttributeContribution> Contributions = new List<AttributeContribution>();

        public bool ThinPool => PoolSize <= 2;
    }

    /// <summary>
    /// A group's weight vector as an ORDERED list of (attribute, weight) pairs plus a lookup.
    /// Order is pinned (attributes_for_group order, as emitted by the Python config) so the
    /// summation order is identical across runtimes and float drift stays sub-1e-12.
    /// </summary>
    public sealed class WeightVector
    {
        public readonly string[] Attrs;
        private readonly double[] _weights;
        private readonly Dictionary<string, double> _map;
        public readonly double TotalWeight;

        public WeightVector(IList<KeyValuePair<string, double>> orderedPairs)
        {
            int n = orderedPairs.Count;
            Attrs = new string[n];
            _weights = new double[n];
            _map = new Dictionary<string, double>(n);
            double total = 0.0;
            for (int i = 0; i < n; i++)
            {
                var kv = orderedPairs[i];
                Attrs[i] = kv.Key;
                _weights[i] = kv.Value;
                _map[kv.Key] = kv.Value;
                total += kv.Value;
            }
            TotalWeight = total;
        }

        public double WeightOf(string attribute) => _map[attribute];
    }
}
