# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""new_checkout: a file with a new number and a new time is the same source for
zig, if it has the same bytes. A source with other bytes gives a new object.

The rule asks the zig of the store itself. An object that zig makes again keeps
its name and gets a new time. So the rule reads the times of the objects.

RENEWS    Calls the module alone. With the word lock, it holds the lock of each
          list meanwhile. With number, each file has the number that is given, as
          on a disk with larger numbers. With change, a source gets other bytes
          as soon as its first list is written. With clock, the time is the one
          that is given. It goes on only by a wait, and the last line names it.
          With gone, each list goes away just before its opening.
NUMBERS   The first one needs all 64 bits. The second one has no place in a list.
LEVELS    So 2 lists have the same source.
PARTS     2 sources have the same name and the same size, each in a folder of its
          own. Only their words differ, and each object holds its word.
LIBRARY   No rule can change the library of zig. So the list of its source gets
          the number and the time of an older unpack. zig knows its library only
          by the real path, and the store of a rule has a link to it.
OTHER     Each of the 2 sources gets the bytes of the other one. So a digest that
          nobody compares is a fault, and so is that of a different file.
TAKES     Windows lets nobody read a list with a lock. So with no look at the lock,
          the list stays too, and only Linux has this fault.
SETTLED   zig trusts no time that is not over. So each source is older than now.
FRESH     An unpack gives the sources of zig the time of now. A disk with a clock of
          2 s can give a later change the same time. So 1.9 s is too new.
LENGTHS   Lists of 2 files, with a name of each of these lengths for each one. With
          any wrong step from a file to the next one, the reader refuses some. The
          rule draws them, since zig writes whole paths for a project. So a source
          with a short path would need a folder at the root of the disk.
STORES    The store of WARM has zig and a cache of its own. With the fault of that
          claim, a fetch writes lists there, and not into the shared cache.
tools     Each checkout has a store of its own. A fault writes wrong lists, and all
          other rules use the cache of the shared store.
STAYS     A list with no right to write, one that goes away, a file in the place
          of the lists, and a cache outside of our folders. Windows lets no
          rule make a link, so the tools get another project for that one. UNPACKS
          and TOLD have a folder in the place of 1 list.
UNPACKS   The store of this claim has only the archive of zig, so a fetch unpacks
          it there. The usual store has zig, and no fetch reads a list there.
