# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""same_time: runs at the same time give the same as one after the other. They
stay in the memory of the PC, and each one that waits gets its turn.

The rule starts several commands of 1 project at once, and compares the outputs
with those of a run after the other. Then 2 projects test at the same time, and
their cases use 1 thing of the machine. Each case writes when it starts and when
it ends.

TWICE   A case that 2 runs can start together is tried so. A fixed file is then
        red, also in a table and in a rule, whose seeds are its runs. The first
        run keeps the file until the second one wants it. With the fault of this
        claim the second one waits for the first one. COUNTED sees that, since
        the pool of the copies then has more runs than threads.
whole   2 worktrees use the same thing, and each case takes all its slots. So
        1 case runs at a time, and each case runs 1 time. There are as many
        slots as cases, so with the fault no case waits. Each program waits for
        a second one, or until a run finds no free slot (NO_SLOT).
SLOTS   So many cases of the machine can use the thing at the same time.
MANY    The first project has so many cases, and the second one has 1. That one
        must not wait until the first project has no case left.
turns   The first cases hold the thing until the second project waits for it, or
        until more cases run than there are slots. The fault of TURN makes the
        second project wait until the rule saw the start of each case of the
        first one (all.txt). So the rule needs no luck with the time.
WORKERS More than SLOTS, also on a machine with few processors. So a run that
        does not wait has too many cases at once.
parts   2 runs take the list of the mirrors into 1 store. A stand-in gives both
        the same number of a process, as 2 containers do. The first one has half
        of its list when the second one starts and ends. The server gives each
        one a list of its own, so a file that both write has lines of both.
texts   2 runs write 1 file with a different text. The first one has its text
        beside the file when the second one starts and ends. That text must be
        there after it. If it is not, the rule ends the first run at once.
held    A program of Windows can hold a file so that nobody reads it, or so that
        nobody replaces it. The rule does both, and lets the file go when the
        tools wait to try again. Tools that do not wait have an error before
        that. Linux refuses nothing, so the run ends while the rule holds it.
        The clock of these tools stands still, so a slow rule is never too late.
fetched The rule holds the folder of a project, as a build does. A run in another
        folder that waits for anything breaks the claim at once.
alone   A case empties its folder before it runs. The cases of the tools need
        no build, and 2 runs of them would use the same folders.
LINES   So many that half of them is more than Python keeps in its memory for
        a file. Windows gives the size of an open file too late, so the rule
        reads the bytes.
stuck   A disk gives a file no fixed number, or a program holds each file
        for ever. The command must end, with the path and the reason. For the
        first one the stand-in counts the tries. For the second one it gives
        the tools a clock that only their own waits move.
trees   2 runs need 1 tree of a source, and one more needs a place that others
        hold. Each run has a folder of its own for the uses. The first one ends
        well in the first round, and is stopped in the second one. A run that
        got a lock from the system and asks for the same one again would never
        end. The stand-in of the lock ends it there with the number AGAIN, so
        only this stand may end with that number. A run that waits says why, and
        says it 1 time. So the trees are made only after the second wait of a
        run began (.again), and a line in each look is then there 2 times.
        3 more runs come after them. late and more wait at the gate of a run that
        waits, and last waits until more is there. Each says why before its first
        wait (it waits). more then waits behind the gate too (.some_of), and says
        nothing again. If the first run is stopped, the run with the same tree
        needs a place too, and can be the one behind the gate.
python  Each program that the rule starts itself ends with the seed, also after a
        broken claim, and no loop of theirs is without an end.
nested  A command in a case waits for ever if it takes the uses of that case
        again. ASKS sees that the command waits for a use, and ends it there.
        The 2 copies of the case wait for other things, such as the folder of
        the project, and that is no fault. The name of the outer case looks
        like a text with a variable (BRACED), and the command gets it as it is.
memory  A setting asks for more free memory than a machine has. Then 1 case runs
        at a time, and all of them still end. Tools that take notice of the
        memory ask the system for it while a case runs (ASKED). The programs of
        the case wait for that, or for the programs of a second case.
