# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""branch_places holds what the writers and the readers of the branches share.

parts        The place of each file in the results. The languages come in the
             order of their table, so each one can write its places before
             the next one starts.
gets_probes  A file gets probes only if each group that tests it runs. Else the
             report would blame the groups that run.
"""
from core.languages import LANGUAGES, language_named
from core.settings import part_of

DECIDES, UNPROBED, ELSEWHERE = 'decided', 'unprobed', 'elsewhere'
SIDES = {'function': ('function',), 'case': ('case',), 'condition': ('false', 'true')}


def parts(rows, first=0):
    found, size, rank = {}, first, list(LANGUAGES)
    for path in sorted(rows, key=lambda path: (rank.index(language_named(path)), path)):
        found[path] = (size, 2 * max(1, len(rows[path])))
        size += found[path][1]
    return found, size


def gets_probes(config, path, named, claimed=None):
    top, _, inner = path.partition('/')
    if named and not (top in ('src', 'include') and part_of(config, inner) in named):
        return False
    return not claimed or claimed(path)
