# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import collections
import concurrent.futures
import sys
import types
from pathlib import Path

MASK = (1 << 64) - 1
WORDS = ('Ada', 'Bob', 'Eve')
AGAIN = '    if broken or counted or len(forward) < 2%s or not all(ok for ok, _ in found):'
CUTS = {'serial': ('    if alone or count < 2:\n        return [task(at)', '    if True:\n        return [task(at)'),
        'no-alone': ('    if alone or count < 2:\n        return [task(at)',
                     '    if count < 2:\n        return [task(at)'),
        'no-cap': ('ThreadPoolExecutor(min(count, SLOTS[\'count\']))', 'ThreadPoolExecutor(count)'),
        'completed': ('            return list(pool.map(lambda at: slotted(free, task, at), range(count)))',
                      '            return [one.result() for one in concurrent.futures.as_completed(\n'
                      '                [pool.submit(slotted, free, task, at) for at in range(count)])]'),
        'one-folder': ("'%s/world_%d' % (where, at)", "'%s/world' % where"),
        'no-memo': ('        if flipped not in kept:\n            kept[flipped] = run(',
                    '        if True:\n            kept[flipped] = run('),
        'no-lend': ('    if free:\n        free.release()\n', ''),
        'no-slot': ('    with free:\n        return task(at)', '    if free:\n        return task(at)'),
        'ports': ('            port = 0 if port in PORTS else port', '            port = port'),
        'apart': (AGAIN % " or case.get('apart')", AGAIN % ''),
        'kept-once': (AGAIN % " or case.get('apart')",
                      AGAIN[:-1] % " or case.get('apart')" + " or len({row['in'] for row in case['rows']}) == 1:")}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def chance(draw, count):
    return next(draw) % count == 0


def reached(reach, kind):
    reach[kind] = reach.get(kind, 0) + 1


class Pool:
    def __init__(self, made, draw, workers):
        self.draw, self.waiting = draw, []
        made.append({'workers': workers, 'tasks': 0})
        self.mine = made[-1]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.ran(self.waiting)

    def submit(self, task, *args):
        future = concurrent.futures.Future()
        self.waiting.append((future, task, args))
        self.mine['tasks'] += 1
        return future

    def ran(self, jobs):
        jobs = list(jobs)
        done = []
        while jobs:
            future, task, args = jobs.pop(next(self.draw) % len(jobs))
            if (future, task, args) in self.waiting:
                self.waiting.remove((future, task, args))
                future.set_result(task(*args))
            done.append(future)
        return done

    def map(self, task, items):
        futures = [self.submit(task, item) for item in items]
        self.ran([job for job in self.waiting if job[0] in futures])
        return (future.result() for future in futures)

    def completed(self, futures):
        return self.ran([job for job in self.waiting if job[0] in futures])


class Slot:
    def __init__(self):
        self.level, self.low, self.taken = 0, 0, 0

    def acquire(self):
        self.level -= 1
        self.taken += 1
        self.low = min(self.low, self.level)

    def release(self):
        self.level += 1

    def __enter__(self):
        self.acquire()

    def __exit__(self, *_):
        self.release()


def pooled(space, draw):
    made, pools, draw = [], [], drawn(next(draw))

    def executor(workers):
        pools.append(Pool(made, draw, workers))
        return pools[-1]

    def completed(futures):
        return pools[-1].completed(list(futures))
    space['concurrent'] = types.SimpleNamespace(futures=types.SimpleNamespace(
        ThreadPoolExecutor=executor, as_completed=completed, Future=concurrent.futures.Future))
    return made