"""
import http.server
import os
import subprocess
import sys
import threading
import time

if sys.platform == 'win32':
    import _winapi
    import msvcrt

from core.locks import file_locked
from projects import drawn_libraries
from projects.claims import claim
from projects.drawn_libraries import STORE, with_libraries
from projects.languages import LANGUAGES
from projects.put_files import put_text, send_data
from projects.small_projects import HERE, draw_project
from projects.states import need_met, need_unseen, until, with_stand_ins
from projects.toml_text import toml_text
from projects.tools import need_ended

GATE = 'a run at the gate of a thing says 1 time why it waits'
PLACES = 'a run waits with a line for a free place to make a tree'
ONCE = 'a run waits with a line for the tree that another run makes, and makes none'
MACHINE = 'the places for trees are the same for a run with other uses'
BACK = 'a run gets what a stopped run held'
SLOT, TURN = 'only so many cases as stated use a thing at the same time', 'a run that waits gets its turn'
MEMORY = 'only 1 case runs with no free memory'
PARTS_OF = 'runs with the same number of a process write no file of each other'
GONE = 'what a stopped run left goes away'
BESIDE = 'a run waits for no other build folder'
ALONE = 'a run of the cases waits for a run that holds the folder'
HELD, ENDS = 'fetch waits for a run that holds the folder', 'a command beside others ends well'
FREE = 'a run waits for a file that another program holds'
STUCK = 'a try that never works ends with the path and the reason'
TWICE, WHOLE = '2 runs of a case that share a file are red', 'a case with all slots runs alone and 1 time'
NESTED = 'a command in a case takes no use of that case again'
NEEDS = 'a command in a case stops if it needs more than the case holds'
FAR = 'a command with lock folders of its own takes its uses'
STORES = drawn_libraries.STORES
CLAIMS = (SLOT, TURN, MEMORY, TWICE, WHOLE, PARTS_OF, GONE, HELD, ENDS, 'runs at the same time give the same outputs',
          BESIDE, NESTED, NEEDS, FAR,
          ALONE, 'a run with a shared thing ends well', 'each case runs', FREE,
          STUCK, PLACES, ONCE, MACHINE, BACK, GATE)
WINDOWS = sys.platform == 'win32'
FAULTS = {
    'a run makes a tree with no free place': (
        'syntax/c/syntax_tree.py', "with locks.one_of('dumps', SLOTS[0], 'the trees'):", 'if True:', PLACES),
    'a run never says that it waits for a place': (
        'core/locks.py', '                say()\n                paused()\n', '                paused()\n', PLACES),
    'a run says in each look that it waits for a place': (
        'core/locks.py', 'return functools.cache(functools.partial(print, ', 'return (functools.partial(print, ',
        PLACES),
    'a run at the gate says nothing': (
        'core/locks.py', "file_locked(name + '.gate', place, say))", "file_locked(name + '.gate', place))", GATE),
    'a run before the gate says nothing': (
        'core/locks.py', "file_locked(name + '.turn', place, say):", "file_locked(name + '.turn', place):", GATE),
    'a run behind the gate says it again': (
        'core/locks.py', 'with at_gate(name, machine_folder(), say):',
        "with at_gate(name, machine_folder(), said_once(group, 'a use %s, which other runs hold' % name)):", GATE),
    '2 runs make the same tree': (
        'syntax/c/syntax_tree.py', "with locks.uses_locked(['trees.' + key[-2:]], 'the trees', folder / 'locks'):",
        'if True:', ONCE),
    'the places for trees go with the uses': (
        'core/locks.py', "(name, at), machine_folder())", '(name, at), lock_folder())', MACHINE),
    'a run that waits never asks again': (
        'core/locks.py', '    while not SYSTEM.take_lock(handle):\n', '    while SYSTEM.take_lock(handle) or True:\n',
        BACK),
    'all projects of a folder have 1 lock': (
        'core/locks.py', 'def named_lock(place):\n', 'def named_lock(place):\n    place = lock_folder()\n', BESIDE),
    'a lock is tried again with no end': (
        'core/locks.py', 'for _ in range(TRIES):', 'while True:', STUCK),
    'a refused file is tried again with no end': (
        'core/own_writes.py', 'if time.monotonic() > end:', 'if not end:', STUCK),
    'nobody waits for the use of a thing': (
        'testing/held_uses.py', '    count = runs_at_once(names, slots, case, copies)\n',
        '    count, names = runs_at_once(names, slots, case, copies), []\n', SLOT),
    'a run that waits gets no turn': (
        'core/locks.py', "with file_locked(name + '.turn', place, say):",
        "with contextlib.nullcontext([paused() for _ in iter(Path('../all.txt').is_file, True)]\n"
        "                                     if Path.cwd().name == 'few_project' else ()):", TURN),
    'the memory of the PC does not count': (
        'core/memory.py', 'return not (self.floor and self.busy and', 'return not (False and', MEMORY),
    'the copies run one after the other': (
        'testing/case_runs.py', 'ThreadPoolExecutor(count)', 'ThreadPoolExecutor(1)', TWICE),
    'a case takes 1 slot and not all': (
        'testing/held_uses.py', "None if 'slots' in case else count", 'count', WHOLE),
    'a command in a case takes the uses of the case again': (
        'testing/case_runs.py', 'USES: uses or False', 'USES: False', NESTED),
    'the name of a case is a text with variables': (
        'testing/test_process.py', 'env[name] = str(value)', 'env[name] = expand(str(value), values)', NESTED),
    'a command in a case takes any other use': ('testing/held_uses.py', '    if lost:\n', '    if False:\n', NEEDS),
    'a command in a case takes each slot': ('testing/held_uses.py', '    if part:\n', '    if False:\n', NEEDS),
    'the locks of another folder count as held': (
        'testing/held_uses.py', ' if Path(path).parent in (lock_folder(), machine_folder())}', '}', FAR),
    'a run names its file by its process': (
        'fetching/download.py', 'part = own_name(kept)',
        "part = kept.with_name('%s.%d.part' % (kept.name, __import__('os').getpid()))", PARTS_OF),
    'a text has 1 fixed name before it is whole': (
        'core/files.py', '_put_by_part(own_name(path), path', "_put_by_part(path.with_name(path.name + '.part'), path",
        PARTS_OF),
    'fetch works in the folder of another run': (
        'fetching/fetch.py', "            folder_held(Path(values['build']).resolve())\n", '            pass\n', HELD),
    'the cases of the tools run in the folder of another run': (
        'testing/test.py', "        folder_held(Path(values['build']).resolve())\n        return config, values, []\n",
        '        return config, values, []\n', ALONE),
    'what a stopped run left stays': (
        'core/own_writes.py', 'time.time() - left.stat().st_mtime > OLD:', 'False:', GONE)}
FAULTS_OF = {'Windows': {
    'a run does not wait for a file': ('core/own_writes.py', 'if time.monotonic() > end:', 'if True:',
        'PermissionError: [', FREE)}}
TOGETHER = (('build',), ('test',), ('pack',))
SPEAKER, SLOTS, MANY, PATIENCE = 'tests/speaker.py', 3, 6, 100
WORKERS, COPIES, AGAIN = 4, 2, 9
LINES = 20000
STAND_IN = '''import os
import sys

os.getpid = lambda: 7
sys.path.insert(0, sys.argv[1])
from fetching.download import mirrors_of

fetch = {'archives': 'archives', 'mirrors_age': 0, 'mirror_timeout': 100, 'mirror_rate': 0, 'mirror_size': 0}
print(*mirrors_of({'mirrors': sys.argv[2], 'source': 'it'}, fetch, 'a.zip'), sep='\\n')
'''
WRITER = '''import os
import sys
import time
from pathlib import Path

os.getpid = lambda: 7
sys.path.insert(0, sys.argv[1])
from core.files import write_whole

replace, (path, text, here, go) = os.replace, sys.argv[2:]


def later(*words):
    Path(here).touch()
    for _ in range(%d):
        if Path(go).is_file():
            return replace(*words)
        time.sleep(0.05)
    sys.exit('nobody let this run go on')


os.replace = later
write_whole(Path(path), text)
''' % (PATIENCE * 20)
TREES = '''import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from core import locks
from core.machine import SYSTEM
from syntax.c.syntax_tree import SLOTS, kept_tree

paused, takes, gives, mine, given_back, waits = (
    locks.paused, SYSTEM.take_lock, SYSTEM.give_lock, set(), [], [])


def taken(handle):
    if handle in mine:
        print('the system gave this run a lock, and the run asks for the same lock again', flush=True)
        os._exit(%d)
    got = takes(handle)
    mine.update([handle] if got else [])
    return got


def given(handle):
    mine.discard(handle)
    given_back.append(handle)
    return gives(handle)


def waited():
    if not waits:
        print('it waits', flush=True)
    waits.append(name)
    if len(waits) == 2:
        Path(marks, name + '.again').touch()
    Path(marks, '%%s.%%s' %% (name, sys._getframe(1).f_code.co_name)).touch()
    paused()


SYSTEM.take_lock, SYSTEM.give_lock, locks.paused = taken, given, waited
folder, key, slots, marks, name = sys.argv[2:]
SLOTS[0] = int(slots)


def make():
    Path(marks, name + '.start').touch()
    for _ in range(%d):
        if Path(marks, name + '.go').is_file():
            return [name]
        time.sleep(0.02)
    sys.exit('nobody let this run go on')


print(json.dumps(kept_tree(Path(folder), key, make)), flush=True)
if not given_back or mine:
    sys.exit('the stand-ins of take_lock and give_lock see nothing: %%s %%s' %% (given_back, mine))
''' % (AGAIN, PATIENCE * 50)
KEEPER = '''import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from core import own_writes
from core.files import write_whole


class Clock:
    def __getattr__(self, name):
        return getattr(time, name)

    def monotonic(self):
        return 0.0

    def sleep(self, seconds):
        Path(sys.argv[4]).touch()
        time.sleep(seconds)


own_writes.time = Clock()
write_whole(Path(sys.argv[2]), sys.argv[3])
'''
SHARES = 0, 3
TRIED = '''from core import locks, own_writes

tries, now, begun = [], [0.0], {}


class Clock:
    def __getattr__(self, name):
        return getattr(time, name)

    def monotonic(self):
        return now[0]

    def sleep(self, seconds):
        met('the sleep of own_writes')
        now[0] += seconds


def other_file(*_):
    if sys._getframe(1).f_code.co_name == 'holds_name':
        met('holds_name')
        tries.append(1)
    if len(tries) > locks.TRIES:
        seen('a try comes after the last one, which is the try %d' % locks.TRIES)
    return False


def refused(source, target, **_):
    spent = now[0] - begun.setdefault(str(source), now[0])
    if spent > 2 * own_writes.HELD:
        seen('a try comes after %g seconds, and the last one is after %g' % (spent, own_writes.HELD))
    raise PermissionError(13, 'no', str(source), None, str(target))


own_writes.time = Clock()
'''
ASKED = '''from core.machine import SYSTEM

free = SYSTEM.free_memory


def free_memory():
    if sys._getframe(1).f_code.co_name == 'is_free':
        Path(%r).touch()
    return free()


SYSTEM.free_memory = free_memory
'''
NO_SLOT = '''from core import locks

free = locks.free_one


def free_one(name, count):
    found = free(name, count)
    if found is None:
        Path(%r).touch()
    return found


locks.free_one = free_one
'''
COUNTED = '''import concurrent.futures, types

from testing import case_runs


class Pool(concurrent.futures.ThreadPoolExecutor):
    def __init__(self, count):
        super().__init__(count)
        self.free = count
        met('the pool of the copies')

    def submit(self, *given):
        self.free -= 1
        if self.free < 0:
            Path(%r).touch()
        return super().submit(*given)


case_runs.concurrent = types.SimpleNamespace(futures=types.SimpleNamespace(ThreadPoolExecutor=Pool))
'''
NEVER = {'os.path.samestat = other_file': ('holds_name', 'folder.lock', 'gives a file no fixed number'),
         'os.replace = refused': ('the sleep of own_writes', '.part', 'refused for 5 seconds')}
ASKS = '''from core import locks

paused = locks.paused


def asked():
    frame = sys._getframe(1)
    while frame:
        if frame.f_code.co_name == 'held_uses':
            seen('a command in a case waits for a use')
        frame = frame.f_back
    paused()


locks.paused = asked
'''
INNER = '''import os
import subprocess
import sys

root, place, *words = sys.argv[1:]
own, hook = ({'MC23T_LOCKS': place, 'MC23T_MACHINE': place}, ()) if place != 'same' else ({}, %r)
sys.exit(subprocess.run(
    [sys.executable, *hook, *words], cwd=root, env={**os.environ, 'MTC_ROOT': root, **own}).returncode)
''' % (with_stand_ins(ASKS),)
ALL_MEMORY, FORMS = 1 << 60, ('plain', 'rows', 'seeds')
BRACED = 'reads {%s} 2 times', '%s goes to {out}'


def worked(draw, count, act, **keys):
    return [{'name': draw.word(), 'run': ['{python}', '{root}/' + SPEAKER, act, 'end=0'],
             'claims': {'status': 0, 'line': ['done']},
             'process': 'status', 'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}, **keys}
            for _ in range(count)]


def with_cases(project, cases, test):
    return project.changed(more=(
        (SPEAKER, (HERE / 'tests' / 'projects' / 'speaker.py').read_text(encoding='utf-8')),
        ('.toolchain/config/uses.toml', toml_text({'test': test})),
        ('tests/cases/main.toml', toml_text({'code': ['src/*/*'], 'case': cases}))))


def spans_of(place):
    return [tuple(map(float, path.read_text(encoding='utf-8').split())) for path in place.glob('*.end')]


def most_at_once(spans):
    now, most = 0, 0
    for _, step in sorted([(start, 1) for start, _ in spans] + [(end, -1) for _, end in spans]):
        now += step
        most = max(most, now)
    return most


def together(draw, world, project):
    single, root = world.folder('alone', project), world.folder('together', project)
    for words in TOGETHER:
        world.need_good(single, *words)
    ends = [world.tools.end(one) for one in [world.tools.begin(root, *words) for words in draw.order(TOGETHER)]]
    claim(not any(end.status for end in ends), '%s: not %s' % (ENDS, [
        end.text[-900:] for end in ends if end.status]))
    one, other = world.outputs(single), world.outputs(root)
    differ = sorted(name for name in {*one, *other} if one.get(name) != other.get(name))
    claim(not differ, 'runs at the same time give the same outputs: not %s' % differ)
    return sorted(one)


def ended_well(world, runs):
    for end in [world.tools.end(one) for one in runs]:
        claim(end.status == 0, 'a run with a shared thing ends well: %d: %s' % (end.status, end.text[-1500:]))


def turns(draw, world, project):
    slots, waits = 1 + draw.below(SLOTS), world.place / 'waits.txt'
    test = {'workers': WORKERS, 'uses': {'thing': {'files': ['src/**'], 'slots': slots} if slots > 1 else ['src/**']}}
    places = world.place / 'many', world.place / 'few'
    roots = [world.folder(place.name + '_project',
                          with_cases(project, worked(draw, count, 'during=' + place.as_posix()), test))
             for place, count in zip(places, (MANY, 1))]
    for place, root in zip(places, roots):
        place.mkdir(parents=True)
        world.need_good(root, 'build')
    own = {'MC23T_LOCKS': str(world.place / 'locks'), 'MC23T_MACHINE': str(world.place / 'locks')}
    many = world.tools.begin(roots[0], 'test', more=own)
    each = min(slots, COPIES)
    until(TURN + ': the first project holds the thing', lambda: len(list(places[0].glob('*.start'))) >= each, many)
    few = world.tools.begin(roots[1], 'test', more={**own, 'MTC_WAITS': str(waits)})
    until(SLOT + ': the second project waits, or more cases than slots run',
          lambda: waits.is_file() or sum(len(list(place.glob('*.start'))) for place in places) > slots, few)
    (world.place / 'go.txt').touch()
    until(TURN + ': each case of the first project starts',
          lambda: len(list(places[0].glob('*.start'))) >= MANY * each, many)
    (world.place / 'all.txt').touch()
    ended_well(world, (many, few))
    first, second = map(spans_of, places)
    most = most_at_once(first + second)
    claim(most <= slots, '%s: %d and not %d' % (SLOT, most, slots))
    claim(len(first) == MANY * each and len(second) == each,
          'each case runs: only %d and %d' % (len(first), len(second)))
    claim(second[0][0] < max(start for start, _ in first), '%s: not the run with 1 case' % TURN)
    return slots


def memory(draw, world, project):
    place = world.place / 'memory'
    place.mkdir(parents=True)
    root = world.folder('memory_project', with_cases(
        project, worked(draw, 3, 'beside=%d %s' % (COPIES + 1, place.as_posix())),
        {'memory_floor': ALL_MEMORY, 'workers': WORKERS}))
    world.need_good(root, 'test', hook=with_stand_ins(ASKED % (place / 'waits.txt').as_posix()))
    spans = spans_of(place)
    claim(most_at_once(spans) <= COPIES and len(spans) == 3 * COPIES, '%s: %d at once, and %d runs' % (
        MEMORY, most_at_once(spans), len(spans)))
    claim((place / 'waits.txt').is_file(), '%s: is_free does not ask for the memory while a case runs' % MEMORY)


def whole(draw, world, project):
    place, counts = world.place / 'whole', [1 + draw.below(2) for _ in range(2)]
    place.mkdir(parents=True)
    slots, hook = sum(counts) + draw.below(2), with_stand_ins(NO_SLOT % (place / 'waits.txt').as_posix())
    test = {'workers': WORKERS, 'uses': {'thing': {'files': ['src/**'], 'slots': slots}}}
    roots = [world.folder('whole_%d' % at, with_cases(
        project, worked(draw, count, 'beside=2 ' + place.as_posix(), slots='all'), test))
        for at, count in enumerate(counts)]
    for root in roots:
        world.need_good(root, 'build')
    own = {'MC23T_LOCKS': str(world.place / 'locks'), 'MC23T_MACHINE': str(world.place / 'locks')}
    ended_well(world, [world.tools.begin(root, 'test', hook=hook, more=own) for root in roots])
    spans = spans_of(place)
    claim(most_at_once(spans) == 1 and len(spans) == sum(counts), '%s: %d at once, and %d runs of %d cases' % (
        WHOLE, most_at_once(spans), len(spans), sum(counts)))
    claim((place / 'waits.txt').is_file(), '%s: free_one never finds that all slots are taken' % WHOLE)


def uses_of(slots, *more):
    return {'uses': {'place': ['src/**'], 'thing': {'files': ['src/**'], 'slots': slots},
                     **dict.fromkeys(more, ['src/**'])}}


def nested(draw, world, project):
    slots, far = COPIES + draw.below(SLOTS - 1), world.place / 'far'
    every, told = {'slots': 'all'}, 'it runs in the case main: '
    for at, (what, given, asked, more, place, green) in enumerate((
            (NESTED, {}, {}, (), 'same', True), (NESTED, every, every, (), 'same', True),
            (NEEDS, {}, {}, ('more',), 'same', False),
            (NEEDS, {}, every, (), 'same', False), (FAR, {}, every, ('more',), far.as_posix(), True))):
        if world.aimed not in ('', what):
            continue
        inner = world.folder('inner%d' % at, with_cases(
            project, worked(draw, 1, 'say=done', **asked), uses_of(slots, *more)))
        [case] = worked(draw, 1, 'say=done', **given)
        case['run'] = ['{python}', '{root}/tests/inner.py', inner.as_posix(), place,
                       (world.tools.home / 'src' / 'code' / 'commands.py').as_posix(), 'test']
        case['claims'], case['false'] = {'status': 0}, {**case['false'], 'breaks': 'status'}
        case['name'] = BRACED[at % len(BRACED)] % case['name']
        outer = with_cases(project, [case], uses_of(slots))
        root = world.folder('outer%d' % at, outer.changed(more=(*outer.more, ('tests/inner.py', INNER))))
        said = world.tools.end(world.tools.begin(root, 'test'), late=what)
        need_unseen('%s: %d' % (what, at), said)
        claim((said.status == 0) == green and (told + case['name'] in said.text) != green, '%s: %d: %d: %s' % (
            what, at, said.status, said.text[-1500:]))
    return slots


def with_file(draw, form, place, met):
    met.mkdir(parents=True)
    own, claims = 'own=%s/%s|%s' % (place, draw.word(), met.as_posix()), {'line': ['done']}
    run, other = ['{python}', '{root}/' + SPEAKER], ['{python}', '-c', 'print()']
    case = {'name': draw.word(), 'claims': {'status': 0, **claims}, 'process': 'status'}
    if form == 'rows':
        rows = [{'name': draw.word(), 'in': one, 'claims': {'line': [said]}, 'kind': 'message',
                 'false': {'in': 'say=no', 'breaks': 'line'}} for one, said in ((own, 'done'), ('say=yes', 'yes'))]
        return {'name': case['name'], 'run': [*run, 'rows', '0'], 'claims': {'status': 0}, 'rows': rows}
    if form == 'plain':
        return {**case, 'run': [*run, own], 'false': {'run': other, 'breaks': 'line'}}
    case['claims']['inputs'] = True
    return {**case, 'run': [*run, own, 'seeds={seeds}'], 'seeds': draw.order(range(9))[:2 + draw.below(3)],
            'false': {'run': [*other, '{seeds}'], 'breaks': 'line'}}


def twice(draw, world, project):
    met, places = world.place / 'met', ('{case}', '{root}/build')
    cases = {(form, place): with_file(draw, form, place, met / ('%s%d' % (form, at)))
             for form in FORMS for at, place in enumerate(places)}
    waits = met / 'waits.txt'
    said = world.run(world.folder('twice', with_cases(project, list(cases.values()), {})), 'test',
                     hook=with_stand_ins(COUNTED % waits.as_posix()))
    for (form, place), case in cases.items():
        green = '%s: as written' % case.get('rows', [case])[0]['name'] in said.text.splitlines()
        claim(green == (place == '{case}'), '%s: the %s in %s is %s, and %s: %s' % (
            TWICE, form, place, 'green' if green else 'red',
            'a copy waits for the end of the other one' if waits.is_file() else 'no copy waits', said.text[-1200:]))
    need_met(TWICE, said, 'the pool of the copies')


class Mirrors(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self):
        name = self.path[1:]
        data = b''.join(b'https://%s.example.org/%d\n' % (name.encode(), at) for at in range(LINES))
        self.send_response(200)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        send_data(self.wfile, data[:len(data) // 2])
        if name != self.server.first or self.server.over.wait(PATIENCE):
            send_data(self.wfile, data[len(data) // 2:])

    do_GET = answer


def both_ends(world, server, names, store, folder):
    runs = []
    for name in names:
        runs.append(python(world, STAND_IN, world.tools.home / 'src' / 'code', 'http://127.0.0.1:%d/%s' % (
            server.server_port, name), env={**os.environ, 'MTC_STORE': str(store)}))
        until(PARTS_OF + ': the first run has half of its list',
              lambda: sum(len(read_or_none(path)) for path in folder.iterdir()) > LINES, runs[0])
    second = stood(world, runs[1])
    server.over.set()
    return stood(world, runs[0]), second


def read_or_none(path):
    try:
        return path.read_bytes()
    except OSError:
        return b''


def parts(draw, world, _):
    names, store = [draw.word() for _ in range(2)], world.place / 'store_of_parts'
    kept, new = store / 'archives' / 'zig-mirrors.txt', time.time()
    kept.parent.mkdir(parents=True)
    rows = [('%016x' % draw.number(), 9), ('%016x' % draw.number(), 0), (draw.word(), 9)]
    for name, age in rows:
        left = kept.with_name('%s.%s.part' % (kept.name, name))
        put_text(left, 'it')
        os.utime(left, (new - age * 86400,) * 2)
    young = {'%s.%s.part' % (kept.name, name) for name, _ in rows[1:]}
    with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Mirrors) as server:
        server.first, server.over = names[0], threading.Event()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        ends = both_ends(world, server, names, store, kept.parent)
        server.shutdown()
    for name, end in zip(names, ends):
        wanted = ['https://%s.example.org/%d/a.zip?source=it' % (name, at) for at in range(LINES)]
        claim(sorted(end.lines()) == sorted(wanted), '%s: the run for %s has %d lines: %s' % (
            PARTS_OF, name, len(end.lines()), end.text[:300]))
    left = {path.name for path in kept.parent.iterdir()} - {kept.name}
    claim(left == young, '%s: %s is there, and not only %s' % (GONE, sorted(left), sorted(young)))
    return names


def python(world, *words, **how):
    world.tools.begun.append(subprocess.Popen([sys.executable, '-c', *map(str, words)], stdin=subprocess.DEVNULL,
                                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **how))
    return world.tools.begun[-1]


def stood(world, run, ends=(0,), **how):
    said = world.tools.end(run, **how)
    world.tools.need_stand(said.status, said.text, ends)
    return said


def texts(draw, world, _):
    folder, names = world.place / 'texts', [draw.word() for _ in range(2)]
    folder.mkdir(parents=True)
    path, here, go = (folder / name for name in ('kept.txt', 'here', 'go'))
    code = world.tools.home / 'src' / 'code'
    first = python(world, WRITER, code, path, names[0], here, go)
    until(PARTS_OF + ': the first run has its text beside the file', here.is_file, first)
    second = stood(world, python(world, WRITER, code, path, names[1], folder / 'other', here))
    beside = [one.read_text(encoding='utf-8') for one in folder.glob('*.part')]
    if beside != names[:1]:
        world.tools.over(first)
    claim(beside == names[:1], '%s: beside the file is %s and not the text of the first run: %s' % (
        PARTS_OF, beside, names[0]))
    between = path.read_text(encoding='utf-8') if path.is_file() else ''
    go.touch()
    ends = [stood(world, first), second]
    found = [between, path.read_text(encoding='utf-8')]
    claim(not any(end.status for end in ends) and found == names[::-1], '%s: %s and not %s: %s' % (
        PARTS_OF, found, names[::-1], [end.text[-300:] for end in ends]))
    return names


def tree_run(world, place, key, slots, name):
    own = {'MC23T_MACHINE': str(place), 'MC23T_LOCKS': str(place / ('uses_' + name))}
    return python(world, TREES, world.tools.home / 'src' / 'code', place / 'trees', key, slots, place, name,
                  env={**os.environ, **own})


def begun_or_waits(place, name):
    return any((place / (name + form)).is_file() for form in ('.start', '.again'))


def round_of_trees(draw, world, place, stops):
    slots = 1 + draw.below(2)
    keys = ['%030x%02x' % (draw.below(1 << 60), at) for at in draw.order(range(256))[:slots + 3]]
    names = ['first%d' % at for at in range(slots)] + ['same', 'other', 'late', 'more', 'last']
    place.mkdir(parents=True)
    runs = []
    for name, key in zip(names, [*keys[:-3], keys[0], keys[-3], keys[0], *keys[-2:]]):
        runs.append(tree_run(world, place, key, slots, name))
        until(ONCE + ': each run makes its tree or waits', lambda: begun_or_waits(place, name), runs[-1])
    early = {name for name in names[slots:] if (place / (name + '.start')).is_file()}
    if stops:
        runs[0].kill()
        need_ended(runs[0])
    (place / 'first0.go').touch()
    if not early:
        until(GATE + ': a run at the gate comes behind it', lambda: any(
            (place / (name + '.some_of')).is_file() for name in ('more', 'last', 'same')), runs[-1])
    for name in names:
        (place / (name + '.go')).touch()
    return early, [stood(world, one, (0, AGAIN), most=PATIENCE, late=BACK) for one in runs[stops:]]


def trees(draw, world, _):
    for stops in (False, True):
        early, ends = round_of_trees(draw.inner(str(stops)), world, world.place / ('trees%d' % stops), stops)
        same, other, late, *last = ends[-5:]
        claim(same.text.count('waits for the use trees.') == 1 and 'same' not in early, '%s: %s' % (
            ONCE, same.text[-900:]))
        claim('other' not in early, '%s: it made its tree at once' % (MACHINE if world.aimed == MACHINE else PLACES))
        claim(other.text.count('waits for a use dumps, which other runs hold') == 1, '%s: %s' % (
            PLACES, other.text[-900:]))
        for end, what in ((late, 'the use trees.'), *((one, 'a use dumps, which other runs hold') for one in last)):
            claim(end.text.count('waits for ' + what) == 1 and 'waits for ' in end.text.partition('it waits')[0],
                  '%s: %s' % (GATE, end.text[-900:]))
        claim(not any(end.status for end in ends), '%s: %s' % (BACK, [end.text[-600:] for end in ends]))
        wanted = '["%s"]' % ('same' if stops else 'first0')
        claim(same.lines()[-1] == wanted, '%s: it answers %s and not %s' % (
            BACK if stops else ONCE, same.lines()[-1], wanted))
    return early


def held_file(path, shares):
    if not WINDOWS:
        return path.open('rb')
    handle = _winapi.CreateFile(str(path), _winapi.GENERIC_READ, shares, 0, _winapi.OPEN_EXISTING, 0, 0)
    return open(msvcrt.open_osfhandle(handle, os.O_RDONLY), 'rb')


def held(draw, world, _):
    folder, names = world.place / 'held', []
    folder.mkdir(parents=True)
    path = folder / 'kept.txt'
    put_text(path, 'old')
    for shares in draw.order(SHARES):
        names.append(draw.word())
        here, reader = folder / ('here%d' % shares), held_file(path, shares)
        run = python(world, KEEPER, world.tools.home / 'src' / 'code', path, names[-1], here)
        until(FREE + ': the run ends, or waits to try again', here.is_file, run)
        reader.close()
        end, text = stood(world, run), path.read_text(encoding='utf-8')
        claim(end.status == 0 and text == names[-1], '%s: it has %s and not %s: %s' % (
            FREE, text, names[-1], end.text[-600:]))
        claim(here.is_file() == WINDOWS, '%s: the sleep of own_writes comes only on Windows' % FREE)
    return names


def fetched(draw, world, project):
    tools, waits = world.tools.with_store(STORE), world.place / 'fetch_waits.txt'
    stands = world.place / 'beside_waits.txt'
    root = world.folder('fetched', with_libraries(draw, project))
    next_to = world.folder('beside', with_libraries(draw, project))
    with file_locked('folder', root / 'build'), file_locked('folder', tools.store):
        run = tools.begin(root, 'fetch', more={'MTC_WAITS': str(waits)})
        until(HELD + ': the run waits for the folder', waits.is_file, run)
        other = tools.begin(next_to, 'fetch', more={'MTC_WAITS': str(stands)})
        until(BESIDE + ': the run in the other folder ends or waits', stands.is_file, other)
        if stands.is_file():
            tools.over(other)
        early = [path.as_posix() for path in (root / 'build').rglob('fetched.txt')]
    claim(not stands.is_file(), '%s: it waits: %s' % (BESIDE, tools.end(other).text))
    end = tools.end(run)
    claim(waits.is_file() and not early, '%s: it got %s: %s' % (HELD, early, end.text[-600:]))
    claim(end.status == 0 and any((root / 'build').rglob('fetched.txt')),
          '%s: not fetch: %s' % (ENDS, end.text[-900:]))


def stuck(draw, world, project):
    root = world.folder('stuck', project)
    for change, (name, *wanted) in NEVER.items():
        said = world.tools.end(world.tools.begin(root, 'build', hook=with_stand_ins(TRIED + change)),
                               late='%s: %s' % (STUCK, change))
        need_unseen('%s: %s' % (STUCK, change), said)
        claim(said.status == 1 and 'Traceback' not in said.text and all(one in said.text for one in wanted),
              '%s: %s: %d: %s' % (STUCK, change, said.status, said.text[-1200:]))
        need_met('%s: %s' % (STUCK, change), said, name)


def alone(draw, world, project):
    way = draw.pick(((), ('--break',)))
    waits, root = world.place / 'test_waits.txt', world.folder('tools', with_cases(
        project, worked(draw, 1, 'say=done'), {}))
    with file_locked('folder', root / 'build'):
        run = world.tools.begin(root, 'test', '--toolchain', *way, more={'MTC_WAITS': str(waits)})
        until(ALONE + ': the run waits for the folder', waits.is_file, run)
        early = [path.as_posix() for path in (root / 'build').glob('*/scratch/cases/*')]
    end = world.tools.end(run)
    claim(waits.is_file() and not early, '%s: it made %s: %s' % (ALONE, early, end.text[-900:]))
    claim(end.status == 0 and 'waits for another run in' in end.text, '%s: not test %s: %s' % (
        ENDS, way, end.text[-900:]))
    return way


def holds(draw, world):
    project = draw_project(draw, languages=draw.some(LANGUAGES, 1)[:1])
    found = []
    for part, claims in PARTS:
        if world.aimed in ('', *claims):
            found.append(part(draw.inner(part.__name__), world, project))
    return repr((project.name, found))


PARTS = ((together, CLAIMS[8:10]), (turns, (SLOT, TURN)), (memory, (MEMORY,)), (twice, (TWICE,)), (whole, (WHOLE,)),
         (nested, (NESTED, NEEDS, FAR)),
         (parts, (PARTS_OF, GONE)),
         (texts, (PARTS_OF,)), (held, (FREE,)), (fetched, (HELD, BESIDE)),
         (trees, (PLACES, ONCE, MACHINE, BACK, GATE)), (alone, (ALONE,)),
         (stuck, (STUCK,)))
