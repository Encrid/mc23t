# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""ended_programs: after the time limit, an error or a stop of the tool, nothing
that a case started still runs.

The program of a case starts more programs, some of them through one another.
Each one holds a lock on a file of its own. The system gives the lock back at
the end of the program, so it shows which one still runs. Then the case ends in
a drawn way. After the end of the tool, no lock is held. The tool also ends
soon, since a program that holds the output of the case must not keep it
waiting. A case that is good but leaves programs fails, and the output names
each of them.

ENDS     How the case ends: it is good but leaves programs of 1 kind, the tool
         gets a stop in the middle, it hangs until the time limit, or it fails.
         `helper` hangs in the helper. `clean` is good and leaves none. The
         programs of `soon` end by themselves after the tool has seen that they
         are left (second_look), so it is good. Each seed has 1 end of each row,
         so it meets each planted fault.
living   After the end of the tool, the rule asks each program to answer. Each one
         then ends its lock or answers, and the rule waits for that. A program
         that answers was not ended, so it breaks the claim at once. On Windows,
         the end of the tool has given the order to end the others before.
SHORT    The ends that have the time limit LIMIT. The others have a long one.
lent     On a slow machine the limit could come before the programs of the case
         are there. The tools give a case its time again while a file says that
         it waits. So the rule keeps that file new until all programs run, and
         only then the limit counts. SOON begins there too. If they do not all
         come in ALONE seconds, the rule stops the tool and says so.
MOMENTS  A limit can come before the first look at the programs that are left, or
         between 2 looks. The stand calls the stop of the limit itself at each
         of these moments, with no clock. Before the first look the program is
         late, and after it the tool names what it left. READERS are the 2 users
         of these answers: `test` for a case, and `package` for a program of a
         package.
COPIES   The tool starts each case so many times. Each copy has a folder of its
         own for its files, and the rule counts them all.
AIMED    The row of ENDS that shows a claim. A run with a fault makes only that
         one.
KINDS    A program holds the output of the case, or lets it go, or also leaves
         the group of the case. Its first program starts the next one that way, so
         it always has 2.
DEEP     The ends whose programs start more programs.
after    The 1 worker of `stop` has a second case. The stop ends the program of the
         first one, and that says nothing about the case. So it is not red, and
         the second one never starts.
script   The script of the case removes a file that is not there, when all programs
         run. This is a fault of the table, so the run ends, and it leaves no
         program. A later step has a signal, so Windows gives the case a console.
         The first program ends by itself. Else the tools would wait for it with
         no end, if a fault lets them lose its group.
LATER    The last step of the tool after a stop waits until no worker has a case.
         So a case that goes on after the stop has judged it then, or started
         the next one. If the stop left a program, the worker waits for that
         one, so the tool ends at once.
WAITED   The tools wait for the end of the first program of a case, and then for
         the rest of its group. If they take the end of the first one alone, a
         program that holds the output keeps them. So this stand-in looks if the
         group is closed then. If it is not, it says so and ends the tool.
LIMITED  If the limit of a case is over and its first program still runs, then
         nothing ends that one. This stand-in says so and ends the tool.
MARKS    A person stops the run with SIGINT, so the main thread gives the mark
         for the end. This program sends SIGTERM to itself at that moment:
         inside the lock if the mark has one, and else at its end. A thread
         that waits for its own lock never ends, so the stand-in says so and ends
         the tool. Only Linux has such a signal.
ELSE     The main thread waits for the case. Then another thread gets the signal,
         as Linux does it after a halt of the tool. Python calls no function of
         the tools in that thread. If the tools take the signal and do not wake
         the main thread, the stand-in says so and ends the tool. SENT has the
         status after each signal. Only Linux has them.
NOHUP    The tools start with 1 signal ignored, as below `nohup`. When the main
         thread waits for the case, this thread gets that signal. Then it lets
         the case end. Linux drops an ignored signal at once. Else Python calls
         the function of the tools before the main thread goes on, so the run
         cannot end well before that.
over     At its end the rule writes a file for all programs, so those of a fault
         end too. Else the case of this rule would leave programs. The file
         stays until the next run of the rule, outside of each folder that a
         seed or a fault removes. So a program that starts late still finds it.
all_ended
         Then the rule waits until none of them holds its lock. The first
         program of a case has one too. A program that goes on after SOON
         seconds is an error of the rule, and the text has its number.
