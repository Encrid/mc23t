# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""ended_programs: after the time limit, an error or a stop of the tool, nothing
that a case started still runs.

The program of a case starts more programs, some of them through one another.
Each one writes into a file of its own again and again, so a file that grows
shows a program that runs. Then the case ends in a drawn way. After the end of
the tool, no file can grow. The tool also ends soon, since a program that holds
the output of the case must not keep it waiting. A case that is good but leaves
programs fails, and the output names each of them.

ENDS     How the case ends: it is good but leaves programs of 1 kind, the tool
         gets a stop in the middle, it hangs until the time limit, or it fails.
         `helper` hangs in the helper. `clean` is good and leaves none. The
         programs of `soon` end 2 seconds after the case, so it is good. Each
         seed has 1 end of each row, so it meets each planted fault.
LIMITS   The time limit of the project. That of `good` is shorter than the time that
         a program left behind has to end, so the names must also come if the
         limit ends that wait. An end with no row has a long limit, so a slow
         machine makes no case red.
COPIES   The tool starts each case so many times. Each copy has a folder of its
         own for its files, and the rule counts them all.
AIMED    The row of ENDS that shows a claim. A run with a fault makes only that
         one.
KINDS    A program holds the output of the case, or lets it go, or also leaves
         the group of the case. Its first program starts the next one that way, so
         it always has 2. The ends with a short limit start only 3 programs.
DEEP     The ends whose programs start more programs.
after    The 1 worker of `stop` has a second case. The stop ends the program of the
         first one, and that says nothing about the case. So it is not red, and
         the second one never starts.
SLOW     The last step of the tool takes 2 seconds, as on a machine with much
         work. So a case that goes on after the stop has the time to do so.
MARKS    A person stops the run with SIGINT, so the main thread gives the mark
         for the end. This program sends SIGTERM to itself at that moment:
         inside the lock if the mark has one, and else at its end. Only Linux
         has such a signal.
over     At its end the rule writes a file for all programs, so those of a fault
         end too. Else the case of this rule would leave programs. The file is
         outside of the folder of the seed, since the next seed removes that
         one. A program that starts late still finds the file. Then the rule
         waits until none of them writes.
