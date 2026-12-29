# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""case_runs runs 1 case 1 time, and gives its copies.

tried  A file of the build is linked into the folder of the case and not
       copied. So a case that writes into it would change the next case, and
       fails for that.
"""
import concurrent.futures
from pathlib import Path

from core import time_limits
from core.variables import expand, expanded
from testing.case_files import made_false
from testing.cases import hold_text, part_of_group, typed_rows
from testing.claims import CRASHES, MEANT, RAN, WROTE, meant_of
from testing.test_files import cleared, place_files, stamp
from testing.test_process import ended, environment, free_port, scripted, timed_start, waited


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
    counting = {'C23_WAITS': folder.as_posix() + '.waits'}
    counting.update({'C23_LEAKS': folder.as_posix() + '.leaks'} if counted else {})
    plan = ''.join(' %s=%s' % pair for pair in use.get('fail', {}).items()) + hold_text(use.get('hold'), mine) or False
    part = ''.join(' %s ' % name for name in use['fail_parts']) if 'fail_parts' in use else part
    mine[CRASHES] = use.get('crash', False)
    mine[RAN] = [Path(expanded(one['run'], mine)[0]).name for one in (use, use.get('helper')) if one]
    linked = place_files(use, outputs, mine)
    root, timeout, helper = values['root'], config['test']['timeout'], use.get('helper')
    beside = timed_start(expanded(helper['run'], mine), root, timeout, environment(counting, mine)) \
        if helper else None
    if helper:
        waited(beside, expand(helper['wait'], mine))
    running = timed_start(expanded(use['run'], mine), root, timeout,
                      environment({**counting, 'C23_FAIL': plan,
                                   'C23_FAIL_PART': bool(plan or use.get('sweep')) and part}, mine), use)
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
        with time_limits.starting('a copy of a case'):
            runs = pool.map(lambda place: tried(config, values, outputs, place, case, broken, counted, failing,
                                                part_of_group(config, group), order), wheres)
        return list(runs)
