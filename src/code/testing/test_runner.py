# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""test_runner runs all groups of cases, and writes what failed.

test    Writes the groups in their order, also when a later one ends first.
Times   The seconds of each case in the last run, for the order of the next.
timed   The limit of a table is for 1 row, so its whole time says nothing.
told    Writes the output of a failed case, and each claim that a program could
        not make here.
report_possible
        A case that its time limit ended ran only a part of the code. So a
        report would blame the other cases.
"""
import concurrent.futures
import contextlib
import json
import threading
import time
from pathlib import Path

from core import time_limits
from core.memory import Room, floor_of
from core.process_groups import end_all
from core.report import die
from core.tool_commands import status
from testing.case_runs import run_copies
from testing.case_seeds import seeded, seeds_file
from testing.cases import left_out_told, run_of
from testing.claims import NONE, UNENDED, UNMADE, judged
from testing.table_runs import tabled
from testing.test_files import failure_kept, failure_marked
from testing.test_lanes import SLOTS, Seats, held_uses, lanes_of, slots_of, uses_of
from testing.test_pins import with_pins
from testing.true_variants import TrueVariants, is_alone

TRUE = 'the true variants that passed'
MOST = 600


def verdict(config, values, outputs, group, index, case, broken, copies, counted=False, failing=None):
    count = 1 if case.get('alone') else copies
    runs = run_copies(config, values, outputs, group, '%s/%d' % (group, index), case, broken, count, counted, failing)
    verdicts = [judged(config, group, broken, run) for run in runs]
    bad = [one for one in verdicts if not one[0]]
    if not bad:
        return verdicts[0]
    ok, how, ends = bad[0]
    return ok, how + (' in %d of %d copies' % (len(bad), count) if count > 1 else ''), ends


def group_results(group, mine, broken, lists):
    took, wrong = lists
    right, count, spent = 0, 0, 0.0
    for _, _, case, future in mine:
        (named, ends), seconds = future.result()
        took.append((seconds, group, case['name']))
        spent += seconds
        told(named, ends, broken)
        right += sum(ok for _, ok, _ in named)
        count += len(named)
        wrong.update((name, how) for name, ok, how in named if not ok)
    print('%s: %d claims made false: %d cases failed' % (group, count, right) if broken else
          '%s: %d cases: %d as written' % (group, count, right))
    print('%s: its cases took %.1f s' % (group, spent), flush=True)


def report_possible(flag, wrong):
    late = [name for name, how in wrong.items() if how.startswith(UNENDED)]
    if late:
        die('%s: no report, because the time limit ended these cases: %s' % (flag, ', '.join(late)))


def test(config, values, outputs, groups, broken, copies, counted=False, failing=None, workers=1):
    wrong, uses = {}, uses_of(config, values, {group for group, _ in groups})
    jobs = [[(group, index, case, concurrent.futures.Future()) for index, case in enumerate(cases)]
            for group, cases in groups]
    times, trues = Times(values, broken), TrueVariants(values, outputs)
    values = dict(with_pins(config, values, groups), **{TRUE: trues})
    slots, seats, stop, room = slots_of(config), Seats(workers), threading.Event(), Room(floor_of(config))
    lanes = lanes_of(jobs, uses, times.known, slots)
    SLOTS.update(free=seats, count=workers)

    def ran(lane):
        for group, index, case, future in lane:
            if stop.is_set():
                return
            try:
                with room, held_uses(uses.get(group, []), slots, group, case.get('alone')), \
                        seats.taken(1 if case.get('alone') else copies):
                    start = time.monotonic()
                    found = run_one(config, values, outputs, group, index, case, broken, copies, counted, failing)
                    future.set_result((found, time.monotonic() - start))
            except BaseException as error:
                future.set_exception(error)

    time_limits.START, limit = start_of(config), limit_of(config)
    begun, took = time.monotonic(), []
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        with time_limits.starting('a worker'):
            for lane in lanes:
                pool.submit(ran, lane)
        try:
            for (group, _), mine in zip(groups, jobs):
                group_results(group, mine, broken, (took, wrong))
        except BaseException:
            stop.set()
            end_all()
            raise
    times.stored(took)
    trues.stored()
    timed(took, time.monotonic() - begun, limit, tables_of(groups))
    return wrong


class Times:
    def __init__(self, values, broken):
        self.path, self.known = Path(values['out']) / ('times_broken.json' if broken else 'times.json'), {}
        with contextlib.suppress(OSError, ValueError, AttributeError):
            self.known = {name: float(seconds) for name, seconds in json.loads(
                self.path.read_text(encoding='utf-8')).items()}

    def stored(self, took):
        self.known.update({'%s: %s' % (group, name): round(seconds, 3) for seconds, group, name in took})
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.known, sort_keys=True, indent=1), encoding='utf-8', newline='\n')


def limit_of(config):
    limit = config.get('test', {}).get('timeout')
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MOST:
        die('[test] timeout is a count of seconds from 1 to %d' % MOST)
    return limit


def start_of(config):
    seconds = config.get('test', {}).get('thread_start', time_limits.START)
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds <= 0:
        die('[test] thread_start is a count of seconds above 0')
    return seconds


def tables_of(groups):
    return {(group, case['name']) for group, cases in groups for case in cases if 'rows' in case}


def timed(took, seconds, limit, tables):
    took = sorted(took, key=lambda one: -one[0])
    print('the %d slowest cases:' % min(10, len(took)))
    for spent, group, name in took[:10]:
        print('  %.1f s %s: %s' % (spent, group, name))
    for spent, group, name in took:
        if spent > limit / 2 and (group, name) not in tables:
            print('%s: %s took %.1f s, more than half of the %s s of [test] timeout' % (group, name, spent, limit))
    print('the run of the cases took %.1f s' % seconds)


def named_verdicts(config, values, outputs, group, index, case, broken, copies, counted, failing):
    if 'rows' not in case:
        ok, how, ends = verdict(config, values, outputs, group, index, case, broken, copies, counted, failing)
        return [(case['name'], ok, how)], ends
    found, ends = tabled(config, values, outputs, group, index, case, broken, copies, counted, failing)
    named = [(row['name'], ok, how) for row, (ok, how) in zip(case['rows'], found)]
    killed = [how for _, _, how in named if how.startswith(NONE)]
    return [(case['name'], False, killed[0])] + [one for one in named if not one[2].startswith(NONE)] \
        if killed else named, ends


def run_one(config, values, outputs, group, index, case, broken, copies, counted, failing):
    values, where = seeds_file(values, group, index, case), '%s/%d' % (group, index)
    failure_kept(values['out'], where)

    def run(false):
        return named_verdicts(config, values, outputs, group, index, case if false else run_of(case, False), false,
                              copies, counted, failing)
    void = broken and is_alone(case) and values[TRUE].fails(group, case, lambda: run(False))
    named, ends = ([(case['name'], False, void[0])], void[1]) if void else run(broken)
    if not broken and not counted:
        values[TRUE].add(group, case, all(ok for _, ok, _ in named))
    file = '%s/%s.toml' % (config['test'].get('cases', 'tests/cases'), group)
    if not all(ok for _, ok, _ in named):
        failure_marked(values['out'], where)
        why = left_out_told(values, ends)
        named = [(name, ok, how if ok else how + why) for name, ok, how in named]
    return seeded(values, group, file, case, named, ends, broken), ends


def told(named, ends, broken):
    for name, ok, how in named:
        print('%s%s: %s' % (name, ', made false' if broken else '', how))
    if not all(ok for _, ok, _ in named):
        for whose, (code, said) in zip(('', 'the helper '), ends):
            print('  %sended with %s, and printed:\n%s' % (whose, 'no status' if code is None else status(code),
                                                          said.rstrip()))
    for line in dict.fromkeys(line for _, said in ends for line in said.splitlines() if UNMADE in line):
        print('  ' + line)
