"""FM27 Database 2700, 27.1.1 export. Source and scope: docs/matchlab_ratings.md."""

SOURCE = 'fm27-database-2700'

# Each coefficient applies to the mean of its group. Attributes within one
# group have equal weight. GK's unwanted group uses 100 minus Eccentricity.
GROUPS = {
    'GK': ('Handling AerialReach CommandOfArea Communication Positioning Reflexes Agility Concentration',
           'Kicking Throwing Anticipation Decisions OneOnOnes', 'Eccentricity'),
    'BCB': ('Heading Marking Passing Tackling Anticipation Positioning Strength JumpingReach Composure',
            'Vision Decisions FirstTouch Technique Pace Bravery Aggression Concentration', ''),
    'DM': ('Tackling Anticipation Positioning Teamwork Concentration',
           'Marking Passing Decisions FirstTouch WorkRate Strength Stamina Aggression Composure', ''),
    'DLP': ('Passing Vision Decisions FirstTouch Technique Teamwork Composure',
            'Marking OffTheBall Tackling Anticipation Positioning WorkRate Stamina Balance Concentration', ''),
    'W': ('Crossing Dribbling Technique Teamwork Acceleration Pace Agility',
          'OffTheBall Passing Anticipation FirstTouch Flair WorkRate Stamina Balance', ''),
    'FR': ('Dribbling LongShots OffTheBall Passing Vision FirstTouch Technique Flair Composure',
           'Crossing Finishing Anticipation Decisions Acceleration Agility', ''),
    'DLF': ('Finishing OffTheBall FirstTouch Technique Strength Composure',
            'Dribbling Passing Vision Anticipation Decisions Teamwork Balance', ''),
    'P': ('Finishing Heading OffTheBall Anticipation Acceleration Composure Concentration',
          'Decisions FirstTouch Technique Balance', ''),
}
GROUPS = {role: tuple(tuple(group.split()) for group in groups) for role, groups in GROUPS.items()}
WEIGHTS = {role: {attr: weight / len(group)
                  for group, weight in zip(groups, (16, 4, 3)) for attr in group}
           for role, groups in GROUPS.items()}
TOTALS = {role: 23 if unwanted else 20 for role, (_, _, unwanted) in GROUPS.items()}
