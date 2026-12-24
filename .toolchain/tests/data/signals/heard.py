# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import ctypes
import io
import os
import queue
import signal
import sys
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard
import rules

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
KINDS, LINES = ('told', 'silent', 'second', 'ignores', 'ended'), {'told': (1, 2), 'second': (1,)}
SENT = 'def sent(proc, name):\n'
WAIT = 'if not self.k.WaitForSingleObject(self.process, 50):'
CUTS = {'ended-stops': (WAIT, 'if False:'),
        'unsaid': ("return print('the command ended before its %s: error %d' % (name, error), flush=True)",
                   'return None'),
        'one-try': ('in range(TRIES):', 'in range(1):'),
        'failure-dropped': ("die('GenerateConsoleCtrlEvent failed: error %d' % error)", 'return None'),
        'kept-alive': ('        self.kill()\n', ''),
        'deaf-start': ('        k.SetConsoleCtrlHandler(None, False)\n', ''),
        'dropped': (SENT, SENT + '    return\n'),
        'repeated': (SENT, SENT + '    once(proc, name)\n    threading.Event().wait(0.1)\n    once(proc, name)\n\n\n'
                     'def once(proc, name):\n'),
        'spread': (SENT, 'SEEN = []\n\n\n' + SENT + '    SEEN.append(proc)\n    for one in SEEN[-2:]:\n'
                   '        once(one, name)\n\n\ndef once(proc, name):\n'),
        'by-character': ('        if name not in EVENTS:\n',
                         "        if name == 'interrupt':\n            return self.tty.write(b'\\x03')\n"
                         '        if name not in EVENTS:\n')}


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
            if told(signals, program) != (kind == 'ended' and os.name == 'nt'):
                return ['the program %d, %s: the tool does not tell a lost interrupt' % (at, kind)]
            given[at] += 1
            found, want = digests.gave(program.reaches(wanted(kind, given[at]))), wanted(kind, given[at])
            if found != want:
                return ['the program %d, %s, after %d interrupts gives %s, not %s' % (at, kind, given[at], found, want)]
        return settled(programs, given)
    except SystemExit as stop:
        return ['the tool stops: %s' % stop]
    finally:
        for _, program in programs:
            program.proc.kill()
            program.proc.wait()


def told(signals, program):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        signals.sent(program.proc, 'interrupt')
    return said.getvalue().startswith('the command ended before its interrupt: error ')


def broken(signals, folder, failures):
    right, tries, stopped, most = signals.Console.event, [], False, signals.TRIES
    program = Heard(signals, 'told', folder, 5)
    # Only a helper that never works uses each try.
    signals.TRIES = 3 if failures > 9 else most
    signals.Console.event = lambda self, name: tries.append(1) or (5 if len(tries) <= failures else right(self, name))
    try:
        if program.until('ready', 60) != 'ready':
            return ['the program told does not start']
        try:
            signals.sent(program.proc, 'interrupt')
        except SystemExit as stop:
            stopped = 'GenerateConsoleCtrlEvent failed: error 5' in str(stop)
        found, want = program.count(), 'the end' if failures > 9 else 'count 1'
        if found != want:
            found = program.reaches(want)
        return [] if found == want and stopped == (failures > 9) else [
            'after %d failures of the helper the program gives %s, and the tool stops: %s' % (failures, found, stopped)]
    finally:
        signals.Console.event, signals.TRIES = right, most
        program.proc.kill()
        program.proc.wait()


def programs_of(draw):
    kinds = mixed(draw, [*KINDS, rules.pick(draw, KINDS[:3])])
    made = [(kind, 1 + next(draw) % 2) for kind in kinds]
    return made, mixed(draw, [at for at, (_, sends) in enumerate(made) for _ in range(sends)])


def mixed(draw, items):
    return [item for _, item in sorted([(next(draw), item) for item in items])]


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


def answer(root, folder, seeds, mode):
    signals, failed, sent, given, lines = tool(root / '.toolchain' / 'tools', mode), 0, 0, [], []
    for seed in seeds:
        draw = rules.drawn(seed)
        made, order = programs_of(draw)
        digests.seen(made, order)
        if os.name == 'nt':
            ctypes.WinDLL('kernel32').SetConsoleCtrlHandler(None, True)
        faults = counted(signals, made, order, folder, 2 if mode in CUTS else 20)
        for failures in (1 + next(draw) % 2, 1 << 20) if os.name == 'nt' else ():
            faults = faults + broken(signals, folder, failures)
        given.append(digests.taken())
        sent, failed = sent + len(order), failed + bool(faults)
        lines += ['seed %d: %s' % (seed, fault) for fault in faults]
    return lines + [digests.line_of(given), 'the interrupts: %d sent, each one heard 1 time: %s' % (
        sent, 'no' if failed else 'yes')]


def main():
    root, folder, answers, mine = Path(sys.argv[1]), Path(sys.argv[3]), {}, []
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    sys.path.insert(0, str(root / '.toolchain' / 'tools'))
    signal.signal(signal.SIGINT, lambda *_: mine.append(1))
    for row, line in enumerate(sys.stdin, 1):
        mode = line.strip()
        print('row %d:' % row, flush=True)
        answers[mode] = answers.get(mode) or answer(root, folder, seeds, mode)
        print('\n'.join(answers[mode]))
        print('the interrupts that the rule itself hears: %d' % len(mine))
        print('row %d done' % row, flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
