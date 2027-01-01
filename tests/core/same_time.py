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
        run keeps the file until the second one wants it, for MEET seconds.
        With the fault of this claim no second one comes, so the time is short.
whole   2 worktrees use the same thing, and each case takes all its slots. So
        1 case runs at a time, and each case runs 1 time.
SLOTS   So many cases of the machine can use the thing at the same time.
MANY    The first project has so many cases, and the second one has 1. That one
        must not wait until the first project has no case left.
turns   The first cases hold the thing until the second project waits for it. So
        the rule needs no luck with the time.
WORKERS More than SLOTS, also on a machine with few processors. So a run that
        does not wait has too many cases at once.
parts   2 runs take the list of the mirrors into 1 store. A stand-in gives both
        the same number of a process, as 2 containers do. The first one has half
        of its list when the second one starts and ends. The server gives each
        one a list of its own, so a file that both write has lines of both.
texts   2 runs write 1 file with a different text. The first one has its text
        beside the file when the second one starts and ends.
held    A program of Windows can hold a file so that nobody reads it, or so that
        nobody replaces it. The rule does both while a run writes the file.
fetched The rule holds the folder of a project, as a build does.
alone   A case empties its folder before it runs. The cases of the tools need
        no build, and 2 runs of them would use the same folders.
LINES   So many that half of them is more than Python keeps in its memory for
        a file. Windows gives the size of an open file too late, so the rule
        reads the bytes.
stuck   A disk gives a file no fixed number, or a program holds each file
        for ever. The command must end, with the path and the reason.
trees   2 runs need 1 tree of a source, and one more needs a place that others
        hold. Each run has a folder of its own for the uses. The first one ends
        well in the first round, and is stopped in the second one.
nested  A command in a case waits for ever if it takes the uses of that case
        again. The time limit of the case does not count while a command waits.
        So the rule stops the run, and that is the broken claim.
memory  A setting asks for more free memory than a machine has. Then 1 case runs
        at a time, and all of them still end.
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
from projects.small_projects import HERE, draw_project, files_of
from projects.toml_text import toml_text
from projects.tools import need_ended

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
          STUCK, PLACES, ONCE, MACHINE, BACK)
WINDOWS = sys.platform == 'win32'
FAULTS = {
    'a run makes a tree with no free place': (
        'syntax/c/syntax_tree.py', "with locks.one_of('dumps', SLOTS[0], 'the trees'):", 'if True:', PLACES),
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
        'core/locks.py', "with file_locked(name + '.turn', place):",
        "with contextlib.nullcontext([paused() for _ in range(20) if Path.cwd().name == 'few_project']):",
        TURN),
    'the memory of the PC does not count': (
        'core/memory.py', 'return not (self.floor and self.busy and', 'return not (False and', MEMORY),
    'the copies run one after the other': (
        'testing/case_runs.py', 'ThreadPoolExecutor(count)', 'ThreadPoolExecutor(1)', TWICE),
    'a case takes 1 slot and not all': (
        'testing/held_uses.py', "None if 'slots' in case else count", 'count', WHOLE),
    'a command in a case takes the uses of the case again': (
        'testing/case_runs.py', 'USES: uses or False', 'USES: False', NESTED),
    'a command in a case takes any other use': ('testing/held_uses.py', '    if lost:\n', '    if False:\n', NEEDS),
    'a command in a case takes each slot': ('testing/held_uses.py', '    if part:\n', '    if False:\n', NEEDS),
    'the locks of another folder count as held': (
        'testing/held_uses.py', ' if Path(path).parent in (lock_folder(), machine_folder())}', '}', FAR),
    'a run names its file by its process': (
        'fetching/download.py', 'part = own_name(kept)',
        "part = kept.with_name('%s.%d.part' % (kept.name, __import__('os').getpid()))", PARTS_OF),
    'a text has 1 fixed name before it is whole': (
        'core/files.py', 'part = own_name(path)', "part = path.with_name(path.name + '.part')", PARTS_OF),
    'fetch works in the folder of another run': (
        'fetching/fetch.py', "            folder_held(Path(values['build']).resolve())\n", '            pass\n', HELD),
    'the cases of the tools run in the folder of another run': (
        'testing/test.py', "        folder_held(Path(values['build']).resolve())\n        return config, values, []\n",
        '        return config, values, []\n', ALONE),
    'what a stopped run left stays': (
        'core/own_writes.py', 'time.time() - left.stat().st_mtime > OLD:', 'False:', GONE)}
