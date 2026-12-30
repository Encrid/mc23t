# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""test builds the project and runs its cases. With --break, each false variant
must fail.

changed        The steps that --branches, --leaks and the failing calls share:
               a changed copy of the code, and a build of it.
measured       Writes each report of --branches and --leaks, also when the
               first one has faults.
stale_removed  Removes an output that no artifact makes now. Else a case could
               pass with a program that is gone.
built_of       Builds only what the chosen cases use. --build builds all.
"""
import copy
import os
import time
from pathlib import Path

from building.build_graph import made
from building.build_setup import prepared, ready
from building.project_parts import artifacts, parts_config
from building.step_inputs import output_of
from core.arguments import arguments
from core.locks import folder_held
from core.process_groups import own_group
from core.report import Phases, die
from core.settings import config_of
from core.variables import expanded
from instrumenting import branch_coverage, branch_writer, code_rewriter, failing_calls, resource_leaks, unreached
from testing import affected_tests
from testing.case_files import made_false
from testing.case_seeds import seeds_added, seeds_told, swept
from testing.cases import (GIVEN, LEFT, OUTPUTS, cased, cases_of, chosen_groups, groups_of, masks_of, needed_only,
                           run_of, unbuilt)
from testing.claims import refusal_of
from testing.test_files import cleared
from testing.test_lanes import workers_of
from testing.test_runner import report_possible, test


def outputs_of(config, values):
    outputs, patterns = set(), set()
    for artifact in artifacts(config):
        mine, output = output_of(config, values, artifact)
        outputs |= {cased(output)} | {cased(output.parent / Path(file).name)
                                   for file in expanded(artifact.get('beside', []), mine)}
        patterns.add(output_of(config, values, dict(artifact, name='*'))[1])
    return outputs, {pattern for pattern in patterns if pattern.name != '*'}


def stale_removed(values, needed=None):
    whole = config_of(Path(values['root']))
    out, (every, patterns) = Path(values['out']), outputs_of(whole, values)
    kept = every if needed is None else outputs_of(needed, values)[0]
    listed, inside = out / OUTPUTS, cased(out) + os.sep
    before = listed.read_text(encoding='utf-8').splitlines() if listed.is_file() else []
    found = {cased(path) for pattern in patterns for path in pattern.parent.glob(pattern.name)} | set(before)
    removed = sorted(path for path in found - kept if path.startswith(inside) and Path(path).is_file())
    for path in removed:
        os.unlink(path)
    out.mkdir(parents=True, exist_ok=True)
    listed.write_text(''.join(path + '\n' for path in sorted(kept)), encoding='utf-8', newline='\n')
    if removed:
        print('removed %d old outputs that no artifact makes: %s' % (len(removed), ' '.join(
            path[len(inside):].replace(os.sep, '/') for path in removed)))
    return removed


def changed(args, run, write, begun=None, phases=None, uses=None):
    config, values = begun or ready(args, not getattr(args, 'built', False))
    folder_held(Path(values['build']).resolve())
    if phases:
        phases.done('the preparation')
    values = dict(values, out=(Path(values['build']) / run / values['target']).as_posix())
    scoped = parts_config(config, set(args.part)) if args.part else config
    written = write(dict(scoped, dumped=needed_only(scoped, values, uses)) if uses else scoped, values)
    code_rewriter.settled(values, run)
    start = time.monotonic()
    built = made(needed_only(config, values, uses) if uses else config, values, code_rewriter.tree(values, run))
    print('the build of the tree %s took %.1f s' % (run, time.monotonic() - start), flush=True)
    if phases:
        phases.done('the build of the counted tree')
    unlinked = [name for name, paths in built if not paths]
    if unlinked:
        die('the cases need what is linked: ' + ' '.join(unlinked))
    stale_removed(values, needed_only(config, values, uses) if uses else None)
    groups = groups_of(config, values, args.broken)
    groups = chosen_groups(config, groups, args) if groups else groups
    return config, values, written, {name: paths[0] for name, paths in built}, groups


def measured(args):
    if args.broken or args.toolchain or args.copies or args.rounds:
        die('--branches and --leaks run each case one time: they take no --break, --toolchain, --copies or --rounds')
    phases = Phases('branches and leaks' if args.branches and args.leaks else 'leaks' if args.leaks else 'branches')
    config, values, written, outputs, groups = measured_tree(args, phases)
    if args.branches:
        hits = Path(values['out']) / 'hits.bin'
        hits.write_bytes(bytes(branch_writer.parts(written['probes'])[1]))
        os.environ['C23_BRANCHES'] = str(hits)
    cleared(Path(values['out']) / 'cases')
    wrong = test(config, values, outputs, groups, False, 1, args.leaks, workers=workers_of(args, config))
    swept(values, wrong)
    report_possible('--branches and --leaks', wrong)
    phases.done('the cases')
    reports = [lambda: branches_told(args, written, hits)] * args.branches
    reports += [lambda: leaks_told(values, written, groups)] * args.leaks
    reports += [lambda: differed(wrong, False)] * args.leaks
    failures = [failure for failure in map(failure_of, reports) if failure]
    phases.done('the report')
    if failures:
        die('; '.join(failures))


def failure_of(report):
    try:
        report()
    except SystemExit as stop:
        return str(stop.code).partition(': ')[2]
    return None


def branches_told(args, written, hits):
    probes, gaps, left = written['probes'], written['gaps'], written['left']
    if args.group:
        unreached.said_groups(args.group, [*probes, *gaps], left, args.unmeasured)
    unreached.report_branches(probes, gaps, hits, args.part or [])


def leaks_told(values, written, groups):
    folder = Path(values['out']) / 'cases'
    resource_leaks.report_leaks(written['counting'], written['kinds'], [
        (case['name'], folder / group / ('%d.leaks' % index))
        for group, listed in groups for index, case in enumerate(listed)])


def measured_tree(args, phases=None):
    write = probed_of if args.branches else counted_of
    return changed(args, 'branches' if args.branches else 'leaks',
                   lambda config, values: write(args, config, values, phases), phases=phases)


def counted_of(args, config, values, phases):
    return dict(zip(('counting', 'kinds'), resource_leaks.counted(config, values, phases)))


def probed_of(args, config, values, phases):
    left, counted = {}, {}
    layers, kinds = resource_leaks.layers_of(config, values, phases) if args.leaks else (None, None)
    if args.leaks:
        counted = {'counting': [path for path, layer in layers.items() if layer[1]], 'kinds': kinds}
    claimed = args.group and affected_tests.group_filter(config, Path(values['root']), args.group, left)
    probes, gaps, copies = branch_coverage.probed(config, values, args.part or [], claimed, layers, kinds or ())
    if args.leaks:
        counted['counting'] += copies
    if not args.unmeasured:
        unreached.measured_some(args.group or [], [*probes, *gaps], left)
    return dict(counted, probes=probes, gaps=gaps, left=left)


def trees_built(args, config, values):
    names = []
    groups = groups_of(config, values, True)
    if failing_of(args, config, values, chosen_groups(config, groups, args) if groups else groups, True):
        names.append('fail')
    if args.branches or args.leaks:
        measured_tree(args)
        names.append('branches' if args.branches else 'leaks')
    return ', and the trees %s' % ', '.join(names) if names else ''


def differed(wrong, broken):
    if wrong:
        die(('still as written with their claims made false: ' if broken else 'not as written: ') + ', '.join(wrong))


def built_of(args):
    if args.built and (args.toolchain or args.broken):
        die('--build builds each artifact and runs no case: it takes no --toolchain or --break')
    if args.toolchain:
        config, values = prepared(args, True)
        return config, values, []
    start = time.monotonic()
    config, values = ready(args, not args.built)
    folder_held(Path(values['build']).resolve())
    every = args.built and not (args.k or args.group)
    needed = config if every else needed_only(config, values, cases_of(config, values, args), True)
    built = made(needed, values)
    print('the build took %.1f s' % (time.monotonic() - start))
    unlinked = [name for name, paths in built if not paths]
    if unlinked:
        die('the cases need what is linked: ' + ' '.join(unlinked))
    stale_removed(values, None if every else needed)
    return config, dict(values, **{LEFT: unbuilt(config, values, needed)}), built


def failing_of(args, config, values, groups, both=False):
    uses = [use for _, cases in groups for case in cases
            for use in ((case, made_false(case)) if both else (run_of(case, args.broken),))]
    if not any(use.get('fail') or use.get('sweep') or use.get('hold') for use in uses):
        return None
    wider = copy.copy(args)
    if args.part:
        wider.part = sorted(set(args.part) | {name for _, cases in groups for case in cases
                                              for use in (case, made_false(case)) for name in use.get('fail_parts',
                                                                                                      [])})
    sweeps = None if args.built else [use for use in uses if use.get('fail') or use.get('sweep') or use.get('hold')]
    _, mine, _, outputs, _ = changed(wider, 'fail', failing_calls.failed, (config, values), uses=sweeps)
    if sweeps:
        values[LEFT] = sorted({*values.get(LEFT, []), *unbuilt(config, values, needed_only(config, values, sweeps))})
    return mine, outputs


def given(args):
    if args.masks is not None and not args.broken:
        die('--masks sets the worlds of the tables of --break: give --break too')
    if args.seeds is not None and (args.broken or args.branches or args.leaks or args.built):
        die('--seeds adds seeds to a run of the cases: it takes no --break, --branches, --leaks or --build')
    if args.seeds is not None and not 1 <= args.seeds <= 100000:
        die('--seeds is a count of seeds from 1 to 100000')
    GIVEN.update(masks=args.masks, seeds=args.seeds)


def options():
    return arguments(('-k', str, 'append'), ('--copies', int), ('--rounds', int), ('--workers', int),
                            ('--masks', str), ('--seeds', int), broken='--break', toolchain='--toolchain',
                            branches='--branches', leaks='--leaks', built='--build', unmeasured='--unmeasured')


def main():
    own_group()
    args = options()
    given(args)
    if (args.branches or args.leaks) and not args.built:
        return measured(args)
    config, values, built = built_of(args)
    masks_of(config)
    refusal_of(config)
    if args.built:
        return print('built %d artifacts%s' % (len(built), trees_built(args, config, values)))
    groups = groups_of(config, values, args.broken)
    if not groups:
        die('%s holds no case, so nothing is tested' % config.get('test', {}).get('cases', 'tests/cases'))
    groups = chosen_groups(config, groups, args)
    groups = groups if args.broken else seeds_added(values, groups, args.seeds)
    copies = args.copies or config['test'].get('copies') or die('.toolchain/project.toml: write [test] copies')
    rounds, failing = args.rounds or 1, failing_of(args, config, values, groups, args.broken)
    for done in range(rounds):
        if rounds > 1:
            print('round %d of %d' % (done + 1, rounds))
        wrong = test(config, values, {name: paths[0] for name, paths in built}, groups, args.broken, copies,
                     failing=failing, workers=workers_of(args, config))
        if wrong or done + 1 == rounds:
            seeds_told()
        differed(wrong, args.broken)
    swept(values, [])
