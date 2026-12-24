# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
import os
import queue
import random
import signal
import sys
import threading
import time
import types
from pathlib import Path

PROGRAM = '''
import ctypes, os, signal, sys
kind, count = sys.argv[1], [0]


def heard(*_):
    count[0] += 1
    if kind == 'told' or kind == 'second' and count[0] == 1:
        os.write(1, b'heard %d\\n' % count[0])
    if kind == 'second' and count[0] == 2:
        os._exit(9)
    return True


if os.name == 'nt':
    kernel = ctypes.WinDLL('kernel32')
    handler = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)(heard)
    kernel.SetConsoleCtrlHandler(None if kind == 'ignores' else handler, True)
else:
    signal.signal(signal.SIGINT, signal.SIG_IGN if kind == 'ignores' else heard)
os.write(1, b'ready\\n')
if kind == 'ended':
    os._exit(0)
while sys.stdin.readline():
    os.write(1, b'count %d\\n' % count[0])
'''
KINDS, LINES = ('told', 'silent', 'second', 'ignores', 'ended'), {'told': (1, 2, 3), 'second': (1,)}
SENT = 'def sent(proc, name):\n'
CUTS = {'ended-stops': ('done.returncode and self.k.WaitForSingleObject(self.process, 5000)', 'done.returncode'),
        'dropped': (SENT, SENT + '    return\n'),
        'repeated': (SENT, SENT + '    once(proc, name)\n    threading.Event().wait(0.1)\n    once(proc, name)\n\n\n'
                     'def once(proc, name):\n'),
        'spread': (SENT, 'SEEN = []\n\n\n' + SENT + '    SEEN.append(proc)\n    for one in SEEN[-2:]:\n'
                   '        once(one, name)\n\n\ndef once(proc, name):\n'),
        'by-character': ('        if name in EVENTS:\n',
                         "        if name == 'interrupt':\n            self.tty.write(b'\\x03')\n"
                         '        elif name in EVENTS:\n')}


class Heard:
    def __init__(self, signals, kind, folder, limit):
        env = {name: value for name, value in os.environ.items() if name.upper() != 'PYTHONUNBUFFERED'}
        self.proc = signals.started([sys.executable, '-c', PROGRAM, kind], folder, env,
                                    {'script': [{'signal': 'interrupt'}]})
        self.lines, self.said, self.limit = queue.Queue(), [], limit
        if os.name == 'nt':
            self.tty, self.proc.tty = self.proc.tty, types.SimpleNamespace(write=lambda text: None)
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        for line in iter(self.proc.stdout.readline, b''):
            self.lines.put(line.decode().strip())
        self.lines.put(None)

    def until(self, word, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                line = self.lines.get(timeout=max(0.01, end - time.monotonic()))
            except queue.Empty:
                return None
            if line is None:
                self.lines.put(None)
                return 'the end'
            if line.startswith(word):
                return line
            self.said.append(line)
        return None

    def count(self):
        try:
            os.write(self.proc.stdin.fileno(), b'count\n')
        except OSError:
            pass
        return self.until('count ', self.limit)

    def reaches(self, want):
        end, found = time.monotonic() + self.limit, self.count()
        while found not in (want, 'the end') and time.monotonic() < end:
            time.sleep(0.02)
            found = self.count()
        return found


def wanted(kind, number):
    if kind == 'ended' or kind == 'second' and number == 2:
        return 'the end'
    return 'count %d' % (0 if kind == 'ignores' else number)


def settled(programs, given):
    time.sleep(0.3)
    faults = []
    for at, (kind, program) in enumerate(programs):
        found, want = program.count(), wanted(kind, given[at])
        lines = ['heard %d' % one for one in LINES.get(kind, ()) if one <= given[at]]
        if found != want or program.said != lines:
            faults.append('the program %d, %s, after %d interrupts gives %s and %r, not %s and %r' % (
                at, kind, given[at], found, program.said, want, lines))
    return faults


def counted(signals, made, order, folder, limit):
    programs, given = [], [0] * len(made)
    try:
        for kind, _ in made:
            programs.append((kind, Heard(signals, kind, folder, limit)))
        for kind, program in programs:
            if program.until('ready', 60) != 'ready' or kind == 'ended' and program.until('nothing', 60) != 'the end':
                return ['the program %s does not start' % kind]
        for at in order:
            kind, program = programs[at]
            signals.sent(program.proc, 'interrupt')
            given[at] += 1
            found, want = program.reaches(wanted(kind, given[at])), wanted(kind, given[at])
            if found != want:
                return ['the program %d, %s, after %d interrupts gives %s, not %s' % (at, kind, given[at], found, want)]
        return settled(programs, given)
    except SystemExit as stop:
        return ['the tool stops: %s' % stop]
    finally:
        for _, program in programs:
            program.proc.kill()
            program.proc.wait()


def drawn(seed):
    draw = random.Random(seed)
    kinds = list(KINDS) + [draw.choice(KINDS[:4]) for _ in range(3)]
    draw.shuffle(kinds)
    made = [(kind, draw.randint(1, 2 if kind == 'second' else 3)) for kind in kinds]
    order = [at for at, (_, sends) in enumerate(made) for _ in range(sends)]
    draw.shuffle(order)
    return made, order


def tool(tools, mode):
    path = tools / 'signals.py'
    text = path.read_text(encoding='utf-8')
    if mode in CUTS:
        if CUTS[mode][0] not in text:
            print('the cut finds no text of signals.py to change')
        text = text.replace(*CUTS[mode])
    module = types.ModuleType('signals')
    exec(compile(text, str(path), 'exec'), module.__dict__)
    return module


def main():
    root, folder = Path(sys.argv[1]), Path(sys.argv[3])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    sys.path.insert(0, str(root / '.toolchain' / 'tools'))
    mine = []
    signal.signal(signal.SIGINT, lambda *_: mine.append(1))
    for row, line in enumerate(sys.stdin, 1):
        mode, failed, sent, digests = line.strip(), 0, 0, []
        print('row %d:' % row, flush=True)
        tool_of = tool(root / '.toolchain' / 'tools', mode)
        for seed in seeds:
            made, order = drawn(seed)
            digests.append(hashlib.sha256(repr((made, order)).encode()).hexdigest()[:16])
            faults = counted(tool_of, made, order, folder, 2 if mode in CUTS else 20)
            sent += len(order)
            failed += bool(faults)
            for fault in faults:
                print('seed %d: %s' % (seed, fault))
        print('inputs: ' + ' '.join(digests))
        print('the interrupts: %d sent, each one heard 1 time: %s' % (sent, 'no' if failed else 'yes'))
        print('the interrupts that the rule itself hears: %d' % len(mine))
        print('row %d done' % row, flush=True)


if __name__ == '__main__':
    main()
