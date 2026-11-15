# Match Lab 13b active model

Match Lab 13b is the sole active model. It drives Meta, XI and backup selection,
tactical fit, candidates, recommendation quality and natural/tactical world
rankings. Saved model preferences are migrated automatically. The app no longer
shows GRF or old role-score comparisons. Historical implementations and files
remain in source control for reproducibility, not as selectable app models.

The versioned coefficients and provenance are in
[`weights/matchlab-13b.json`](../weights/matchlab-13b.json), transcribed from
[Study 13b at commit 28ea2b1](https://github.com/caiograco289/Fm-Match-Lab/blob/28ea2b1392e5787218b027e1c0133d87f1e62343/docs/studies/13b-value-by-position-random.md).
This uses the 50,000-match Gegenpress results published on 14 November 2026.
It is a Rosebot implementation of a research index, not an official GRF or a
demonstrated improvement in a head-to-head match test.

## Construction

Outfield profiles use all nine rows in the published **Goal difference** summary,
including the smaller estimates not confirmed in both random halves. Goalkeeper
weights use goals prevented, limited to the six rows with absolute t greater
than 2. Unlisted attributes are zero-weighted, not inferred from xG or invented.
This is the published summary, not the study's complete 240-cell regression.

Score = `sum(weight * max(5, raw_attribute)) / sum(weight)` for positively weighted
attributes. The reader stores raw attributes on a 1–100 scale, five per displayed
level. This equals five times a weighted mean on the 1–20 scale, preserves raw
precision and gives a perfect player 100. Missing or invalid required data gives
no score. No CA or position-family boost is added. GRF can exceed 100, so compare
within-position ranks rather than subtracting the two scores.

DC maps to CB; DL/DR/WBL/WBR to FB; DM/MC to DM; AMC/AML/AMR/ML/MR to AM; ST and
GK have their own profiles. MC and central/wide midfield mappings are explicit
extrapolations from the tested Gegenpress groups. Descriptive roles do not change
these positional coefficients. Attribute Meta prefers natural positions, falling
back to familiarity 15+ only when no natural position is scorable.

Selection retains the existing Rosebot phase policy: mean of attacking score
times familiarity/20 and defensive score times familiarity/20 for the same
position, or times `0.75 + 0.25 * familiarity/20` for a different defensive
position. Attacking familiarity must be at least 15; low defensive familiarity
is flagged. This is a separate heuristic, not a measured effect from Study 13b.

## Limits and next experiments

Work Rate below 9 is flagged for review, with no invented numeric penalty or
reward above the threshold. Speed below 9 also warns that the linear model can
understate the downside. The study finds nonlinear Jumping Reach and some
interactions, but this version does not combine xPts curvature with GD slopes.
Fitness, injuries and player development require separate checks.

The Catenaccio replication supports the broad pattern but changes magnitudes;
the study does not publish its complete goal-difference table here. The
disagreement with Purity's striker magnitudes is still unexplained. Do not
claim that one- versus two-striker formations explains it.

Before replacing the default GRF, compare the two XIs and recruitment choices on
held-out Rangers matches with the same opponents, tactics and seed distribution.
Report goals for/against, points and uncertainty, including losses as well as
wins. Unit tests and ranking changes validate the implementation, not match
performance. Run `python -m unittest agent.test_matchlab agent.test_workspace`.

History is namespaced by research profile ID, so switching from historical GRF
scores starts a fresh baseline without deleting earlier snapshots or reporting
the model change as player development. Saved targets are filtered using Match
Lab recomputed from their stored raw attributes; incomplete snapshots stay
unranked until refreshed.
