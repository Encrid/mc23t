# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""limited_memory: a rule whose programs take too much memory together ends with
2, and a rule that takes less ends as it wants.

Each stand is a rule program: it calls the guard of the tools, and then it starts
programs that take memory in steps.

PART    No test may take as much as the limit of the tools. So each stand has a copy
        of the tools with a limit of about MOST bytes. Only the claim HALF asks
        for the true limit, for machines of each size in SIZES.
TAKES   1 program. It takes its steps, says so, and waits some seconds. Then it
        ends by itself, also if nobody holds the memory. All programs of a stand
        together stop at OVER of the limit, so a fault takes no more than that.
RULE    The programs start in 2 ways: alone, and in a group of the tools. Each
        one has less than the limit, so only the sum shows it. The parent of the
        first one ends at once. A group of the tools would then take the lost
        program, so the rule makes the group after that.
SHARES  On Linux, the guard starts the rule again in bwrap with the same variables.
        The stand does that on each system: its guard starts the same words
        again. Then it says how many processors a build and a check get. It ends
        with 2, so the rule removes nothing. 1 drawn machine has more processors
        than a rule uses, and 1 has not.
sealed  The guard asks that nobody can write beside it, and the copy is in the
        folder of the case. So its folder refuses new files for that time.
QUICK   Each program holds the output of the stand for ALONE seconds. So 1 that
        stays holds it longer than this after the end of the stand.
