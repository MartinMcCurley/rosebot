"""FM27 single-assignment stars and staff hiring comparisons."""
# Triple the published /100 formula so every weight is an integer.
# https://fm27database.wiki/guides/player-development/
CATEGORIES = {
    'at': ('Attacking Tactical', {'Attacking': 6, 'Tactical': 3}),
    'ac': ('Attacking Technical', {'Attacking': 6, 'Technical': 3}),
    'dt': ('Defending Tactical', {'Defending': 6, 'Tactical': 3}),
    'dc': ('Defending Technical', {'Defending': 6, 'Technical': 3}),
    'pt': ('Possession Tactical', {'Possession': 3, 'Tactical': 6}),
    'pc': ('Possession Technical', {'Possession': 3, 'Technical': 6}),
    'gk': ('Goalkeeping', {'Goalkeeping': 9}),
    'fit': ('Fitness', {'Fitness': 9}),
    'sp': ('Set Pieces', {'Set pieces': 6, 'Tactical knowledge': 3}),
}
MENTAL = {'Authority': 2, 'Determination': 2, 'Motivating': 2}
BANDS = {'Unsuited': (1, 3), 'Reasonable': (4, 6), 'Competent': (7, 9),
         'Average': (10, 11), 'Good': (12, 14), 'Very Good': (15, 17),
         'Outstanding': (18, 19), 'Elite': (20, 20)}


def stars(points):
    return min(5, (points // 30 + 1) / 2)


# FM27 profile highlights, recorded by fm-scoring and FM Workbench.
# The equal-weight average is Rosebot's hiring comparison.
JOBS = {
    'manager': ('Manager', ('Motivating', 'People management', 'Judging ability', 'Judging potential', 'Tactical knowledge')),
    'assistant': ('Assistant manager', ('People management', 'Judging ability', 'Judging potential')),
    'youth': ('Head of youth development', ('Working with youngsters', 'Judging ability', 'Judging potential')),
    'director': ('Director of football', ('Negotiating', 'Judging ability', 'Judging potential')),
    'scout': ('Scout', ('Judging ability', 'Judging potential', 'Adaptability')),
    'performance': ('Performance analyst', ('Data analysis', 'Tactical knowledge')),
    'recruitment': ('Recruitment analyst', ('Data analysis', 'Judging ability')),
    'loans': ('Loan manager', ('Judging ability', 'Judging potential', 'People management', 'Data analysis')),
    'physio': ('Physiotherapist', ('Physiotherapy',)),
    'science': ('Sports scientist', ('Sports science',)),
}


def coach_points(attributes, key, *, human=False):
    """Return lower and upper bounds on the 300-point scale before workload."""
    weights = CATEGORIES[key][1]
    if human and key == 'sp':
        weights = {'Set pieces': 6, 'Tactical': 3}
    low = high = 0
    for name, weight in (weights | MENTAL).items():
        value = attributes.get(name)
        if type(value) is int and 1 <= value <= 20:
            lo = hi = value
        elif isinstance(value, str) and value in BANDS:
            lo, hi = BANDS[value]
        elif value is None and name in ('Authority', 'Tactical knowledge') and attributes:
            lo, hi = 1, 20
        else:
            return None
        low += lo * weight
        high += hi * weight
    return low, high


def rating(attributes, role, *, human=False):
    if role in CATEGORIES:
        points = coach_points(attributes, role, human=human)
        if points is not None:
            return {'low': stars(points[0]), 'high': stars(points[1]),
                    'points_low': points[0] // 3, 'points_high': points[1] // 3}
    elif role in JOBS:
        values = [attributes.get(name) for name in JOBS[role][1]]
        if all(type(v) is int and 1 <= v <= 20 for v in values):
            average = round(sum(values) / len(values), 2)
            return {'low': average, 'high': average}
    else:
        raise ValueError('Unknown staff comparison role.')
    return None


def options():
    return [{'key': k, 'name': name, 'unit': 'stars', 'fields': list(weights | MENTAL)}
            for k, (name, weights) in CATEGORIES.items()] + [
                {'key': k, 'name': name, 'unit': '/20', 'fields': fields}
                for k, (name, fields) in JOBS.items()]


