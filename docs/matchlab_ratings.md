# Community positional Meta and Rangers role fit

RoseBot adopted the Gegenpress summary from Study 13b on 15 November. Its coefficient file and formula remain available for historical reproduction. The 23 November default uses a pooled positional profile and measured outfield response curves. [Previous profile](../weights/matchlab-13b.json) · [All 63 active coefficients](../weights/community-2026-11-23.json) · [Measured knots, counts and reliability decisions](../weights/harvestgreen-v4-home.json)

## Rangers 2-2-2-1-3, 11 December 2026

All eleven slots use the attribute component of the role suitability formula reported by FM27 Database, an independent export from game version 27.1.1, database 2700, dated 7 December. Each outfield role weights the mean of its key attributes at 16 and the mean of its preferred attributes at 4, then divides by 20. The goalkeeper also weights inverted Eccentricity at 3 and divides by 23. Inversion uses the greater of 1 and 100 minus the saved attribute. The source lists the groups for each role. [Suitability calculation](https://fm27database.wiki/guides/tactical-effectiveness/) · [Role directory](https://fm27database.wiki/roles/) · [Rosebot attribute tables](../RoseAI/ui/fm_role_weights.py)

Rosebot applies these weights to continuous save attributes and scales the best eligible player to 99 for each slot. Ignoring outfield familiarity and keeping foot requirements are Rangers selection preferences. The formula describes suitability. Its ability to predict results for this formation on 27.2.0 has yet to be tested.

In Harvestgreen22’s FM27 team experiments the impact of Pace, Stamina and Agility varied with the tactic. Applying the same intervention across the outfield prevents estimating a coefficient for one individual role. FMDelicious’s corrected 27.1.0 winger study raised one attribute from 5 to 20 for the winger group against unchanged opposition. Estimated gains per 38 matches included 9.9 points for Acceleration, 8.3 for Pace, 7.7 for Jumping Reach and 5.9 for Dribbling. The neutral squads, preset tactics and size of those changes limit extrapolation to one Rangers player. [Harvestgreen22’s original experiments](https://fm-arena.com/threads/5-12-2026-updated-tikitaka-wingplay-controlpossession-fluidcounterattack-attribute-test.456/) · [FMDelicious’s positional tests and uncertainty](https://www.fmdelicious.com/forum/topic/12742/fm27-full-attribute-index-complete-rankings-by-position-attribute-curves/)

In the 10 August 2027 Rangers save on 27.2.0, the shared attacking-midfield position formula had ranked Kevin Kelsy above Adam Aznou at ML, 78.5 to 70.6. With the published Winger groups, Aznou scores 87.2 and Kelsy 68.7. Their underlying Crossing is 72 and 50 respectively on the runtime scale, and their Acceleration is 79 and 60. Stefano Di Mario scores 78.0 at ML and 77.6 at DCL. Findlay Curtis scores 75.6 at MR and has 1/20 at GK, which excludes him from goalkeeper selection at every depth. These comparisons use current save attributes and eligible world leaders.

## Billericay and Rangers 2-4-1-3, 7 December 2026

The 2-4-1-3 uses the club's FM role-panel weights plus the following adjustments. These are club coefficients. The experiments below determine which attributes merit inclusion. Their team points do not calibrate an individual player's weight.

| Role | Adjustment to the role-panel weights |
| --- | --- |
| Ball-Playing Centre-Back | Acceleration and Stamina each count 1. |
| Advanced Wing-Back | Pace counts 1. |
| Free Role | Acceleration increases from 0.5 to 1. Jumping Reach and Pace each count 1. |
| Poacher | Jumping Reach counts 1. |
| Defensive Midfielder and Deep-Lying Playmaker | Acceleration and Pace each count 0.5, reflecting evidence for the position across duties. |
| Deep-Lying Forward and Ball-Playing Goalkeeper | Use the manager's original panel weights. |

Each attribute counts once. Current and potential Role Meta, lineup selection and replacement comparisons use the revised weights. The mean divides by their sum. For example, the Poacher now has total weight 10. Each key and Jumping Reach contributes one tenth and each preferred attribute contributes one twentieth. The slot's eligible leader sets 99.

Recruitment screens qualifying transfers and loans for configured roles by IP Position Meta, then Role Meta. Opening a slot in Search follows that order and displays both ratings. A specific replacement search opens on role gain. The XI and backups use Role Meta to allocate each player to a duty. The two scores have separate world benchmarks.

On 2 July 2027, among 25 available Billericay players in FM27 27.1.1+2511875, two of eleven independent slot leaders changed. At right centre-back Tom Brewitt scored 54.18 and Coby Small 53.36 under the revised role index. Brewitt also led Nicholas Pozo for the right DM slot. These are individual slot comparisons before lineup assignment.

## Audit of the previous model, 7 December 2026

The Rangers and Billericay 2-4-1-3 presets resolve to the same eleven slot definitions and eight role formulas. All eleven rank eligible players on the club's key/preferred attribute average. Position Meta uses the pooled positional coefficients and outfield response curves. It contributes zero to those eleven role scores. Scaling each slot's leader to 99 preserves the order within the slot. Potential Role Meta inherits the same attribute choices.

FMDelicious tested five attributes per role in a Gasperini 3-4-2-1 against 84 FM27 AI managers. The numbers below are changes in team league points per 38 matches when one attribute increased from 10 to 20 for the selected positional group. The initial trials used 1,008 matches per level. Selected comparisons received fresh seeds and 6,048 matches per level. The author did not identify the exact executable in the role report. The tactic, group sizes and size of the attribute change limit transfer to individual signings in our 2-4-1-3. [Role experiment and methodology](https://www.fmdelicious.com/forum/topic/12538/fm27-player-attributes-by-role-781-200-matches-23-roles-tested/)

| Current IP role | Evidence and implication for selection |
| --- | --- |
| Ball-Playing Centre-Back | Jumping Reach is already key. Acceleration and Stamina receive zero weight despite extended results of +7.3 and +4.7 in the back three. [Centre-back trials](https://www.fmdelicious.com/forum/assets/uploads/files/1796197324181-01_centre_backs.png) |
| Advanced Wing-Back | Stamina is key. Pace receives zero weight despite the largest extended gain among the five tested attributes, +9.0. [Wing-back trials](https://www.fmdelicious.com/forum/assets/uploads/files/1796197355590-02_wing_backs.png) |
| Free Role | Acceleration receives half weight. Jumping Reach and Pace receive zero. Extended gains were +6.5, +6.4 and +4.0 respectively for the pair behind a lone striker. [Attacking-midfield trials](https://www.fmdelicious.com/forum/assets/uploads/files/1796197397350-04_attacking_midfielders.png) |
| Poacher | Heading is key. Jumping Reach receives zero despite an extended +4.1 for the lone Poacher. [Poacher trials](https://www.fmdelicious.com/forum/assets/uploads/files/1796197447214-07_poacher_and_target_forward.png) |
| Deep-Lying Forward | All five comparisons stayed at the initial sample size. Jumping Reach returned +2.9 and Pace −0.5. Evidence for the two supporting strikers in our shape is too weak to set a role-specific coefficient or penalise speed. [Striker trials](https://www.fmdelicious.com/forum/assets/uploads/files/1796197426557-06_strikers.png) |
| Defensive Midfielder and Deep-Lying Playmaker | Both omit Acceleration and Pace. In the separate 27.1.0 positional index these led at DM. The test groups both duties together. Passing also has an unresolved input question in the role experiment, so its results give little basis for reweighting a playmaker's passing. [Positional index v2](https://www.fmdelicious.com/forum/topic/12742/fm27-full-attribute-index-complete-rankings-by-position-attribute-curves/) · [Role study](https://www.fmdelicious.com/forum/topic/12538/fm27-player-attributes-by-role-781-200-matches-23-roles-tested/) |
| Ball-Playing Goalkeeper | Agility and Reflexes are key and lead the 27.1.0 goalkeeper positional results. The positive half weight on Eccentricity remains a club preference. Evidence for this goalkeeper's distribution duties is limited. [Goalkeeper positional results](https://www.fmdelicious.com/forum/topic/12742/fm27-full-attribute-index-complete-rankings-by-position-attribute-curves/) |

The 5 December positional index corrected its earlier figures to report one team's estimated gain against an unchanged opponent. It supports the positional model's emphasis on speed and aerial reach. Four unusual initial results failed to reproduce, including the apparent penalty for centre-back Positioning. The index tests positional groups at 5–20 against level-10 squads, so it provides an independent check on direction, with limited precision for typical player differences. [Corrected 27.1.0 positional study](https://www.fmdelicious.com/forum/topic/12742/fm27-full-attribute-index-complete-rankings-by-position-attribute-curves/)

Harvestgreen22 added a Tiki-taka workbook on 5 December and reported broadly similar attribute effects. A separate FM27 familiarity test in the same thread found a much larger win-rate loss when all three forwards had familiarity 1 in possession than out of possession. This reinforces checking striker familiarity. It gives no measured difference between 15 and 16 in our formation. The outfield threshold of 15 remains a club choice. [Harvestgreen22's experiments](https://fm-arena.com/threads/5-12-2026-updated-tikitaka-wingplay-controlpossession-fluidcounterattack-attribute-test.456/)

**Observed in Billericay.** On 2 July 2027 in FM27 27.1.1+2511875, the club roster contained 25 players after excluding outgoing loans. For each slot, we compared its highest eligible Role Meta player with the highest Position Meta player from the same eligible pool, before world scaling, pins or assigning anybody to another slot. The leaders differed at DCR, WBL, DMR and all three striker slots. The two supporting striker slots use the same role and candidate pool.

| Eligible right centre-back | Role index | DC position index | Acceleration /20 |
| --- | ---: | ---: | ---: |
| Coby Small | 57.83 | 43.97 | 3.8 |
| Tom Brewitt | 53.96 | 57.06 | 9.6 |

These differences measure ranking sensitivity. They do not establish which XI wins more matches. For recruitment, use Position Meta as the first screen and Role Meta to assess the club's tactical preferences. Inspect the role-specific omissions above when the scores disagree. The evidence does not supply an optimal blending ratio or validate either index on the forthcoming 27.2.0 engine. [Sports Interactive's 7 December patch announcement](https://community.sports-interactive.com/forums/topic/613834-fm27-update-2720-official-patch-notes/)

## Score and selection

The underlying attribute index is `5 × Σ(weight × effective_attribute) / Σ(weight)`. Complete attributes yield 5–100 index points. Missing, nonfinite or invalid required values make the position unavailable. CA, PA, reputation, price and positional familiarity do not enter this sum.

**Live Meta** is `99 × player index / highest eligible current index` in the loaded save. Each position has its own leader, including positions that share attribute weights. A positional leaderboard includes outfield players with at least 15 familiarity and goalkeepers with 20. A tactical slot compares its score against the best player eligible under that slot’s selection rules. A missing benchmark leaves the rating unavailable. Rankings use full precision. Selection still optimises the underlying tactical scores, and session development measures underlying attribute changes on a fixed scale.

Current and projected scores use the same current leader. A projection above 99 means the player could surpass that leader under the full-PA growth assumption.

**Potential Meta** estimates future Meta at the same position using Rosebot’s scouting projection. It discounts the CA–PA gap based on the player’s age and the size of the gap. The model starts reducing projected growth after age 18 and assumes zero further growth from 27. Each 10 points of projected ability growth adds one displayed level to each weighted attribute, capped at 20. Pressure, Important Matches and Determination keep their current values. With zero projected growth, Potential Meta equals current Meta. Missing CA, PA or scoring attributes leave the estimate blank, as does missing age when PA exceeds CA.

| In-possession position | Profile |
| --- | --- |
| GK | Goalkeeper, linear at every attribute |
| DC | Centre-back |
| DL, DR, WBL, WBR | Full-back / wing-back |
| DM | Defensive midfield |
| MC | Defensive midfield proxy |
| AML, AMC, AMR, ML, MR | Attacking midfield. Pooling central and wide attackers and extending it to ML/MR limits role specificity. |
| ST | Striker |

For Position Meta, the configured IP position chooses the profile. AML/WBL and AMC/DM both use AM. These coefficients describe complete matches. None of the studies estimates attacking and defending phase weights or a numerical split between them. The board shows the actual IP and OOP positions and familiarity for each choice. An unfamiliar OOP assignment prompts review.

All eleven slots in Rangers’ 2-4-1-3 use the role formula below. Meta is displayed to one decimal place and ranked at full precision.

DCL and WBL require the left foot to be at least as strong as the right. DCR and WBR require the reverse. Missing foot ratings rule a player out of all four slots. Equal ratings qualify on either side. Rosebot ranks eligible defenders by their role attributes.

In the older Rangers 3-2-1-3-1 preset, the centre AMC plays Shadow Striker in possession and moves to ST out of possession. When lineups fill the same number of slots with exactly equal total IP Meta, that role favours higher ST familiarity, followed by higher striker Meta. The same rule applies to backups.

The outfield IP minimum is a configurable club selection preference, initially 15/20. It applies to XI, backups, prospects, tactical world ranks and candidate selection. Goalkeepers require 20/20 even when the outfield preference changes. The assignment fills the maximum number of slots, then maximises total IP Meta, respecting pins and availability. Transfer and loan candidates for configured roles rank by Position Meta followed by Role Meta. Cost and squad-building preferences are separate, and the bargain list explicitly orders by value. The prospect tier considers development separately. General scouting rates the selected position. Without one it prefers the highest index among scorable natural positions, falling back to established outfield positions (15+). Profile contributions show the actual level, coefficient, effective level and points.

## Original Rangers role-panel weights, 2 December 2026

This section records the original club formula. The December 7 adjustments above apply to current scores.

The manager supplied the FM27 key and preferred attributes for eight in-possession roles. Rangers assigns each key attribute a weight of 1, each preferred-only attribute 0.5 and all others 0. These are club scouting preferences. The match studies below provide context for the separate positional rating. Their experiments do not establish a numerical key-to-preferred ratio.

For each role, Rosebot calculates `(sum of key levels + 0.5 × sum of preferred-only levels) / (number of keys + 0.5 × number of preferred-only attributes)`. It uses the underlying raw levels on the 5–100 index scale, preserving fractions of displayed FM levels. A missing scoring input leaves that role unrated. The eligible leader in the loaded save sets 99 for that slot. Potential Role Meta applies the development projection to the same attributes using the same denominator and current benchmark.

| Slot | In-possession role | Key · weight 1 | Preferred only · weight 0.5 |
| --- | --- | --- | --- |
| Central striker | Poacher | Finishing, Heading, Off the Ball, Anticipation, Acceleration, Composure, Concentration | First Touch, Technique, Decisions, Balance |
| Left and right strikers | Deep-Lying Forward | Finishing, Off the Ball, First Touch, Technique, Strength, Composure | Dribbling, Passing, Anticipation, Decisions, Teamwork, Vision, Balance |
| AMC | Free Role | Dribbling, Long Shots, Off the Ball, Passing, Vision, First Touch, Technique, Flair | Crossing, Finishing, Anticipation, Decisions, Acceleration, Agility |
| Left DM | Defensive Midfielder | Tackling, Anticipation, Positioning, Teamwork, Concentration | First Touch, Marking, Passing, Aggression, Composure, Decisions, Work Rate, Stamina, Strength |
| Right DM | Deep-Lying Playmaker | Passing, Vision, Decisions, First Touch, Technique, Teamwork, Composure | Marking, Tackling, Anticipation, Concentration, Off the Ball, Positioning, Work Rate, Balance, Stamina |
| Both wing-backs | Advanced Wing-Back | Crossing, Dribbling, Off the Ball, Technique, Teamwork, Work Rate, Acceleration, Stamina | First Touch, Marking, Passing, Tackling, Anticipation, Decisions, Flair, Positioning, Balance |
| Both centre-backs | Ball-Playing Defender | Heading, Marking, Passing, Tackling, Anticipation, Positioning, Strength, Jumping Reach | First Touch, Technique, Aggression, Bravery, Concentration, Decisions, Vision, Pace |
| Goalkeeper | Ball-Playing Goalkeeper | Handling, Aerial Reach, Command of Area, Communication, Kicking, Positioning, Reflexes, Agility | Eccentricity, One on Ones, Passing, Throwing, Anticipation, Composure, Decisions |

The Poacher has seven keys and four preferred attributes, for a total weight of nine. Finishing contributes 1/9 of the raw score and First Touch contributes 0.5/9. Composure appears on both supplied Deep-Lying Forward lists and counts once as a key. Eccentricity counts positively at half weight for the Ball-Playing Goalkeeper, as requested. The deep-lying forwards drop towards midfield to link play, while the central Poacher attacks the last line. [Football Manager’s striker guide](https://www.footballmanager.com/the-dugout/leading-line-fm26-lone-strikers)

In the Rangers save dated 4 January 2027 (FM27 27.1.0+2505117), both Lawrence Shankland (17/20 at AMC) and Darryl Bakola (15/20) met the default familiarity minimum. Shankland led on the underlying AMC positional index, 66.15 to 65.60. Bakola led on the Free Role attribute index, 65.95 to 63.32, before world benchmarking. This comparison uses their recorded attributes and measures scouting fit only.

### Evidence reviewed

Purity’s 200,000 FM27 outfield replays estimated that one extra level of Jumping Reach in one player improved goal difference over a 38-match season by 0.73 at ST and 0.35 at CB. The test used a single centre-forward and three ball-playing centre-backs. It informs Position Meta. The study did not switch between a Deep-Lying Forward and a Poacher. Caiograco’s FM27 investigation found that roles influence actions and movement, with no general multiplier for highlighted attributes identified in the routines examined. [Purity’s experiment](https://fm-arena.com/threads/attribute-importance-by-position-in-fm27-a-test-on-my-own-tactic.125/) · [Researcher’s post on r/footballmanagergames](https://www.reddit.com/r/footballmanagergames/comments/1xtudl9/made_a_tool_that_runs_fm27s_match_engine_outside/) · [Follow-up on role weights](https://www.fm-arena.com/threads/inside-the-fm27-match-engine-how-it-actually-works.140/page-2)

One r/footballmanagergames experiment changed a lone Advanced Forward to Poacher in FM24. Across 25 clubs, the author reported a drop from 1.92 to 1.80 points per game overall, with some clubs improving. It tested a role switch in a different system and game version. In r/footballmanager, an FM27 manager reported 17 goals in seven matches after introducing a Free Role, changing full-backs to wing-backs and increasing passing directness together. Neither result isolates the return on a particular role attribute. [FM24 striker experiment](https://www.reddit.com/r/footballmanagergames/comments/1r5f68i/is_the_poacher_role_the_equivalent_of_a/) · [FM27 Free Role observation](https://www.reddit.com/r/footballmanager/comments/1xvkdry/fm27_attackers_passing_backwards_inside_the_box/)

On 29 November, Harvestgreen22 published further FM27 results for Fluid Counter-Attack
and Control Possession. In the earlier four-tactic comparison covering approximately
1.05 million simulated matches, most team-wide attribute effects were similar. The
estimated effects of Pace, Stamina and Agility varied between setups. The experiments
measure team results after changing attributes across a squad. The exact build for
the 29 November workbooks is unspecified. Rosebot uses the published 22 November
home response curves for its current outfield attribute model. The role board uses
the newer work as context and reports crossing, chance creation and defending directly
from the live game. Evidence for an optimal per-role crossing rate or a win-rate weight
for pressures would require a separate experiment. [Harvestgreen22’s original FM27 results and workbooks](https://fm-arena.com/threads/29-11-2026-updated-preset-control-possession-fluid-counter-attack-attribute-test.456/)

Harvestgreen22’s 25 November update added 356,387 matches with a three-striker tactic. Attribute rankings were broadly similar across the tested tactics, though Pace and Stamina had larger effects and Agility a smaller effect in the new setup than in the comparison tactic. Its team-wide interventions estimate how an attribute affects the tactic as a whole. They cannot isolate its return for the middle striker or either supporting striker. [Original experiment and v5 workbook](https://fm-arena.com/threads/attribute-test-of-meta-tactic-chatgpt-2-1-4-3-sseulitob-25-11-2026.456/)

FMDelicious varied one attribute at a time in eight positional zones across 1,908,000 matches. Acceleration and Pace passed the strict selection for defensive midfielders. The all-10 starting squads and positional groupings limit what that result tells us about a particular player's passing or screening duties. A 24 November update reported early agreement after the lab recalibrated its environment. Neither report supplies within-position role coefficients for these Rangers slots. [Attribute study](https://fmdelicious.com/forum/topic/11945/fm27-player-attributes-tested-1-9-million-matches/) · [Lab update](https://fmdelicious.com/forum/topic/12063/fm27-lab-update-what-we-changed-and-why-it-matters/)

## Coefficients

Caiograco's 16 November post #41 lists six profiles. We transcribed every term, including Heading, Important Matches and full-back Long Shots. Pressure uses 18 at ST, 24 at AM and 14 at CB, the figures explicitly marked as the originals. The larger displayed figures were a Genie Scout-specific adjustment. The reader already multiplies the eight 1–20 personality bytes by five once. Ordinary and hidden player attributes, including Consistency and Important Matches, are already on the common raw scale. The scorer uses `max(1, raw/5)` for valid bytes 1–100, retaining fractional levels. [Published profiles and discussion](https://fm-arena.com/threads/fm27-match-engine-what-we-know-so-far.122/post-614)

| Source | Evidence available by 23 November | Scope and limits |
| --- | --- | --- |
| [Study 13b](https://github.com/caiograco289/Fm-Match-Lab/blob/main/docs/studies/13b-value-by-position-random.md) | 14 Nov, pre-27.1 FM27. Randomised starters in 50,000 Gegenpress and 34,340 Catenaccio matches. Goals, points and xG-derived outcomes. | Five outfield groups plus GK. The earlier RoseBot version used just the Gegenpress summary. |
| [Purity](https://fm-arena.com/threads/attribute-importance-by-position-in-fm27-a-test-on-my-own-tactic.125/) | 13–14 Nov, pre-27.1 FM27. Brentford 3-4-2-1 against 38 fixtures. Separate 200,000-match outfield and GK campaigns. Main pooled metric is seasonal goal difference per one-player attribute level. | ST, AM, WB, DM, CB and GK. Additional analyses of the same configurations are reanalyses. Exact patch unreported in the forum setup. |
| [Composite implementation](https://github.com/caiograco289/Fm-Match-Lab/blob/main/port/validation/composite_values.py) | 16 Nov synthesis. Random-effects pooling of the above experiments allows effect sizes to vary by setup. Compares held-out sources with the remaining sources. | A reanalysis of existing matches. Neither the published relative coefficients nor RoseBot's nonlinear index are a separate match experiment. |
| [Study 17/17b](https://github.com/caiograco289/Fm-Match-Lab/blob/main/docs/studies/17-positions-in-and-out-of-possession.md) | 13 Nov, pre-27.1. 3,200 plus 1,600 matches. IP/OOP caps of 10 in Fluid Counter-Attack and Vertical Tiki-Taka, with Gegenpress follow-up. Outfield xPts effects small or undetectable in the tested assignments. | MC, DM, ST and central/wide midfield transitions. Capping GK familiarity at 10 cost about 0.7 saves per game. One tested level does not define a GK penalty curve. |
| [Study 27](https://github.com/caiograco289/Fm-Match-Lab/blob/main/docs/studies/27-personality.md) | Published 20 Nov, FM27 27.0.1. 2,700 replays, ten fixtures and 30 seeds, four whole-squad personality attributes at 1 or 20. Points/game and xG difference fell most with Pressure at 1. | One squad and tactic. Supports reviewing very low values. The exact Pressure, Professionalism, Determination, Injury Proneness and Natural Fitness recruitment thresholds are club preferences. |
| [Study 30](https://github.com/caiograco289/Fm-Match-Lab/blob/main/docs/studies/30-game-update-27-1.md) | 20 Nov, 1,500 matches comparing 27.0.1 with engine switches in 27.1. Pass completion, shot volume and cards shifted. | The old engine setting reproduced its old outcomes. The live 27.1 engine did not undergo a new full positional coefficient or response-curve study here. |
| [Rains' GRF](https://pixeldrain.com/u/vCJEvbn5) | Shared 22 Nov. Secondary comparison. The file omits Work Rate and full-back Long Shots by author preference. | Reuses the same underlying research. Supplies no independent validation or active weights. |

## Outfield response curves

Harvestgreen's 22 November v4 workbook tests Hull with level-12 players, 180 cm tall, against 19 unmodified Premier League opponents and their manager tactics. The researcher changes one attribute on every outfield player together. The precise executable build is unreported. Home, away and equal-venue sheets cover different experiments. We use **home win-rate difference from the shared level-12 baseline** throughout, because the home sheet also reports the updated hidden experiments. [Research and wide-position tests](https://fm-arena.com/threads/completed-in-stages-fm27-new-player-attribute-1-4-8-12-16-20-test-updated-22-11-2026.276/) · [Workbook v4](https://pixeldrain.com/u/DKugc2pW)

The home sheet's Table 1 gives levels 1, 4, 8, 12, 16, 20. Table 4 reports total nonbaseline sample sizes and endpoint uncertainty. The opponent-strength sheet, A3 and B26, gives 19 × 90 home matches and a baseline win rate of 0.393567 (673/1,710). Each fitted row totals 8,550 across the five nonbaseline levels. We use 1,710 per complete level, the balanced design implied by the total and the three seed blocks per opponent. Each published difference reproduces an integer win count at that denominator within the workbook's six-decimal rounding. The 1,710 baseline matches are shared, not five additional experiments. The record retains the reported aggregate counts separately from the reconstructed fitting counts.

RoseBot admits a curve only for a weighted outfield attribute with a positive home endpoint difference exceeding the workbook's 95% half-width and a complete balanced series. It fits sample-weighted, nondecreasing least squares (pool-adjacent-violators), then interpolates linearly between measured levels. It rescales the fitted response using `1 + 19 × (curve(x) − curve(1)) / (curve(20) − curve(1))`. Smoothing, normalization, the reliability rule and applying the shape to each player are implementation choices. A nonpositive span or unreliable response retains the linear level. Goalkeepers always use linear levels.

**We apply the measured whole-team response shape to individual positional weights. The combined scoring formula has not itself been independently validated.**

Fifteen curves qualify. Work Rate's largest gain is at the bottom and the noisy top levels pool. Its coefficient exists only at CB. Elsewhere a below-9 flag is a suitability preference. Jumping Reach gains more from 16 to 20 than from 1 to 4. Heading and Important Matches keep their positional coefficients and linear responses because their home endpoint intervals include zero. Pressure has a measured home series (+20.53 percentage points from 1 to 20, 8,550 nonbaseline matches). Consistency also has a measured series (+8.42 points, 8,513 matches), superseding the earlier forum reply about hidden attributes. It has no composite positional coefficient. The positional baseline omits Flair, Crossing and Off the Ball. Rangers uses Flair for the Free Role, Crossing for the advanced wing-backs and Off the Ball for both of those roles and all three strikers.

The separate 4-2-4 / 4-4-2 familiarity experiment changed just the two wide players moving AML/AMR to ML/MR. The author's roughly 8–9 figure concerns those assignments. It supplies no universal position cutoff.

The retained recruitment flags use displayed levels: Pressure and Professionalism below 8, Determination below 6, Natural Fitness below 7, and Injury Proneness above 10. They express recruitment preferences. Age, remaining PA headroom and projected ability drive the separate prospect decision.

## Versioning and reproduction

- Active nonlinear formula — `composite-2026-11-23-home-isotonic-v1`.
- Linear composite reference — `composite-2026-11-23-linear-v1`, same coefficients with `score(raw, pos, linear=True)`.
- Archived 15 November model — `matchlab-13b-gd-v1`, linear weighted raw bytes with a floor of five. The historical phase selection policy was `phase-v2`.
- Active selection — `ip-meta-2026-12-07-role-weights-v5`. Both clubs’ 2-4-1-3 presets set `role_fit_share` to 1 for all eleven slots. Older positive values also enable the full role formula. A tactic without role scoring enabled, or a slot without a configured role profile, uses the IP position model. Search identifies these slots as using the position model. Both clubs require the corresponding foot for the two centre-backs and two wing-backs. Saved targets use their stored raw attributes and the current selection model. Session development compares positional indices at both dates under one formula.
