# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""persons_files: no path of a setting, a case, a patch or a record leads a
command to a file of a person.

Each function of WAYS gives a project 1 path that leads out of the folder of the
tools, to a folder with files of a person. That folder is in the project or
beside it. After each command, all files of the person have the same bytes and
the same rights. The command also has to refuse the path. Else a path that no
command reads would prove nothing.

refused  A command that has to stop at the path. It runs 2 times, since the first
         run could leave a record for the second one. The folder has a license,
         since pack stops first at one in third_party that has none.
again    A check makes files in the folder of --out and holds no lock there. A
         second run of it must still know that folder.
links    A link in the build folder shows a folder or a file of the person.
         Windows lets no program with a guard make a link, so this is only for
         Linux.
kept     clean keeps what fetch got for each target.
WATCHER  Starts a command, and looks at each removal if another program could
         take the lock of the folder at that moment.
named    A run waits while the folder and its lock go away. Windows keeps a file
         that a program holds open, so this is only for Linux.
BESIDE   Another program removes each file of a folder 1 moment before the tool.
deep     A program of a test can make a path that is too long for each call of
         the system. This builds it from the lowest folder up, so no path that
         it uses is long. On Linux, nobody has the right to write into the
         highest folder.
TOO_LONG The error of Python on Windows for such a path. Linux gives an error of
         the system, which the tools tell in their own words.
no_right A folder on Linux with no right, or a file on Windows that is read only.
RACER    Makes and removes a folder, and asks for it at the same time. 2 copies
         of a case do that to the folder over them.
lone     A copy of the tools gets lines that write by themselves, and lines that
         only look like it. The check names the first ones only.
"""
import hashlib
import io
import os
import re
import shutil
import stat
import tomllib
import zipfile
from pathlib import Path

from core.machine import SYSTEM
from core.variables import this_target
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.put_files import put_text
from projects.small_projects import draw_project
from projects.toml_text import toml_text

WINDOWS = os.name == 'nt'
SAFE, STOPS = 'a file of a person stays as it is', 'a path out of our folders stops the command'
RACED = 'a folder of ours stays ours while it comes and goes'
GOES, ON = 'clean removes what it has no right to', 'a removal goes on after another program removed a file'
KEPT, HOLDS = 'clean keeps the sources of each target', 'distclean holds the folder until only the lock is there'
NAMED, LONE = 'a run that waited for distclean has a lock with a name', 'the check finds each write beside own_writes'
LINKED = 'a link goes, and what it shows stays'
DEEP = 'clean removes a path that is too long for the system'
AGAIN = 'the folder of --out is ours in each later run'
CLAIMS = (SAFE, STOPS, KEPT, HOLDS, RACED, GOES, DEEP, ON, AGAIN, *(() if WINDOWS else (NAMED, LINKED)), LONE)
DOOR = 'core/own_writes.py'
TOO_LONG = ('ValueError: lstat: path too long',) if WINDOWS else ()
FAULTS = {
    'each path is ours': (DOOR, '    return any(whole.is_relative_to(one)',
                          '    return True or any(whole.is_relative_to(one)', SAFE),
    'a path out of our folders is left out': (
        'building/old_outputs.py', '    for name in sorted(set(chain(*old.values())) - set(chain(*lists.values()))):\n',
        "    for name in {one for one in chain(*old.values()) if '..' not in one} - set(chain(*lists.values())):\n",
        STOPS),
    'clean keeps the sources of 1 target': (
        'building/clean.py', "for target in config['targets']:", "for target in list(config['targets'])[:1]:", KEPT),
    'no right is given': (DOOR, 'SYSTEM.let_delete(one)', 'pass', GOES),
    'no folder goes up': (DOOR, '    if len(os.fsencode(folder)) < FAR:', '    if folder:', *TOO_LONG, DEEP),
    'a file that is gone stops the removal': (
        DOOR, '        except FileNotFoundError:\n            return\n',
        '        except InterruptedError:\n            return\n',
        ON),
    'distclean gives the lock back first': (
        'building/clean.py', '    removed(build, {build / LOCK} if',
        '    os.close(lock) if args.everything else None\n    removed(build, {build / LOCK} if', HOLDS),
    'only a lock marks the folder of --out': (DOOR, '    os.close(lock_opened(mark))\n', '', AGAIN),
    'a write of a text is no write': ('../../tools/lone_writes.py', "'write_text', ", '', LONE)}
FAULTS_OF = {'Windows': {'the first answer of Windows counts': (
    'core/systems/windows.py', '    return found.replace(', '    return found or found.replace(',
    RACED)}, 'Linux': {
    'the highest folder gets no right': (DOOR, '            SYSTEM.let_delete(top)\n', '', DEEP),
    'a link is what it shows': (DOOR, '    return stat.S_ISLNK(found.st_mode) or', '    return', LINKED),
    'a lock with no name is a lock': (
        'core/locks.py', '        return os.path.samestat(', '        return True or os.path.samestat(', NAMED)}}
STORES = {'archives': ('archives',)}
FIRST, REFUSAL = 'first\nsecond\n', 'so the tools write nothing there'
PATCH = '--- a/{0}\n+++ b/{0}\n@@ -1,2 +1,2 @@\n first\n-second\n+changed\n'
FOLDERS = ('src/{0}', 'include/{0}', 'docs/{0}', 'third_party/{0}', 'data/{0}', '../beside/{0}')
WATCHER = """import os
import runpy
import sys

