# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""handwritten_tests refuses a row that is written by hand with no reason, and a
rule that does not prove its inputs.

A rule finds inputs that nobody thought of. A written row finds only its own.

fixed_count  test --seeds adds seeds. A claim with the count of the seeds is
             false in such a run.
"""
import re

from core.arguments import arguments
from core.report import report
from core.settings import case_tables, config_of

KINDS = ('message', 'format', 'wire', 'code', 'whole')
RULE, SEEDED, BARE = ('rule',), ('seeded',), ('whole',)
FLAG = re.compile(r'(?:^|\s)--seeds ([1-9][0-9]*)(?=\s|$)')
STEPS = ('order', 'output')
SHOWS = ('line', 'has', 'matches', 'order')
COUNTED = re.compile(r'\b[1-9][0-9]* seeds\b')
WORDS = {None: 'is written by hand with no reason: make it a rule, or state its kind: ' + ', '.join(KINDS),
         SEEDED: 'is a rule that does not claim its inputs: write inputs = true in its claims',
         BARE: 'has the kind whole and no catches: state the fault that it catches and no rule of a part can see'}


def names_seeds(given, claims):
    flag = FLAG.search(given)
    count = flag and re.compile(r'(?<![0-9])%s(?![0-9])' % flag.group(1))
    return bool(flag) and any(re.search(r'\bseeds?\b', text) and count.search(text)
                              for claim in claims for text in claim.get('line', []) + claim.get('matches', []))


def reason_of(case, row, rows):
    kind, text = (row.get(key, case.get(key)) for key in ('kind', 'catches'))
    if kind not in (None, *KINDS):
        return kind
    mine = [case.get('claims', {}), row.get('claims', {})]
    shown = any(claim.get('inputs') is True for claim in mine)
    if 'sweep' in case and shown and not any(key in claim for claim in mine for key in STEPS):
        return RULE
    given = ' '.join([*case['run'], row.get('in', '')])
    twins = [one.get('claims', {}) for one in rows if one.get('in') == row.get('in')]
    if 'seeds' in case or names_seeds(given, mine + twins):
        return RULE if shown else SEEDED
    return BARE if kind == 'whole' and not (isinstance(text, str) and text.strip()) else kind


def fixed_count(case, row):
    lines = [text for one in (case, row) for key in SHOWS for text in one.get('claims', {}).get(key, [])]
    return 'seeds' in case and any(map(COUNTED.search, lines))


def row_fault(path, name, kind):
    if kind == RULE or kind in KINDS:
        return []
    return ['%s: the row %s %s' % (path, name, WORDS.get(kind, 'states the kind %s, and a kind is %s' % (
        kind, ', '.join(KINDS))))]


def main():
    root = arguments().root
    rows = [(path, case, row) for path, table in case_tables(root, config_of(root)) for case in table.get('case', [])
            for row in case.get('rows', [case])]
    faults = ['%s: the row %s claims the number of its seeds, so --seeds cannot add seeds: write the number '
              'as [0-9]+ in matches' % (path, row['name']) for path, case, row in rows if fixed_count(case, row)]
    faults += [fault for path, case, row in rows
               for fault in row_fault(path, row['name'], reason_of(case, row, case.get('rows', [case])))]
    report(faults, len(rows), 'rows')
