# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
from core import check_exceptions
from core.report import die
from testing import unmeasured_files
from testing.branch_coverage import DECIDES, SIDES, parts

UNREACHED = {'true': 'no case makes this condition true',
            'false': 'no case makes this condition false',
            'function': 'no case calls this function',
            'case': 'no case reaches this case'}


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


MACRO = 'is in a macro, and is not measured'


def sided(side, said):
    return UNREACHED.get(side) == said or (side == 'macro' and said.endswith(MACRO)) \
        or (side == 'file' and said == unmeasured_files.SAYS)


def matched(entry, system, name, line, col, said):
    whole = entry.get('side') in ('macro', 'file') and 'line' not in entry and 'col' not in entry
    return ((whole or (entry.get('line') == line and entry.get('col') == col)) and sided(entry.get('side'), said)
            and check_exceptions.is_path(entry, name) and check_exceptions.is_system(entry, system))


def excused(listed, system, *fault):
    return any(check_exceptions.used(entry) for entry in listed if matched(entry, system, *fault))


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
    unmeasured_files.tell(gaps)


def report_branches(probes, gaps, hits, excepted=(), system=None, named=()):
    said_first(gaps, named)
    unreached, every, cut = unreached_of(probes, hits)
    if cut:
        print('branches: branches left out, because the shipped build turns their cut off: %d' % cut)
    total = len(every)
    gapped = [(name, row['line'], row['col'], unmeasured_files.SAYS if row['kind'] == unmeasured_files.UNPROBED
               else 'this %s %s' % (row['kind'], MACRO))
              for name, rows in gaps.items() for row in rows
              if row['kind'] not in (DECIDES, unmeasured_files.ELSEWHERE)]
    listed, wrong = check_exceptions.listed(excepted, 'branch_coverage')
    missed = [fault for fault in unreached if not excused(listed, system, *fault)]
    macros = [fault for fault in gapped if not excused(listed, system, *fault)]
    exempt = len(unreached) - len(missed) + len(gapped) - len(macros)
    for entry in listed:
        if entry.get('may_reach') and any(matched(entry, system, *one) for one in every):
            check_exceptions.used(entry)
    stale = wrong + check_exceptions.stale(listed, system)
    for fault in sorted(missed + macros):
        print('%s: %s' % (fault[0], fault[3]) if fault[3] == unmeasured_files.SAYS else '%s:%d:%d: %s' % fault)
    for fault in stale:
        print(fault)
    print('branches: %d branches, %d reached%s'
          % (total, total - len(unreached), ', %d exempt' % exempt if exempt else ''))
    if missed or macros or stale:
        whole = sum(fault[3] == unmeasured_files.SAYS for fault in macros)
        die('branches not reached: %d; branches not measured: %d%s' % (
            len(missed), len(macros) - whole, '; files with no probe: %d' % whole if whole else ''))