"""
import contextlib
import ctypes
import platform
import subprocess
import sys
import time

from projects.claims import claim
from projects.put_files import put_text
from projects.tools import HERE, need_program

OVER_IT = 'a rule whose programs take more than the limit together ends with 2 and says so'
GONE = 'no program of a rule that took too much stays'
FITS, HALF = 'a rule that takes less than the limit ends as it wants', \
    'the limit is half of a small machine, and the same number for each large one'
PARTS = 'the seeds of a rule share at most 4 processors 1 time, and a check gets all of these'
CLAIMS = OVER_IT, GONE, FITS, HALF, PARTS
OWN, GUARD = '../../tests/projects/memory_limit.py', '../../tests/projects/guard.py'
JUDGE, RUNS = '../../tests/projects/rule.py', '../../tests/projects/tools.py'
FAULTS = {
    'the processors are divided before the guard too': (
        JUDGE, '    guarded(case, stores_of(rule, store))\n',
        '    shared_out(len(numbers))\n    guarded(case, stores_of(rule, store))\n', PARTS),
    'each seed gets all processors': (JUDGE, '    shared_out(len(numbers))\n', '', PARTS),
    'a rule uses each processor of a large machine': (
        JUDGE, 'whole = min(MOST, os.cpu_count() or 1)', 'whole = os.cpu_count() or 1', PARTS),
    'a check gets only the part of its seed': (RUNS, 'words[0] in CHECKS else {}', 'words[0] in () else {}', PARTS),
    'the guard holds no memory': (GUARD, '    memory_held()\n', '', OVER_IT),
    'the limit is a quarter of what it says': (
        OWN, 'min(memory_of_machine() // PART,', 'min(memory_of_machine() // PART // 4,', FITS),
    'the limit is the whole of a small machine': (
        OWN, 'min(memory_of_machine() // PART,', 'min(memory_of_machine(),', HALF),
    'a large machine has a large limit': (
        OWN, 'min(memory_of_machine() // PART,', 'max(memory_of_machine() // PART,', HALF),
    'the tools do not see the memory of the machine': (
        OWN, '        return found.sizes[0]\n    return os.sysconf(', '        return found.sizes[0] // 2\n'
        '    return os.sysconf(\'SC_PAGE_SIZE\') // os.sysconf(', HALF)}
FAULTS_OF = {'Windows': {
    'only the rule itself ends': (OWN, 'need(k.TerminateJobObject(job, 2))', 'os._exit(2)', GONE),
    'the rule is in another job': (
        OWN, 'need(k.AssignProcessToJobObject(job, k.GetCurrentProcess()))',
        'k.AssignProcessToJobObject(need(k.CreateJobObjectW(None, None)), k.GetCurrentProcess())', OVER_IT)}, 'Linux': {
    'only the rule itself ends': (OWN, '            end_all()\n', '', GONE),
    'only the largest program counts': (OWN, 'if not pid and sum(taken().values()) > most:',
                                        'if not pid and max(taken().values()) > most:', OVER_IT),
    'a program without its parent does not count': (OWN, '    adopt_orphans()\n', '', OVER_IT),
    'the status of the rule is lost': (OWN, 'os._exit(code if code >= 0 else 128 - code)', 'os._exit(0)', FITS)}}
MOST, STEP, OVER, UNDER = 640 << 20, 8 << 20, 1.3, 0.6
ALONE, SHORT, QUICK = 14, 1, 7
SPLIT, PAGES, PAGE = 20, 3, 9
EVERYBODY, ADDS = '*S-1-1-0', '(WD,AD)'
TAKES = '''import subprocess, sys, time
steps, size, seconds, *more = sys.argv[1:]
if more:
    subprocess.Popen([sys.executable, '-c', more[0], steps, size, seconds], start_new_session=True)
    sys.exit()
held = []
for _ in range(int(steps)):
    held.append(bytearray(b'1') * int(size))
    time.sleep(0.01)
print('took it', flush=True)
time.sleep(float(seconds))
'''
RULE = '''import subprocess, sys
sys.path[:0] = sys.argv[1:3]
sys._xoptions['in_bwrap'] = True
from pathlib import Path
from core.process_groups import Program
from projects.guard import guarded
case, takes, size, seconds, end, *steps = sys.argv[3:]
guarded(Path(case), {})
lost, *others = steps
words = [sys.executable, '-c', takes]
subprocess.run([*words, lost, size, seconds, takes], check=True)
running = [kind([*words, one, size, seconds]) for kind, one in zip((Program, subprocess.Popen), others)]
for one in running:
    one.wait()
sys.exit(int(end))
'''
LIMIT = '''import sys
sys.path[:0] = sys.argv[1:3]
from projects import memory_limit
memory_limit.on_windows = memory_limit.on_linux = print
print(memory_limit.memory_of_machine())
for size in map(int, sys.argv[3:]):
    memory_limit.memory_of_machine = lambda: size
    memory_limit.memory_held()
'''
SHARES = '''import os, subprocess, sys
sys.path[:0] = sys.argv[1:3]
sys.path += [sys.argv[1] + '/projects', sys.argv[3]]
from pathlib import Path
from projects import rule, tools
words = sys.argv[4:]
def guarded(*_):
    if 'in_bwrap' not in sys._xoptions:
        sys.exit(subprocess.run([sys.executable, '-X', 'in_bwrap', *sys.orig_argv[1:]]).returncode)
def asked(*_):
    started = tools.Tools(Path(words[2]))
    told = [started.begin(words[3], one, kind=lambda argv, env, **how: Told(env)) for one in ('build', 'check')]
    print(*(one.count for one in told))
    return 2
class Told:
    def __init__(self, env):
        self.count = env['PYTHON_CPU_COUNT']
rule.guarded, rule.asked, sys.argv = guarded, asked, ['rule.py', *words]
sys.exit(rule.main())
'''
SIZES = 2 << 30, 64 << 30, 512 << 30


def memory_here():
    if platform.system() != 'Windows':
        with open('/proc/meminfo', encoding='ascii') as rows:
            return next(int(row.split()[1]) << 10 for row in rows if row.startswith('MemTotal:'))
    found = (ctypes.c_size_t * 13)(ctypes.sizeof(ctypes.c_size_t * 13))
    if not ctypes.windll.kernel32.K32GetPerformanceInfo(found, ctypes.sizeof(found)):
        raise OSError('Windows does not tell the memory of this machine')
    return found[1 + PAGES] * found[1 + PAGE]


@contextlib.contextmanager
def sealed(folder):
    if platform.system() == 'Windows':
        need_program('icacls', folder, '/deny', '%s:%s' % (EVERYBODY, ADDS), '/Q')
    else:
        folder.chmod(0o555)
    try:
        yield
    finally:
        if platform.system() == 'Windows':
            need_program('icacls', folder, '/remove:d', EVERYBODY, '/Q')
        else:
            folder.chmod(0o755)


def paths_of(tools):
    return tools.home / 'tests', tools.home / 'src' / 'code'


def small(tools, place):
    part = 'PART, MORE, PAUSE, LAST = %d,'
    return tools.copied(place).changed(OWN, part % 2, part % (memory_here() // MOST))


def steps_of(draw, share):
    whole = int(MOST * share) // STEP
    first, second = (whole // 3 + draw.below(SPLIT) - SPLIT // 2 for _ in range(2))
    return first, second, whole - first - second


def ended(draw, world, tools, share, seconds):
    end, steps = 3 + draw.below(90), steps_of(draw, share)
    case = world.place / ('case_%d' % seconds)
    with sealed(tools.home / 'tests' / 'projects'):
        running = subprocess.Popen([sys.executable, '-c', RULE, *map(str, (
            *paths_of(tools), case, TAKES, STEP, seconds, end, *steps))], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=tools.env(world.place))
        status, since = running.wait(), time.monotonic()
        said = running.stdout.read().decode('utf-8', 'replace')
        late = time.monotonic() - since
    return status, end, late, '%s steps, %d: %s' % (steps, status, said[-900:])


def parts_told(draw, world):
    world.place.mkdir(parents=True, exist_ok=True)
    rows = (1 + draw.below(4), 1 + draw.below(5)), (5 + draw.below(12), 2 + draw.below(4))
    for here, number in rows:
        seeds = world.place / 'seeds.txt'
        put_text(seeds, ''.join('%d\n' % one for one in range(number)))
        said = world.tools.stand(
            SHARES, *paths_of(world.tools), HERE / 'tests', 'testing/limited_memory', seeds, world.place / 'build',
            world.place / 'case', ends=(2,),
            env={**world.tools.env(world.place), 'PYTHON_CPU_COUNT': str(here)}).stdout.split()
        whole = min(4, here)
        claim(said == [str(max(1, whole // min(4, number))), str(whole)], '%s: %s for %d seeds and %d processors' % (
            PARTS, said, number, here))


def holds(draw, world):
    if world.aimed in ('', PARTS):
        parts_told(draw.inner('parts'), world)
    if world.aimed == PARTS:
        return PARTS
    if world.aimed in ('', HALF):
        seen, small_one, *large = map(int, world.tools.stand(LIMIT, *paths_of(world.tools), *SIZES).stdout.split())
        claim(abs(seen / memory_here() - 1) < 0.01 and 2 * small_one == SIZES[0] and len({*large}) == 1
              and small_one < large[0] < SIZES[1] // 4, '%s: %s of %s, and %d is %d' % (
                  HALF, (small_one, *large), SIZES, memory_here(), seen))
    if world.aimed == HALF:
        return HALF
    tools = small(world.tools, world.place / 'small')
    if world.aimed in ('', FITS):
        status, end, _, said = ended(draw.inner('fits'), world, tools, UNDER, SHORT)
        claim(status == end, '%s: with %d: %s' % (FITS, end, said))
    if world.aimed in ('', OVER_IT, GONE):
        status, _, late, said = ended(draw.inner('over'), world, tools, OVER, ALONE)
        claim(status == 2 and 'memory_limit.py: ' in said, '%s: %s' % (OVER_IT, said))
        claim(late < QUICK, '%s: %.1f s after its end, 1 of them holds the output: %s' % (GONE, late, said))
    return str(steps_of(draw.inner('over'), OVER))
