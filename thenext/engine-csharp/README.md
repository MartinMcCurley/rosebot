# TheNext.Engine

The C# library implements the original The Next similarity algorithm. The FM27 companion uses the Python engine and Rosebot shortlist input. Its age and potential eligibility rules are implemented in Python. [FM27 roadmap](../ROADMAP.md)

## Projects

| Project | Target | Purpose |
|---|---|---|
| `TheNext.Engine` | `netstandard2.0` | Computes comparisons over player and legend objects supplied by the caller. The library has no external packages or serialization dependency. |
| `TheNext.Engine.Tests` | `net8.0` (xUnit) | Loads the Python golden fixtures and checks the C# results. |
| `TheNext.Plugin` | `net6.0` | Historical FM26 BepInEx smoke test. It logs a load banner and runs a comparison on a synthetic player. FM27 compatibility remains unverified. |

## What the tests cover

The fixtures cover weighted Euclidean and cosine metrics, all three calibration modes, missing and partial attributes, the minimum known-weight threshold, age boundaries, multi-position candidates, a thin reference pool, squad percentiles and the cosine zero-norm guard. They exercise the C# equivalents of `Calibrator.Build`, `Engine.ScorePair`, `Engine.RankPool`, `Engine.EvaluatePlayer` and `Engine.EvaluateAll`.

The Python generator writes prepared inputs and per-group weight vectors to `tests/fixtures/engine_cases.json`. It writes the expected outputs to `tests/fixtures/engine_expected.json`. The Python test `test_engine_golden.py` checks that these files agree with the generator. The C# regressions compare strings and integers exactly and allow a tolerance of `1e-9` for floating-point values.

Run the tests from `thenext`.

```powershell
dotnet test engine-csharp/TheNext.Engine.Tests/TheNext.Engine.Tests.csproj
```

All 17 golden cases passed under .NET 8. This command exercises the original similarity behavior. FM27 shortlist import and PA eligibility are covered by the Python suite. To regenerate the golden fixtures after an intentional change to the shared behavior, run `python scripts/gen_engine_golden.py`.

Both similarity implementations process attributes in the fixture order, use population variance, and use nearest-even rounding. C# breaks legend-ID ties with ordinal string comparison. Any future in-game runtime will need its own numerical and presentation checks.
