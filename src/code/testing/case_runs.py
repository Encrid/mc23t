# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""case_runs runs 1 case 1 time, and gives its copies.

tried  A file of the build is linked into the folder of the case and not
       copied. So a case that writes into it would change the next case, and
       fails for that.
ends_read
       A program that the case leaves behind ends here, and is a fault of the
       case. A false variant gets 1 processor for all its programs. So it
       does not depend on this machine if 2 threads of it meet: the case must
       force it.
"""
import concurrent.futures
import contextlib
from pathlib import Path

from core import time_limits
from core.own_writes import cleared
from core.process_groups import need_running
from core.processors import one_processor
from core.variables import expand, expanded
from testing import failing_places
from testing.case_files import made_false
from testing.case_seeds import shares_of
from testing.cases import part_of_group, typed_rows
from testing.claims import ALIVE, BREAKS, CRASHES, MEANT, RAN, TRAPS, UNMET, WROTE, meant_of
from testing.held_uses import GIVEN_USES, USES
from testing.test_files import place_files, stamp
from testing.test_process import ended, environment, free_port, scripted, timed_start, waited

UNHEARD = 'the text of each wait that never came'


def ends_read(use, timeout, changes, mine, outputs, processor, rows):
    root, helper, mine[UNHEARD] = mine['root'], use.get('helper'), {}
    if helper:
        beside = timed_start(expanded(helper['run'], mine), root, timeout, environment(changes[0], mine), None,
                             processor)
        mine[UNHEARD]['helper'] = None if waited(beside, expand(helper['wait'], mine)) else expand(helper['wait'], mine)
    running = timed_start(expanded(use['run'], mine), root, timeout, environment(changes[1], mine), use, processor)
    mine[UNHEARD]['script'] = scripted(running, use.get('script', []), outputs, mine)
    answers = rows()
    ends = [ended(running, expand(use.get('stdin', ''), mine) if answers is None else answers, answers is not None)]
    ends += [ended(beside, expand(helper.get('stdin', ''), mine))] if helper else []
    mine[ALIVE] = [name for one in ([running, beside] if helper else [running]) for name in one['proc'].group.left]
    return ends


def unheard(given, texts):
    return next(('waits in its %s for "%s", and no line had that text' % (key, text) for key, text in texts.items()
                 if text is not None and key in given), None)


def tried(config, values, outputs, where, case, broken, counted=False, failing=None, part=False, order=None):
    use, seeds, uses = made_false(case) if broken else case, values.get('seeds'), values[GIVEN_USES]
    values, outputs = failing if failing and failing_places.changes_calls(use) else (values, outputs)
    folder = Path(values['out']) / 'cases' / where
    cleared(folder)
    folder.mkdir(parents=True, exist_ok=True)
    mine = dict(values, case=folder.as_posix())
    mine[MEANT] = meant_of(use, broken, order, mine)
    if seeds:
        mine['seeds'] = seeds
    if '{port}' in str(use):
        mine['port'] = free_port()
    plan, places = failing_places.plan_of(use) or False, Path(folder.as_posix() + '.places')
    cleared(places)
    counting = {'C23_WAITS': folder.as_posix() + '.waits', 'C23_PLACES': plan and places.as_posix(),
                USES: uses or False}
    counting.update({'C23_LEAKS': folder.as_posix() + '.leaks'} if counted else {})
    part = ''.join(' %s ' % name for name in use['fail_parts']) if 'fail_parts' in use else part
    mine[CRASHES], mine[BREAKS] = use.get('crash', False), use.get('breaks')
    mine[RAN] = [Path(expanded(one['run'], mine)[0]).name for one in (use, use.get('helper')) if one]
    linked = place_files(use, outputs, mine)
    parts = {'C23_FAIL': plan, 'C23_FAIL_PART': bool(plan or use.get('sweep')) and part}
    with contextlib.nullcontext() if broken is False else one_processor() as processor:
        ends = ends_read(use, config['test']['timeout'], (counting, {**counting, **parts}), mine, outputs, processor,
                       lambda: typed_rows(use, broken, order, mine) if order is not None else None)
    need_running()
    met = failing_places.met_of(places)
    given = case.get('false', case) if broken else case
    mine[UNMET] = failing_places.missed(given, met) or unheard(given, mine[UNHEARD])
    mine[TRAPS] = failing_places.trapped(use, met)
    mine[WROTE] = sorted(path.as_posix() for path, was in linked.items() if stamp(path) != was)
    return ends, [one.get('claims', {}) for one in (use, use.get('helper')) if one], mine


def run_copies(config, values, outputs, group, where, case, broken, count, counted, failing, order=None):
    wheres = [where] if count == 1 else ['%s/%d' % (where, one_copy) for one_copy in range(count)]
    with concurrent.futures.ThreadPoolExecutor(count) as pool:
        with time_limits.starting('a copy of a case'):
            runs = pool.map(lambda place, given: tried(config, given, outputs, place, case, broken, counted, failing,
                                                       part_of_group(config, group), order),
                            wheres, shares_of(values, count))
        return list(runs)
