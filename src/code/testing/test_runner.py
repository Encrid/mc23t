# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""test_runner runs all groups of cases, and writes what failed.

test    Writes the groups in their order, also when a later one ends first.
Times   The seconds of each case in the last run, for the order of the next.
timed   The limit of a table is for 1 row, so its whole time says nothing.
told    Writes the output of a failed case, and each claim that a program could
        not make here.
lone_told
        No case has this fault, since nothing tells which one. The run is
        still not good.
report_possible
        A case that its time limit ended ran only a part of the code. So a
        report would blame the other cases.
"""
import concurrent.futures
import contextlib
import json
import sys
import threading
import time
from pathlib import Path

from core import time_limits
from core.files import read_whole, write_whole
from core.memory import Room, floor_of
from core.process_groups import end_all, lone_ended
from core.report import die, need_nothing
from core.settings import time_limit
from core.shares import costs_told
from core.tool_commands import status
from fetching.used_pins import with_pins
from testing.case_runs import run_copies
from testing.case_seeds import seeded, seeds_file
from testing.cases import left_out_told, run_of
from testing.claims import NONE, UNENDED, UNMADE, UNVARIED, inputs_differ, judged, said_by_all
from testing.held_uses import GIVEN_USES, held_uses
from testing.table_runs import tabled
from testing.test_files import failure_kept, failure_marked
from testing.test_lanes import IN_TURN, SLOTS, Seats, lanes_of, uses_of, whole_uses
from testing.true_variants import TrueVariants, is_alone

TRUE = 'the true variants that passed'
NOBODYS, LONE = [], 'a case left this program with a clean environment, and nothing tells which case: %s'


def verdict(config, values, outputs, group, index, case, broken, copies, counted=False, failing=None):
    runs = run_copies(config, values, outputs, group, '%s/%d' % (group, index), case, broken, copies, counted, failing)
    verdicts = [judged(config, group, broken, run) for run in runs]
    bad = [one for one in verdicts if not one[0]]
    if not bad and not inputs_differ(runs[0], runs[0][1][0]):
        return False, UNVARIED, verdicts[0][2]
    if not bad:
        return verdicts[0]
    ok, how, _ = bad[0]
    how += ' in %d of %d copies' % (len(bad), copies) if copies > 1 else ''
    return ok, how, said_by_all([ends for _, _, ends in bad])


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


def kept(times, trues, took):
    NOBODYS.extend(lone_ended())
    sys.stdout.writelines(LONE % command + '\n' for command in NOBODYS)
    times.keep_times(took)
    trues.keep_passed()


def lone_told():
    if NOBODYS:
        die('a case left %d programs with a clean environment' % len(NOBODYS))


def report_possible(flag, wrong):
    late = [name for name, how in wrong.items() if how.startswith(UNENDED)]
    if late:
        die('%s: no report, because the time limit ended these cases: %s' % (flag, ', '.join(late)))


def test(config, values, outputs, groups, broken, copies, counted=False, failing=None, workers=1, costs=False):
    wrong, uses = {}, uses_of(config, values, {group for group, _ in groups})
    jobs = [[(group, index, case, concurrent.futures.Future()) for index, case in enumerate(cases)]
            for group, cases in groups]
    times, trues, seats = Times(values, broken), TrueVariants(values, outputs), Seats(workers)
    values = {**with_pins(config, values, [cases for _, cases in groups]), TRUE: trues}
    slots, stop, room = whole_uses(config, groups, uses), threading.Event(), Room(floor_of(config))
    SLOTS.update(free=seats, count=workers)

    def ran(lane):
        for group, index, case, future in lane:
            if stop.is_set():
                return
            try:
                mine = uses.get(group, [])
                with room, held_uses(mine, slots, group, case, copies) as (count, given), seats.taken(count):
                    start = time.monotonic()
                    found = run_one(config, {**values, IN_TURN: bool(mine), GIVEN_USES: given}, outputs, group, index,
                                    case, broken, count, counted, failing)
                    future.set_result((found, time.monotonic() - start))
            except BaseException as error:
                future.set_exception(error)

    time_limits.START, limit = start_of(config), time_limit(config)
    begun, took = time.monotonic(), []
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        with time_limits.starting('a worker'):
            working = [pool.submit(ran, lane) for lane in lanes_of(jobs, uses, times.known, slots)]
        try:
            for (group, _), mine in zip(groups, jobs):
                group_results(group, mine, broken, (took, wrong))
        except BaseException:
            stop.set()
            sys.stdout.writelines(text + '\n' for text in end_all())
            raise
        for one in working:
            need_nothing(one.result(), 'a worker')
    kept(times, trues, took)
    timed(took, time.monotonic() - begun, limit, groups, broken, costs)
    return wrong


class Times:
    def __init__(self, values, broken):
        self.path, self.known = Path(values['out']) / ('times_broken.json' if broken else 'times.json'), {}
        with contextlib.suppress(OSError, ValueError, AttributeError):
            self.known = {name: float(seconds) for name, seconds in json.loads(
                read_whole(self.path)).items()}

    def keep_times(self, took):
        self.known.update({'%s: %s' % (group, name): round(seconds, 3) for seconds, group, name in took})
        write_whole(self.path, json.dumps(self.known, sort_keys=True, indent=1))


def start_of(config):
    return config['test'].get('thread_start', time_limits.START)


def spent_by_cost(groups, took, broken):
    return [(group, sum({case['at']: case['cost'][1 if broken else 0] for case in cases}.values()),
             sum(seconds for seconds, whose, _ in took if whose == group)) for group, cases in groups]


def tables_of(groups):
    return {(group, case['name']) for group, cases in groups for case in cases if 'rows' in case}


def timed(took, seconds, limit, groups, broken, costs):
    rows, tables = spent_by_cost(groups, took, broken) if costs else [], tables_of(groups)
    took = sorted(took, key=lambda one: -one[0])
    print('the %d slowest cases:' % min(10, len(took)))
    for spent, group, name in took[:10]:
        print('  %.1f s %s: %s' % (spent, group, name))
    for spent, group, name in took:
        if spent > limit / 2 and (group, name) not in tables:
            print('%s: %s took %.1f s, more than half of the %s s of [test] timeout' % (group, name, spent, limit))
    print('the run of the cases took %.1f s' % seconds)
    costs_told(rows)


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
        values[TRUE].keep_end(group, case, all(ok for _, ok, _ in named))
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