SOON     The most seconds from the start of the case to the end of the tool.
ALONE    Each program ends itself after so many seconds, also if the rule fails.
"""
import concurrent.futures
import sys
import time

from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import SETTINGS as STATED
from projects.small_projects import Project
from projects.toml_text import toml_text

ENDS, KINDS = (('good',), ('soon',), ('stop',), ('hang', 'helper'), ('fail', 'clean')), ('held', 'free', 'alone')
WINDOWS = sys.platform == 'win32'
NAMED, UNNAMED = 'leaves programs that still run: ', 'the output does not name each program that is left'
LEFT, LATE, SOON, ALONE = 'a program of the case still runs', 'the tool does not end', 40, 90
DEEP = 'good', 'soon', 'stop', 'fail'
LIMITS, COPIES = {'good': 8, 'hang': 12, 'helper': 12}, 2
STARTED, STATUS = 'the case starts each program', 'the end %s has a wrong status'
UNJUDGED = 'a stop judges no case and starts no other one'
TWICE = 'a stop ends a run that ends already'
CLAIMS = UNNAMED, LEFT, LATE, STARTED, UNJUDGED, TWICE, *(STATUS % end for ends in ENDS for end in ends)
AIMED = {UNNAMED: 0, STATUS % 'soon': 1, LEFT: 2, UNJUDGED: 2, LATE: 3}
FAULTS = {
    'a program that holds the output keeps the run': (
        'testing/test_process.py', "set_result(running['proc'].wait())",
        "set_result(super(type(running['proc']), running['proc']).wait())",
        UNNAMED),
    'a case that leaves programs is good': ('testing/claims.py', 'if mine[ALIVE]:', 'if False:', UNNAMED),
    'a program is not seen': (
        'core/systems/windows.py', 'found.pids[:found.given]', 'found.pids[:0]', UNNAMED) if WINDOWS else (
        'core/process_tree.py', 'if self.judged(one, row_of(one), direct):', 'if False:', LEFT),
    'a program that ends soon after the case is a fault': (
        'core/process_groups.py', 'SOON = 10', 'SOON = 0', STATUS % 'soon'),
    'the limit hides the names of the programs': (
        'testing/test_process.py', 'if not proc.ended:', 'if True:', UNNAMED),
    'the time limit ends no program': (
        'testing/test_process.py', '        proc.kill()\n        return None\n', '        return None\n', LATE),
    'a stop of the tool leaves the programs': (
        'core/systems/windows.py', 'Limits(flags=KILL_ON_CLOSE)', 'Limits(flags=0)', LEFT) if WINDOWS else (
        'core/systems/posix.py', 'if signal.signal(number, stopped) not in', 'if signal.getsignal(number) not in',
        LEFT)}
FAULTS_OF = {'Linux': {
    'the mark for the end has a lock': (
        'core/process_groups.py', 'threading.Lock(), Mark(), []', 'threading.Lock(), threading.Event(), []', TWICE),
    'a case that a stop ended is judged': ('testing/case_runs.py', '    need_running()\n    met', '    met', UNJUDGED),
    'a case starts after a stop': (
        'core/systems/posix.py', "            need_nothing(over(), 'the mark for the end of the run')\n", '',
        UNJUDGED)}}
SLOW = '''import os, runpy, sys, time
ends, sys.argv = os._exit, sys.argv[1:]


def later(code):
    time.sleep(2)
    ends(code)


os._exit = later
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
'''
MARKS = '''import os, runpy, signal, sys, threading


def seen(frame, event, _):
    before = frame.f_back
    names = event, frame.f_code.co_name, before and before.f_code.co_name
    if names[:2] == ('call', 'group_results'):
        threading.Timer(1, os.kill, (os.getpid(), signal.SIGINT)).start()
    if names == ('return', 'set', 'end_all') or names == ('call', 'notify_all', 'set') and (
            before.f_back.f_code.co_name == 'end_all'):
        sys.setprofile(None)
        os.kill(os.getpid(), signal.SIGTERM)


sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
signal.signal(signal.SIGINT, signal.default_int_handler)
sys.setprofile(seen)
runpy.run_path(sys.argv[0], run_name='__main__')
'''
AFTER = "import pathlib, sys; pathlib.Path(sys.argv[1]).write_text('')"
BEAT = '''import subprocess, sys, time
from pathlib import Path
place, kind, depth = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
overs = [place.parent.with_suffix('.over'), Path(sys.argv[4])]
left = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
own = {'creationflags': 0x208} if sys.platform == 'win32' else {'start_new_session': True}
if depth:
    subprocess.Popen([sys.executable, __file__, str(place) + 'x', kind, str(depth - 1), sys.argv[4]],
                     **({} if kind == 'held' else left), **(own if kind == 'alone' else {}))
end = time.monotonic() + %d
while time.monotonic() < end:
    with place.open('a') as file:
        file.write('.')
    if any(over.exists() for over in overs):
        time.sleep(2)
        break
    time.sleep(0.05)
''' % ALONE
START = '''import os, subprocess, sys, time
from pathlib import Path
folder, end, over, *rows = sys.argv[1:]
folder = Path(folder) / str(os.getpid())
folder.mkdir()
for number, row in enumerate(rows):
    kind, depth = row.split(':')
    beat = str(Path(__file__).with_name('beat.py'))
    subprocess.Popen([sys.executable, beat, '%%s/%%d' %% (folder, number), kind, depth, over])
want = sum(1 + int(row.split(':')[1]) for row in rows)
while len(list(folder.iterdir())) < want:
    time.sleep(0.02)
print('ready', flush=True)
late = time.monotonic() + %d
while end in ('hang', 'stop', 'helper') and time.monotonic() < late:
    if Path(over).exists():
        break
    time.sleep(0.05)
if end == 'soon':
    folder.with_suffix('.over').write_text('')
sys.exit(3 if end == 'fail' else 0)
''' % ALONE


def project_of(draw, end, folder, over, rows):
    run = ['{python}', 'tests/data/start.py', folder.as_posix(), end, over.as_posix(), *rows]
    case = {'name': draw.word(), 'process': 'status', 'kind': 'whole', 'catches': 'a program that goes on',
            'claims': {'status': 0},
            'false': {'run': ['{python}', '-c', 'raise SystemExit(5)'], 'breaks': 'status'}}
    case.update({'run': ['{python}', '-c', 'print()'], 'helper': {'run': run, 'wait': 'ready'}} if end == 'helper'
                else {'run': run})
    after = {**case, 'name': draw.word(), 'run': ['{python}', '-c', AFTER, (folder / 'after').as_posix()]}
    return Project(draw.word(), (), (
        ('.toolchain/project.toml', STATED.format(name='ended', layers='"src"').replace(
            'timeout = 60', 'timeout = %d%s' % (LIMITS.get(end, 60), '\nworkers = 1' * (end == 'stop')))),
        ('tests/data/beat.py', BEAT), ('tests/data/start.py', START), ('tests/cases/main.toml', toml_text({
            'case': [case] + [after] * (end == 'stop')}))))


def sizes(folder):
    return {path.relative_to(folder).as_posix(): path.stat().st_size for path in folder.glob('*/*')}


def stopped_in_time(tools, root, folder, end, count):
    running, start = tools.begin(root, 'test', hook=('-c', SLOW)), time.monotonic()
    if end == 'stop':
        while len(sizes(folder)) < count and running.poll() is None and time.monotonic() - start < SOON:
            time.sleep(0.05)
        running.terminate()
    said = tools.end(running, SOON, LATE)
    return said.status, said.text


def ended(draw, world, at):
    end = ENDS[at][int(draw.seed) % len(ENDS[at])]
    kinds = {'clean': [], 'good': [KINDS[int(draw.seed) % 3]]}.get(end, draw.order(KINDS))
    deep = {'held': draw.below(3), 'free': draw.below(3), 'alone': 1 + draw.below(2)} if end in DEEP else {}
    rows = ['%s:%d' % (kind, deep.get(kind, 0)) for kind in kinds]
    folder = world.place / ('beats%d' % at)
    folder.mkdir(parents=True)
    over = world.place.parent / ('over_%d_%d' % (at, time.time_ns()))
    root = world.folder('project%d' % at, project_of(draw, end, folder, over, rows))
    count = sum(1 + int(row[-1]) for row in rows)
    try:
        return end, judged(world, root, folder, end, count, rows)
    finally:
        put_text(over, '')
        silent(folder)


def silent(folder):
    before, end = None, time.monotonic() + SOON
    while before != sizes(folder) and time.monotonic() < end:
        before = sizes(folder)
        time.sleep(0.5)


def judged(world, root, folder, end, count, rows):
    status, said = stopped_in_time(world.tools, root, folder, end, count * COPIES)
    claim(len(sizes(folder)) == count * COPIES, '%s: %d programs: %s' % (STARTED, count * COPIES, said[-2000:]))
    named = [line.split(NAMED)[1].split(', ') for line in said.splitlines() if NAMED in line]
    claim(end != 'good' or named and len(named[0]) >= count,
          '%s: %d of %s: %s' % (UNNAMED, count, rows, said[-2000:]))
    claim((status == 0) == (end in ('clean', 'soon')), '%s: %d %s' % (
        STATUS % end, status, said[-2000:]))
    time.sleep(0.5)
    before = sizes(folder)
    time.sleep(0.5)
    after = sizes(folder)
    marks = [path.name for path in (root / 'build').rglob('*.failed')]
    claim(end != 'stop' or not marks and not (folder / 'after').exists(), '%s: %s: %s' % (
        UNJUDGED, marks, said[-2000:]))
    claim(before == after, '%s: after the end %s of %s, %s' % (LEFT, end, rows, sorted(
        name for name in after if after[name] != before[name])))
    return rows


def stopped_twice(draw, world):
    folder, over = world.place / 'marked', world.place / 'marked.over'
    folder.mkdir(parents=True)
    root = world.folder('marks', project_of(draw, 'stop', folder, over, []))
    try:
        said = world.tools.end(world.tools.begin(root, 'test', hook=('-c', MARKS)), SOON, TWICE)
    finally:
        put_text(over, '')
    claim(said.status == 128 + 15, '%s: it ended with %d: %s' % (TWICE, said.status, said.text[-2000:]))


def holds(draw, world):
    if not WINDOWS and world.aimed in ('', TWICE):
        stopped_twice(draw.inner('marks'), world)
    if world.aimed == TWICE:
        return ''
    rows = [at for at in range(len(ENDS)) if AIMED.get(world.aimed, at) == at]
    with concurrent.futures.ThreadPoolExecutor(len(rows)) as pool:
        return repr(list(pool.map(lambda at: ended(draw.inner(str(at)), world, at), rows)))
