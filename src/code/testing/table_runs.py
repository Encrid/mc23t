# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""table_runs runs a table of cases in 1 process, and gives each row a verdict.

raced      Runs copies of the table at the same time. A row must pass in each.
ran_once   Equal true rows run 1 time in a world. A true row that met each
           false row in earlier worlds does not run again. The false rows come
           first, so each true row comes after them.
worlds_of  With --break, each run makes some rows false. A true row must stay
           true beside them.
culprit    Finds the false row that took the answer of a true one, with half of
           the rows each time.
tabled     Runs a good table again in the reverse order. A row that needs an
           earlier one fails then.
"""
from testing.case_runs import run_copies
from testing.cases import masks_of
from testing.claims import (LOST, MUST, NONE, SELF, UNVARIED, answered, inputs_differ, owned,
                            said_by_all, table_verdicts)
from testing.test_lanes import IN_TURN, spread


def raced(config, values, outputs, group, where, case, broken, count, counted, failing, order):
    runs = run_copies(config, values, outputs, group, where, case, broken, count, counted, failing, order)
    founds = [answered(config, group, broken, run, case['rows'], order) for run in runs]
    alike = [at for at, row in enumerate(case['rows'])
             if all(found[at][0] for found, _ in founds) and not inputs_differ(runs[0], row['claims'])]
    founds = [([(False, UNVARIED) if at in alike else (ok, how) for at, (ok, how) in enumerate(found)], tail)
              for found, tail in founds]
    failed = [run for run, (found, _) in zip(runs, founds) if not all(ok for ok, _ in found)]
    tail = next((tail for _, tail in founds if tail), [])
    ends = said_by_all([ends for ends, *_ in failed or runs])
    return table_verdicts([found for found, _ in founds], count), ends, tail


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


def with_killed(found, shown, kept):
    killed = [(how, ends) for verdicts, ends, _ in kept.values() for _, how in verdicts if how.startswith(NONE)]
    if not killed:
        return found, shown or next(iter(kept.values()))[1]
    return [(False, killed[0][0]) if ok else (ok, how) for ok, how in found], shown or killed[0][1]


def same_input(row):
    return repr((row['in'], row['claims']))


def spared_of(rows, flipped, met):
    trues = {at: same_input(row) for at, row in enumerate(rows) if at not in flipped}
    needed = {given for given in trues.values() if any((one, given) not in met for one in flipped)}
    met.update((one, given) for one in flipped for given in needed)
    return frozenset(at for at, given in trues.items() if given not in needed)


def ran_once(run, rows, flipped, spared):
    first = {}
    twins = [at if at in flipped else first.setdefault(same_input(row), at) for at, row in enumerate(rows)]
    taken = sorted(flipped) + sorted(set(twins) - flipped - spared)
    found, ends, tail = run([rows[at] for at in taken], frozenset(range(len(flipped))))
    return ([(True, 'ran in another world') if at in spared else found[taken.index(at)] for at in twins], ends,
            [(line, frozenset(taken[at] for at in named)) for line, named in tail])


def masked(config, values, outputs, group, where, case, copies, counted, failing):
    rows, kept, met = case['rows'], {}, set()
    first = [(flipped, spared_of(rows, flipped, met))
             for flipped in dict.fromkeys(worlds_of(len(rows), masks_of()))]

    def run(flipped, spared, at):
        return ran_once(lambda mine, false: raced(
            config, values, outputs, group, '%s/world_%d' % (where, at), dict(case, rows=mine), false, copies, counted,
            failing, list(range(len(mine)))), rows, flipped, spared)

    def world(flipped, spared=frozenset()):
        if (flipped, spared) not in kept:
            kept[flipped, spared] = run(flipped, spared, len(kept))
        return kept[flipped, spared]

    kept.update(zip(first, spread(lambda at: run(*first[at], at), len(first), values[IN_TURN], copies)))
    found, shown = [(True, MUST)] * len(rows), None
    for flipped, spared in first:
        verdicts, ends, tail = world(flipped, spared)
        lost = [at for at, (ok, how) in enumerate(verdicts) if not ok and at not in flipped and how.startswith(LOST)]
        guilty = culprit(world, losing(lost[0]), flipped) if lost else None
        for at, (ok, how) in enumerate(verdicts):
            if found[at][0] and ok and at in flipped:
                found[at] = (ok, how)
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
    if broken:
        return masked(config, values, outputs, group, where, case, copies, counted, failing)
    found, ends, _ = raced(config, values, outputs, group, where, case, broken, copies, counted, failing, forward)
    if broken or counted or len(forward) < 2 or case.get('apart') or not all(ok for ok, _ in found):
        return found, ends
    back, again, _ = raced(config, values, outputs, group, where + '/reverse', case, broken, 1, counted, failing,
                        forward[::-1])
    if all(ok for ok, _ in back):
        return found, ends
    return [(ok, how if ok else how + ' in the reverse order') for ok, how in back], again