SOON     The most seconds from the start of the last program to the end of the tool.
ALONE    Each program ends itself after so many seconds, also if the rule fails.
"""
import concurrent.futures
import json
import os
import signal
import sys
import tempfile
import time
from pathlib import Path

from core.machine import SYSTEM
from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import SETTINGS as STATED
from projects.small_projects import Project
from projects.states import need_met, need_unseen, second_look, with_stand_ins
from projects.toml_text import toml_text

ENDS = ('good',), ('soon',), ('stop',), ('hang', 'helper'), ('fail', 'clean'), ('script',)
KINDS = 'held', 'free', 'alone'
WINDOWS = sys.platform == 'win32'
NAMED, UNNAMED = 'leaves programs that still run: ', 'the output does not name each program that is left'
LEFT, LATE, SOON, ALONE = 'a program of the case still runs', 'the tool does not end', 40, 90
DEEP = 'good', 'soon', 'stop', 'fail', 'script'
SHORT, LIMIT, COPIES = ('good', 'hang', 'helper'), 12, 2
READERS, MOMENTS = ('test', 'package'), 3
STARTED, STATUS = 'the case starts each program', 'the end %s has a wrong status'
UNJUDGED = 'a stop judges no case and starts no other one'
WRONG = 'a wrong script leaves a program that still runs'
TWICE = 'a stop ends a run that ends already'
OTHER = 'a stop ends the run, also if another thread gets the signal'
STAYS = 'a signal that was ignored at the start does not end the run'
HIDDEN = 'a limit hides no program that a good case leaves'
CLAIMS = (HIDDEN, UNNAMED, LEFT, LATE, STARTED, UNJUDGED, WRONG, TWICE, OTHER, STAYS,
          *(STATUS % end for ends in ENDS for end in ends))
AIMED = {UNNAMED: 0, STATUS % 'soon': 1, LEFT: 2, UNJUDGED: 2, LATE: 3, WRONG: 5}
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
        'testing/test_process.py', 'if not proc.ended:', 'if True:', HIDDEN),
    'a look after the limit takes the names away': (
        'core/process_groups.py', '                if self.stopped:\n                    break\n', '', HIDDEN),
    'a program has ended before the first look at the rest': (
        'core/process_groups.py', 'return self.group.looked', 'return self.returncode is not None', HIDDEN),
    'the time limit ends no program': (
        'testing/test_process.py', '        proc.kill()\n        return None\n', '        return None\n', LATE),
    'a wrong script leaves the programs of the case': (
        'core/systems/windows.py', 'if not _job_calls().AssignProcessToJobObject(job, handle):',
        'if not _job_calls():', WRONG) if WINDOWS else (
        'core/process_tree.py', 'left = [(one, True) for one in sorted(first) if one == self.pid or one not in '
        'self.groups]', 'left = []', WRONG),
    'a stop of the tool leaves the programs': (
        'core/systems/windows.py', 'Limits(flags=KILL_ON_CLOSE)', 'Limits(flags=0)', LEFT) if WINDOWS else (
        'core/systems/posix.py', 'if signal.signal(number, run) not in', 'if signal.getsignal(number) not in',
        LEFT)}
FAULTS_OF = {'Linux': {
    'the tools take a signal that was ignored': (
        'core/systems/posix.py', ' if signal.getsignal(one) != signal.SIG_IGN]', ']', STAYS),
    'the mark for the end has a lock': (
        'core/process_groups.py', 'threading.Lock(), Mark(), []', 'threading.Lock(), threading.Event(), []', TWICE),
    'nothing wakes the main thread': (
        'core/systems/posix.py', 'signal.pthread_kill(thread, signal.SIGURG)', 'pass', OTHER),
    'a case that a stop ended is judged': ('testing/case_runs.py', '    need_running()\n    met', '    met', UNJUDGED),
    'a case starts after a stop': (
        'core/systems/posix.py', "            need_nothing(over(), 'the mark for the end of the run')\n", '',
        UNJUDGED)}}
RUNS = '''def runs(one):
    if sys.platform == 'win32':
        return one.poll() is None
    try:
        return Path('/proc/%d/stat' % one.pid).read_text().rpartition(')')[2].split()[0] not in 'ZX'
    except OSError:
        return False


'''
FRAMES = '''def frames_of(frame):
    while frame:
        yield frame
        frame = frame.f_back


def main_frames():
    return list(frames_of(sys._current_frames()[threading.main_thread().ident]))


'''
LATER = RUNS + FRAMES + '''from core import process_groups, process_tree
from core.machine import SYSTEM
ends, end_group, stops = os._exit, SYSTEM.end_group, []


def stopped_group(group, pid, *given):
    stops.extend([1] if pid == process_tree.EVERY else [])
    if len(stops) == 1 and not works():
        seen('no worker is in `ran` when the stop comes, so nothing shows its end')
    return end_group(group, pid, *given)


def works():
    return any(one.f_code.co_name == 'ran' for top in sys._current_frames().values() for one in frames_of(top))


def later(code):
    while works() and not any(map(runs, list(process_groups.RUNNING))):
        time.sleep(0.01)
    ends(code)


os._exit, SYSTEM.end_group = later, stopped_group
'''
WAITED = '''from testing import test_process
fed = test_process.fed


def watched(running, text, ending):
    fed(running, text, ending)
    met('the end of a program')
    if running['proc'].group.pid:
        seen('the tools took the end of the first program, and did not wait for its group')


test_process.fed = watched
'''
LIMITED = RUNS + '''import inspect
from core import time_limits
limited = time_limits.limited


def watched(seconds, stop):
    def act():
        answer = stop()
        met('the end of a limit')
        if answer is not time_limits.AGAIN and runs(inspect.getclosurevars(stop).nonlocals['proc']):
            seen('the limit of the case is over, and its first program still runs')
        return answer
    return limited(seconds, act)


time_limits.limited = watched
'''
MARKS = FRAMES + '''import signal


def waits_for_itself():
    while True:
        held = [id(one.f_locals['self']) for one in main_frames() if one.f_code is threading.Event.set.__code__]
        if len(held) > len({*held}):
            seen('the main thread waits for a lock that it holds itself')
        time.sleep(0.01)


def profiled(frame, event, _):
    before = frame.f_back
    names = event, frame.f_code.co_name, before and before.f_code.co_name
    if names[:2] == ('call', 'group_results'):
        threading.Timer(1, os.kill, (os.getpid(), signal.SIGINT)).start()
    if names == ('return', 'set', 'end_all') or names == ('call', 'notify_all', 'set') and (
            before.f_back.f_code.co_name == 'end_all'):
        sys.setprofile(None)
        threading.Thread(target=waits_for_itself, daemon=True).start()
        os.kill(os.getpid(), signal.SIGTERM)


signal.signal(signal.SIGINT, signal.default_int_handler)
sys.setprofile(profiled)
'''
WAITS = FRAMES + '''def waits():
    names = [one.f_code.co_name for one in main_frames()]
    with open('/proc/self/stat') as file:
        state = file.read().rpartition(')')[2].split()[0]
    return names[0] == 'wait' and 'group_results' in names and state == 'S'


'''
NOHUP = WAITS + '''import signal
number = %d
signal.signal(number, signal.SIG_IGN)


def sent():
    while not waits():
        time.sleep(0.01)
    signal.pthread_kill(threading.get_ident(), number)
    met('the ignored signal')
    Path(%r).touch()


threading.Thread(target=sent, daemon=True).start()
'''
ELSE = WAITS + '''import signal
from core.machine import SYSTEM
woken, signals, kills = [], [], signal.pthread_kill


def told(thread, number):
    if thread == threading.main_thread().ident:
        woken.append(1)
        met('the wake of the main thread')
    return kills(thread, number)


class Clock:
    def __getattr__(self, name):
        return getattr(time, name)

    def sleep(self, seconds):
        if signals and not woken and threading.current_thread() != threading.main_thread():
            seen('the tools took the signal and did not wake the main thread')
        time.sleep(seconds)


def sent(number):
    while not waits():
        time.sleep(0.01)
    signals.append(number)
    kills(threading.get_ident(), number)
    threading.Event().wait()


signal.pthread_kill, SYSTEM.time = told, Clock()
signal.signal(signal.SIGINT, signal.default_int_handler)
threading.Thread(target=sent, args=(%d,), daemon=True).start()
'''
STANDS = {'good': (WAITED, UNNAMED, 'the end of a program'), 'stop': ('' if WINDOWS else LATER, UNJUDGED, ''),
          **dict.fromkeys(('hang', 'helper'), (LIMITED, LATE, 'the end of a limit'))}
SENT = {'SIGTERM': 128 + 15, 'SIGHUP': 128 + 1, 'SIGINT': -2}
AFTER = "import pathlib, sys; pathlib.Path(sys.argv[1]).write_text('')"
LOCKS = '''file = place.open('wb')
if sys.platform == 'win32':
    import msvcrt
    msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
else:
    import fcntl
    fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
'''
HOLDS = '''import os, subprocess, sys, time
from pathlib import Path
place, kind, depth, over = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4])
''' + LOCKS + '''place.with_suffix('.up').write_text(str(os.getpid()))
left = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
own = {'creationflags': 0x208} if sys.platform == 'win32' else {'start_new_session': True}
if depth:
    subprocess.Popen([sys.executable, __file__, str(place) + 'x', kind, str(depth - 1), sys.argv[4]],
                     **({} if kind == 'held' else left), **(own if kind == 'alone' else {}))
end = time.monotonic() + %d
while time.monotonic() < end and not over.exists():
    if over.with_suffix('.asked').exists():
        place.with_suffix('.lives').touch()
    time.sleep(0.02)
''' % ALONE
START = '''import os, subprocess, sys, time
from pathlib import Path
folder, end, over, *rows = sys.argv[1:]
folder = Path(folder) / str(os.getpid())
folder.mkdir()
place = folder / 'first'
''' + LOCKS + '''for number, row in enumerate(rows):
    kind, depth = row.split(':')
    holds = str(Path(__file__).with_name('holds.py'))
    subprocess.Popen([sys.executable, holds, '%%s/%%d' %% (folder, number), kind, depth, over])
want = sum(1 + int(row.split(':')[1]) for row in rows)
while len(list(folder.glob('*.up'))) < want:
    time.sleep(0.02)
print('ready', flush=True)
late = time.monotonic() + %d
while end in ('hang', 'stop', 'helper') and time.monotonic() < late:
    if Path(over).exists():
        break
    time.sleep(0.05)
sys.exit(3 if end == 'fail' else 0)
''' % ALONE
LEAVES = '''import subprocess, sys
none = subprocess.DEVNULL
subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(%d)'], stdin=none, stdout=none, stderr=none)
''' % ALONE
STAND = '''import json, sys, threading
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from building import package_programs
from core import process_groups, time_limits
from testing import test_process
argv, moment, way = [sys.executable, '-c', sys.argv[2]], int(sys.argv[3]), sys.argv[4]
start_group = process_groups.Group.__init__


class Guard:
    def __init__(self):
        self.lock, self.looks, self.came = threading.Lock(), 0, False

    def __enter__(self):
        self.looks += not self.came
        if self.looks == moment and not self.came:
            self.came = True
            self.stop()
        self.lock.acquire()

    def __exit__(self, *_):
        self.lock.release()

    def limited(self, seconds, stop):
        self.stop = stop
        return self

    def forget(self):
        pass


def guarded(group, processor=None):
    start_group(group, processor)
    group.guard = guard


def answer():
    if way == 'test':
        running = test_process.timed_start(argv, '.', 60)
        code, _ = test_process.ended(running, '')
        return [code is None, running['proc'].group.left]
    try:
        package_programs.program_end(argv, '.', Path('build') / 'said.txt', 60)
    except SystemExit as error:
        return ['did not end in' in str(error), 'leaves programs' in str(error)]
    return [False, False]


guard, process_groups.Group.__init__ = Guard(), guarded
time_limits.limited = package_programs.limited = guard.limited
late, left = answer()
print(json.dumps([guard.came, late, left]))
'''


def project_of(draw, end, folder, over, rows):
    run = ['{python}', 'tests/data/start.py', folder.as_posix(), end, over.as_posix(), *rows]
    case = {'name': draw.word(), 'process': 'status', 'kind': 'whole', 'catches': 'a program that goes on',
            'claims': {'status': 0},
            'false': {'run': ['{python}', '-c', 'raise SystemExit(5)'], 'breaks': 'status'}}
    case.update({'run': ['{python}', '-c', 'print()'], 'helper': {'run': run, 'wait': 'ready'}} if end == 'helper'
                else {'run': run})
    case.update({'script': [{'wait': 'ready', 'remove': ['tests/data/lost.txt']}, {'signal': 'termination'}]}
                if end == 'script' else {})
    after = {**case, 'name': draw.word(), 'run': ['{python}', '-c', AFTER, (folder / 'after').as_posix()]}
    return Project(draw.word(), (), (
        ('.toolchain/project.toml', STATED.format(name='ended', layers='"src"').replace(
            'timeout = 60', 'timeout = %d%s' % (LIMIT if end in SHORT else 60, '\nworkers = 1' * (end == 'stop')))),
        ('tests/data/holds.py', HOLDS), ('tests/data/start.py', START), ('tests/cases/main.toml', toml_text({
            'case': [case] + [after] * (end == 'stop')}))))


def started(folder):
    return sorted(path.with_suffix('') for path in folder.glob('*/*.up'))


def has_ended(path):
    handle = os.open(path, os.O_RDWR)
    try:
        return SYSTEM.take_lock(handle)
    finally:
        os.close(handle)


def living(folder, over, what):
    put_text(over.with_suffix('.asked'), '')
    left, found, end = started(folder), [], time.monotonic() + SOON
    while left and not found:
        claim(time.monotonic() < end, '%s: %s: no end and no answer in %d s' % (what, left, SOON))
        time.sleep(0.02)
        left = [path for path in left if not has_ended(path)]
        found = [path.relative_to(folder).as_posix() for path in left if path.with_suffix('.lives').is_file()]
    return found


def copies_of(root):
    return list((root / 'build').glob('*/scratch/cases/main/0/[01]'))


def lent(root):
    for place in copies_of(root):
        put_text(place.with_suffix('.waits'), '')
        os.utime(place.with_suffix('.waits'), (time.time() + LIMIT,) * 2)


def all_started(running, root, folder, count):
    end = time.monotonic() + ALONE
    while len(started(folder)) < count and running.poll() is None:
        if time.monotonic() > end:
            return False
        lent(root)
        time.sleep(0.05)
    lent(root)
    if count and running.poll() is None and len(copies_of(root)) != COPIES:
        raise OSError('the rule finds no folder of each copy of the case, so the limit does not wait')
    return True


def stopped_in_time(tools, root, folder, end, count, over):
    stand, what, name = {**STANDS, 'soon': (second_look(over), LATE, '')}.get(end, ('', LATE, ''))
    running = tools.begin(root, 'test', hook=with_stand_ins(stand))
    if not all_started(running, root, folder, count) or end == 'stop':
        running.terminate()
    said = tools.end(running, SOON, LATE)
    need_unseen(what, said)
    if name:
        need_met(what, said, name)
    return said.status, said.text


def ended(draw, world, at):
    end = ENDS[at][int(draw.seed) % len(ENDS[at])]
    kinds = {'clean': [], 'good': [KINDS[int(draw.seed) % 3]]}.get(end, draw.order(KINDS))
    deep = {'held': draw.below(3), 'free': draw.below(3), 'alone': 1 + draw.below(2)} if end in DEEP else {}
    rows = ['%s:%d' % (kind, deep.get(kind, 0)) for kind in kinds]
    folder = world.place / ('programs%d' % at)
    folder.mkdir(parents=True)
    over = over_of(world, folder)
    root = world.folder('project%d' % at, project_of(draw, end, folder, over, rows))
    count = sum(1 + int(row[-1]) for row in rows)
    try:
        return end, judged(world, root, folder, end, count, rows, over)
    finally:
        all_ended(folder, over)


def over_of(world, folder):
    return Path(tempfile.gettempdir()) / ('over_%s_%s_%d' % (world.place.name, folder.name, time.time_ns()))


def number_of(path):
    return path.parent.name if path.name == 'first' else path.with_suffix('.up').read_text(encoding='utf-8')


def all_ended(folder, over):
    put_text(over, '')
    end = time.monotonic() + SOON
    while left := [path for path in (*started(folder), *folder.glob('*/first')) if not has_ended(path)]:
        if time.monotonic() > end:
            raise OSError('%s is there for %d s, and these programs of the rule still run: %s' % (
                over, SOON, ', '.join('%s (%s)' % (number_of(path), path.relative_to(folder).as_posix())
                                      for path in left)))
        time.sleep(0.02)


def judged(world, root, folder, end, count, rows, over):
    status, said = stopped_in_time(world.tools, root, folder, end, count * COPIES, over)
    claim(len(started(folder)) == count * COPIES, '%s: %d programs: %s' % (STARTED, count * COPIES, said[-2000:]))
    named = [line.split(NAMED)[1].split(', ') for line in said.splitlines() if NAMED in line]
    claim(end != 'good' or named and len(named[0]) >= count,
          '%s: %d of %s: %s' % (UNNAMED, count, rows, said[-2000:]))
    claim((status == 0) == (end in ('clean', 'soon')), '%s: %d %s' % (
        STATUS % end, status, said[-2000:]))
    marks = [path.name for path in (root / 'build').rglob('*.failed')]
    claim(end != 'stop' or not marks and not (folder / 'after').exists(), '%s: %s: %s' % (
        UNJUDGED, marks, said[-2000:]))
    what = WRONG if end == 'script' else LEFT
    left = living(folder, over, what)
    claim(not left, '%s: after the end %s of %s, these answer: %s' % (what, end, rows, left))
    return rows


def stopped_twice(draw, world):
    folder = world.place / 'marked'
    over = over_of(world, folder)
    folder.mkdir(parents=True)
    root = world.folder('marks', project_of(draw, 'stop', folder, over, []))
    try:
        said = world.tools.end(world.tools.begin(root, 'test', hook=with_stand_ins(MARKS)), SOON, TWICE)
    finally:
        all_ended(folder, over)
    need_unseen(TWICE, said)
    claim(said.status == 128 + 15, '%s: it ended with %d: %s' % (TWICE, said.status, said.text[-2000:]))


def stopped_elsewhere(draw, world):
    for name in draw.order(sorted(SENT)):
        folder = world.place / name
        over = over_of(world, folder)
        folder.mkdir(parents=True)
        root = world.folder('else_' + name, project_of(draw, 'stop', folder, over, []))
        try:
            said = world.tools.end(world.tools.begin(
                root, 'test', hook=with_stand_ins(ELSE % getattr(signal, name))), SOON, OTHER)
        finally:
            all_ended(folder, over)
        need_unseen('%s: %s' % (OTHER, name), said)
        need_met('%s: %s' % (OTHER, name), said, 'the wake of the main thread')
        claim(said.status == SENT[name], '%s: %s: it ended with %d: %s' % (OTHER, name, said.status, said.text[-2000:]))


def stayed(draw, world):
    for name in draw.order(sorted(SENT)):
        folder = world.place / ('stays_' + name)
        over = over_of(world, folder)
        folder.mkdir(parents=True)
        root = world.folder('stays_root_' + name, project_of(draw, 'stop', folder, over, []))
        try:
            said = world.tools.end(world.tools.begin(
                root, 'test', hook=with_stand_ins(NOHUP % (getattr(signal, name), over.as_posix()))), SOON, STAYS)
        finally:
            all_ended(folder, over)
        need_met('%s: %s' % (STAYS, name), said, 'the ignored signal')
        claim(said.status == 0, '%s: %s: it ended with %d: %s' % (STAYS, name, said.status, said.text[-2000:]))


def hidden(world):
    (world.place / 'build').mkdir(parents=True)
    for way, moment in [(way, moment) for way in READERS for moment in range(1, 1 + MOMENTS)]:
        done = world.tools.stand(STAND, world.tools.home / 'src' / 'code', LEAVES, moment, way,
                                 timeout=ALONE, env=world.tools.env(world.place), cwd=world.place)
        came, late, left = json.loads(done.stdout)
        claim(came and (late, bool(left)) == (moment == 1, moment > 1), '%s: %s, look %d: came %s, late %s, left %s' % (
            HIDDEN, way, moment, came, late, left))


def holds(draw, world):
    if world.aimed in ('', HIDDEN):
        hidden(world)
    if world.aimed == HIDDEN:
        return ''
    if not WINDOWS and world.aimed in ('', TWICE):
        stopped_twice(draw.inner('marks'), world)
    if not WINDOWS and world.aimed in ('', OTHER):
        stopped_elsewhere(draw.inner('else'), world)
    if not WINDOWS and world.aimed in ('', STAYS):
        stayed(draw.inner('stays'), world)
    if world.aimed in (TWICE, OTHER, STAYS):
        return ''
    rows = [at for at in range(len(ENDS)) if AIMED.get(world.aimed, at) == at]
    with concurrent.futures.ThreadPoolExecutor(len(rows)) as pool:
        return repr(list(pool.map(lambda at: ended(draw.inner(str(at)), world, at), rows)))