FAULTS_OF = {'Windows': {
    'a run does not wait for a file': ('core/own_writes.py', 'if time.monotonic() > end:', 'if True:',
        FREE)}}
TOGETHER = (('build',), ('test',), ('pack',))
SPEAKER, SLOTS, MANY, PATIENCE = 'tests/speaker.py', 3, 6, 100
WORKERS, COPIES = 4, 2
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
    while not Path(go).is_file():
        time.sleep(0.05)
    replace(*words)


os.replace = later
write_whole(Path(path), text)
'''
TREES = '''import json
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from syntax.c.syntax_tree import SLOTS, kept_tree

folder, key, slots, marks, name = sys.argv[2:]
SLOTS[0] = int(slots)


def make():
    Path(marks, name + '.start').touch()
    while not Path(marks, name + '.go').is_file():
        time.sleep(0.02)
    return [name]


print(json.dumps(kept_tree(Path(folder), key, make)), flush=True)
'''
KEEPER = '''import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from core.files import write_whole

Path(sys.argv[4]).touch()
write_whole(Path(sys.argv[2]), sys.argv[3])
'''
SHARES, MOMENT, LONGEST = (0, 3), 0.5, 12
MEET = 50, 3
PATCHED = '''import os
import runpy
import sys
import time

began = []


def tried():
    began.append(time.monotonic())
    if began[-1] - began[0] > %d:
        print('the try has no end', flush=True)
        os._exit(9)


def refused(source, target, **_):
    tried()
    raise PermissionError(13, 'no', str(source), None, str(target))


%s
sys.argv = sys.argv[1:]
sys.path[0] = os.path.dirname(sys.argv[0])
runpy.run_path(sys.argv[0], run_name='__main__')
'''
NEVER = {'os.path.samestat = lambda *_: tried()': ('folder.lock', 'gives a file no fixed number'),
         'os.replace = refused': ('.part', 'refused for 5 seconds')}
INNER = '''import os
import subprocess
import sys

