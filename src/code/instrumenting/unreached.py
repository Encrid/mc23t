# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unreached writes which branches no case reached, and fails if there is one.

It names also what it does not count: a condition that the build decides, a
part of a macro, and a fault made on purpose.

MACRO  A probe cannot stand in a part of a call of a macro. Such a branch is
       not measured, and that is a fault too.
"""
from core.report import die
from instrumenting.branch_places import DECIDES, ELSEWHERE, SIDES, UNPROBED, UNPROVED, parts

UNREACHED = {'true': 'no case makes this condition true',
            'false': 'no case makes this condition false',
            'function': 'no case calls this function',
            'case': 'no case reaches this case',
            'past': 'no case gives this switch a value that no label has',
            'null': 'no case gives null here',
            'value': 'no case gives a value here'}


def measured_some(groups, files, left):
    if left and not files:
        die('the groups %s measure no file, because other groups test each of their files too: add the groups %s' % (
            ' '.join(groups), absent_of(left)))


def absent_of(left):
    return ' '.join(sorted({name for names in left.values() for name in names}))


def said_groups(groups, files, left, unmeasured):
    if unmeasured:
        print('branches: the pull request changes only documents, so this run needs no measured file')
    print('branches: the groups %s measure %d files' % (' '.join(groups), len(files)))
    if left:
        print('branches: %d files of these groups are not measured: the run has not the groups %s, which test them too'
              % (len(left), absent_of(left)))


def bits_of(probes, hits):
    data, (found, _) = hits.read_bytes(), parts(probes)
    return {name: ''.join('1' if one else '0' for one in data[start:start + bits])
            for name, (start, bits) in found.items()}


SAYS = 'this file has a condition and no probe'
ALONE = 'this label stands in no block, so a probe cannot tell if a case reaches it'
JOINED = 'the code before this label falls into it from a macro that writes more: write [[fallthrough]] outside of it'
MACRO = 'is in a macro, and is not measured'
TREE = 'the code reads this lambda as a tree, and it gives no value, so a probe cannot tell if it runs'
WORDS = {UNPROBED: SAYS, UNPROVED: TREE, 'alone': ALONE, 'joined': JOINED}


def unreached_of(probes, hits):
    seen, unreached, every, cut = bits_of(probes, hits), [], [], 0
    for name, rows in probes.items():
        bits = seen[name]
        for number, row in enumerate(rows):
            sides = [UNREACHED[side] for side in SIDES[row['kind']]]
            for side, said in zip(range(2 - len(sides), 2), sides):
                if side in row.get('cut', ()) and bits[2 * number + side] == '0':
                    cut += 1
                    continue
                every.append((name, row['line'], row['col'], said))
                if bits[2 * number + side] == '0':
                    unreached.append((name, row['line'], row['col'], said))
    return unreached, every, cut


def said_first(gaps, named):
    if named:
        print('branches: measured parts %s' % ', '.join(named))
    decided = sorted((name, row['line'], row['col']) for name, rows in gaps.items() for row in rows
                     if row['kind'] == DECIDES)
    for spot in decided:
        print('%s:%d:%d: the build decides this condition, so it has no probe' % spot)
    if decided:
        print('branches: conditions with no probe, because the build decides them: %d' % len(decided))
    other = sorted(path for path, rows in gaps.items() if any(row['kind'] == ELSEWHERE for row in rows))
    if other:
        print('branches: files that only a different target compiles, and this run does not measure: %s'
              % ', '.join(other))


def report_branches(probes, gaps, hits, named=()):
    said_first(gaps, named)
    unreached, every, cut = unreached_of(probes, hits)
    if cut:
        print('branches: branches left out, because the shipped build turns their cut off: %d' % cut)
    total = len(every)
    gapped = [(name, row['line'], row['col'], WORDS.get(row['kind'], 'this %s %s' % (row['kind'], MACRO)))
              for name, rows in gaps.items() for row in rows
              if row['kind'] not in (DECIDES, ELSEWHERE)]
    for fault in sorted(unreached + gapped):
        print('%s: %s' % (fault[0], fault[3]) if fault[3] == SAYS else '%s:%d:%d: %s' % fault)
    print('branches: %d branches, %d reached' % (total, total - len(unreached)))
    if unreached or gapped:
        whole = sum(fault[3] == SAYS for fault in gapped)
        die('branches not reached: %d; branches not measured: %d%s' % (
            len(unreached), len(gapped) - whole, '; files with no probe: %d' % whole if whole else ''))
