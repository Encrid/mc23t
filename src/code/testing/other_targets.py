# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""other_targets runs a case that only reads built files for each target, since
this machine builds for all of them.

chosen_cases   The groups and the names that the command chose, or the cases of
               its share. `named` also has the groups with no case for this
               machine. A target can lack a group that another one has, and
               that is no fault.
read_there     Builds only the files that these cases name. None says that the
               target has no such case.
read_elsewhere The cases that are not as written, for each target that has one.
"""
import copy

from building.build_setup import ready
from core.settings import in_part
from testing.case_files import read_cases
from testing.cases import LEFT, groups_of, narrowed, needed_only, unbuilt
from testing.test_runner import test


def chosen_cases(config, args, group, cases):
    if args.shared is not None:
        return [case for case in cases if (group, case['at']) in args.shared]
    if args.named and group not in args.named or args.part and not any(
            in_part(group, config['parts'][part]['folder']) for part in args.part):
        return []
    return [case for case in (narrowed(case, args.k) if args.k else case for case in cases) if case]


def read_there(args, target, build):
    there = copy.copy(args)
    there.target = target
    config, values = ready(there)
    groups = [(group, [dict(case, name='%s, for %s' % (case['name'], target)) for case in chosen_cases(
        config, args, group, cases)]) for group, cases in groups_of(config, values, args.broken, True)]
    groups = [(group, cases) for group, cases in groups if cases]
    if not groups:
        return None
    needed = needed_only(config, values, [case for _, cases in groups for case in cases], True)
    outputs = {name: paths[0] for name, paths in build(values, needed)}
    values[LEFT] = unbuilt(config, values, needed)
    return test(config, values, outputs, groups, args.broken, 1)


def reads_some(config, values):
    folder = config['test'].get('cases', 'tests/cases')
    return any('reads' in case for _, cases in read_cases(config, values, folder) for case in cases)


def read_elsewhere(args, config, values, build):
    if args.toolchain or args.sanitize or not reads_some(config, values):
        return []
    ends = [read_there(args, target, build) for target in config['targets'] if target != values['target']]
    return [wrong for wrong in ends if wrong is not None]