root, place, *words = sys.argv[1:]
own = {'MC23T_LOCKS': place, 'MC23T_MACHINE': place} if place != 'same' else {}
sys.exit(subprocess.run([sys.executable, *words], cwd=root, env={**os.environ, 'MTC_ROOT': root, **own}).returncode)
'''
ALL_MEMORY, SHORT, FORMS = 1 << 60, 2, ('plain', 'rows', 'seeds')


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


def until(happens, running):
    end = time.monotonic() + PATIENCE
    while time.monotonic() < end and running.poll() is None and not happens():
        time.sleep(0.05)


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
    until(lambda: len(list(places[0].glob('*.start'))) >= each, many)
    few = world.tools.begin(roots[1], 'test', more={**own, 'MTC_WAITS': str(waits)})
    until(lambda: waits.is_file() or any(places[1].glob('*.start')), few)
    (world.place / 'go.txt').touch()
    ended_well(world, (many, few))
    first, second = map(spans_of, places)
    most = most_at_once(first + second)
    claim(most <= slots, '%s: %d and not %d' % (SLOT, most, slots))
    claim(len(first) == MANY * each and len(second) == each,
          'each case runs: only %d and %d' % (len(first), len(second)))
    claim(second[0][0] < max(start for start, _ in first), '%s: not the run with 1 case' % TURN)
    return slots


def beside(world, name, count, place):
    return 'beside=%d %d %s' % (count, PATIENCE // 3 if world.aimed == name else SHORT, place.as_posix())


def memory(draw, world, project):
    place = world.place / 'memory'
    place.mkdir(parents=True)
    root = world.folder('memory_project', with_cases(
        project, worked(draw, 3, beside(world, MEMORY, COPIES + 1, place)),
        {'memory_floor': ALL_MEMORY, 'workers': WORKERS}))
    world.need_good(root, 'test')
    spans = spans_of(place)
    claim(most_at_once(spans) <= COPIES and len(spans) == 3 * COPIES, '%s: %d at once, and %d runs' % (
        MEMORY, most_at_once(spans), len(spans)))


def whole(draw, world, project):
    place, slots = world.place / 'whole', COPIES + draw.below(SLOTS - 1)
    place.mkdir(parents=True)
    test = {'workers': WORKERS, 'uses': {'thing': {'files': ['src/**'], 'slots': slots}}}
    counts = [1 + draw.below(2) for _ in range(2)]
    roots = [world.folder('whole_%d' % at, with_cases(
        project, worked(draw, count, beside(world, WHOLE, 2, place), slots='all'), test))
        for at, count in enumerate(counts)]
    for root in roots:
        world.need_good(root, 'build')
    own = {'MC23T_LOCKS': str(world.place / 'locks'), 'MC23T_MACHINE': str(world.place / 'locks')}
    ended_well(world, [world.tools.begin(root, 'test', more=own) for root in roots])
    spans = spans_of(place)
    claim(most_at_once(spans) == 1 and len(spans) == sum(counts), '%s: %d at once, and %d runs of %d cases' % (
        WHOLE, most_at_once(spans), len(spans), sum(counts)))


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
        outer, stated = with_cases(project, [case], uses_of(slots)), '.toolchain/project.toml'
        root = world.folder('outer%d' % at, outer.changed(more=(*outer.more, ('tests/inner.py', INNER), (
            stated, files_of(project)[stated].replace('timeout = 60', 'timeout = %d' % (20 if world.aimed else 60))))))
        said = world.tools.end(world.tools.begin(root, 'test'), PATIENCE // 2 if world.aimed else PATIENCE * 3, what)
        claim((said.status == 0) == green and (told + case['name'] in said.text) != green, '%s: %d: %d: %s' % (
            what, at, said.status, said.text[-1500:]))
    return slots


def with_file(draw, form, place, seconds, met):
    met.mkdir(parents=True)
    own, claims = 'own=%s/%s|%d|%s' % (place, draw.word(), seconds, met.as_posix()), {'line': ['done']}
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
    seconds, places = MEET[world.aimed == TWICE], ('{case}', '{root}/build')
    cases = {(form, place): with_file(draw, form, place, seconds, world.place / ('met_%s%d' % (form, at)))
             for form in FORMS for at, place in enumerate(places)}
    said = world.run(world.folder('twice', with_cases(project, list(cases.values()), {})), 'test')
    for (form, place), case in cases.items():
        green = '%s: as written' % case.get('rows', [case])[0]['name'] in said.text.splitlines()
        claim(green == (place == '{case}'), '%s: the %s in %s is %s: %s' % (
            TWICE, form, place, 'green' if green else 'red', said.text[-1200:]))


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
        runs.append(python(STAND_IN, world.tools.home / 'src' / 'code', 'http://127.0.0.1:%d/%s' % (
            server.server_port, name), env={**os.environ, 'MTC_STORE': str(store)}))
        until(lambda: sum(len(read_or_none(path)) for path in folder.iterdir()) > LINES, runs[0])
    second = world.tools.end(runs[1])
    server.over.set()
    return world.tools.end(runs[0]), second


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


def python(*words, **how):
    return subprocess.Popen([sys.executable, '-c', *map(str, words)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, **how)


def texts(draw, world, _):
    folder, names = world.place / 'texts', [draw.word() for _ in range(2)]
    folder.mkdir(parents=True)
    path, here, go = (folder / name for name in ('kept.txt', 'here', 'go'))
    code = world.tools.home / 'src' / 'code'
    first = python(WRITER, code, path, names[0], here, go)
    until(here.is_file, first)
    second = world.tools.end(python(WRITER, code, path, names[1], folder / 'other', here))
    between = path.read_text(encoding='utf-8') if path.is_file() else ''
    go.touch()
    ends = [world.tools.end(first), second]
    found = [between, path.read_text(encoding='utf-8')]
    claim(not any(end.status for end in ends) and found == names[::-1], '%s: %s and not %s: %s' % (
        PARTS_OF, found, names[::-1], [end.text[-300:] for end in ends]))
    return names


def tree_run(world, place, key, slots, name):
    own = {'MC23T_MACHINE': str(place), 'MC23T_LOCKS': str(place / ('uses_' + name)),
           'MTC_WAITS': str(place / (name + '.waits'))}
    return python(TREES, world.tools.home / 'src' / 'code', place / 'trees', key, slots, place, name,
                  env={**os.environ, **own})


def begun_or_waits(place, name):
    return any((place / (name + form)).is_file() for form in ('.start', '.waits'))


def round_of_trees(draw, world, place, stops):
    slots = 1 + draw.below(2)
    keys = ['%030x%02x' % (draw.below(1 << 60), at) for at in draw.order(range(256))[:slots + 1]]
    names = ['first%d' % at for at in range(slots)] + ['same', 'other']
    place.mkdir(parents=True)
    runs = []
    for name, key in zip(names, [*keys[:-1], keys[0], keys[-1]]):
        runs.append(tree_run(world, place, key, slots, name))
        until(lambda: begun_or_waits(place, name), runs[-1])
    early = {name for name in names[slots:] if (place / (name + '.start')).is_file()}
    if stops:
        runs[0].kill()
        need_ended(runs[0])
    for name in names:
        (place / (name + '.go')).touch()
    return early, [world.tools.end(one, most=PATIENCE // 3 if world.aimed == BACK else PATIENCE, late=BACK)
                   for one in runs[stops:]]


def trees(draw, world, _):
    for stops in (False, True):
        early, ends = round_of_trees(draw.inner(str(stops)), world, world.place / ('trees%d' % stops), stops)
        same, other = ends[-2:]
        claim('waits for the use trees.' in same.text and 'same' not in early, '%s: %s' % (ONCE, same.text[-900:]))
        claim('other' not in early, '%s: it made its tree at once' % (MACHINE if world.aimed == MACHINE else PLACES))
        claim('waits for a use dumps, which other runs hold' in other.text, '%s: %s' % (PLACES, other.text[-900:]))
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
        run = python(KEEPER, world.tools.home / 'src' / 'code', path, names[-1], here)
        until(here.is_file, run)
        time.sleep(MOMENT)
        reader.close()
        end, text = world.tools.end(run), path.read_text(encoding='utf-8')
        claim(end.status == 0 and text == names[-1], '%s: it has %s and not %s: %s' % (
            FREE, text, names[-1], end.text[-600:]))
    return names


def fetched(draw, world, project):
    tools, waits = world.tools.with_store(STORE), world.place / 'fetch_waits.txt'
    root = world.folder('fetched', with_libraries(draw, project))
    next_to = world.folder('beside', with_libraries(draw, project))
    with file_locked('folder', root / 'build'), file_locked('folder', tools.store):
        run = tools.begin(root, 'fetch', more={'MTC_WAITS': str(waits)})
        until(waits.is_file, run)
        other, late = tools.begin(next_to, 'fetch'), False
        try:
            need_ended(other, most=SHORT if world.aimed == BESIDE else PATIENCE)
        except subprocess.TimeoutExpired:
            late = True
            other.kill()
        early = [path.as_posix() for path in (root / 'build').rglob('fetched.txt')]
    claim(not late, '%s: %s' % (BESIDE, tools.end(other).text))
    end = tools.end(run)
    claim(waits.is_file() and not early, '%s: it got %s: %s' % (HELD, early, end.text[-600:]))
    claim(end.status == 0 and any((root / 'build').rglob('fetched.txt')),
          '%s: not fetch: %s' % (ENDS, end.text[-900:]))


def stuck(draw, world, project):
    root = world.folder('stuck', project)
    for change, wanted in NEVER.items():
        most = LONGEST if world.aimed == STUCK else PATIENCE
        said = world.tools.end(world.tools.begin(root, 'build', hook=('-c', PATCHED % (most, change))),
                               late='%s: %s' % (STUCK, change))
        claim(said.status == 1 and 'Traceback' not in said.text and all(one in said.text for one in wanted),
              '%s: %s: %d: %s' % (STUCK, change, said.status, said.text[-1200:]))


def alone(draw, world, project):
    way = draw.pick(((), ('--break',)))
    waits, root = world.place / 'test_waits.txt', world.folder('tools', with_cases(
        project, worked(draw, 1, 'say=done'), {}))
    with file_locked('folder', root / 'build'):
        run = world.tools.begin(root, 'test', '--toolchain', *way, more={'MTC_WAITS': str(waits)})
        until(waits.is_file, run)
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
         (trees, (PLACES, ONCE, MACHINE, BACK)), (alone, (ALONE,)),
         (stuck, (STUCK,)))
