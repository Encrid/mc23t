# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shares divides a list, so that several runs do it together. Each thing is in
exactly 1 of them.

share_of  `1/4` is the first share of 4: each fourth thing from the first one.
          The order of the list decides, so each run needs the same list. A
          word that is no share gives nothing, and also a share past the last.
cases_of_share
          The cases of 1 share: the group of each, its place in the file and
          the case. A case stays whole, with its false variants. The case with
          the highest cost comes first, and goes to the share with the least
          work. Each run of a share makes the same list of all cases, also of
          those that this machine leaves out.
cost      2 numbers of seconds: the good form of the case, then all its false
          variants. They have 1 measure: the line `its cases took` of CI on
          x86_64-windows. A run of a share gives the first number, and with
          --break the second one. The cases of 1 file divide it. No time of an
          old run counts. 2 machines can have different ones, and a case would
          then be lost.
costs_told
          Each machine has a speed of its own: the middle one of the run, as
          time by cost. A group is far off if its own one is more than 2 times
          that, or less than half. A group below SHORT says nothing.

llvm_needed
          A case states that it needs LLVM. fetch gets it for the share of such
          a case, and a run of this share without it stops. A target with no
          sanitizers does without, and the run names the case.
"""
import re
import statistics
from pathlib import PurePosixPath

from core.report import die
from core.settings import case_tables

SHARE, NEEDS = re.compile('([1-9][0-9]*)/([1-9][0-9]*)'), ('llvm', 'sanitize')
SHORT = 10


def share_of(things, share):
    stated = SHARE.fullmatch(share)
    at, count = map(int, stated.groups()) if stated else (1, 0)
    return list(things)[at - 1::count] if at <= count else []


def cases_of_share(root, config, share):
    folder = config['test'].get('cases', 'tests/cases')
    every = [(PurePosixPath(path).relative_to(folder).with_suffix('').as_posix(), at, case)
             for path, table in case_tables(root, config) for at, case in enumerate(table.get('case', []))]
    for group, _, case in every:
        if 'cost' not in case:
            die('--share needs the cost of each case, and the case %s of %s states none' % (case['name'], group))
    stated = SHARE.fullmatch(share)
    mine, count = map(int, stated.groups()) if stated else (0, 0)
    work, found = [0] * min(count, len(every)), []
    for group, at, case in sorted(every, key=lambda one: (-sum(one[2]['cost']), *one[:2])) if work else ():
        least = work.index(min(work))
        work[least] += sum(case['cost'])
        found += [(group, at, case)] * (least == mine - 1)
    return found or die('--share %s has no case: 1/4 is the first share of 4, and there are %d cases' % (
        share, len(every)))


def costs_told(rows):
    speeds = {group: spent / max(cost, 1) for group, cost, spent in rows if max(cost, spent) >= SHORT}
    middle = statistics.median(speeds.values()) if speeds else 0
    far = ['%s %d s by %d' % (group, spent, cost) for group, cost, spent in rows
           if group in speeds and not middle / 2 <= speeds[group] <= middle * 2]
    if far:
        print('the time is far from the stated cost: ' + ', '.join(far))


def llvm_needed(config, home, cases):
    target = config['targets'].get(home, {})
    here = {home, target.get('system')}
    return bool(target.get('sanitize')) and any(
        {*NEEDS} & {*case.get('needs', [])} and here & {*case.get('systems', here)} for _, _, case in cases)
