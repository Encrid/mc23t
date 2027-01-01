# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""whole_ends: when a group is ended, no program of it still runs. If the system
does not end them, the run stops and names them.

The rule starts a program that starts drawn ones, and ends its group. A stand-in
takes the place of the call that ends programs, since the real one is late or
refuses only on a full machine.

WAYS     `real` is the call of the system. `late` ends the programs when the
         tools wait for that, and not before. `refused` gives an error, and
         `never` does nothing. `unstarted` refuses the start: only Windows starts a program in 2 steps.
         `between` starts a program when the tools have the list of the
         programs. On Linux, its parent then ends before the tools read about
         it.
ALONE    With another child in the group, the tools would look again.
KINDS    A child stays in the session of its parent, or has one of its own.
late_start
         What the start of `between` says: the number of its program, or the
         error. Windows must refuse it, since nobody waits for the end of a
         program that no list has. An end can be fast, so the rule asks for the
         start and not for the end. On Linux it starts, and must end.
FULL     The error if a job has as many programs as its limit allows. Each other
         error says nothing about the limit.
end_at_wait
         The stand-in of `late`. It keeps the order to end the programs, and
         gives it to the system when the tools ask the system to let them wait.
         A look with no time is no such call. So tools that do not wait leave
         each program, on each machine.
SHORT    The rule cannot wait for the whole limit of the tools, so `refused`
         and `never` have this one. The last end of a stand is a real one, so
         it has the whole limit again. It only cleans up, so it comes after the
         answer.
MOST     A stand-in that has no end after so many seconds hangs. It shows no
         claim about time, so it is far more than a slow machine needs. A child
         rests longer than that: one that ends by itself looks like an ended one.
STAND    The rule asks the system for each program itself. The tools could give
         a wrong answer. If the tools stop, it gives their reason and ends well.
