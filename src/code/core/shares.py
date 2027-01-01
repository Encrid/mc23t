# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shares divides a list, so that several runs do it together. Each thing is in
exactly 1 of them.

share_of  `1/4` is the first share of 4: each fourth thing from the first one.
          The order of the list decides, so each run needs the same list. A
          word that is no share gives nothing, and also a share past the last.
shared_groups
          The groups of cases of 1 share, with their cases. Each run of a share
          makes the same list of all groups, also of those that this machine
          leaves out. A group stays whole, since a false variant needs the true
          one of the same folder. The groups with the most cases and faults
          come first, so 2 of them are not in 1 share. No time of an old run
          counts: 2 machines can have different ones, and a group would then be
          lost.

llvm_needed
          A case states that it needs LLVM. fetch gets it for the share of such
          a case, and a run of this share without it stops. A target with no
          sanitizers does without, and the run names the case.
"""
import re
from pathlib import PurePosixPath

from core.report import die
from core.settings import case_tables

SHARE, NEEDS = re.compile('([1-9][0-9]*)/([1-9][0-9]*)'), ('llvm', 'sanitize')


def share_of(things, share):
    stated = SHARE.fullmatch(share)
    at, count = map(int, stated.groups()) if stated else (1, 0)
    return list(things)[at - 1::count] if at <= count else []


def faults_in(cases):
    return sum(len(case['false']) if 'rows' not in case and isinstance(case.get('false'), list) else 1
               for case in cases)


def shared_groups(root, config, share):
    folder = config['test'].get('cases', 'tests/cases')
    every = {PurePosixPath(path).relative_to(folder).with_suffix('').as_posix(): table.get('case', [])
             for path, table in case_tables(root, config)}
    order = sorted(every, key=lambda group: (-faults_in(every[group]), group))
    return {group: every[group] for group in share_of(order, share)} or die(
        '--share %s has no case: 1/4 is the first share of 4, and there are %d groups' % (share, len(order)))


def llvm_needed(config, home, groups):
    target = config['targets'].get(home, {})
    here = {home, target.get('system')}
    return bool(target.get('sanitize')) and any(
        {*NEEDS} & {*case.get('needs', [])} and here & {*case.get('systems', here)}
        for cases in groups.values() for case in cases)
