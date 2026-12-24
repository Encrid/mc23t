# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
CUTS = {'no-notify': ('            self.gate.notify()\n', ''),
        'no-cancel': ('WATCH.limits = [one for one in WATCH.limits if one is not self]', 'pass'),
        'early': ('if first and first.end <= now:', 'if first and first.end <= now + 30:'),
        'twice': ('                    limit.cancel()\n', ''),
        'no-order': ('min(self.limits, key=lambda one: one.end, default=None)',
                     'min(self.limits, key=lambda one: (one.end > now, one.program), default=None)')}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


class Gate(threading.Condition):
    def __init__(self):
        super().__init__()
        self.idle = threading.Event()

    def wait(self, timeout=None):
        self.idle.set()
        super().wait(timeout)
        self.idle.clear()


def seed_faults(space, draw, reach):
    gate, ended, called, faults = threading.Event(), threading.Event(), [], []

    def call(name):
        if ended.is_set():
            raise SystemExit
        called.append(name)
    clock, limit = [0.0], 1 if space['CUT'] else 20
    space['time'] = types.SimpleNamespace(monotonic=lambda: clock[0])
    watcher = space['WATCH'] = space['Watcher']()
    watcher.gate, watcher.over = Gate(), lambda why: None
    limits = [(1000.0, 'far')] + [((1 + next(draw) % 20) / 2.0, at) for at in range(4 + next(draw) % 8)]
    made = {name: watcher.add(space['Limit'](end, lambda name=name: call(name), True)) for end, name in limits}
    cancelled = {name for _, name in limits[1:] if next(draw) % 3 == 0}
    digests.seen(limits, cancelled)
    for name in cancelled:
        made[name].cancel()
    kept = [(end, name) for end, name in limits[1:] if name not in cancelled]
    for step in (5.0, 11.0):
        watcher.gate.idle.wait(limit)
        clock[0] = step
        last = watcher.add(space['Limit'](0, gate.set, True))
        if not gate.wait(limit):
            faults.append('a new limit that is past is not called while a later one waits')
        gate.clear()
        last.cancel()
        want = sorted(end for end, _ in kept if end <= step)
        ends = dict((name, end) for end, name in limits)
        got = digests.gave([ends[name] for name in list(called)])
        faults += ['at %s it called %s, not %s' % (step, got[:12], want)] if got != want else []
        reach['due'] += len(want)
        reach['waiting'] += sum(end > step for end, _ in kept)
    ended.set()
    reach['cancelled'] += len(cancelled)
    return faults


def checked(space, seeds):
    reach, failed = dict.fromkeys(('due', 'waiting', 'cancelled'), 0), 0
    given = []
    for seed in seeds:
        lines = seed_faults(space, drawn(seed), reach)
        given.append(digests.taken())
        failed += 1 if lines else 0
        for line in lines[:2]:
            print('seed %d: the limits: %s' % (seed, line))
        if lines and space['CUT']:
            break
    for name, count in reach.items():
        print('the reach of %s: %d' % (name, count))
    print(digests.line_of(given))
    print('the limits: %d seeds, %d fail' % (len(seeds), failed))


def main():
    path = Path(sys.argv[1]) / '.toolchain' / 'tools' / 'watch.py'
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    source = path.read_text(encoding='utf-8')
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        if mode in CUTS:
            old, new = CUTS[mode]
            if text.count(old) != 1:
                print('the cut %s finds no text of watch.py to change' % mode)
            text = text.replace(old, new)
        space = {'__name__': 'watch', 'CUT': mode in CUTS}
        exec(compile(text, str(path), 'exec'), space)
        checked(space, seeds)
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded()
    main()
