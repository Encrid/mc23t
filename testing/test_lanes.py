# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""test_lanes gives each case a place to run, and keeps apart the cases that use 1
thing.

spread  Gives the results in the order of the cases, so the output is the same
        each time. The case lends its place to its own runs while it waits.
        Else each place could wait for another one.
"""
import concurrent.futures
import fnmatch
import os
import re
from pathlib import Path

from core import time_limits
from core.files import files
from core.report import die
from testing import affected_tests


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
            with time_limits.starting('a world of a table'):
                found = pool.map(lambda at: slotted(free, task, at), range(count))
            return list(found)
    finally:
        if free:
            free.acquire()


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


def lanes_of(jobs, uses):
    in_common, free = {}, []
    for job in (job for mine in jobs for job in mine):
        key = tuple(sorted(uses.get(job[0], [])))
        if key:
            in_common.setdefault(key, []).append(job)
        else:
            free.append([job])
    return list(in_common.values()) + free


def workers_of(args, config):
    count = args.workers if args.workers is not None else config.get('test', {}).get('workers', os.cpu_count() or 1)
    if not (isinstance(count, int) and not isinstance(count, bool) and count > 0):
        die('[test] workers and --workers are a count of 1 or more')
    return count
