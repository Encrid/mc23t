# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import concurrent.futures
import fnmatch
import os
import random
import re
import shutil
import threading
import time
from pathlib import Path

from core import locks, watch
from core.files import files
from core.memory import Room, floor_of
from core.programs import status
from core.report import die
from core.values import expand, expanded
from testing import scope
from testing.cases import SEED, TOP, hold_text, made_false, masks_of, part_of_group, typed_rows
from testing.claims import (CRASHES, LOST, MEANT, NONE, RAN, SELF, WROTE, answered, judged, meant_of, owned,
                            table_verdicts)
from testing.placing import cleared, place_files, stamp
from testing.process import common_env, ended, environment, free_port, scripted, timed_start, waited

RUN = time.strftime('%Y%m%d-%H%M%S') + '-%d-%s' % (os.getpid(), os.urandom(4).hex())


def tried(config, values, outputs, where, case, broken, counted=False, failing=None, part=False, order=None):
    use, seeds = made_false(case) if broken else case, values.get('seeds')
    values, outputs = failing if failing and (use.get('fail') or use.get('sweep') or use.get('hold')) else (values,
                                                                                                            outputs)
    folder = Path(values['out']) / 'cases' / where
    cleared(folder)
    folder.mkdir(parents=True, exist_ok=True)
    mine = dict(values, case=folder.as_posix())
    mine[MEANT] = meant_of(use, broken, order, mine)
    if seeds:
        mine['seeds'] = seeds
    if '{port}' in str(use):
        mine['port'] = free_port()
    counting = {'C23_LEAKS': folder.as_posix() + '.leaks'} if counted else {}
    plan = ''.join(' %s=%s' % pair for pair in use.get('fail', {}).items()) + hold_text(use.get('hold'), mine) or False
    part = ''.join(' %s ' % name for name in use['fail_parts']) if 'fail_parts' in use else part
    mine[CRASHES] = use.get('crash', False)
    mine[RAN] = [Path(expanded(one['run'], mine)[0]).name for one in (use, use.get('helper')) if one]
    linked = place_files(use, outputs, mine)
    root, timeout, helper = values['root'], config['test']['timeout'], use.get('helper')
    common = common_env(config)
    beside = timed_start(expanded(helper['run'], mine), root, timeout, environment({**common, **counting}, mine)) \
        if helper else None
    if helper:
        waited(beside, expand(helper['wait'], mine))
    running = timed_start(expanded(use['run'], mine), root, timeout,
                      environment({**common, **counting, 'C23_FAIL': plan,
                                   'C23_FAIL_PART': bool(plan or use.get('sweep')) and part,
                                   **use.get('env', {})},
                                  mine), use)
    scripted(running, use.get('script', []), outputs, mine)
    typing = expand(use.get('stdin', ''), mine) if order is None else typed_rows(use, broken, order, mine)
    ends = [ended(running, typing, order is not None)]
    if helper:
        ends.append(ended(beside, expand(helper.get('stdin', ''), mine)))
    mine[WROTE] = sorted(path.as_posix() for path, was in linked.items() if stamp(path) != was)
    return ends, [use.get('claims', {})] + ([helper.get('claims', {})] if helper else []), mine


def run_copies(config, values, outputs, group, where, case, broken, count, counted, failing, order=None):
    wheres = [where] if count == 1 else ['%s/%d' % (where, one_copy) for one_copy in range(count)]
    with concurrent.futures.ThreadPoolExecutor(count) as pool:
        with watch.starting('a copy of a case'):
            runs = pool.map(lambda place: tried(config, values, outputs, place, case, broken, counted, failing,
                                                part_of_group(config, group), order), wheres)
        return list(runs)


def raced(config, values, outputs, group, where, case, broken, count, counted, failing, order):
    runs = run_copies(config, values, outputs, group, where, case, broken, count, counted, failing, order)
    founds = [answered(config, group, broken, run, case['rows'], order) for run in runs]
    failed = [run for run, (found, _) in zip(runs, founds) if not all(ok for ok, _ in found)]
    tail = next((tail for _, tail in founds if tail), [])
    return table_verdicts([found for found, _ in founds], count), (failed or runs)[0][0], tail


