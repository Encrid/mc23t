# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""whole_ends: when a group is ended, no program of it still runs. If the system
does not end them, the run stops and names them.

The rule starts a program that starts drawn ones, and ends its group. A stand-in
takes the place of the call that ends programs, since the real one is late or
refuses only on a full machine.

WAYS     `real` is the call of the system. `late` ends the programs after a
         moment. `refused` gives an error, and `never` does nothing. `unstarted`
         refuses the start: only Windows starts a program in 2 steps.
         `between` starts a large program when the tools have the list of the
         programs. On Linux, its parent then ends before the tools read about
         it. A `hopping` program starts a copy of itself and ends at
         once, with no pause: only Linux has a start that is so fast.
         The first thread of a `headless` program ends, and its parent too.
         Linux then shows it as a program that has ended.
ALONE    With another child in the group, the tools would look again.
KINDS    A child stays in the session of its parent, or has one of its own.
MOMENT   So long the stand-in waits. It is far more than the end of a program
         needs, and less than SHORT.
SHORT    The rule cannot wait for the whole limit of the tools, so `refused`
         and `never` have this one.
MOST     A stand-in that has no end after so many seconds hangs.
STAND    The rule asks the system for each program itself. The tools could give
         a wrong answer.
"""
import json
import os
import subprocess
import sys

from projects.claims import claim

WINDOWS = sys.platform == 'win32'
MOMENT, SHORT, MOST = 0.7, 2, 20
GONE, NAMED = 'a group that is ended has no program', 'the run names the programs that the system does not end'
WHY, STARTS = 'the run says why they still run', 'a program that the system does not start stops the run'
CLAIMS = (GONE, NAMED, WHY, *((STARTS,) if WINDOWS else ()))
WAYS = {'real': GONE, 'late': GONE, 'between': GONE, 'refused': NAMED, 'never': WHY,
        **({'unstarted': STARTS} if WINDOWS else {'hopping': GONE, 'headless': GONE})}
KINDS = {'same': {}, 'own': {'creationflags': 0x208} if WINDOWS else {'start_new_session': True}, 'headless': {}}
ALONE = {} if WINDOWS else {'headless': ['headless'], 'between': []}
WINDOW, LINUX = 'core/systems/windows.py', 'core/systems/posix.py'
FAULTS = {
    'an end does not wait': (WINDOW, 'most = 0 if error else', 'most = 0 if True else', GONE) if WINDOWS else (
        LINUX, 'if not names and missed <= before:', 'if True:', GONE),
    'a program starts between the look and the end': (WINDOW, 'active=0', 'active=900', GONE) if WINDOWS else (
        LINUX, 'if not names and missed <= before:', 'if not names:', GONE),
    **({} if WINDOWS else {'a program with no first thread has ended': (
        LINUX, "if state in 'ZX' and int(said[THREADS]) < 2:", "if state in 'ZX':", GONE)}),
    'a refused end is silent': (
        WINDOW, "error = 'TerminateJobObject: error %d' % ctypes.get_last_error()", "error = ''", WHY) if WINDOWS
    else (LINUX, 'return str(refused)', "return ''", WHY),
    'a program that stays has no name': ('core/process_groups.py', "', '.join(names)", "len(names)", NAMED),
    'a program that stays does not stop the run': (
        'core/process_groups.py', '        if names or error:\n', '        if error:\n', NAMED),
    **({'a refused start waits for the limit': (
        WINDOW, '    if status:\n', '    if False:\n', STARTS)} if WINDOWS else {})}
HOPS = '''import os, sys
print(0, flush=True)
while os.fork() == 0:
    os.setsid()
os._exit(0)
'''
HEADLESS = '''import ctypes, os, threading, time
def rests():
    while open('/proc/self/stat').read().rpartition(')')[2].split()[0] != 'Z':
        time.sleep(0.001)
    print(os.getpid(), flush=True)
    time.sleep(60)
threading.Thread(target=rests).start()
ctypes.CDLL(None).pthread_exit(None)
'''
RESTS = 'import os, time; %sprint(os.getpid(), flush=True); time.sleep(60)'
TEXTS = {'same': RESTS % '', 'own': RESTS % '', 'headless': HEADLESS, 'hopping': HOPS,
         'large': RESTS % "room = b'1' * (300 << 20); "}
CHILD = '''import json, os, subprocess, sys
kinds, way, texts, options = json.loads(sys.argv[1])
for kind in kinds:
    subprocess.Popen(
        [sys.executable, '-c', texts[kind]], stdin=subprocess.DEVNULL, stdout=sys.stdout, **options[kind])
if way == 'hopping':
    os.execv(sys.executable, [sys.executable, '-S', '-c', texts['hopping']])
for line in sys.stdin if way != 'headless' else ():
    try:
        subprocess.Popen(
            [sys.executable, '-c', texts['large']], stdin=subprocess.DEVNULL, stdout=sys.stdout, **options['own'])
    except OSError:
        print(0, flush=True)
    if sys.platform != 'win32':
        break
'''
STAND = '''import ctypes, json, os, select, subprocess, sys, threading, time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from core import process_groups
from core.machine import SYSTEM

moment, short, child, given = float(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
kinds, way, *_ = json.loads(given)
windows = sys.platform == 'win32'


class Calls:
    def __init__(self, real, name, act):
        self.real = real
        setattr(self, name, act)

    def __getattr__(self, name):
        return getattr(self.real, name)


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


def stand_in(real):
    def act(*given):
        if way == 'late':
            threading.Timer(moment, lambda: real(*given)).start()
        if way == 'refused' and windows:
            ctypes.set_last_error(5)
        elif way == 'refused':
            raise PermissionError(1, 'Operation not permitted')
        return int(way != 'refused')
    return act


def and_then(real):
    def act(*given):
        done = real(*given) if windows else list(real(*given))
        if len(pids) == count:
            started.stdin.write(b'1\\n')
            started.stdin.flush()
            pids.append(int(started.stdout.readline()))
            if not windows:
                os.waitid(os.P_PID, started.pid, os.WEXITED | os.WNOWAIT)
        return done
    return act


calls, flags = SYSTEM._job_calls if windows else None, SYSTEM._flag_calls if windows else None
kill = '' if windows else os.killpg
if way == 'unstarted':
    SYSTEM._flag_calls = lambda: Calls(flags(), 'NtResumeProcess', lambda handle: 0xC0000022)
started = process_groups.Program(
    [sys.executable, '-c', child, given], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    stderr=subprocess.DEVNULL)
pids = [started.pid] + [int(started.stdout.readline()) for _ in kinds]
count = len(pids)
if way == 'hopping':
    started.stdout.readline()
    time.sleep(0.03)
if way == 'headless':
    os.waitid(os.P_PID, started.pid, os.WEXITED | os.WNOWAIT)
if way == 'between' and windows:
    asks = 'QueryInformationJobObject'
    SYSTEM._job_calls = lambda: Calls(calls(), asks, and_then(getattr(calls(), asks)))
elif way == 'between':
    Path.glob = and_then(Path.glob)
elif way in ('late', 'refused', 'never') and windows:
    ends = 'TerminateJobObject'
    SYSTEM._job_calls = lambda: Calls(calls(), ends, stand_in(getattr(calls(), ends)))
elif way in ('late', 'refused', 'never'):
    os.killpg = stand_in(kill)
if way in ('refused', 'never'):
    process_groups.LAST = short
said, begun = '', time.monotonic()
try:
    started.kill()
except SystemExit as error:
    said = str(error)
took, left = time.monotonic() - begun, [pid for pid in pids if runs(pid)]
if way == 'hopping' and not select.select([started.stdout], [], [], short)[0]:
    left = ['one that hops']
SYSTEM._job_calls, os.killpg = calls, kill
started.kill()
print(json.dumps([said, took, len(left), len(pids)]))
'''


def ended(world, way, kinds):
    try:
        return subprocess.run(
            [sys.executable, '-c', STAND, str(world.tools.home / 'src' / 'code'), str(MOMENT), str(SHORT), CHILD,
             json.dumps([kinds, way, TEXTS, KINDS])], capture_output=True, encoding='utf-8', timeout=MOST,
            env={**os.environ, 'MC23T_MACHINE': str(world.place)})
    except subprocess.TimeoutExpired:
        return claim(False, '%s: %s: no end after %d s' % (WAYS[way], way, MOST))


def judged(way, done):
    text = done.stderr[-900:]
    if way == 'unstarted':
        return claim(done.returncode == 1 and 'NtResumeProcess gives 0xc0000022' in text, '%s: %s' % (STARTS, text))
    claim(done.returncode == 0, '%s: %s: %s' % (WAYS[way], way, text))
    said, took, left, count = json.loads(done.stdout)
    if way not in ('refused', 'never'):
        return claim(
            not left and not said and (way != 'late' or took > MOMENT / 2),
            '%s: %s: %d of %d still run after %.2f s: %s' % (GONE, way, left, count, took, said))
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
