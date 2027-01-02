# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""test builds the project and runs its cases. With --break, each false variant
must fail.

changed        The steps that --branches, --leaks and the failing calls share:
               a changed copy of the code, and a build of it.
measured       Writes each report of --branches and --leaks, also when the
               first one has faults. A case that is not as written ends each
               run with an error, also if the reports have no fault.
need_groups    A run with no case tests nothing, so it is not green.
made_only      Removes each output that this run does not need. Else a case
               could pass with a program that it does not name.
grouped        The groups of a run that names some, or of its share. A gate
               names groups for each machine, so one with no case here is good.
               A share is for this machine alone, so it must test something.
only_elsewhere With no case for this machine, a case can still read the files
               of another target.
built_of       Builds only what the chosen cases use. --build builds all.
"""
import copy
import itertools
import os
import time
from pathlib import Path

from building.build_graph import made
from building.build_setup import prepared, ready
from building.old_outputs import forget_old, output_names
from building.project_parts import parts_config
from core.arguments import OF_BUILD, arguments
from core.locks import folder_held
from core.machine import SYSTEM
from core.own_writes import cleared, data_written
from core.report import Phases, die, need_nothing
from core.settings import config_of, project_name
from fetching.used_pins import with_pins
from instrumenting import branch_places, changed_copies, copied_trees, resource_leaks, unreached
from testing import affected_tests
from testing.case_files import made_false
from testing.case_seeds import seeds_added, seeds_told, swept
from testing.cases import (GIVEN, LEFT, cases_of, cases_shared, chosen_groups, counted_modules, groups_here, groups_of,
                           groups_shared, left_told, need_masks, needed_only, run_of, unbuilt)
from testing.claims import states_crash
from testing.failing_places import changes_calls, parts_changed, unknown_places
from testing.other_targets import read_elsewhere
from testing.test_lanes import TOGETHER, workers_of
from testing.test_runner import lone_told, report_possible, test


def made_only(values, needed, run=None):
    whole, out = config_of(Path(values['root'])), Path(values['out'])
    every = output_names(whole, values)
    forget_old(values, 'out', {project_name(whole): every}, [project_name(whole)])
    kept = set(output_names(needed, values))
    built = made(needed, values, copied_trees.tree(values, run) if run else None)
    for name in every:
        if name not in kept:
            cleared(out / name, inside=out)
    return built


def changed(args, run, write, begun=None, phases=None, uses=None):
    config, values = begun or ready(args, not getattr(args, 'built', False))
    folder_held(Path(values['build']).resolve())
    if phases:
        phases.phase_done('the preparation')
    values = dict(values, out=(Path(values['build']) / run / values['target']).as_posix())
    scoped = parts_config(config, set(args.part)) if args.part else config
    written = write(dict(scoped, dumped=needed_only(scoped, values, uses)) if uses else scoped, values)
    copied_trees.settled(values, run)
    start = time.monotonic()
    built = made_only(values, needed_only(config, values, uses) if uses else config, run)
    print('the build of the tree %s took %.1f s' % (run, time.monotonic() - start), flush=True)
    if phases:
        phases.phase_done('the build of the counted tree')
    groups = groups_of(config, values, args.broken)
    groups = chosen_groups(config, groups, args) if groups else groups
    return config, values, written, {name: paths[0] for name, paths in built}, groups


def measured(args):
    if args.broken or args.toolchain or args.copies or args.rounds:
        die('--branches and --leaks run each case one time: they take no --break, --toolchain, --copies or --rounds')
    phases = Phases('branches and leaks' if args.branches and args.leaks else 'leaks' if args.leaks else 'branches')
    config, values, written, outputs, groups = measured_tree(args, phases)
    need_groups(config, groups)
    if args.branches:
        changed_copies.places_settled(config, values, 'branches', written)
        hits = Path(values['out']) / 'hits.bin'
        data_written(hits, bytes(branch_places.parts(written['probes'])[1]))
        os.environ['MTC_BRANCHES'] = str(hits)
    cleared(Path(values['out']) / 'cases')
    wrong = test(config, values, outputs, groups, False, 1, args.leaks, workers=workers_of(args, config))
    swept(values, wrong)
    seeds_told()
    report_possible('--branches and --leaks', wrong)
    phases.phase_done('the cases')
    reports = [lambda: branches_told(args, written, hits)] * args.branches
    reports += [lambda: leaks_told(config, values, written, groups, args.unmeasured)] * args.leaks
    reports += [left_told, lambda: differed(wrong, False)]
    reports += [lone_told]
    failures = [failure for failure in map(failure_of, reports) if failure]
    phases.phase_done('the report')
    unread = changed_copies.unread_said(written['unread']) if written['unread'] else ''
    for line in written['nothing']:
        print(line)
    if failures:
        die('; '.join(failures + [unread] * bool(unread)))
    if unread:
        print(unread)


def failure_of(report):
    try:
        need_nothing(report(), 'a report')
    except SystemExit as stop:
        return str(stop.code).partition(': ')[2]
    return None


def branches_told(args, written, hits):
    probes, gaps, left = written['probes'], written['gaps'], written['left']
    if args.group:
        unreached.said_groups(args.group, [*probes, *gaps], left, args.unmeasured)
    unreached.report_branches(probes, gaps, hits, args.part or [])


def leaks_told(config, values, written, groups, unmeasured):
    folder = Path(values['out']) / 'cases'
    resource_leaks.report_leaks(written['counting'], written['kinds'], [
        (case['name'], folder / group / ('%d.leaks' % index), states_crash(case))
        for group, listed in groups for index, case in enumerate(listed)], unmeasured, counted_modules(
            config, values, written['counting'], [case for _, listed in groups for case in listed]))


def measured_tree(args, phases=None):
    run = 'branches' if args.branches else 'leaks'

    def write(config, values):
        left, root = {}, Path(values['root'])
        claimed = args.branches and args.group and affected_tests.group_filter(config, root, args.group, left)
        found = changed_copies.copies_made(config, values, run, args.leaks, args.branches, args.part or [], claimed,
                                           phases)
        if args.branches and not args.unmeasured:
            unreached.measured_some(args.group or [], [*found['probes'], *found['gaps']], left)
        return dict(found, left=left)
    return changed(args, run, write, phases=phases)


def trees_built(args, config, values):
    names = []
    groups = groups_of(config, values, True)
    if failing_of(args, config, values, chosen_groups(config, groups, args) if groups else groups, True):
        names.append('fail')
    if args.branches or args.leaks:
        _, mine, *_ = measured_tree(args)
        names.append(Path(mine['out']).parent.name)
    return ', and the trees %s' % ', '.join(names) if names else ''


def need_groups(config, groups):
    if not groups:
        die('%s holds no case, so nothing is tested' % config['test'].get('cases', 'tests/cases'))


def differed(wrong, broken):
    if wrong:
        die(('still as written with their claims made false: ' if broken else 'not as written: ') + ', '.join(wrong))


def built_of(args):
    if args.built and (args.toolchain or args.broken):
        die('--build builds each artifact and runs no case: it takes no --toolchain or --break')
    if args.toolchain:
        config, values = prepared(args, True)
        folder_held(Path(values['build']).resolve())
        return config, values, []
    start = time.monotonic()
    config, values = ready(args, not args.built)
    folder_held(Path(values['build']).resolve())
    every = args.built and not (args.k or args.group)
    needed = config if every else needed_only(config, values, cases_of(config, values, args), True)
    built = made_only(values, needed)
    print('the build took %.1f s' % (time.monotonic() - start))
    return config, dict(values, **{LEFT: unbuilt(config, values, needed)}), built


def failing_of(args, config, values, groups, both=False):
    uses = [use for _, cases in groups for case in cases
            for use in ((case, made_false(case)) if both else (run_of(case, args.broken),))]
    if not any(map(changes_calls, uses)):
        return None
    wider = copy.copy(args)
    if args.part:
        wider.part = sorted(set(args.part) | {name for use in uses for name in parts_changed(config, use)})
    sweeps = None if args.built else list(filter(changes_calls, uses))
    _, mine, written, outputs, _ = changed(wider, 'fail', lambda config, values: changed_copies.copies_made(
        config, values, 'fail'), (config, values), uses=sweeps)
    unknown_places(uses, written['places'])
    if sweeps:
        values[LEFT] = sorted({*values.get(LEFT, []), *unbuilt(config, values, needed_only(config, values, sweeps))})
    return mine if args.built else with_pins(config, mine, [cases for _, cases in groups]), outputs


def given(args):
    if args.masks is not None and not args.broken:
        die('--masks sets the worlds of the tables of --break: give --break too')
    if args.unmeasured and not (args.branches or args.leaks):
        die('--unmeasured is for --branches and --leaks: give one of them too')
    if args.seeds is not None and (args.broken or args.branches or args.leaks or args.built):
        die('--seeds adds seeds to a run of the cases: it takes no --break, --branches, --leaks or --build')
    if args.seeds is not None and args.seeds > 100000:
        die('--seeds is a count of seeds from 1 to 100000')
    if args.share is not None and (args.group or args.part or args.k or args.branches or args.leaks):
        die('--share runs a part of all groups, and no measure is whole then: '
            'it takes no --group, --part, -k, --branches or --leaks')
    args.shared, args.named = None, args.group
    GIVEN.update(masks=args.masks, seeds=args.seeds)


def options():
    return arguments(*OF_BUILD, ('--group', str, 'append'), ('-k', str, 'append'), ('--copies', int), ('--rounds', int),
                     ('--workers', int), ('--masks', str), ('--seeds', int), ('--share', str), broken='--break',
                     toolchain='--toolchain', branches='--branches', leaks='--leaks', built='--build',
                     unmeasured='--unmeasured')


def only_elsewhere(args):
    config, values = prepared(args, not args.built)
    folder_held(Path(values['build']).resolve())
    ends = [] if args.built or args.branches or args.leaks else read_elsewhere(args, config, values, made_only)
    left_told()
    differed([*itertools.chain(*ends)], args.broken)
    if ends:
        return lone_told()
    if args.share:
        die('the share %s has no case for this machine, so nothing was tested: take fewer shares' % args.share)
    return print('none of these groups has a case for this machine, so nothing was tested')


def grouped(args):
    config, values = prepared(args, not args.built)
    if args.share is None:
        return groups_here(config, values, args.group, args.broken)
    args.shared = cases_shared(config, values, args.share)
    return groups_shared(config, values, args.shared, args.broken)


def main():
    args = options()
    given(args)
    SYSTEM.prove_memory()
    if args.group or args.share is not None:
        args.group = grouped(args)
        if not args.group:
            return only_elsewhere(args)
    if (args.branches or args.leaks) and not args.built:
        return measured(args)
    config, values, built = built_of(args)
    need_masks()
    if args.built:
        return print('built %d artifacts%s' % (len(built), trees_built(args, config, values)))
    groups = groups_of(config, values, args.broken)
    need_groups(config, groups)
    groups = chosen_groups(config, groups, args)
    groups = groups if args.broken else seeds_added(values, groups, args.seeds)
    copies = args.copies or (1 if args.broken else TOGETHER)
    rounds, failing = args.rounds or 1, failing_of(args, config, values, groups, args.broken)
    for done in range(rounds):
        if rounds > 1:
            print('round %d of %d' % (done + 1, rounds))
        wrong = test(config, values, {name: paths[0] for name, paths in built}, groups, args.broken, copies,
                     failing=failing, workers=workers_of(args, config), costs=bool(args.shared))
        wrong = [*wrong, *itertools.chain(*read_elsewhere(args, config, values, made_only))]
        if wrong or done + 1 == rounds:
            seeds_told()
            left_told()
        differed(wrong, args.broken)
        lone_told()
    swept(values, [])