def worlds_of(count, masks):
    bits = min(masks, (count - 1).bit_length())
    return [frozenset(at for at in range(count) if (at >> bit) & 1 == side)
            for bit in range(bits) for side in (0, 1)] or [frozenset(range(count))]


def culprit(world, shows, flipped):
    if shows(world(frozenset())):
        return SELF
    while len(flipped) > 1:
        half = frozenset(sorted(flipped)[:len(flipped) // 2])
        flipped = half if shows(world(half)) else flipped - half
    return min(flipped) if shows(world(flipped)) else None


def losing(at):
    return lambda result: not result[0][at][0]


def carrying(line):
    return lambda result: any(one == line for one, _ in result[2])


def slotted(free, task, at):
    if not free:
        return task(at)
    with free:
        return task(at)


def spread(task, count, alone=False):
    if alone or count < 2:
        return [task(at) for at in range(count)]
    free = SLOTS['free']
    if free:
        free.release()
    try:
        with concurrent.futures.ThreadPoolExecutor(min(count, SLOTS['count'])) as pool:
            with watch.starting('a world of a table'):
                found = pool.map(lambda at: slotted(free, task, at), range(count))
            return list(found)
    finally:
        if free:
            free.acquire()


def with_killed(found, shown, kept):
    killed = [(how, ends) for verdicts, ends, _ in kept.values() for _, how in verdicts if how.startswith(NONE)]
    if not killed:
        return found, shown or next(iter(kept.values()))[1]
    return [(False, killed[0][0]) if ok else (ok, how) for ok, how in found], shown or killed[0][1]


def masked(config, values, outputs, group, where, case, copies, counted, failing):
    rows, forward, kept = case['rows'], list(range(len(case['rows']))), {}
    count = 1 if case.get('alone') else copies
    first = list(dict.fromkeys(worlds_of(len(rows), masks_of(config))))

    def run(flipped, at):
        return raced(config, values, outputs, group, '%s/world_%d' % (where, at), case, flipped, count, counted,
                     failing, forward)

    def world(flipped):
        if flipped not in kept:
            kept[flipped] = run(flipped, len(kept))
        return kept[flipped]

    kept.update(zip(first, spread(lambda at: run(first[at], at), len(first), case.get('alone'))))
    found, shown = [(True, 'fails, as it must')] * len(rows), None
    for flipped in first:
        verdicts, ends, tail = world(flipped)
        lost = [at for at, (ok, how) in enumerate(verdicts) if not ok and at not in flipped and how.startswith(LOST)]
        guilty = culprit(world, losing(lost[0]), flipped) if lost else None
        for at, (ok, how) in enumerate(verdicts):
            if found[at][0] and not ok and not how.startswith(NONE):
                shown = shown or ends
                found[at] = (ok, how) if at not in lost else lost_of(rows, (at, how), guilty, flipped, world)
        for one in tail:
            shown = shown or ends
            found = owned(found, one, culprit(world, carrying(one[0]), flipped), flipped)
    return with_killed(found, shown, kept)


def lost_of(rows, row, guilty, flipped, world):
    at, how = row
    if losing(at)(world(frozenset())):
        return world(frozenset())[0][at]
    if guilty in (None, SELF) or not losing(at)(world(frozenset([guilty]))):
        guilty = culprit(world, losing(at), flipped)
    return False, '%s in the world where %s' % ('refuses' if how.startswith(LOST[2]) else 'loses its true lines',
        'the row "%s" runs its false input' % rows[guilty]['name'] if guilty is not None else
        'the rows %s run their false input' % ', '.join('"%s"' % rows[one]['name'] for one in sorted(flipped)))


def tabled(config, values, outputs, group, index, case, broken, copies, counted=False, failing=None):
    where, forward = '%s/%d' % (group, index), list(range(len(case['rows'])))
    count = 1 if case.get('alone') else copies
    if broken:
        return masked(config, values, outputs, group, where, case, copies, counted, failing)
    found, ends, _ = raced(config, values, outputs, group, where, case, broken, count, counted, failing, forward)
    if broken or counted or len(forward) < 2 or case.get('apart') or not all(ok for ok, _ in found):
        return found, ends
    back, again, _ = raced(config, values, outputs, group, where + '/reverse', case, broken, 1, counted, failing,
                        forward[::-1])
    if all(ok for ok, _ in back):
        return found, ends
    return [(ok, how if ok else how + ' in the reverse order') for ok, how in back], again


def verdict(config, values, outputs, group, index, case, broken, copies, counted=False, failing=None):
    count = 1 if case.get('alone') else copies
    runs = run_copies(config, values, outputs, group, '%s/%d' % (group, index), case, broken, count, counted, failing)
    verdicts = [judged(config, group, broken, run) for run in runs]
    bad = [one for one in verdicts if not one[0]]
    if not bad:
        return verdicts[0]
    ok, how, ends = bad[0]
    return ok, how + (' in %d of %d copies' % (len(bad), count) if count > 1 else ''), ends


USE = re.compile(r'[A-Za-z0-9_-]+')
SLOTS = {'free': None, 'count': os.cpu_count() or 1}


def seeds_added(groups, count):
    if not count:
        return groups
    if not any('seeds' in case for _, cases in groups for case in cases):
        die('--seeds adds seeds to the rule cases, and no case of the run states seeds')
    more = random.SystemRandom()
    return [(group, [dict(case, seeds=case['seeds'] + [more.randrange(TOP) for _ in range(count)])
                     if 'seeds' in case else case for case in cases]) for group, cases in groups]


def swept(values, wrong):
    if not wrong:
        shutil.rmtree(Path(values['build']) / 'tmp' / 'seeds' / RUN, ignore_errors=True)


def seeds_file(values, group, index, case):
    if 'seeds' not in case:
        return values, None
    path = Path(values['build']) / 'tmp' / 'seeds' / RUN / group / ('%d.txt' % index)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join('%d\n' % seed for seed in case['seeds']), encoding='utf-8', newline='\n')
    return dict(values, seeds=path.as_posix()), path


def seeded(path, named, ends, broken):
    if path is None or all(ok for _, ok, _ in named):
        return named
    failed = list(dict.fromkeys(SEED.findall('\n'.join(said for _, said in ends))))
    tail = '' if broken else ': the seeds that fail are %s: write them in the seeds of the case' % ', '.join(
        failed) if failed else ', and no line seed <n>: names the seed of the fault'
    tail += '; the seeds of the run are in %s' % path.as_posix()
    return [(name, ok, how if ok else how + tail) for name, ok, how in named]


def uses_of(config, values, running):
    table = config.get('test', {}).get('uses', {})
    if not table:
        return {}
    if not isinstance(table, dict):
        die('[test] uses: write a table of the uses')
    root = Path(values['root'])
    paths = files(root, [top + '**/*' for top in scope.CODE + scope.BUILT]) + files(root, list(scope.FILES))
    found, named = scope.groups(config, root), {}
    run = [group for group in found if group['name'] in running]
    for name, patterns in sorted(table.items()):
        if not USE.fullmatch(name):
            die('[test] uses: %s is not a name of letters, digits, _ and -' % name)
        if not (isinstance(patterns, list) and all(isinstance(pattern, str) for pattern in patterns)):
            die('[test] uses: %s is a list of patterns' % name)
        if not patterns:
            die('[test] uses: %s has no pattern' % name)
        for pattern in patterns:
            if not any(fnmatch.fnmatch(path, pattern) for path in paths):
                die('[test] uses: %s matches no file' % pattern)
        mine = [path for path in paths if any(fnmatch.fnmatch(path, pattern) for pattern in patterns)]
        for group in run:
            whole = group['whole'] and group['code'] is None
            if whole or any(scope.tests(config, root, found, group, path) for path in mine):
                named.setdefault(group['name'], []).append(name)
    return named


def group_results(group, mine, broken, lists):
    took, texts, wrong = lists
    right, count, spent = 0, 0, 0.0
    for _, _, case, future in mine:
        (named, ends), seconds = future.result()
        took.append((seconds, group, case['name']))
        spent += seconds
        texts += [said for _, said in ends]
        told(named, ends, broken)
        right += sum(ok for _, ok, _ in named)
        count += len(named)
        wrong += [name for name, ok, _ in named if not ok]
    print('%s: %d claims made false: %d cases failed' % (group, count, right) if broken else
          '%s: %d cases: %d as written' % (group, count, right))
    print('%s: its cases took %.1f s' % (group, spent), flush=True)


def test(config, values, outputs, groups, broken, said, copies, counted=False, failing=None, workers=1):
    wrong, texts, uses = [], [], uses_of(config, values, {group for group, _ in groups})
    jobs = [[(group, index, case, concurrent.futures.Future()) for index, case in enumerate(cases)]
            for group, cases in groups]
    lanes, stop, room = lanes_of(jobs, uses), threading.Event(), Room(floor_of(config))
    slot = threading.BoundedSemaphore(workers)
    SLOTS.update(free=slot, count=workers)

    def ran(lane):
        for group, index, case, future in lane:
            if stop.is_set():
                return
            try:
                with room, locks.uses_locked(uses.get(group, []), group), slot:
                    start = time.monotonic()
                    found = run_one(config, values, outputs, group, index, case, broken, copies, counted, failing)
                    future.set_result((found, time.monotonic() - start))
            except BaseException as error:
                future.set_exception(error)

    watch.START = start_of(config)
    slow, begun, took = slow_of(config), time.monotonic(), []
    common_env(config)
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        with watch.starting('a worker'):
            for lane in lanes:
                pool.submit(ran, lane)
        try:
            for (group, _), mine in zip(groups, jobs):
                group_results(group, mine, broken, (took, texts, wrong))
        except BaseException:
            stop.set()
            raise
    timed(slow, took, time.monotonic() - begun)
    if said:
        (Path(values['out']) / 'said.txt').write_text('\n'.join(texts), encoding='utf-8', newline='\n')
    return wrong


def start_of(config):
    seconds = config.get('test', {}).get('thread_start', watch.START)
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds <= 0:
        die('[test] thread_start is a count of seconds above 0')
    return seconds


def slow_of(config):
    slow = config.get('test', {}).get('slow', 10)
    if isinstance(slow, bool) or not isinstance(slow, (int, float)) or slow < 0:
        die('[test] slow is a count of seconds, 0 or more')
    return slow


def timed(slow, took, seconds):
    took = sorted(took, key=lambda one: -one[0])
    print('the %d slowest cases:' % min(10, len(took)))
    for spent, group, name in took[:10]:
        print('  %.1f s %s: %s' % (spent, group, name))
    for spent, group, name in took:
        if spent > slow:
            print('a slow case: %s: %s took %.1f s, above [test] slow of %s s' % (group, name, spent, slow))
    print('the run of the cases took %.1f s' % seconds)


def lanes_of(jobs, uses):
    in_common, free = {}, []
    for job in (job for mine in jobs for job in mine):
        key = tuple(sorted(uses.get(job[0], [])))
        if key:
            in_common.setdefault(key, []).append(job)
        else:
            free.append([job])
    return list(in_common.values()) + free


def run_one(config, values, outputs, group, index, case, broken, copies, counted, failing):
    values, path = seeds_file(values, group, index, case)
    if 'rows' in case:
        found, ends = tabled(config, values, outputs, group, index, case, broken, copies, counted, failing)
        named = [(row['name'], ok, how) for row, (ok, how) in zip(case['rows'], found)]
        killed = [how for _, _, how in named if how.startswith(NONE)]
        named = [(case['name'], False, killed[0])] + [one for one in named if not one[2].startswith(NONE)] \
            if killed else named
    else:
        ok, how, ends = verdict(config, values, outputs, group, index, case, broken, copies, counted, failing)
        named = [(case['name'], ok, how)]
    return seeded(path, named, ends, broken), ends


def told(named, ends, broken):
    for name, ok, how in named:
        print('%s%s: %s' % (name, ', made false' if broken else '', how))
    if not all(ok for _, ok, _ in named):
        for whose, (code, said) in zip(('', 'the helper '), ends):
            print('  %sended with %s, and printed:\n%s' % (whose, 'no status' if code is None else status(code),
                                                          said.rstrip()))


def workers_of(args, config):
    count = args.workers if args.workers is not None else config.get('test', {}).get('workers', os.cpu_count() or 1)
    if not (isinstance(count, int) and not isinstance(count, bool) and count > 0):
        die('[test] workers and --workers are a count of 1 or more')
    return count
