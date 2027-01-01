# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""found_programs: the end of a group finds each program of it, and touches no
other one. A program can leave its parent, its session and its environment.

The rule starts 2 groups and 1 program with no group, and ends 1 group. That
program holds nothing of the stand and ends with it. So a stand that stops with
an error gives its text at once.

WAYS     In `orphans`, the first program of each group ends before its children.
         The rest are for Linux. A `hopping` program starts a copy of itself
         with a session of its own, and ends at once. The first thread of a
         `headless` program ends, and Linux then shows it as a program that has
         ended. A `clean` program has an empty environment and a session of its
         own. A `nested` one is in 1 more group, as a tool that a case starts
         gives it. In `strangers`, 200 programs a second start and end that no tool
         started.
CLEAN    Nothing tells the group of such a program. So no end of a group takes
         it, and the end of the run ends it and gives its command.
STARTS   3 threads start COUNT short programs each. So groups end while other
         ones start. A program that starts has no environment for a moment. 1
         thread more starts and ends threads, since Linux keeps the children of
         a tool in lists of its threads. Before them, 1 group is at its start,
         and a program with no environment stands for the one that it starts.
         Another group ends then, so that moment comes in each run.
read_late
         A thread of the tool ends after the tools have the list of its threads,
         and before they read about it. Linux has no file of that thread then.
         A stand-in for the list makes this moment 1 time, and waits until Linux
         does not name the thread any more. The tools must look again. If that
         read stops a thread, the other parts of this stand do not start.
ENDS     On Windows, the tools get end_at_wait of whole_ends. So tools that do
         not wait for the end of the programs leave each of them.
READ     The tools must not even read about a stranger. Else 1 that hangs at its
         end, or many short ones, would hold up each end.
