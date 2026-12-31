# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""branch_places holds what the writers and the readers of the branches share.

parts        The place of each file in the results, in the order of the rows.
             Each language gives its rows in 1 order, so it can write its
             places before the next one starts.
past         A switch with no default: a value that no label has.
UNPROVED     A lambda of C# that becomes a tree and gives no value.
AREA_FILE    A kind of a module names this file, since it has no other way out.
gets_probes  A file gets probes only if each group that tests it runs. Else the
             report would blame the groups that run.
"""
from core.settings import part_of

DECIDES, UNPROBED, ELSEWHERE, UNPROVED = 'decided', 'unprobed', 'elsewhere', 'tree'
AREA_FILE = 'c23b_area.c'
SIDES = {'function': ('function',), 'case': ('case',), 'condition': ('false', 'true'),
         'past': ('past',), 'value': ('null', 'value')}


def parts(rows, first=0):
    found, size = {}, first
    for path, mine in rows.items():
        found[path] = (size, 2 * max(1, len(mine)))
        size += found[path][1]
    return found, size


def gets_probes(config, path, named, claimed=None):
    top, _, inner = path.partition('/')
    if named and not (top in ('src', 'include') and part_of(config, inner) in named):
        return False
    return not claimed or claimed(path)
