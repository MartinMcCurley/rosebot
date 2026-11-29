# Community positional Meta and Rangers role fit

RoseBot adopted the Gegenpress summary from Study 13b on 15 November. Its coefficient file and formula remain available for historical reproduction. The 23 November default uses a pooled positional profile and measured outfield response curves. [Previous profile](../weights/matchlab-13b.json) · [All 63 active coefficients](../weights/community-2026-11-23.json) · [Measured knots, counts and reliability decisions](../weights/harvestgreen-v4-home.json)

## Score and selection

The underlying attribute index is `5 × Σ(weight × effective_attribute) / Σ(weight)`. Complete attributes yield 5–100 index points. Missing, nonfinite or invalid required values make the position unavailable. CA, PA, reputation, price and positional familiarity do not enter this sum.

**Live Meta** is `99 × player index / highest eligible current index` in the loaded save. Each position has its own leader, including positions that share attribute weights. A positional leaderboard includes outfield players with at least 15 familiarity and goalkeepers with 20. A tactical slot compares the final role-weighted, foot-adjusted score against the best player eligible under that slot's selection rules. A missing benchmark leaves the rating unavailable. Rankings use full precision. Selection still optimises the underlying tactical scores, and session development measures underlying attribute changes on a fixed scale.

Current and projected scores use the same current leader. A projection above 99 means the player could surpass that leader under the full-PA growth assumption.

**Potential Meta** estimates the same positional score if the player reaches full PA. RoseBot assumes each 10 points of remaining ability adds one displayed level to each weighted attribute, capped at 20. Pressure, Important Matches and Determination retain their current values. The calculation keeps fractional gains and uses the usual position weights and response curves. Zero headroom gives the current score. Missing ability or required attributes leave the estimate blank. Actual development depends on which attributes improve.

| In-possession position | Profile |
| --- | --- |
| GK | Goalkeeper, linear at every attribute |
| DC | Centre-back |
| DL, DR, WBL, WBR | Full-back / wing-back |
| DM | Defensive midfield |
| MC | Defensive midfield proxy |
| AML, AMC, AMR, ML, MR | Attacking midfield. Pooling central and wide attackers and extending it to ML/MR limits role specificity. |
| ST | Striker |

The configured IP position chooses the headline profile. AML/WBL and AMC/DM both use AM. These coefficients describe complete matches. None of the studies estimates attacking and defending phase weights or a numerical split between them. The board shows the actual IP and OOP positions and familiarity for each choice. An unfamiliar OOP assignment prompts review.

Rangers’ 2-4-1-3 uses attacking midfield Meta for the free role. The front three and the two defensive midfield slots have role-specific scores. Meta is displayed to one decimal place and ranked at full precision.

DCL and WBL require the left foot to be at least as strong as the right. DCR and WBR require the reverse. Missing foot ratings rule a player out of all four slots. Equal ratings qualify on either side. Rosebot ranks eligible defenders by their in-possession positional Meta.

In the older Rangers 3-2-1-3-1 preset, the centre AMC plays Shadow Striker in possession and moves to ST out of possession. When lineups fill the same number of slots with exactly equal total IP Meta, that role favours higher ST familiarity, followed by higher striker Meta. The same rule applies to backups.

The outfield IP minimum is a configurable club selection preference, initially 15/20. It applies to XI, backups, prospects, tactical world ranks and candidate selection. Goalkeepers require 20/20 even when the outfield preference changes. The assignment fills the maximum number of slots, then maximises total IP Meta, respecting pins and availability. Qualifying transfer and loan candidates rank by IP Meta. Cost and squad-building preferences are separate, and the bargain list explicitly orders by value. The prospect tier considers development separately. General scouting rates the selected position. Without one it prefers the highest index among scorable natural positions, falling back to established outfield positions (15+). Profile contributions show the actual level, coefficient, effective level and points.

## Rangers role fit, 28 November 2026

In the 2-4-1-3, the positional index supplies 80% of the score for the five slots below. The remaining 20% comes from the mean of the FM-highlighted attributes for the in-possession role. Each attribute contributes equally, using its full-precision level on the 1–20 scale. Multiplying the mean by five puts it on the same scale as positional Meta. The numbers on FM’s radar describe the selected player’s attribute levels. The 20% share is a Rangers selection preference. A ten-point advantage on the role panel adds two points to the final score at equal positional Meta.

| Slot | Role | Highlighted attributes |
| --- | --- | --- |
| Centre striker | Poacher | Composure, Concentration, Finishing, Heading, Off the Ball, Anticipation, Acceleration |
| Left and right strikers | Deep-lying forward | Strength, Composure, Finishing, Off the Ball, First Touch, Technique |
| Left DM | Defensive midfielder | Teamwork, Concentration, Tackling, Anticipation, Positioning |
| Right DM | Deep-lying playmaker | Teamwork, Composure, Passing, Vision, Decisions, First Touch, Technique |

The deep-lying forward panel rewards controlling the ball and holding off a defender as well as finishing. Passing and Vision appear explicitly on the deep-lying playmaker panel. A missing required attribute makes that role score unavailable. Players can still have a complete positional score.

### Evidence reviewed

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

Fifteen curves qualify. Work Rate's largest gain is at the bottom and the noisy top levels pool. Its coefficient exists only at CB. Elsewhere a below-9 flag is a suitability preference. Jumping Reach gains more from 16 to 20 than from 1 to 4. Heading and Important Matches keep their positional coefficients and linear responses because their home endpoint intervals include zero. Pressure has a measured home series (+20.53 percentage points from 1 to 20, 8,550 nonbaseline matches). Consistency also has a measured series (+8.42 points, 8,513 matches), superseding the earlier forum reply about hidden attributes. It has no composite positional coefficient. The positional baseline omits Flair, Crossing and Off the Ball. The separate Rangers role panels include Off the Ball for the poacher and deep-lying forwards.

The separate 4-2-4 / 4-4-2 familiarity experiment changed just the two wide players moving AML/AMR to ML/MR. The author's roughly 8–9 figure concerns those assignments. It supplies no universal position cutoff.

The retained recruitment flags use displayed levels: Pressure and Professionalism below 8, Determination below 6, Natural Fitness below 7, and Injury Proneness above 10. They express recruitment preferences. Age, remaining PA headroom and projected ability drive the separate prospect decision.

## Versioning and reproduction

- Active nonlinear formula — `composite-2026-11-23-home-isotonic-v1`.
- Linear composite reference — `composite-2026-11-23-linear-v1`, same coefficients with `score(raw, pos, linear=True)`.
- Archived 15 November model — `matchlab-13b-gd-v1`, linear weighted raw bytes with a floor of five. The historical phase selection policy was `phase-v2`.
- Active selection — `ip-meta-2026-11-28-role-foot-v2`. The Rangers 2-4-1-3 sets `role_fit_share` to 0.20 and configures `required_foot` on both centre-backs and wing-backs. Live world and search scores are cached by model. Saved targets and session endpoints use the active scorer on retained raw values. Incomplete historical rows keep available source attribution, and unknown provenance is labelled explicitly. Development compares the same position at both ends under the current formula. A model update alone produces no development delta.
