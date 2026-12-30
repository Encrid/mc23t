# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""test_lanes gives each case a place to run, and keeps apart the cases that use 1
thing.

Seats   Each copy of a case takes 1 place. The last case can take more than are
        free, else a case with more copies than places would never start.
slots_of
        A use with slots can have as many cases at the same time as it has
        slots, on the whole machine. A case that runs alone takes all of them.
lanes_of
        The longest cases of the last run start first, and new ones before
        them. So the run does not end with 1 long case.
spread  Gives the results in the order of the cases, so the output is the same
        each time. The case lends its place to its own runs while it waits.
        Else each place could wait for another one.
"""
import concurrent.futures
import contextlib
import fnmatch
import os
import re
import threading
from pathlib import Path

from core import locks, time_limits
from core.files import files
from core.report import die
from testing import affected_tests


class Seats:
    def __init__(self, most):
        self.free, self.gate = most, threading.Condition()

    def take(self, count):
        with self.gate:
            self.gate.wait_for(lambda: self.free > 0)
            self.free -= count

    def give(self, count):
        with self.gate:
            self.free += count
            self.gate.notify_all()

    @contextlib.contextmanager
    def taken(self, count):
        self.take(count)
        try:
            yield
        finally:
            self.give(count)


def slotted(free, task, at, each):
    if not free:
        return task(at)
    with free.taken(each):
        return task(at)


def spread(task, count, alone=False, each=1):
    if alone or count < 2:
        return [task(at) for at in range(count)]
    free = SLOTS['free']
    if free:
        free.give(each)
    try:
        with concurrent.futures.ThreadPoolExecutor(min(count, SLOTS['count'])) as pool:
            with time_limits.starting('a world of a table'):
                found = pool.map(lambda at: slotted(free, task, at, each), range(count))
            return list(found)
    finally:
        if free:
            free.take(each)


LONG = 3600.0
USE = re.compile(r'[A-Za-z0-9_-]+')
SLOTS = {'free': None, 'count': os.cpu_count() or 1}


def uses_of(config, values, running):
    table = config.get('test', {}).get('uses', {})
    if not table:
        return {}
    if not isinstance(table, dict):
        die('[test] uses: write a table of the uses')
    root = Path(values['root'])
    paths = files(root, [top + '**/*' for top in affected_tests.CODE + affected_tests.BUILT])
    paths += files(root, list(affected_tests.FILES))
    found, named = affected_tests.groups(config, root), {}
    run = [group for group in found if group['name'] in running]
    for name, patterns in sorted(table.items()):
        if not USE.fullmatch(name):
            die('[test] uses: %s is not a name of letters, digits, _ and -' % name)
        patterns = patterns.get('files') if isinstance(patterns, dict) else patterns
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
            if whole or any(affected_tests.tests(config, root, found, group, path) for path in mine):
                named.setdefault(group['name'], []).append(name)
    return named


def slots_of(config):
    found = {}
    for name, use in config.get('test', {}).get('uses', {}).items():
        if not isinstance(use, dict):
            continue
        count = use.get('slots')
        if set(use) != {'files', 'slots'} or isinstance(count, bool) or not isinstance(count, int) or count < 1:
            die('[test] uses: %s has the keys files and slots, and slots is a count of 1 or more' % name)
        found[name] = count
    return found


@contextlib.contextmanager
def held_uses(names, slots, group, alone):
    with locks.uses_locked([name for name in names if name not in slots], group), \
            locks.counted_uses({name: slots[name] for name in names if name in slots}, group, alone):
        yield


def lanes_of(jobs, uses, times, slots):
    in_common, free = {}, []
    for job in (job for mine in jobs for job in mine):
        key = tuple(sorted(uses.get(job[0], [])))
        if key:
            in_common.setdefault(key, []).append(job)
        else:
            free.append([job])

    def expected(lane):
        return -sum(times.get('%s: %s' % (group, case['name']), LONG) for group, _, case, _ in lane)
    whole = sorted(list(in_common.values()) + free, key=expected)
    ways = [min([slots.get(name, 1) for name in uses.get(lane[0][0], [])], default=1) for lane in whole]
    return [lane for lane, count in zip(map(iter, whole), ways) for _ in range(count)]


def workers_of(args, config):
    count = args.workers if args.workers is not None else config.get('test', {}).get('workers', os.cpu_count() or 1)
    if not (isinstance(count, int) and not isinstance(count, bool) and count > 0):
        die('[test] workers and --workers are a count of 1 or more')
    return count
