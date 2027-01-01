# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""free_processors: programs that hold 1 processor each take a free core first,
also if different runs of the machine start them.

The rule starts runs of the tools on a drawn machine. Each run takes some
processors, tells their numbers and holds them. Some runs end, and others start.
The rule knows what is taken, so it knows which processors are the best ones.

SPREAD   A second program goes on a core only if each core has one.
APART    No program goes on a processor of another run while one is free.
FULL     With no free processor, a run gives its own programs different ones.
KNOWN    The cores of the real machine. The rule asks the system in another way
         than the tools do.
drawn_cores
         The processors 0 and 1 are 1 core. So a run that takes the lowest free
         number is wrong at its second program.
"""
import json
import os
import subprocess
import sys

from projects.claims import claim
from projects.tools import need_ended

WINDOWS = sys.platform == 'win32'
SPREAD, APART = 'a free core comes before a second program on a core', 'no 2 runs share a processor while one is free'
FULL, KNOWN = 'a run on a full machine spreads its programs', 'the tools know the cores of the machine'
CLAIMS = SPREAD, APART, FULL, KNOWN
FAULTS = {
    'the lowest processor comes first': (
        'core/processors.py', 'key=lambda one: (busy[core_of[one]], GIVEN[one], one)', 'key=lambda one: one', SPREAD),
    'a run does not see the others': (
        'core/processors.py', "'processor.%d' % number", "'processor.%d.%d' % (os.getpid(), number)", APART),
    'a full machine has 1 processor': ('core/processors.py', 'GIVEN[one], one))', 'one))', FULL),
    'the tools take something else for a core': (
        'core/systems/windows.py', 'if row.kind == A_CORE', 'if row.kind != A_CORE', KNOWN) if WINDOWS else (
        'core/systems/posix.py', '[0-9]*/topology/thread_siblings_list', '0/topology/thread_siblings_list', KNOWN)}
RUN = '''import contextlib
import json
import sys

sys.path.insert(0, sys.argv[1])
from core import processors
from core.machine import SYSTEM

cores, count = json.loads(sys.argv[2]), int(sys.argv[3])
SYSTEM.cores, SYSTEM.processors = lambda: cores, lambda: sorted(sum(cores, []))
with contextlib.ExitStack() as held:
    print(json.dumps([held.enter_context(processors.one_processor()) for _ in range(count)]), flush=True)
    sys.stdin.readline()
'''
REAL = '''import json
import sys

sys.path.insert(0, sys.argv[1])
from core.machine import SYSTEM

print(json.dumps(SYSTEM.cores()))
'''
ASKS = ['powershell', '-NoProfile', '-Command', '(Get-CimInstance Win32_Processor | Measure NumberOfCores -Sum).Sum'
        ] if WINDOWS else ['lscpu', '--parse=CORE,SOCKET']


def drawn_cores(draw):
    count, each = 2 + draw.below(3), 2 + draw.below(2)
    others = draw.order(list(range(2, count * each)))
    first = [0, 1, *others[count * each - each:]]
    return [first] + [sorted(others[at * each:][:each]) for at in range(count - 1)]


def begun(world, cores, count):
    run = subprocess.Popen(
        [sys.executable, '-c', RUN, str(world.tools.home / 'src' / 'code'), json.dumps(cores), str(count)],
        env={**os.environ, 'MC23T_MACHINE': str(world.place)}, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, encoding='utf-8')
    line = run.stdout.readline()
    if not line.startswith('['):
        ended(world, run, line)
    return run, json.loads(line)


def one_taken(cores, taken, number, text):
    core = next(core for core in cores if number in core)
    free = [one for one in sum(cores, []) if one not in taken]
    claim(not free or number in free, '%s: %d is taken: %s' % (APART, number, text))
    busy = {one: sum(other in taken for other in core) for core in cores for one in core}
    claim(not free or busy[number] == min(busy[one] for one in free), '%s: %d is on the core %s: %s' % (
        SPREAD, number, core, text))


def spread(draw, world):
    cores, runs, story = drawn_cores(draw), [], []
    every = len(sum(cores, []))
    counts = [1, 1, 2 + draw.below(2)]
    while sum(counts) < every:
        counts.append(1 + draw.below(2))
    try:
        for at, count in enumerate(counts):
            if at > 2 and draw.happens(3):
                given_back(world, runs.pop(draw.below(len(runs)))[0])
            taken = {one for _, numbers in runs for one in numbers}
            run, numbers = begun(world, cores, count)
            runs.append((run, numbers))
            story.append('beside %s, a run takes %s' % (sorted(taken), numbers))
            for number in numbers:
                one_taken(cores, taken, number, '%s on the cores %s' % (story, cores))
                taken.add(number)
        while len({one for _, numbers in runs for one in numbers}) < every:
            runs.append(begun(world, cores, 1))
        runs.append(begun(world, cores, 3))
        claim(len(set(runs[-1][1])) == 3, '%s: it takes %s' % (FULL, runs[-1][1]))
    finally:
        for one, _ in runs:
            given_back(world, one)
    return cores, counts


def ended(world, run, line=''):
    text = line + run.stdout.read()
    need_ended(run)
    world.tools.need_stand(run.returncode, text)


def given_back(world, run):
    print(file=run.stdin, flush=True)
    ended(world, run)


def real(world):
    known = json.loads(world.tools.stand(REAL, world.tools.home / 'src' / 'code').stdout)
    said = subprocess.run(ASKS, capture_output=True, encoding='utf-8', check=True).stdout.split()
    count = int(said[0]) if WINDOWS else len({line for line in said if line[:1].isdigit()})
    claim(len(known) == count, '%s: %s, and the system has %d' % (KNOWN, known, count))
    numbers = sum(known, [])
    claim(len(numbers) == len(set(numbers)), '%s: a processor is in 2 cores: %s' % (KNOWN, known))


def holds(draw, world):
    world.place.mkdir(parents=True, exist_ok=True)
    found = spread(draw, world)
    real(world)
    return repr(found)