RECORD, BUILD = open(sys.argv[1], 'w', encoding='utf-8'), sys.argv[2]
LOCK, asks = os.path.join(BUILD, 'folder.lock'), []


def heard(event, given):
    machine = sys.modules.get('core.machine')
    if event not in ('os.remove', 'os.rmdir') or asks or not machine or os.path.basename(given[0]) in (
            'folder.lock', os.path.basename(BUILD)):
        return
    asks.append(event)
    handle = os.open(LOCK, os.O_RDWR)
    RECORD.write('free\\n' if machine.SYSTEM.take_lock(handle) else 'held\\n')
    RECORD.flush()
    os.close(handle)
    asks.clear()


sys.addaudithook(heard)
sys.argv = sys.argv[3:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
"""
BESIDE = """import os
import runpy
import sys

asks = []


def heard(event, given):
    if event == 'os.remove' and not asks and os.path.basename(os.path.dirname(given[0])) == 'shared':
        asks.append(event)
        os.unlink(given[0])
        asks.clear()


sys.addaudithook(heard)
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
"""
RACER = """import itertools
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(sys.argv[2]))
from core.own_writes import is_own

PLACE, ended = os.path.join(sys.argv[1], 'raced'), threading.Event()


def raced():
    while not ended.is_set():
        os.mkdir(PLACE)
        os.rmdir(PLACE)