def model_worlds(space, rows, own, takes, first):
    def shows(at, flipped):
        return own[at] or any(at in takes[one] for one in flipped)

    def search(at, flipped):
        if own[at]:
            return space['SELF']
        while len(flipped) > 1:
            half = frozenset(sorted(flipped)[:len(flipped) // 2])
            flipped = half if shows(at, half) else flipped - half
        return min(flipped)

    found, shown = [(True, 'fails, as it must')] * len(rows), None
    for place, flipped in enumerate(first):
        lost = [at for at in range(len(rows)) if at not in flipped and shows(at, flipped)]
        guilty = search(lost[0], flipped) if lost else None
        for at in lost:
            if not found[at][0]:
                continue
            shown = place if shown is None else shown
            one = guilty if guilty != space['SELF'] and at in takes.get(guilty, ()) or own[at] else search(at, flipped)
            found[at] = (False, 'differs') if one == space['SELF'] else (
                False, 'loses its true lines in the world where the row "%s" runs its false input' % rows[one]['name'])
    return found, [(0, 'g/0/world_%d' % (shown or 0))]


def tried_worlds(space, draw, reach):
    count, masks, cap, alone = 1 + next(draw) % 12, 1 + next(draw) % 16, 1 + next(draw) % 6, chance(draw, 5)
    rows = [{'name': 'row %d' % at} for at in range(count)]
    own = [chance(draw, 9) for _ in range(count)]
    takes = {at: {other for other in range(count) if other != at and chance(draw, 6)} for at in range(count)}
    runs, made, slot = [], pooled(space, draw), Slot()

    def raced(config, values, outputs, group, where, case, broken, copies, counted, failing, order):
        runs.append((broken, where))
        return [(True, 'fails, as it must') if at in broken else (False, 'differs')
                if own[at] or any(at in takes[one] for one in broken) else (True, 'as written') for at in order], \
            [(0, where)], []
    space['raced'], space['SLOTS'] = raced, {'free': slot, 'count': cap}
    case = {'name': 't', 'rows': rows, 'alone': alone}
    got = space['masked']({'test': {'masks': masks}}, {}, {}, 'g', 'g/0', case, 1, False, None)
    first = list(dict.fromkeys(space['worlds_of'](count, masks)))
    want, faults, many = model_worlds(space, rows, own, takes, first), [], len(first) > 1 and not alone
    seen = collections.Counter(broken for broken, _ in runs)
    if got != want:
        faults.append('%d rows with %d masks give %r, not %r' % (count, masks, got, want))
    if any(number > 1 for number in seen.values()) or not set(first) <= set(seen):
        faults.append('%d rows with %d masks run the worlds %r' % (count, masks, sorted(map(sorted, seen.elements()))))
    if len({where for _, where in runs}) != len(runs):
        faults.append('%d worlds share %d folders' % (len(runs), len({where for _, where in runs})))
    pools = [(one['workers'], one['tasks']) for one in made]
    if pools != ([(min(len(first), cap), len(first))] if many else []):
        faults.append('%d worlds with %d slots, alone %s, make the pools %r' % (len(first), cap, alone, pools))
    if slot.low < 0 or slot.level != 0 or slot.taken != (len(first) + 1 if many else 0):
        faults.append('%d worlds leave the slots at %d, at least %d, taken %d times' % (
            len(first), slot.level, slot.low, slot.taken))
    reached(reach, 'alone' if alone else 'capped' if len(first) > cap else 'parallel' if many else 'one-world')
    if any(not ok and how.startswith('loses') for ok, how in want[0]):
        reached(reach, 'searched')
    return faults


def program(kind, lines):
    seen, said = set(), []
    for number, line in enumerate(lines, 1):
        word = 'first' if kind == 'counting' and number == 1 else line
        word += ' again' if kind == 'memo' and line in seen else ''
        seen.add(line)
        said += ['row %d:' % number, 'got %s' % word, 'row %d done' % number]
    return '\n'.join(said)


def tried_reverse(space, draw, reach):
    count, kind = 2 + next(draw) % 4, pick(draw, ('fresh', 'counting', 'memo'))
    kept, apart = chance(draw, 2), chance(draw, 3)
    ins = [WORDS[0]] * count if kept else [pick(draw, WORDS) for _ in range(count)]
    answers = program(kind, ins).split('\n')[1::3]
    rows = [{'name': 'row %d' % at, 'in': ins[at], 'false': 'x', 'claims': {'line': [answers[at]]}}
            for at in range(count)]
    starts = []

    def run_copies(config, values, outputs, group, where, case, broken, count, counted, failing, order):
        starts.append(list(order))
        mine = {'root': '.', space['MEANT']: {}, space['WROTE']: []}
        return [([(0, program(kind, [case['rows'][at]['in'] for at in order]))], [case['claims']], mine)] * count
    space['run_copies'] = run_copies
    back = program(kind, ins[::-1]).split('\n')[1::3][::-1]
    want = [(True, 'as written')] * count if back == answers or apart else [
        (True, 'as written') if back[at] == answers[at] else (False, 'differs in the reverse order')
        for at in range(count)]
    case = {'name': 't', 'rows': rows, 'claims': {'status': 0}} | ({'apart': True} if apart else {})
    found, _ = space['tabled']({'test': {'timeout': 60}}, {}, {}, 'g', 0, case, False, 1)
    faults = [] if found == want else ['%s rows %r of a %s program give %r, not %r' % (count, ins, kind, found, want)]
    if starts != [list(range(count))] + ([] if apart else [list(range(count))[::-1]]):
        faults.append('%d rows start the command in the orders %r' % (count, starts))
    reached(reach, 'apart' if apart else '%s-%s' % ('kept' if kept else 'mixed',
                                                  'shared' if back != answers else 'fresh'))
    return faults


def tried_ports(space, draw, reach):
    count, size, given = 2 + next(draw) % 12, 3 + next(draw) % 6, []
    draw = drawn(next(draw))

    def bound(kind, port):
        given.extend([] if port else [40000 + next(draw) % (count + size)])
        return port or given[-1]
    space['bound'], space['PORTS'] = bound, collections.deque(maxlen=256)
    ports = [space['free_port']() for _ in range(count)]
    if len(set(given)) < len(given):
        reached(reach, 'repeat')
    return [] if len(set(ports)) == count else ['%d calls give the ports %r' % (count, ports)]


RULES = {'the worlds': tried_worlds, 'the reverse order': tried_reverse, 'the ports': tried_ports}
FORCED = [(rule, seed) for rule in RULES for seed in range(301, 311)]


def safe(tried, space, draw, reach):
    kept = dict(space)
    try:
        return tried(space, draw, reach)
    except Exception as error:
        return ['a stop by %s: %s' % (type(error).__name__, error)]
    finally:
        space.update(kept)


def checked(space, seeds):
    reach, failed = {}, dict.fromkeys(RULES, 0)
    for seed in seeds:
        draw = drawn(seed)
        for rule, tried in RULES.items():
            lines = [line for _ in range(16) for line in safe(tried, space, draw, reach)]
            failed[rule] += 1 if lines else 0
            for line in lines:
                print('seed %d: %s: %s' % (seed, rule, line))
    lines = [line for rule, seed in FORCED for line in safe(RULES[rule], space, drawn(seed), {})]
    for line in lines:
        print('the forced tables: %s' % line)
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))
    print('the forced tables: %d, %d fail' % (len(FORCED), len(lines)))
    for rule, count in failed.items():
        print('%s: %d seeds, %d fail' % (rule, len(seeds), count))


def main():
    root = Path(sys.argv[1])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    tools = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools))
    sys.argv[0] = 'test.py'
    __import__('test')
    source = (tools / 'test.py').read_text(encoding='utf-8')
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        if mode in CUTS:
            old, new = CUTS[mode]
            if old not in text:
                print('the cut %s finds no text of test.py to change' % mode)
            text = text.replace(old, new)
        space = {'__name__': 'test', '__file__': str(tools / 'test.py')}
        exec(compile(text, str(tools / 'test.py'), 'exec'), space)
        checked(space, seeds)
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    main()
