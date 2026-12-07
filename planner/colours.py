"""Lesson colour sets, and picking a colour that is easy to tell apart from those in use."""
import re

SETS = {
    'Classic': ['#1f5fa8', '#2e7d32', '#c62828', '#6a3d9a', '#ef8a00', '#00838f',
                '#ad1457', '#5d4037', '#455a64', '#9e9d24', '#283593', '#00695c'],
    'Soft': ['#a9cdf5', '#b5e0a8', '#f5b0aa', '#d3bdf0', '#ffd591', '#a5e3e0',
             '#f6bcd9', '#d9c3a8', '#c3cdd6', '#e6e79a', '#bcc3f4', '#f9c9a4'],
    'Bright': ['#1e88e5', '#43a047', '#e53935', '#8e24aa', '#fdd835', '#00acc1',
               '#ec407a', '#fb8c00', '#7cb342', '#3949ab', '#00bfa5', '#8d6e63'],
    'Deep': ['#0d3b66', '#1b4d2e', '#7f1d1d', '#3c2a63', '#7a4a00', '#0f4c5c',
             '#6b1737', '#3e2c23', '#2b3440', '#4d5300', '#1d1b52', '#7c2d12'],
}
DEFAULT_SET = 'Classic'


def lab(colour):
    """OKLab coordinates, so that distance matches how different two colours look."""
    r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    r, g, b = (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in (r, g, b))
    l, m, s = (x ** (1 / 3) for x in (.4122214708 * r + .5363325363 * g + .0514459929 * b,
                                      .2119034982 * r + .6806995451 * g + .1073969566 * b,
                                      .0883024619 * r + .2817188376 * g + .6299787005 * b))
    return (.2104542553 * l + .793617785 * m - .0040720468 * s,
            1.9779984951 * l - 2.428592205 * m + .4505937099 * s,
            .0259040371 * l + .7827717662 * m - .808675766 * s)


def pick(used, preferred=DEFAULT_SET):
    """The colour furthest from every colour already in use, preferring the chosen set.

    Colours from other sets are used once the preferred set has nothing clearly different."""
    taken = [lab(c) for c in used if isinstance(c, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', c)]
    if not taken:
        return SETS[preferred][0]
    gap = lambda c: min(sum((a - b) ** 2 for a, b in zip(lab(c), t)) ** .5 for t in taken)
    best = max(SETS[preferred], key=gap)
    if gap(best) >= .1:
        return best
    return max((c for colours in SETS.values() for c in colours), key=gap)


def assign(count, preferred):
    """Colours for several subjects at once: stay inside the chosen set until it is used up."""
    used, left = [], list(SETS[preferred])
    for _ in range(count):
        if not left:
            used.append(pick(used, preferred))
            continue
        taken = [lab(c) for c in used]
        best = max(left, key=lambda c: min((sum((a - b) ** 2 for a, b in zip(lab(c), x)) for x in taken), default=0))
        left.remove(best); used.append(best)
    return used
