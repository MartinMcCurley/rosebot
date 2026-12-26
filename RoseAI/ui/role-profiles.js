// Tactical interpretation of player-level match statistics. An individual role or
// phase selects which numbers to show; it does not change the minutes sampled.
// Position groupings: https://github.com/mcmedal/FM24-Data-Warehouse
// Crossing and chance creation: https://blogarchive.statsbomb.com/articles/soccer/using-statsbomb-iq-for-player-recruitment-full-backs/
// Phase roles: https://www.footballmanager.com/fm26/features/possession-out-possession-fm26s-new-tactical-evolution
// Wide roles: https://www.footballmanager.com/the-dugout/mastering-wide-forward-fm26
// Forwards: https://www.footballmanager.com/the-dugout/dominate-dual-strikers-fm26
// https://www.footballmanager.com/the-dugout/hitting-target-target-forward-fm26
// https://www.footballmanager.com/the-dugout/leading-line-fm26-lone-strikers
// Familiarity across phases: https://www.footballmanager.com/the-dugout/tactical-effectiveness-understanding-fm27s-key-new-feature
// Attribute experiments measure team outcomes. These match indicators describe
// the jobs to review and do not supply weights for the selection model.
const RoleProfiles = (() => {
  const labels = {
    crosses_p90: 'Crosses attempted /90',
    crosses_completed_p90: 'Crosses completed /90',
    cross_accuracy_pct: 'Cross completion %',
    key_passes_p90: 'Key passes /90',
    open_play_key_passes_p90: 'Open-play key passes /90',
    pressures_attempted_p90: 'Pressures attempted /90',
    xa_p90: 'Expected assists /90',
    progressive_passes_p90: 'Progressive passes /90',
    pass_accuracy_pct: 'Pass completion %',
    dribbles_p90: 'Dribbles /90',
    tackles_won_p90: 'Tackles won /90',
    interceptions_p90: 'Interceptions /90',
    headers_won_p90: 'Headers won /90',
    headers_won_pct: 'Headers won %',
    clearances_p90: 'Clearances /90',
    goals_p90: 'Goals /90',
    xg_p90: 'Expected goals /90',
    shots_p90: 'Shots /90',
    shots_on_target_pct: 'Shots on target %',
    assists_p90: 'Assists /90',
    saves_p90: 'Saves /90',
    save_pct: 'Save %',
    goals_conceded_p90: 'Goals conceded /90',
    possession_won_p90: 'Possession won /90',
  };

  function profile(focus, attributes, ...metrics) {
    return {focus, attributes, metrics};
  }

  const roles = {
    GK: profile('Protect the goal. Read save percentage alongside saves per 90 to see how much work the keeper faces.',
      ['Reflexes', 'Handling', 'Positioning'], 'save_pct', 'saves_p90', 'goals_conceded_p90'),
    BGK: profile('Start attacks from the back. Look for passes that move play forward and still reach a teammate.',
      ['Passing', 'Decisions', 'FirstTouch'], 'progressive_passes_p90', 'pass_accuracy_pct', 'save_pct'),
    NGK: profile('Clear danger and distribute directly. Read pass completion in light of the longer kicks and check how many shots the keeper saves.',
      ['Kicking', 'Handling', 'Reflexes'], 'pass_accuracy_pct', 'saves_p90', 'save_pct'),
    SK: profile('Cover the space behind the defence. Watch for early decisions on through balls and check how the keeper handles shots.',
      ['RushingOut', 'Anticipation', 'OneOnOnes'], 'goals_conceded_p90', 'saves_p90', 'save_pct'),
    CB: profile('Protect the box. Look for defenders who read passes early and win their aerial duels.',
      ['Positioning', 'Heading', 'JumpingReach'], 'interceptions_p90', 'headers_won_pct', 'headers_won_p90', 'clearances_p90'),
    BCB: profile('Play through the first line of pressure. Compare forward progress with pass completion and aerial reliability.',
      ['Passing', 'Composure', 'Vision'], 'progressive_passes_p90', 'pass_accuracy_pct', 'headers_won_pct', 'interceptions_p90'),
    OCB: profile('Join the attack outside the wide player. Look for carries and deliveries from the flank as well as forward passes.',
      ['OffTheBall', 'Crossing', 'Stamina'], 'dribbles_p90', 'crosses_p90', 'progressive_passes_p90', 'key_passes_p90'),
    NCB: profile('Clear danger early. Check how often the defender clears the ball and wins headers under pressure.',
      ['Heading', 'Strength', 'Positioning'], 'clearances_p90', 'headers_won_pct', 'headers_won_p90', 'interceptions_p90'),
    WCB: profile('Cover the channel outside the central defender. Look for tackles on wide runners and interceptions before the ball reaches the box.',
      ['Positioning', 'Tackling', 'Pace'], 'tackles_won_p90', 'interceptions_p90', 'headers_won_pct'),
    WB: profile('Give the attack width. Compare how often the wing-back crosses with how many deliveries reach a teammate.',
      ['Crossing', 'Stamina', 'WorkRate'], 'crosses_p90', 'crosses_completed_p90', 'cross_accuracy_pct', 'key_passes_p90'),
    AWB: profile('Get high up the flank to supply the forwards. Check crossing volume, successful deliveries and the quality of chances created.',
      ['Crossing', 'OffTheBall', 'Acceleration'], 'crosses_p90', 'crosses_completed_p90', 'cross_accuracy_pct', 'xa_p90'),
    IWB: profile('Move inside to give the centre-backs a passing option in midfield. Look for secure passing, forward progress and recoveries when possession changes.',
      ['Positioning', 'FirstTouch', 'Passing'], 'pass_accuracy_pct', 'progressive_passes_p90', 'possession_won_p90'),
    PWB: profile('Help direct the build-up from wing-back. Look for passes that break a line or give a teammate a shooting chance.',
      ['Passing', 'Vision', 'Decisions'], 'progressive_passes_p90', 'key_passes_p90', 'xa_p90', 'pass_accuracy_pct'),
    FB: profile('Protect the flank and give teammates a passing option. Look for tackles won, passes cut out and a reliable first pass.',
      ['Positioning', 'Tackling', 'Anticipation'], 'tackles_won_p90', 'interceptions_p90', 'pass_accuracy_pct'),
    PFB: profile('Step out to challenge the wide receiver. Look for possession regained and tackles won, and watch who covers the space behind.',
      ['WorkRate', 'Acceleration', 'Tackling'], 'pressures_attempted_p90', 'possession_won_p90', 'tackles_won_p90', 'interceptions_p90'),
    HFB: profile('Hold the defensive line on the flank. Watch the space left behind the winger and check interceptions and clearances.',
      ['Positioning', 'Anticipation', 'Concentration'], 'interceptions_p90', 'clearances_p90', 'tackles_won_p90'),
    DM: profile('Shield the centre and give the defence an outlet. Look for interceptions followed by secure distribution.',
      ['Positioning', 'Anticipation', 'Passing'], 'interceptions_p90', 'possession_won_p90', 'pass_accuracy_pct'),
    DLP: profile('Build attacks from deep. Compare progressive passes with pass completion and chances created.',
      ['Passing', 'Vision', 'Decisions'], 'progressive_passes_p90', 'pass_accuracy_pct', 'key_passes_p90'),
    SDM: profile('Stay in front of the centre-backs and block passes into the striker. Watch for passing lanes closed even when the player never touches the ball.',
      ['Positioning', 'Anticipation', 'Concentration'], 'interceptions_p90', 'possession_won_p90', 'headers_won_pct'),
    PDM: profile('Step forward from midfield to press the ball carrier. Compare pressure attempts with recoveries and check who covers the space left behind.',
      ['WorkRate', 'Stamina', 'Acceleration'], 'pressures_attempted_p90', 'possession_won_p90', 'tackles_won_p90'),
    WCCM: profile('Slide across to support the full-back. Watch whether the pair can contain the wide attacker and check tackles and recoveries.',
      ['Positioning', 'Stamina', 'Teamwork'], 'tackles_won_p90', 'interceptions_p90', 'possession_won_p90'),
    BBM: profile('Carry play forward and arrive in the box from midfield. Compare shots and chance creation with the work of recovering the ball.',
      ['Stamina', 'WorkRate', 'OffTheBall'], 'shots_p90', 'open_play_key_passes_p90', 'possession_won_p90', 'progressive_passes_p90'),
    CM: profile('Connect defence and attack. Look for passes that advance the ball and recoveries that sustain possession.',
      ['Passing', 'WorkRate', 'Decisions'], 'progressive_passes_p90', 'pass_accuracy_pct', 'possession_won_p90'),
    CHM: profile('Move into the gap between the opposition full-back and centre-back. Check whether those runs lead to shots or chances for teammates.',
      ['OffTheBall', 'Vision', 'Stamina'], 'key_passes_p90', 'xa_p90', 'shots_p90', 'dribbles_p90'),
    SCM: profile('Screen passes into the centre. Look for interceptions and recoveries, and watch which passing lanes the midfielder closes.',
      ['Positioning', 'Anticipation', 'Concentration'], 'interceptions_p90', 'possession_won_p90', 'tackles_won_p90'),
    TWM: profile('Follow the opposition full-back and help defend the flank. Look for recoveries and tackles that end wide attacks.',
      ['WorkRate', 'Stamina', 'Positioning'], 'possession_won_p90', 'tackles_won_p90', 'interceptions_p90'),
    W: profile('Beat the full-back and supply the box. Look for take-ons, deliveries that find a teammate and passes that lead to shots.',
      ['Dribbling', 'Crossing', 'Acceleration'], 'dribbles_p90', 'crosses_p90', 'crosses_completed_p90', 'open_play_key_passes_p90'),
    WF: profile('Start wide and run beyond the full-back to finish attacks. Look for shots, the quality of the chances and how often those runs produce goals.',
      ['OffTheBall', 'Acceleration', 'Composure'], 'shots_p90', 'xg_p90', 'shots_on_target_pct', 'goals_p90'),
    WOW: profile('Stay high and wide as an outlet when the team defends. Watch how often the first pass after a regain releases the winger to carry or create a chance.',
      ['Dribbling', 'Technique', 'Composure'], 'dribbles_p90', 'open_play_key_passes_p90', 'xa_p90', 'shots_p90'),
    IF: profile('Cut inside from the flank to threaten goal. Check shot volume and expected goals alongside dribbles.',
      ['OffTheBall', 'Dribbling', 'Finishing'], 'shots_p90', 'xg_p90', 'goals_p90', 'dribbles_p90'),
    AM: profile('Find space between the lines. Look for chances created for the forwards and shots from the midfielder’s own runs.',
      ['FirstTouch', 'Vision', 'OffTheBall'], 'open_play_key_passes_p90', 'xa_p90', 'shots_p90', 'assists_p90'),
    FR: profile('Roam to find space and draw defenders out. Look for dribbles and passes that create chances from those openings.',
      ['Flair', 'Vision', 'OffTheBall'], 'dribbles_p90', 'key_passes_p90', 'xa_p90', 'xg_p90'),
    AP: profile('Receive between the lines and release runners. Check how often the final pass creates a shot and how dangerous that shot is.',
      ['Vision', 'Passing', 'Technique'], 'open_play_key_passes_p90', 'xa_p90', 'progressive_passes_p90'),
    SS: profile('Attack the box from behind the striker. Compare shot frequency and expected goals with the goals those runs produce.',
      ['OffTheBall', 'Anticipation', 'Finishing'], 'shots_p90', 'xg_p90', 'goals_p90', 'shots_on_target_pct'),
    DLF: profile('Drop towards midfield to link play. Look for chances made for runners alongside the forward’s own threat in the box.',
      ['FirstTouch', 'Passing', 'Strength'], 'key_passes_p90', 'xa_p90', 'pass_accuracy_pct', 'xg_p90'),
    F9: profile('Drop off the front line to draw a centre-back out. Watch for teammates running into that gap and passes that create chances for them.',
      ['FirstTouch', 'Vision', 'Technique'], 'open_play_key_passes_p90', 'progressive_passes_p90', 'xa_p90', 'dribbles_p90'),
    TF: profile('Give teammates a target for long passes and crosses. Compare how many headers the striker wins with the share won, then look for layoffs that create shots.',
      ['JumpingReach', 'Strength', 'FirstTouch'], 'headers_won_p90', 'headers_won_pct', 'open_play_key_passes_p90', 'xg_p90'),
    CHF: profile('Run into the channel beside the centre-back. Look for chances the forward shoots from there and balls played back to supporting runners.',
      ['OffTheBall', 'Acceleration', 'Dribbling'], 'dribbles_p90', 'shots_p90', 'xg_p90', 'open_play_key_passes_p90'),
    P: profile('Get on the end of chances in the box. Compare expected goals with goals scored and check how often shots test the keeper.',
      ['Anticipation', 'OffTheBall', 'Finishing'], 'xg_p90', 'goals_p90', 'shots_p90', 'shots_on_target_pct'),
    CFD: profile('Lead the line and finish attacks. Look for a regular supply of shots and compare their expected goals with the actual return.',
      ['OffTheBall', 'FirstTouch', 'Finishing'], 'shots_p90', 'xg_p90', 'goals_p90', 'headers_won_pct'),
    TCF: profile('Drop back to support the midfield when defending. Look for interceptions, tackles and recoveries from that extra cover.',
      ['WorkRate', 'Stamina', 'Aggression'], 'interceptions_p90', 'tackles_won_p90', 'possession_won_p90', 'pressures_attempted_p90'),
    SCF: profile('Stay up and split into a channel as an outlet. Watch how the forward carries the first pass after a regain and whether it leads to a shot.',
      ['Pace', 'OffTheBall', 'Dribbling'], 'dribbles_p90', 'open_play_key_passes_p90', 'shots_p90', 'xg_p90'),
    OCF: profile('Stay available for the counterattack. Watch whether the outlet can win a direct ball, bring a runner into play or get a shot away.',
      ['OffTheBall', 'FirstTouch', 'Pace'], 'headers_won_pct', 'key_passes_p90', 'shots_p90', 'xg_p90'),
  };

  const defending = {
    WB: profile('Recover down the flank and stop deliveries into the box. Look for tackles and interceptions in wide areas.',
      ['WorkRate', 'Stamina', 'Tackling'], 'tackles_won_p90', 'interceptions_p90', 'possession_won_p90'),
    DM: profile('Guard the space in front of the centre-backs. Watch for passes cut out and possession won before opponents reach the box.',
      ['Positioning', 'Anticipation', 'Tackling'], 'interceptions_p90', 'possession_won_p90', 'tackles_won_p90'),
    CM: profile('Protect the middle alongside the other midfielders. Look for opposition passes intercepted and tackles that recover possession.',
      ['Positioning', 'WorkRate', 'Teamwork'], 'interceptions_p90', 'tackles_won_p90', 'possession_won_p90'),
    AM: profile('Defend the space behind the forwards. Watch for passes into the opposition midfield that the player cuts out.',
      ['WorkRate', 'Anticipation', 'Positioning'], 'interceptions_p90', 'possession_won_p90', 'tackles_won_p90'),
    W: profile('Defend your side of the pitch. Watch the distance to the full-back and compare pressure attempts with recoveries on the flank.',
      ['WorkRate', 'Positioning', 'Acceleration'], 'pressures_attempted_p90', 'possession_won_p90', 'interceptions_p90'),
    CFD: profile('Defend from the front and stay available when the team regains the ball. Check recoveries and the ability to contest direct passes.',
      ['WorkRate', 'Anticipation', 'Teamwork'], 'pressures_attempted_p90', 'possession_won_p90', 'interceptions_p90', 'headers_won_pct'),
  };
  const positionRoles = {
    GK: 'GK', DL: 'FB', DC: 'CB', DR: 'FB', WBL: 'WB', WBR: 'WB', DM: 'DM',
    ML: 'W', MC: 'CM', MR: 'W', AML: 'W', AMC: 'AM', AMR: 'W', ST: 'CFD',
  };
  const unknown = {focus: 'Choose a position to see its tactical priorities.', attributes: [], metrics: []};

  function normalizeRole(value) {
    return String(value || '').toUpperCase().replace(/[\s\p{Dash_Punctuation}]+/gu, '');
  }

  const roleAliases = Object.entries({
    'Goalkeeper': 'GK',
    'Ball-Playing Goalkeeper': 'BGK',
    'No-Nonsense Goalkeeper': 'NGK',
    'Sweeper Keeper': 'SK',
    'Centre-Back': 'CB',
    'Ball-Playing Centre-Back': 'BCB',
    'Ball-Playing Defender': 'BCB',
    'BPD': 'BCB',
    'Overlapping Centre-Back': 'OCB',
    'No-Nonsense Centre-Back': 'NCB',
    'Wide Centre-Back': 'WCB',
    'Wing-Back': 'WB',
    'Advanced Wing-Back': 'AWB',
    'Inside Wing-Back': 'IWB',
    'Inverted Wing-Back': 'IWB',
    'Playmaking Wing-Back': 'PWB',
    'Full-Back': 'FB',
    'Pressing Full-Back': 'PFB',
    'Holding Full-Back': 'HFB',
    'Holding Wing-Back': 'HFB',
    'HWB': 'HFB',
    'Pressing Wing-Back': 'PFB',
    'Defensive Midfielder': 'DM',
    'Deep-Lying Playmaker': 'DLP',
    'Screening Defensive Midfielder': 'SDM',
    'Pressing Defensive Midfielder': 'PDM',
    'Pressing Central Midfielder': 'PDM',
    'PCM': 'PDM',
    'Wide Covering Midfielder': 'WCCM',
    'Wide Covering Central Midfielder': 'WCCM',
    'Wide Covering Defensive Midfielder': 'WCCM',
    'Box-to-Box Midfielder': 'BBM',
    'Central Midfielder': 'CM',
    'Channel Midfielder': 'CHM',
    'Screening Central Midfielder': 'SCM',
    'Tracking Wide Midfielder': 'TWM',
    'Winger': 'W',
    'Wide Forward': 'WF',
    'Wide Outlet Winger': 'WOW',
    'Inside Forward': 'IF',
    'Attacking Midfielder': 'AM',
    'Free Role': 'FR',
    'Advanced Playmaker': 'AP',
    'Shadow Striker': 'SS',
    'Second Striker': 'SS',
    'Deep-Lying Forward': 'DLF',
    'False Nine': 'F9',
    'Target Forward': 'TF',
    'Channel Forward': 'CHF',
    'Poacher': 'P',
    'Centre Forward': 'CFD',
    'Tracking Centre Forward': 'TCF',
    'Splitting Outlet Centre Forward': 'SCF',
    'Splitting Outlet Forward': 'SCF',
    'Central Outlet Centre Forward': 'OCF',
    'Outlet Centre Forward': 'OCF',
  });
  const roleNames = new Map(roleAliases.map(([name, key]) => [normalizeRole(name), key]));
  const fullNames = new Map();
  for (const [name, key] of roleAliases) {
    if (!fullNames.has(key)) fullNames.set(key, name);
  }

  function roleName(role) {
    const code = normalizeRole(role);
    return fullNames.get(code) || role || '';
  }

  function slotLabel(id, role) {
    return [id, roleName(role)].filter(Boolean).join(' · ');
  }
  function roleCode(role) {
    return roleNames.get(normalizeRole(role)) || role || '';
  }

  function weightedGroups(info) {
    if (info.weight_source === 'fm27-database-2700') return [
      {label:'Key group · weight 16', attributes:info.attributes},
      {label:'Preferred group · weight 4', attributes:info.preferred_attributes},
      {label:'Inverted group · weight 3', attributes:info.unwanted_attributes},
    ].filter(group=>group.attributes?.length);
    const research = Object.entries(info.research_weights || {});
    return [
      {label:'Key attributes (full weight)', attributes:info.attributes},
      {label:'Extended role trials (full weight)', attributes:research.filter(([,w])=>w===1).map(([a])=>a)},
      {label:'Positional evidence (half weight)', attributes:research.filter(([,w])=>w===0.5).map(([a])=>a)},
      {label:'Preferred-only attributes (half weight)', attributes:info.preferred_attributes?.filter(a=>!Object.hasOwn(info.research_weights || {},a))},
    ].filter(group => group.attributes?.length);
  }

  function forRole(role, position, phase) {
    const normalizedRole = normalizeRole(role);
    const roleKey = roleNames.get(normalizedRole) || normalizedRole;
    const positionKey = String(position || '').trim().toUpperCase();
    const key = Object.hasOwn(roles, roleKey) ? roleKey : positionRoles[positionKey];
    const outOfPossession = phase === 'op' || phase === 'oop';
    return (outOfPossession && defending[key]) || roles[key] || unknown;
  }

  return {forRole, labels, roleName, roleCode, slotLabel, weightedGroups};
})();

if (typeof window !== 'undefined') window.RoleProfiles = RoleProfiles;
if (typeof module !== 'undefined') module.exports = RoleProfiles;
