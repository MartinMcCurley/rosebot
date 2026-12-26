"""Shared ability projection for scouting and Potential Meta."""
import math


PEAK_AGE = 27


def age_on(dob, today):
    if dob is None:
        return None
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def project_ability(ca, pa, age, *, peak_age=PEAK_AGE):
    """Discount ability headroom for years left to develop and size of the gap."""
    headroom = max(0, pa - ca)
    remaining_time = max(0.0, min(1.0, (peak_age - age) / 9.0))
    credibility = math.exp(-headroom / 70.0)
    return ca + headroom * remaining_time * credibility
