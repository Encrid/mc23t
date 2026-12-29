# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import copy
import fnmatch
import os
import time
from pathlib import Path

from building.make import artifacts, made, parts_config, prepared, ready
from building.shape import output_of
from core.arguments import arguments
from core.report import Phases, die
from core.settings import config_of
from core.values import expanded
from testing import branches, fail, leaks, rewrite, scope, unreached
from testing.cases import (GIVEN, OUTPUTS, cased, cases_of, chosen_groups, groups_of, made_false, masks_of, needed_only,
                           run_of)
from testing.claims import refusal_of
from testing.messages import check_messages
from testing.placing import cleared
from testing.running import seeds_added, swept, test, workers_of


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


def changed(args, run, write, start=None, phases=None, uses=None):
    config, values = start or ready(args, not getattr(args, 'built', False))
    if phases:
        phases.done('the preparation')
    values = dict(values, out=(Path(values['build']) / run / values['target']).as_posix())
    scoped = parts_config(config, set(args.part)) if args.part else config
    written = write(dict(scoped, dumped=needed_only(scoped, values, uses)) if uses else scoped, values)
    rewrite.settled(values, run)
    built = made(needed_only(config, values, uses) if uses else config, values, rewrite.tree(values, run))
    if phases:
        phases.done('the build of the counted tree')
    unlinked = [name for name, paths in built if not paths]
    if unlinked:
        die('the cases need what is linked: ' + ' '.join(unlinked))
    stale_removed(values, needed_only(config, values, uses) if uses else None)
    groups = groups_of(config, values, config.get('test', {}).get('cases', 'tests/cases'))
    groups = chosen_groups(config, groups, args) if groups else groups
    return config, values, written, {name: paths[0] for name, paths in built}, groups


def scoped_exemptions(args, entries, key, names):
    if not (args.part or args.group):
        return entries
    return [entry for entry in entries if any(fnmatch.fnmatch(name, entry.get(key, '')) for name in names)]


def measured(args):
    if args.broken or args.toolchain or args.copies or args.rounds:
        die('--branches runs each case one time: it takes no --break, --toolchain, --copies or --rounds')
    named = args.part or []
    config, values, (probes, gaps, left), outputs, groups = probed_tree(args)
    hits = Path(values['out']) / 'hits.bin'
    hits.write_bytes(bytes(branches.parts(probes)[1]))
    os.environ['C23_BRANCHES'] = str(hits)
    swept(values, test(config, values, outputs, groups, False, False, 1, workers=workers_of(args, config)))
    excepted = scoped_exemptions(args, config.get('branches', {}).get('exception', []), 'path',
                                 [*probes, *gaps])
    if args.group:
        unreached.said_groups(args.group, [*probes, *gaps], left, args.unmeasured)
    unreached.report_branches(probes, gaps, hits, excepted, values['system'], named)


def probed_tree(args):
    return changed(args, 'branches', lambda config, values: probed_of(args, config, values))


def probed_of(args, config, values):
    left = {}
    probes, gaps = branches.probed(config, values, args.part or [], args.group and scope.group_filter(
        config, Path(values['root']), args.group, left))
    if not args.unmeasured:
        unreached.measured_some(args.group or [], [*probes, *gaps], left)
    return probes, gaps, left


def counted_tree(args, phases=None):
    return changed(args, 'leaks', lambda config, values: leaks.counted(config, values, phases), phases=phases)


def trees_built(args, config, values):
    names = []
    groups = groups_of(config, values, config.get('test', {}).get('cases', 'tests/cases'))
    if failing_of(args, config, values, chosen_groups(config, groups, args) if groups else groups, True):
        names.append('fail')
    for flag, name, tree in ((args.branches, 'branches', probed_tree), (args.leaks, 'leaks', counted_tree)):
        if flag:
            tree(args)
            names.append(name)
    return ', and the trees %s' % ', '.join(names) if names else ''


def tallied(args):
    if args.broken or args.toolchain or args.copies or args.rounds or args.branches:
        die('--leaks runs each case one time: it takes no --break, --toolchain, --copies, --rounds or --branches')
    phases = Phases('leaks')
    config, values, (paths, kinds), outputs, groups = counted_tree(args, phases)
    folder = Path(values['out']) / 'cases'
    cleared(folder)
    swept(values, test(config, values, outputs, groups, False, False, 1, True, workers=workers_of(args, config)))
    phases.done('the cases')
    where = config.get('test', {}).get('cases', 'tests/cases')
    cases = [(case['name'], '%s/%s.toml' % (where, group), folder / group / ('%d.leaks' % index))
             for group, listed in groups for index, case in enumerate(listed)]
    excepted = scoped_exemptions(args, config.get('leaks', {}).get('exception', []), 'path', [file for _, file,
                                                                                              _ in cases])
    try:
        leaks.report_leaks(paths, kinds, cases, excepted, values['system'])
    finally:
        phases.done('the report')


def built_of(args):
    if args.built and (args.toolchain or args.broken):
        die('--build builds each artifact and runs no case: it takes no --toolchain or --break')
    if args.toolchain:
        config, values = prepared(args, True)
        return config, values, []
    start = time.monotonic()
    config, values = ready(args, not args.built)
    needed = config if args.built else needed_only(config, values, cases_of(config, values, args), True)
    built = made(needed, values)
    print('the build took %.1f s' % (time.monotonic() - start))
    unlinked = [name for name, paths in built if not paths]
    if unlinked:
        die('the cases need what is linked: ' + ' '.join(unlinked))
    stale_removed(values)
    return config, values, built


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
    _, mine, _, outputs, _ = changed(wider, 'fail', fail.failed, (config, values), uses=sweeps)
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
    args = options()
    given(args)
    if args.leaks and not args.built:
        return tallied(args)
    if args.branches and not args.built:
        return measured(args)
    config, values, built = built_of(args)
    masks_of(config)
    refusal_of(config)
    if args.built:
        return print('built %d artifacts%s' % (len(built), trees_built(args, config, values)))
    folder = config.get('test', {}).get('cases', 'tests/cases')
    groups = groups_of(config, values, folder)
    if not groups:
        return print('no case: %s holds no case' % folder)
    groups = seeds_added(chosen_groups(config, groups, args), args.seeds)
    copies = args.copies or config['test'].get('copies') or die('.toolchain/project.toml: write [test] copies')
    own, rounds, failing = not (args.broken or args.toolchain or args.k), args.rounds or 1, failing_of(
        args, config, values, groups)
    for done in range(rounds):
        if rounds > 1:
            print('round %d of %d' % (done + 1, rounds))
        wrong = test(config, values, {name: paths[0] for name, paths in built}, groups, args.broken, own, copies,
                     failing=failing, workers=workers_of(args, config))
        if wrong:
            die(('still as written with their claims made false: ' if args.broken else 'not as written: ')
                + ', '.join(wrong))
    swept(values, [])
    if own:
        root = Path(values['root'])
        mine = scope.group_filter(config, root, [group for group, _ in groups], {}) if (
            args.part or args.group) else None
        check_messages(root, Path(values['out']), mine)