"""
import json
import os
import subprocess
import sys

from core.whole_ends import BASE, CHILD, KINDS, MOST, RESTS, WINDOWS
from projects.claims import Broken, claim
from projects.tools import need_ended

COUNT, PATIENCE = 200, 120
GONE, APART = 'an end finds each program of the group', 'an end leaves the programs of other groups alone'
STRANGE, ASKED = 'an end reads nothing about a stranger', 'no program that has ended waits for its status'
WAYS = {'orphans': ('same', 'own'), **({} if WINDOWS else {
    'hopping': ('hopping',), 'headless': ('headless',), 'clean': ('clean',), 'nested': ('nested',),
    'strangers': ('same', 'own')})}
LONE = 'the end of a run gives the command of each program that is in no group'
BEGUN = 'a program that has just started gives its own status, while other groups end'
WHOLE = 'no thread of a tool stops with an error, while other threads start and end'
CLAIMS = (GONE, APART, *(() if WINDOWS else (STRANGE, ASKED, LONE, BEGUN, WHOLE)))
WINDOW, LINUX = 'core/systems/windows.py', 'core/systems/posix.py'
TREE = 'core/process_tree.py'
FAULTS = {}
FAULTS_OF = {'Windows': {
    'an end does not wait': (WINDOW, 'most = 0 if error else', 'most = 0 if True else', GONE),
    'all groups are 1 group': (
        WINDOW, 'CreateJobObjectW(None, None)', "CreateJobObjectW(None, 'all%d' % os.getpid())", APART)}, 'Linux': {
    'a program counts only for the last group that it is in': (
        TREE, ".read_bytes().split(b'\\0')",
        ".read_bytes().replace(b'\\0MTC_GROUP_', b'\\0\\0MTC_GROUP_').split(b'\\0\\0')[-1].split(b'\\0')", GONE),
    'a program with no group has no mark': (TREE, "    os.environ[TOOL] = '1'\n", '', APART),
    'an orphan goes to the system': (TREE, 'prctl(ADOPT, 1,', 'prctl(ADOPT, 0,', GONE),
    'a program with no first thread has ended': (TREE, ' and int(said[THREADS]) < 2', '', GONE),
    'an end takes a program with a clean environment': (TREE, 'in given) else LONE', 'in given) else OURS', LONE),
    'the end of a run finds no program': (TREE, '            self.lone[one] = row\n', '            pass\n', LONE),
    'an end reads about the first program of the machine': (
        TREE, '        first = self.own_children()\n',
        '        first = self.own_children()\n        row_of(1)\n', STRANGE),
    'the end of the last known group takes the programs with no group': (
        TREE, '            self.lone[one] = row\n',
        '            self.lone[one] = row\n            if not self.groups or self.groups == {self.pid}:\n'
        '                self.act(one, row.leader)\n', BEGUN),
    'an end cannot read about a thread that has ended': (
        TREE, '        except LOST:\n            self.unsure.add(os.getpid())\n',
        '        except KeyError:\n            self.unsure.add(os.getpid())\n', WHOLE),
    'an end takes the orphans of each group': (TREE, 'return OTHERS if any(', 'return OURS if any(', APART),
    'nobody asks for the status of an orphan': (LINUX, 'return os.waitpid(one, os.WNOHANG)[0] == one', 'return True',
        ASKED)}}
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
    time.sleep(%d)
threading.Thread(target=rests).start()
ctypes.CDLL(None).pthread_exit(None)
''' % (MOST + 30)
LOAD = '''import os, time
begun, count = time.monotonic(), 0
while True:
    os.waitpid(os.posix_spawn('/bin/true', ['true'], {}, setsid=bool(count % 2)), 0)
    count += 1
    time.sleep(max(0, begun + count / 200 - time.monotonic()))
'''
NESTED = '''import os, sys
os.environ['MTC_GROUP_inner'] = '1'
os.execv(sys.executable, [sys.executable, '-c', %r])
''' % (RESTS % '')
OPTIONS = {
    **KINDS, 'headless': {}, 'hopping': {}, 'nested': KINDS['own'], 'clean': {'start_new_session': True, 'env': {}}}
TEXTS = {
    'nested': NESTED, 'headless': HEADLESS, 'hopping': HOPS, **{one: RESTS % '' for one in ('same', 'own', 'clean')}}
STAND = BASE + '''

def begun(kinds):
    program = process_groups.Program(
        [sys.executable, '-c', child, json.dumps([kinds, way, *more])], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL)
    pids = [int(program.stdout.readline()) for _ in kinds]
    program.stdin.close()
    while runs(program.pid):
        time.sleep(0.001)
    return program, pids


def below(top):
    found = [top]
    for one in found:
        found += [int(pid) for path in Path('/proc/%d/task' % one).glob('*/children')
                  for pid in path.read_text().split()]
    return found


first, mine = begun(kinds)
other, theirs = begun(['same', 'own'])
alone = subprocess.Popen([sys.executable, '-c', 'import sys; sys.stdin.read()'], stdin=subprocess.PIPE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **more[1]['own'])
read, known = [], [] if windows else below(os.getpid())
row_of = getattr(process_tree, 'row_of', None)
process_tree.row_of = lambda pid: read.append(pid) or row_of(pid)
if windows:
    end_at_wait()
time.sleep(0.03)
stays = []


def ended_by_tools(group):
    try:
        group.kill()
    except SystemExit as error:
        stays.append(str(error))


ended_by_tools(first)
alive = [pid for pid in theirs if runs(pid)]
ended_by_tools(other)
commands = process_groups.lone_ended(0)
alive += [alone.pid] if runs(alone.pid) else []
alone.kill()
alone.wait()
hops = way == 'hopping' and not select.select([first.stdout], [], [], 1)[0]
left = [pid for pid in [*mine, *theirs] if runs(pid)]
ended = [] if windows else [pid for pid in below(os.getpid())[1:] if pid not in (first.pid, other.pid)]
strange = [pid for pid in read if pid not in known] if way == 'strangers' else []
print(json.dumps([len(left) + hops, len(alive), len(strange), len(ended), commands, stays]), flush=True)
os._exit(0)
'''


STARTS = '''import json, os, subprocess, sys, threading, time
sys.path.insert(0, sys.argv[1])
from core import process_tree
from core.process_groups import Group, Program
statuses, wrong, errors, over = json.loads(sys.argv[2]), [], [], threading.Event()
threading.excepthook = lambda given: errors.append(repr(given.exc_value))


def works():
    for status in statuses:
        given = Program(['/bin/sh', '-c', 'exit %d' % status]).wait()
        wrong.extend([(status, given)] if given != status else [])


def at_start():
    group = Group()
    group.begin()
    fresh = subprocess.Popen(
        ['/bin/sh', '-c', 'read line; exit 7'], stdin=subprocess.PIPE, env={}, start_new_session=True)
    given = [Program(['/bin/true']).wait(), fresh.communicate() and fresh.returncode]
    group.close()
    wrong.extend([([0, 7], given)] if given != [0, 7] else [])


class Lists:
    def __init__(self):
        self.came = False

    def __getattr__(self, name):
        return getattr(os, name)

    def listdir(self, folder):
        if self.came or str(folder) != '/proc/%d/task' % os.getpid():
            return os.listdir(folder)
        self.came, go = True, threading.Event()
        short = threading.Thread(target=go.wait)
        short.start()
        names = os.listdir(folder)
        go.set()
        short.join()
        while str(short.native_id) in os.listdir(folder):
            time.sleep(0.001)
        return names


def read_late():
    process_tree.os = lists = Lists()
    try:
        given = Program(['/bin/sh', '-c', 'exit 7']).wait()
        wrong.extend([(7, given)] if given != 7 else [])
    except Exception as error:
        errors.append('a thread ended between the list and the read: %r' % error)
    process_tree.os = os
    errors.extend([] if lists.came else ['the tools made no list of their threads'])


def ends():
    while not over.is_set():
        one = threading.Thread(target=int)
        one.start()
        one.join()


read_late()
if errors:
    print(json.dumps([wrong, errors]), flush=True)
    os._exit(0)
threads, short = [threading.Thread(target=works) for _ in range(3)], threading.Thread(target=ends)
at_start()
for one in (short, *threads):
    one.start()
for one in threads:
    one.join()
over.set()
short.join()
print(json.dumps([wrong[:5], errors[:2]]))
'''


def many_starts(draw, world):
    statuses = [draw.below(100) for _ in range(COUNT)]
    done = world.tools.stand(STARTS, world.tools.home / 'src' / 'code', json.dumps(statuses), timeout=PATIENCE)
    wrong, errors = json.loads(done.stdout)
    claim(not errors, '%s: %s: %s' % (WHOLE, errors, done.stderr[-900:]))
    claim(not wrong, '%s: the status and what the tools gave: %s' % (BEGUN, wrong))
    return statuses


def answered(world, way, kinds):
    load = subprocess.Popen([sys.executable, '-c', LOAD]) if way == 'strangers' else None
    try:
        return json.loads(world.tools.stand(
            STAND, world.tools.home / 'src' / 'code', CHILD, json.dumps([kinds, way, TEXTS, OPTIONS]), timeout=MOST,
            env={**os.environ, 'MC23T_MACHINE': str(world.place)}).stdout)
    except subprocess.TimeoutExpired:
        raise Broken('%s: %s: no end after %d s' % (GONE, way, MOST)) from None
    finally:
        if load:
            load.kill()
            need_ended(load)


def holds(draw, world):
    world.place.mkdir(parents=True, exist_ok=True)
    found = []
    for way, kinds in WAYS.items():
        kinds = [draw.pick(kinds) for _ in range(1 + draw.below(2))]
        found.append((way, kinds))
        left, alive, strange, ended, commands, stays = answered(world, way, kinds)
        claim(alive == 3, '%s: %s, %s: %d of 3 still run' % (APART, way, kinds, alive))
        lone = kinds.count('clean')
        claim(len(commands) == lone and all('time.sleep' in one for one in commands), '%s: %s, %s: %s' % (
            LONE, way, kinds, commands))
        claim(not left and not stays, '%s: %s, %s: %d still run: %s' % (GONE, way, kinds, left, stays))
        claim(not strange, '%s: %s, %s: %d were read' % (STRANGE, way, kinds, strange))
        claim(not ended, '%s: %s, %s: %d wait' % (ASKED, way, kinds, ended))
    return repr((found, None if WINDOWS else many_starts(draw.inner('starts'), world)))