other = threading.Thread(target=raced)
other.start()
answers = [is_own(os.path.join(PLACE, 'one')) for _ in range(300)]
ended.set()
other.join()
right, turns = os.path.realpath, itertools.count()
FORMS = (lambda path: '\\\\\\\\?\\\\' + right(path), lambda path: 'C:\\\\$Extend\\\\$Deleted\\\\7', right)
os.path.realpath = lambda path, **_: FORMS[next(turns) % 3](path)
answers += [is_own(os.path.join(PLACE, 'one')) for _ in range(30)] if sys.platform == 'win32' else []
print('%d of %d' % (sum(answers), len(answers)))
"""
WRITES = ('shutil.rmtree(one)', 'os.replace(one, two)', 'one.unlink()', "one.write_text('a', encoding='utf-8')",
          "open(one, 'w', encoding='utf-8')", "one.open('ab')", 'list(map(os.unlink, two))', 'one.replace(two)',
          'shutil.copy(one, two)', 'one.write_bytes(two)', 'from shutil import move', "zipfile.ZipFile(one, 'w')")
READS = ("one.replace('a', 'b')", "open(one, 'rb')", 'one.remove(two)', 'copy.copy(one)', "zipfile.ZipFile(one)",
         'one.read_text()', "open(os.devnull, 'w')")


def archive(**files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as made:
        for name, text in files.items():
            made.writestr(name, text)
    return out.getvalue()


def source_of(name, into, data, **more):
    return toml_text({'source': [{'name': name, 'url': 'third_party/%s.zip' % name, 'into': into, 'license': 'license',
                                  'sha256': hashlib.sha256(data).hexdigest(), **more}]})


def case_of(**keys):
    says = "print('ready', flush=True); input(); print('done')"
    row = {
        'name': 'a file is lost', 'run': ['{python}', '-c', says], 'process': 'script', 'kind': 'whole',
        'catches': 'a lost file', 'claims': {'status': 0, 'line': ['done']}, 'stdin': 'go\n',
        'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}, **keys}
    return 'tests/cases/lost.toml', toml_text({'case': [{key: one for key, one in row.items() if one is not None}]})


def scripted(step):
    return {'stdin': None, 'script': [{'wait': 'ready', **step, 'type': 'go'}]}


class Spot:
    def __init__(self, draw, target):
        self.word, self.target = draw.word(), target
        self.folder, self.name = draw.pick(FOLDERS).format(draw.word()), draw.word() + '.txt'
        self.path = self.folder + '/' + self.name

    def seen_from(self, base):
        return os.path.relpath(self.folder, base).replace(os.sep, '/')


def into_way(spot):
    data = archive(**{'a.txt': FIRST})
    return [('fetch',)], [(SETTINGS, source_of(spot.word, spot.folder, data)), (ZIP % spot.word, data)]


def patch_way(spot):
    data = archive(**{'a.txt': FIRST})
    place = spot.seen_from('build/third_party/' + spot.word) + '/' + spot.name
    text = 'diff --git a/{0} b/{0}\n'.format(place) + PATCH.format(place)
    return [('fetch',)], [(SETTINGS, source_of(spot.word, '{build}/third_party/' + spot.word, data, patches=[
        'third_party/lost.patch'])), (ZIP % spot.word, data), ('third_party/lost.patch', text)]


def top_way(spot):
    data = archive(**{'a.txt': FIRST})
    text = 'diff --git a/{0} b/{0}\n'.format(spot.name) + PATCH.format(spot.name)
    return [('fetch',)], [(SETTINGS, source_of(
        spot.word, '{build}/third_party/' + spot.word, data, patches=['third_party/lost.patch'],
        top=spot.seen_from('build/third_party/' + spot.word))), (ZIP % spot.word, data),
        ('third_party/lost.patch', text)]


def record_way(spot):
    base = 'build/%s/scratch' % spot.target
    return [('build',)], [(base + '/obj/out_files.json', '{"%s": ["%s/%s"]}' % (
        spot.word, spot.seen_from(base), spot.name))]


def package_way(spot):
    base = 'build/%s' % spot.target
    return [('pack',)], [(base + '/scratch/obj/dist_files.json', '{"%s": ["%s/%s"]}' % (
        spot.word, spot.seen_from(base), spot.name))]


def compose_way(spot):
    return [('build',)], [(SETTINGS, toml_text({'compose': {spot.word: {
        'from': 'data', 'headers': [spot.name], 'into': spot.seen_from('build/' + spot.target)}}})),
        ('data/' + spot.name, 'of the project\n')]


def folder_way(spot):
    return [('build',)], [(SETTINGS, toml_text({'artifact': [{
        'name': spot.name, 'kind': 'file', 'folder': spot.seen_from('build/%s/scratch' % spot.target),
        'sources': ['readme.md']}]}))]


def files_way(spot):
    return [('test', '--group', 'lost')], [case_of(files={spot.path: 'of the case\n'})]


def folders_way(spot):
    return [('test', '--group', 'lost')], [case_of(folders={spot.folder: [spot.path]})]


def put_way(spot):
    return [('test', '--group', 'lost')], [case_of(**scripted({'put': {spot.path: 'readme.md'}}))]


def remove_way(spot):
    return [('test', '--group', 'lost')], [case_of(**scripted({'remove': [spot.path]}))]


def out_way(spot):
    return [(word, '--out', '{root}/' + spot.folder) for word in ('build', 'clean', 'distclean')], []


SETTINGS, ZIP = '.toolchain/config/lost.toml', 'third_party/%s.zip'
WAYS = (into_way, patch_way, top_way, record_way, package_way, compose_way, folder_way, files_way, folders_way, put_way,
        remove_way, out_way)


def state(root):
    places = [path for top in (root, root.parent / 'beside') for path in top.rglob('*')
              if not path.is_relative_to(root / 'build')]
    return {path.relative_to(root.parent).as_posix(): (
        path.stat().st_mode, path.read_bytes() if path.is_file() else None) for path in places}


def same(before, root, what, said, name=SAFE):
    now = state(root)
    differ = [path for path in {**before, **now} if before.get(path) != now.get(path)]
    claim(not differ, '%s: %s changes %s: %s' % (name, what, differ, said.text[-1500:]))


def refused(draw, world, way, target):
    spot = Spot(draw, target)
    commands, more = way(spot)
    root = world.place / way.__name__ / 'project'
    (world.place / way.__name__ / 'beside').mkdir(parents=True)
    project = draw_project(draw.inner(way.__name__), languages=draw.order(LANGUAGES)[:1])
    more = [(path, text) for path, text in more]
    world.put(way.__name__ + '/project', project.changed(more=(
        *more, (spot.path, FIRST), *((spot.folder + '/' + name, draw.word()) for name in ('more.txt', 'license')))))
    before = state(root)
    for words in commands:
        words = [word.format(root=root.as_posix()) for word in words]
        for _ in range(2):
            said = world.run(root, *words)
            same(before, root, '%s with %s' % (' '.join(words), spot.path), said)
            claim(said.status and (REFUSAL in said.text or 'the tools did not make' in said.text),
                  '%s: %s: %s: %d %s' % (
                STOPS, way.__name__, ' '.join(words), said.status, said.text[-1500:]))
    return spot.path


def links(draw, world):
    root = world.folder('links/project', draw_project(draw.inner('links'), languages=draw.order(LANGUAGES)[:1]))
    strange = root.parent / 'beside' / draw.word()
    strange.mkdir(parents=True)
    put_text(strange / 'one.txt', FIRST)
    before = state(root)
    for words in (('clean',), ('distclean',)):
        world.need_good(root, 'fetch')
        inner = root / 'build' / draw.word()
        inner.mkdir()
        for place in (root / 'build', inner):
            SYSTEM.link_folder(strange, place / 'to_folder')
            os.symlink(strange / 'one.txt', place / 'to_file')
            os.symlink(strange / 'none.txt', place / 'to_nothing')
        said = world.run(root, *words)
        same(before, root, '%s with a link' % words[0], said, LINKED)
        left = [path.name for path in (root / 'build').glob('**/to_*')]
        claim(said.status == 0 and not left, '%s: %s with a link: %d, and there are %s: %s' % (
            LINKED, words[0], said.status, left, said.text[-1500:]))


def kept(draw, world):
    name, data, chosen = draw.word(), archive(**{'a.txt': FIRST}), draw.order(targets_of(world))[:2]
    project = draw_project(draw.inner('kept'), languages=draw.order(LANGUAGES)[:1])
    root = world.folder('kept', project.changed(more=(
        (SETTINGS, source_of(name, '{build}/third_party/%s/{target}' % name, data)), (ZIP % name, data))))
    for target in chosen:
        world.need_good(root, 'fetch', '--target', target)
    world.need_good(root, 'clean')
    lost = [one for one in chosen if not (root / 'build' / 'third_party' / name / one / 'a.txt').is_file()]
    claim(not lost, '%s: %s are gone' % (KEPT, lost))
    return chosen


def holds_lock(draw, world):
    root = world.folder('lock', draw_project(draw.inner('lock'), languages=('c',)))
    world.need_good(root, 'build')
    watcher, record = world.place / 'watcher.py', world.place / 'record.txt'
    put_text(watcher, WATCHER)
    said = world.run(root, 'distclean', hook=(str(watcher), str(record), str(root / 'build')))
    seen = record.read_text(encoding='utf-8').split()
    claim(seen and set(seen) == {'held'}, '%s: %d removals, %d with a free lock: %s' % (
        HOLDS, len(seen), seen.count('free'), said.text[-1500:]))
    claim(said.status == 0 and not (root / 'build').exists(), '%s: distclean leaves %s: %d %s' % (
        HOLDS, sorted(map(str, (root / 'build').rglob('*')))[:9], said.status, said.text[-1500:]))


def raced(draw, world):
    root = world.folder('raced', draw_project(draw.inner('raced'), languages=('c',)))
    racer = world.place / 'racer.py'
    put_text(racer, RACER)
    said = world.run(root, 'clean', hook=(str(racer), str(root / 'build')))
    claim(said.text.split() in (['300', 'of', '300'], ['330', 'of', '330']), '%s: ours are %s' % (
        RACED, said.text[-1500:]))


def cleaned(draw, world, name, claimed, hook=()):
    root = world.folder(name, draw_project(draw.inner(name), languages=('c',)))
    folder = root / 'build' / draw.word() / 'shared'
    folder.mkdir(parents=True)
    for one in 'abc':
        put_text(folder / one, draw.word())
    if not hook:
        (folder / 'a' if WINDOWS else folder).chmod(stat.S_IREAD if WINDOWS else 0)
    said = world.run(root, 'clean', hook=hook)
    left = folder.parent.exists()
    if left and not hook:
        (folder / 'a' if WINDOWS else folder).chmod(stat.S_IRWXU)
    claim(said.status == 0 and not left, '%s: %d, the folder is there: %s: %s' % (
        claimed, said.status, left, said.text[-1500:]))


def no_right(draw, world):
    cleaned(draw, world, 'no_right', GOES)


def deep(draw, world):
    root = world.folder('deep', draw_project(draw.inner('deep'), languages=('c',)))
    low, high = root / 'build' / 'low', root / 'build' / 'high'
    low.mkdir(parents=True)
    put_text(low / 'one.txt', draw.word())
    for _ in range(200):
        high.mkdir()
        os.rename(low, high / ('0' * 200))
        os.rename(high, low)
    low.chmod(stat.S_IRUSR | stat.S_IXUSR)
    said = world.run(root, 'clean')
    claim(said.status == 0 and not low.exists(), '%s: %d, the folder is there: %s: %s' % (
        DEEP, said.status, low.exists(), said.text[-1500:]))


def beside(draw, world):
    program = world.place / 'beside.py'
    program.parent.mkdir(parents=True, exist_ok=True)
    put_text(program, BESIDE)
    cleaned(draw, world, 'goes_on', ON, (str(program),))


def waited(draw, world):
    root = world.folder('waited', draw_project(draw.inner('waited'), languages=('c',)))
    lock = root / 'build' / 'folder.lock'
    handle = os.open(lock, os.O_RDWR | os.O_CREAT)
    claim(SYSTEM.take_lock(handle), '%s: the rule has no lock' % NAMED)
    run = world.tools.begin(root, 'build')
    while (line := run.stdout.readline()) and b'waits for another run' not in line:
        pass
    shutil.rmtree(root / 'build')
    os.close(handle)
    said = world.tools.end(run)
    claim(said.status == 0 and lock.is_file(), '%s: %d, the lock is there: %s: %s' % (
        NAMED, said.status, lock.is_file(), said.text[-1500:]))


def again(draw, world):
    languages = 'c', draw.pick([one for one in LANGUAGES if one != 'c'])
    root = world.folder('again', draw_project(draw.inner('again'), 2, languages))
    for command in ('tree_rules', draw.pick(('build', 'test', 'fetch'))):
        out = world.place / 'given' / draw.word() / command
        if draw.happens():
            out.mkdir(parents=True)
        for turn in ('first', 'second'):
            said = world.run(root, command, '--out', str(out))
            claim(said.status == 0 and any(out.glob('*')), '%s: the %s %s: %d: %s' % (
                AGAIN, turn, command, said.status, said.text[-1500:]))


def lone(draw, world):
    tools = world.tools.copied(world.place / 'tools')
    paths = [path for path in sorted((tools.home / 'src' / 'code').rglob('*.py'), key=Path.as_posix)
             if 'systems' not in path.parts and path.name != 'own_writes.py']
    path, lines = draw.pick(paths), draw.order([*WRITES, *READS])
    text = path.read_text(encoding='utf-8').rstrip('\n') + '\n\n\ndef drawn(one, two):\n'
    start = text.count('\n') + 1
    put_text(path, text + ''.join('    %s\n' % line for line in lines))
    said = tools.run(tools.home, 'check', '--only', 'tools/lone_writes.py')
    name = re.escape(path.relative_to(tools.home).as_posix())
    found = {lines[int(at) - start] for at in re.findall(r'(?m)^%s:(\d+): ' % name, said.text)}
    claim(found == set(WRITES), '%s: not found: %s, and no write: %s: %s' % (
        LONE, sorted(set(WRITES) - found), sorted(found - set(WRITES)), said.text[-1500:]))
    return path.name


PARTS = ((KEPT, kept), (HOLDS, holds_lock), (RACED, raced), (GOES, no_right), (DEEP, deep), (ON, beside),
         (AGAIN, again), *(() if WINDOWS else ((NAMED, waited), (LINKED, links))), (LONE, lone))


def targets_of(world):
    table = world.tools.home / 'src' / 'code' / 'toolchain.toml'
    return tomllib.loads(table.read_text(encoding='utf-8'))['targets']


def holds(draw, world):
    world.tools = world.tools.with_store('archives')
    target, found = this_target(targets_of(world)), []
    for one, part in PARTS:
        if world.aimed in ('', one):
            found.append(part(draw, world))
    if world.aimed in ('', SAFE, STOPS):
        found += [refused(draw, world, way, target) for way in WAYS]
    return repr(found)