"""
import os
import re
import shutil
import stat
import subprocess
import time

from core.settings import tools_table
from core.variables import this_target
from projects.claims import claim
from projects.put_files import put_data, put_folder, put_text
from projects.small_projects import draw_project
from projects.tools import Tools

AGAIN = 'zig compiles a source with the same bytes no second time'
LIBRARY = 'zig compiles a source of its library no second time after a new unpack'
OTHER = 'a source with other bytes and the same size gives the object of its new bytes'
LATER, LOCKED = 'a source with a time after now stays as it is', 'a list with a lock stays as it is'
FORM, VERSION = 'a list with another form stays as it is', 'the lists of another zig stay as they are'
FRESH = 'no list stays because its source is new, since fetch waits until that time is over'
BESIDE = 'only the number and the time of a list change'
NAMED = 'a list with names of any length gets the new time'
STAYS = 'a list that nobody can open, or outside of our folders, stays as it is, and the fetch goes on'
TOLD = 'a fetch says how many lists stay as they are'
UNPACKS, WARM = 'a fetch that unpacks zig renews the lists', 'a fetch with the zig of the store reads no list'
NUMBER = 'the number of a file goes into a list whole, or the list stays as it is'
MEANWHILE = 'a source that changes while fetch reads the lists gives the object of its new bytes'
CLAIMS = AGAIN, LIBRARY, OTHER, LATER, FRESH, LOCKED, FORM, VERSION, BESIDE, NUMBER, MEANWHILE, NAMED, STAYS, \
    UNPACKS, TOLD, WARM
OWN, FETCH = 'fetching/same_sources.py', 'fetching/fetch.py'
FAULTS = {
    'no list changes': (OWN, '            if found:\n', '            if False:\n', AGAIN),
    'only the sources of the project count': (
        OWN, "TOPS = {0: 'project', 4: 'library'}", "TOPS = {0: 'project'}", LIBRARY),
    'nobody compares the digest': (OWN, 'there[1] == (size, digest)', 'there[1][0] == size', OTHER),
    'the digest of a different file counts': (
        OWN, 'there[1] == (size, digest)', '(size, digest) in [one[1] for one in known.values() if one]', OTHER),
    'the digest can be older than the time': (
        OWN, 'return known[path]', 'return known[path] and (seen(path)[0], known[path][1])', MEANWHILE),
    'a new time counts as it is': (OWN, 'if not (over and stat', 'if not (stat', LATER),
    'a time counts after a tenth of a second': (OWN, '21 * 10 ** 8', '10 ** 8', FRESH),
    'nobody waits for a new source': (OWN, 'if 0 <= left <= TICK:', 'if False:', FRESH),
    'fetch waits for a time after now': (OWN, '        time.sleep(left / 10 ** 9 + 0.05)\n',
                                         '        pass\n    time.sleep(max(left, 0) / 10 ** 9 + 0.05)\n', LATER),
    'a file of a list has 8 bytes or a part of them': (OWN, 'at = end + 1', 'at = end + 8 - end % 8', NAMED),
    'a list that nobody can open stops fetch': (
        OWN, 'except OSError:\n        return None', 'except KeyError:\n        return None',
        'PermissionError: ', STAYS),
    'a file in the place of the lists stops fetch': (
        OWN, 'except OSError:\n        return [folder]', 'except KeyError:\n        return [folder]',
        'NotADirectoryError: ', STAYS),
    'a list outside of our folders gets a new time': (OWN, ' if is_own(path) else None', '', STAYS),
    'nobody says how many lists stay': (FETCH, '% left * bool(left)', '% left * 0', TOLD),
    'a list can end with any byte': (OWN, ' and not data[at]', '', FORM),
    'a list of 1 byte is whole': (OWN, 'return 0 < at ==', 'return at ==', 'struct.error: ', FORM),
    'each name in a list is a text': (OWN, "'utf-8', 'surrogateescape'", "'utf-8'", 'UnicodeDecodeError: ', FORM),
    'the number of a file has a sign': (OWN, "struct.Struct('<Qq')", "struct.Struct('<qq')", 'struct.error: ', NUMBER),
    'each number of a file has a place': (OWN, ' and found.st_ino <= MASK', '', 'struct.error: ', NUMBER),
    'each zig has the same lists': (OWN, 'if version != FORM:', 'if False:', VERSION),
    'the digest changes too': (
        OWN, 'put_data(opened, found)', 'put_data(opened, found + bytes(16))', BESIDE),
    'fetch leaves the lists as they are': (FETCH, '    if unpacks:\n', '    if False:\n', UNPACKS),
    'each fetch reads the lists': (FETCH, '    if unpacks:\n', '    if True:\n', WARM)}
TAKES = OWN, 'if not SYSTEM.take_lock(opened.fileno()):', 'if False:'
FAULTS_OF = {'Linux': {'a list with a lock changes': (*TAKES, LOCKED)}}
HERE, STAT, PARTS, SETTLED = '0.17.1', slice(8, 24), ('one', 'two'), 50
LENGTHS = range(1, 9)
OLDER = (b'\1' + bytes(7)) * 2
AFTER, NEW, LEAST = -5 * 10 ** 9, 19 * 10 ** 8, 2 * 10 ** 9
PLAIN = 'libc', 'musl', 'src', 'stdlib', 'atof.c'
LEAVES, STORES = re.compile('(?m)^1 lists of zig stay as they are'), {'no_cache': ('zig-cache',)}
SAYS = re.compile(r'(?m)^zig keeps the objects of (\d+) sources$')
RENEWS = '''import os
import sys

sys.path.insert(0, sys.argv[1])
from core.machine import SYSTEM
from fetching import same_sources

root, zig, version, kind, given = sys.argv[2:]
put, opened_own = same_sources.put_data, same_sources.opened_own


class Large:
    path = os.path

    def stat(path):
        found = os.stat(path)
        return type('Found', (), {
            'st_mode': found.st_mode, 'st_mtime_ns': found.st_mtime_ns, 'st_ino': int(given)})


def put_data(opened, data):
    put(opened, data)
    same_sources.put_data = put
    source = root + '/src/parts/one/same.c'
    with open(source, 'w', newline='') as out:
        print(given, file=out)
    os.utime(source, (os.stat(source).st_mtime - %s,) * 2)


def gone(path, mode):
    os.unlink(path)
    return opened_own(path, mode)


held = [open(one.path, 'r+b') for one in (os.scandir(root + '/build/zig-cache/h') if kind == 'lock' else ())]
if not all([SYSTEM.take_lock(one.fileno()) for one in held]):
    sys.exit('another program has the lock')
if kind == 'number':
    same_sources.os = Large
if kind == 'change':
    same_sources.put_data = put_data
if kind == 'clock':
    now = [int(given)]
    same_sources.time = type('Clock', (), {
        'time_ns': lambda: sum(now), 'sleep': lambda seconds: now.append(round(seconds * 10 ** 9))})
if kind == 'gone':
    same_sources.opened_own = gone
print(same_sources.lists_renewed(root, zig, version))
if kind == 'clock':
    print(sum(now))
''' % SETTLED
SOURCE = 'const char g_word[] = "%s";'
LEVELS = '-O0', '-O2'
NUMBERS = (1 << 63) + 1, 1 << 64


class Sources:
    def __init__(self, draw, world, name, words):
        self.tools = Tools(world.place / ('store_' + name), world.tools.home, world.tools.told, world.tools.begun)
        self.world, self.root = world, world.folder(name, draw_project(draw, languages=('c',)))
        self.cache = self.root / 'build' / 'zig-cache'
        shutil.rmtree(self.cache, ignore_errors=True)
        self.zig = next(path for path in (world.tools.store / 'zig').glob('*/*/zig*') if path.stem == 'zig').resolve()
        self.words = words
        self.checkout(words)

    def checkout(self, words):
        shutil.rmtree(self.root / 'src' / 'parts', ignore_errors=True)
        for part, word in zip(PARTS, words):
            folder = self.root / 'src' / 'parts' / part
            folder.mkdir(parents=True)
            self.put_source(folder / 'same.c', SOURCE % word + '\n')

    def put_source(self, path, text):
        put_text(path, text)
        os.utime(path, (time.time() - SETTLED,) * 2)

    def compiled(self, *more, level='-O1'):
        made = []
        out = self.root / 'build' / 'same.o'
        caches = {'ZIG_LOCAL_CACHE_DIR': str(self.cache), 'ZIG_GLOBAL_CACHE_DIR': str(self.tools.store / 'zig-cache')}
        for source in more or [self.root / 'src' / 'parts' / part / 'same.c' for part in PARTS]:
            words = self.zig, 'cc', '-c', '-target', 'x86_64-linux-musl', level, '-I.', source, '-o', out
            done = subprocess.run(words, cwd=self.root, env={**os.environ, **caches})
            self.tools.need_stand(done.returncode, 'zig cc', (0,))
            made.append(out.read_bytes())
        return made

    def times(self):
        return {path.relative_to(self.cache).as_posix(): path.stat().st_mtime_ns
                for path in (self.cache / 'o').rglob('*.o')}

    def lists(self):
        return {path.name: path.read_bytes() for path in (self.cache / 'h').glob('*')
                if path.is_file()}

    def renew(self, name, version=HERE, kind='', given='', project=None):
        done = self.tools.stand(RENEWS, self.tools.home / 'src' / 'code', self.root, self.zig, version, kind, given,
                                env=self.tools.env(project or self.root), ends=(0, 1))
        claim(not done.returncode, '%s: the tool ended with %d: %s' % (name, done.returncode, done.stderr[-900:]))
        return done.stdout

    def put_lists(self, change):
        for name, data in self.lists().items():
            if data:
                put_data(self.cache / 'h' / name, change(data))


def need_same(sources, name, before, **how):
    told = sources.renew(name, **how)
    claim(sources.lists() == before, '%s: %s' % (name, told))


def need_kept(sources, name, *more):
    before = sources.times()
    told, objects = sources.renew(name), sources.compiled(*more)
    claim(sources.times() == before, '%s: %s: %s is not %s' % (name, told, sources.times(), before))
    return objects


def same_bytes(sources):
    first = sources.compiled()
    sources.checkout(sources.words)
    claim(need_kept(sources, AGAIN) == first, '%s: the object has other bytes' % AGAIN)


def same_library(sources):
    source = sources.zig.parent.joinpath('lib', *PLAIN)
    made = sources.compiled(source)
    sources.put_lists(lambda data: data[:STAT.start] + OLDER + data[STAT.stop:])
    claim(need_kept(sources, LIBRARY, source) == made, '%s: the object has other bytes' % LIBRARY)


def other_bytes(sources):
    sources.compiled()
    words = sources.words[::-1]
    sources.checkout(words)
    told, objects = sources.renew(OTHER), sources.compiled()
    held = [[word in data.decode('latin-1') for word in words] for data in objects]
    claim(held == [[True, False], [False, True]], '%s: %s: %s hold %s' % (OTHER, told, words, held))


def other_forms(draw, whole):
    drawn = [bytes(draw.below(256) for _ in range(draw.below(200))) for _ in range(4)]
    return [b'', b'\0', whole[:-1], whole[:-1] + b'\1', whole[:draw.below(len(whole))],
            bytes(41) + b'\xff' + drawn[0].replace(b'\0', b'\1') + bytes(2), *drawn]


def times_not_over(sources):
    sources.compiled()
    sources.checkout(sources.words)
    times = [(sources.root / 'src' / 'parts' / part / 'same.c').stat().st_mtime_ns for part in PARTS]
    if sources.world.aimed != FRESH:
        need_same(sources, LATER, sources.lists(), kind='clock', given=str(max(times) + AFTER))
    if sources.world.aimed != LATER:
        told = sources.renew(FRESH, kind='clock', given=str(min(times) + NEW)).split('\n')
        claim(told[0] == str((len(PARTS), 0)) and int(told[1]) - max(times) >= LEAST, '%s: %s: %s' % (
            FRESH, told, times))


def names_of_each_length(sources):
    source, lists = sources.root / 'src' / 'parts' / PARTS[0] / 'same.c', sources.cache / 'h'
    sources.compiled(source)
    whole = max(sources.lists().values())
    for first in LENGTHS:
        sources.put_source(sources.root / ('a' * first), source.read_text(encoding='utf-8'))
        for second in LENGTHS:
            put_data(lists / ('%032x' % (first * 16 + second)), b''.join(
                whole[:STAT.start] + OLDER + whole[STAT.stop:41] + letter * count + b'\0'
                for letter, count in ((b'a', first), (b'b', second))) + b'\0')
    told = sources.renew(NAMED).strip()
    claim(told == str((len(LENGTHS) ** 2, 0)), '%s: %s' % (NAMED, told))


def ways_to_stay(sources):
    lists, away = sources.cache / 'h', sources.cache / 'away'
    for path in lists.iterdir():
        path.chmod(stat.S_IREAD)
    yield 'no right', {}, len(sources.lists())
    for path in lists.iterdir():
        path.chmod(stat.S_IREAD | stat.S_IWRITE)
    other = sources.world.place / 'other'
    other.mkdir()
    yield 'outside', {'project': other}, len(sources.lists())
    os.rename(lists, away)
    put_data(lists, b'')
    yield 'no folder', {}, 0
    lists.unlink()
    os.rename(away, lists)
    yield 'a list that goes away', {'kind': 'gone'}, len(sources.lists())


def lists_that_stay(sources):
    sources.compiled()
    sources.checkout(sources.words)
    for way, how, count in ways_to_stay(sources):
        before = sources.lists()
        told, after = sources.renew(STAYS, **how), sources.lists()
        claim(told.strip() == str((0, count)) and (after == before or 'kind' in how), '%s: %s: %s, not %d' % (
            STAYS, way, told, count))


def left_lists(draw, sources, name):
    sources.compiled()
    sources.checkout(sources.words)
    if name == FORM:
        whole = max(sources.lists().values())
        sources.put_lists(lambda data: data[:-1])
        for at, data in enumerate(other_forms(draw, whole)):
            put_data(sources.cache / 'h' / ('%032x' % at), data)
    how = {LOCKED: {'kind': 'lock'}, VERSION: {'version': HERE + '1'}}.get(name, {})
    need_same(sources, name, sources.lists(), **how)


def only_stat(sources):
    sources.compiled()
    sources.checkout(sources.words)
    before = sources.lists()
    told = sources.renew(BESIDE)
    rest = [{name: data[:STAT.start] + data[STAT.stop:] for name, data in lists.items()}
            for lists in (before, sources.lists())]
    claim(rest[0] == rest[1], '%s: %s' % (BESIDE, told))


def large_numbers(sources):
    for number in NUMBERS:
        sources.compiled()
        sources.checkout(sources.words)
        before = sources.lists()
        told, after = sources.renew(NUMBER, kind='number', given=str(number)), sources.lists()
        held = {data[STAT][:8] for data in after.values() if data}
        fits = held == {number.to_bytes(8, 'little')} if number < 1 << 64 else after == before
        claim(fits, '%s: %d: %s: %s' % (NUMBER, number, told, held))


def changed_meanwhile(sources):
    source, (old, new) = sources.root / 'src' / 'parts' / PARTS[0] / 'same.c', sources.words
    for level in LEVELS:
        sources.compiled(source, level=level)
    sources.checkout(sources.words)
    told = sources.renew(MEANWHILE, kind='change', given=SOURCE % new)
    for level in LEVELS:
        data = sources.compiled(source, level=level)[0].decode('latin-1')
        claim(new in data and old not in data, '%s: %s: with %s' % (MEANWHILE, told, level))


def fetched_lists(sources, name):
    sources.compiled()
    sources.checkout(sources.words)
    tools = sources.world.tools.with_store(*STORES)
    if name != WARM:
        pins, shared = tools_table(), tools.store / 'archives'
        named = pins['pins']['zig']['archives'][this_target(pins['targets'])]['digest'][:64]
        tools = sources.tools
        put_folder(shared / named, tools.store / 'archives' / named)
    if name != WARM:
        (sources.cache / 'h' / 'none').mkdir()
    said = tools.run(sources.root, 'fetch')
    counts = [int(count) for count in SAYS.findall(said.text)]
    if name != TOLD:
        claim(not said.status and counts == [len(PARTS)] * (name == UNPACKS), '%s: %d: %s' % (
            name, said.status, said.text[-900:]))
    if name in (TOLD, UNPACKS) and sources.world.aimed != UNPACKS:
        claim(LEAVES.search(said.text), '%s: %s' % (TOLD, said.text[-900:]))


def holds(draw, world):
    parts = {AGAIN: same_bytes, LIBRARY: same_library, OTHER: other_bytes, BESIDE: only_stat, NUMBER: large_numbers,
             MEANWHILE: changed_meanwhile, LATER: times_not_over, FRESH: times_not_over,
             NAMED: names_of_each_length, STAYS: lists_that_stay}
    words = ['%012d' % draw.below(10 ** 12) for _ in PARTS]
    for at, name in enumerate(CLAIMS):
        if world.aimed == name or not world.aimed and name not in (FRESH, TOLD):
            sources = Sources(draw.inner(name), world, 'p%d' % at, words)
            if name in parts:
                parts[name](sources)
            elif name in (UNPACKS, TOLD, WARM):
                fetched_lists(sources, name)
            else:
                left_lists(draw.inner('left'), sources, name)
    return ' '.join(words)
