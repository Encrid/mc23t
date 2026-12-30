# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""near_numbers judges the claim near: a line whose numbers can differ by a
stated tolerance.

There is no default. How exact a result must be depends on its formula, so only
the case can say it.

INEXACT      A number with a point or an exponent. Each other word of the line
             must be equal, thus a count or a place is always exact.
near_checked check asks it, so a claim that says nothing stops before a build.
near_lines   A relative tolerance is a part of the number that the case states.
"""
import math
import re

from core.report import die, known
from core.variables import expand

INEXACT = re.compile(r'[-+]?(?:\d+\.\d*|\.\d+|\d+(?=[eE]))(?:[eE][-+]?\d+)?')
SIZES = ('absolute', 'relative')


def near_checked(claims, where):
    for one in claims.get('near', []):
        known(one, 'near claim', where)
        sizes = [one[key] for key in SIZES if key in one]
        if len(sizes) != 1 or type(sizes[0]) not in (int, float) or not 0 < sizes[0] < math.inf:
            die('%s: a near claim states absolute or relative, and it is a number above 0' % where)
        if not isinstance(one.get('line'), str) or not any(map(INEXACT.fullmatch, one['line'].split())):
            die('%s: a near claim has a line with a number that has a point or an exponent: %s'
                % (where, one.get('line')))


def is_near(wanted, word, claim):
    if not INEXACT.fullmatch(wanted):
        return word == wanted
    try:
        value, middle = float(word), float(wanted)
    except ValueError:
        return False
    return abs(value - middle) <= claim.get('absolute', claim.get('relative', 0) * abs(middle))


def near_lines(claim, lines, values):
    wanted = expand(claim['line'], values).split()
    return any(len(words) == len(wanted) and all(is_near(*pair, claim) for pair in zip(wanted, words))
               for words in map(str.split, lines))