"""
import json
import os
import subprocess
import sys

from projects.claims import Broken, claim

WINDOWS = sys.platform == 'win32'
SHORT, MOST, FULL = 2, 90, 1816
GONE, NAMED = 'a group that is ended has no program', 'the run names the programs that the system does not end'
WHY, STARTS = 'the run says why they still run', 'a program that the system does not start stops the run'
CLAIMS = (GONE, NAMED, WHY, *((STARTS,) if WINDOWS else ()))
WAYS = {'real': GONE, 'late': GONE, 'between': GONE, 'refused': NAMED, 'never': WHY,
        **({'unstarted': STARTS} if WINDOWS else {})}
KINDS = {'same': {}, 'own': {'creationflags': 0x208} if WINDOWS else {'start_new_session': True}}
ALONE = {} if WINDOWS else {'between': []}
WINDOW, LINUX = 'core/systems/windows.py', 'core/systems/posix.py'
TREE = 'core/process_tree.py'
FAULTS = {
    'an end does not wait': (WINDOW, 'most = 0 if error else', 'most = 0 if True else', GONE) if WINDOWS else (
        LINUX, 'if not look.found and not look.unsure and look.blank <= before:', 'if True:', GONE),
    'a program starts between the look and the end': (WINDOW, 'active=0', 'active=900', GONE) if WINDOWS else (
        TREE, 'if self.own_children() != first:', 'if False:', GONE),
    'a refused end is silent': (
        WINDOW, "error = 'TerminateJobObject: error %d' % ctypes.get_last_error()", "error = ''", WHY) if WINDOWS
    else (LINUX, 'return [str(refused)]', 'return []', WHY),
    'a program that stays has no name': ('core/process_groups.py', "', '.join(names)", "len(names)", NAMED),
    'a program that stays does not stop the run': (
        'core/process_groups.py', '    if names or error:\n', '    if error:\n', NAMED)}
FAULTS_OF = {'Windows': {'a refused start waits for the limit': (
    WINDOW, '    if status:\n', '    if False:\n', STARTS)}}
RESTS = 'import os, time; %%sprint(os.getpid(), flush=True); time.sleep(%d)' % (MOST + 30)
TEXTS = {'same': RESTS % '', 'own': RESTS % '', 'large': RESTS % "room = b'1' * (300 << 20); "}
CHILD = '''import json, os, subprocess, sys
kinds, way, texts, options = json.loads(sys.argv[1])
for kind in kinds:
    subprocess.Popen(
        [sys.executable, '-c', texts[kind]], stdin=subprocess.DEVNULL, stdout=sys.stdout, **options[kind])
for line in sys.stdin:
    try:
        subprocess.Popen(
            [sys.executable, '-c', texts['large']], stdin=subprocess.DEVNULL, stdout=sys.stdout, **options['own'])
    except OSError as error:
        print('refused', getattr(error, 'winerror', error), flush=True)
    if sys.platform != 'win32':
        break
'''
BASE = '''import contextlib, ctypes, json, os, select, subprocess, sys, threading, time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from core import process_groups, process_tree
from core.machine import SYSTEM

child, given = sys.argv[2], sys.argv[3]
kinds, way, *more = json.loads(given)
windows = sys.platform == 'win32'


def runs(pid):
    if not windows:
        try:
            said = Path('/proc/%d/stat' % pid).read_text().rpartition(')')[2].split()
            return said[0] not in 'ZX' or int(said[17]) > 1
        except OSError:
            return False
    k = ctypes.WinDLL('kernel32')
    k.OpenProcess.restype, k.WaitForSingleObject.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_uint32]
    handle = k.OpenProcess(0x100000, 0, pid)
    return bool(handle) and k.WaitForSingleObject(handle, 0) != 0


class Calls:
    def __init__(self, real, **acts):
        self.real = real
        self.__dict__.update(acts)

    def __getattr__(self, name):
        return getattr(self.real, name)


kept = []


def keeps(real):
    def act(*given):
        kept.append((real, given))
        return 1
    return act


def waits(real):
    def act(*given):
        while given[-1] and kept:
            end, words = kept.pop()
            with contextlib.suppress(ProcessLookupError):
                end(*words)
        return real(*given)
    return act


def end_at_wait():
    if windows:
        k = SYSTEM._job_calls
        SYSTEM._job_calls = lambda: Calls(
            k(), TerminateJobObject=keeps(k().TerminateJobObject),
            WaitForSingleObject=waits(k().WaitForSingleObject))
    else:
        os.killpg, SYSTEM.time = keeps(os.killpg), Calls(time, sleep=waits(time.sleep))


'''
STAND = BASE + '''short, late = int(sys.argv[4]), []


def stand_in(real):
    def act(*given):
        if way == 'refused' and windows:
            ctypes.set_last_error(5)
        elif way == 'refused':
            raise PermissionError(1, 'Operation not permitted')
        return int(way != 'refused')
    return act


def and_then(real):
    def act(*given):
        done = real(*given)
        if len(pids) == count:
            started.stdin.write(b'1\\n')
            started.stdin.flush()
            answer = started.stdout.readline().decode().strip()
            late.append([bool(done), answer])
            pids.append(int(answer) if answer.isdigit() else 0)
            if not windows:
                os.waitid(os.P_PID, started.pid, os.WEXITED | os.WNOWAIT)
        return done
    return act


calls, flags = SYSTEM._job_calls if windows else None, SYSTEM._flag_calls if windows else None
kill = '' if windows else os.killpg
if way == 'unstarted':
    SYSTEM._flag_calls = lambda: Calls(flags(), NtResumeProcess=lambda handle: 0xC0000022)
try:
    started = process_groups.Program(
        [sys.executable, '-c', child, given], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL)
except SystemExit as error:
    print(json.dumps(str(error)), flush=True)
    os._exit(0)
if way == 'unstarted':
    started.kill()
    print(json.dumps('no error stops the start'), flush=True)
    os._exit(0)
pids = [started.pid] + [int(started.stdout.readline()) for _ in kinds]
count = len(pids)
if way == 'between' and windows:
    SYSTEM._job_calls = lambda: Calls(
        calls(), QueryInformationJobObject=and_then(calls().QueryInformationJobObject))
elif way == 'between':
    process_tree.children_of = and_then(process_tree.children_of)
elif way == 'late':
    end_at_wait()
elif way in ('refused', 'never') and windows:
    SYSTEM._job_calls = lambda: Calls(calls(), TerminateJobObject=stand_in(calls().TerminateJobObject))
elif way in ('refused', 'never'):
    os.killpg = stand_in(kill)
whole = process_groups.LAST
if way in ('refused', 'never'):
    process_groups.LAST = short
said, begun = '', time.monotonic()
try:
    started.kill()
except SystemExit as error:
    said = str(error)
took, left = time.monotonic() - begun, [pid for pid in pids if runs(pid)]
print(json.dumps([said, took, len(left), len(pids), late]), flush=True)
SYSTEM._job_calls, os.killpg, process_groups.LAST, SYSTEM.time = calls, kill, whole, time
with contextlib.suppress(SystemExit):
    started.kill()
'''


def ended(world, way, kinds):
    try:
        return json.loads(world.tools.stand(
            STAND, world.tools.home / 'src' / 'code', CHILD, json.dumps([kinds, way, TEXTS, KINDS]), SHORT,
            timeout=MOST, env={**os.environ, 'MC23T_MACHINE': str(world.place)}).stdout)
    except subprocess.TimeoutExpired:
        raise Broken('%s: %s: no end after %d s' % (WAYS[way], way, MOST)) from None


def late_start(late):
    claim(len(late) == 1 and late[0][0], '%s: between: the tools made no look: %s' % (GONE, late))
    [[_, answer]] = late
    claim(answer, '%s: between: the start after the look gives no answer' % GONE)
    claim(answer == 'refused %d' % FULL if WINDOWS else answer.isdigit(),
          '%s: between: the start after the look says: %s' % (GONE, answer))


def judged(way, answer):
    if way == 'unstarted':
        return claim('NtResumeProcess gives 0xc0000022' in answer, '%s: %s' % (STARTS, answer))
    claim(isinstance(answer, list), '%s: %s: the tools do not start the program: %s' % (WAYS[way], way, answer))
    said, took, left, count, late = answer
    if way == 'between':
        late_start(late)
    if way not in ('refused', 'never'):
        return claim(
            not left and not said, '%s: %s: %d of %d still run when the tools go on: %s' % (
                GONE, way, left, count, said))
    claim(said.count('python') >= count, '%s: %s, %d programs: %s' % (NAMED, way, count, said))
    refused = 'error 5' if WINDOWS else 'Operation not permitted'
    why = '%d seconds were not enough' % SHORT if way == 'never' else refused
    return claim(
        why in said and (way != 'never' or took > SHORT / 2), '%s: %s after %.2f s: %s' % (WHY, way, took, said))


def holds(draw, world):
    world.place.mkdir(parents=True, exist_ok=True)
    found = []
    for way in WAYS:
        kinds = [draw.pick(('same', 'own')) for _ in range(1 + draw.below(3))]
        kinds = ALONE.get(way, kinds)
        found.append((way, kinds))
        if world.aimed in ('', NAMED, WHY, WAYS[way]):
            judged(way, ended(world, way, kinds))
    return repr(found)
