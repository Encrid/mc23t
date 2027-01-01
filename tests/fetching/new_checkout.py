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
          as soon as its first list is written.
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
          the tool stops there. Linux lets it write.
SETTLED   zig trusts no time that is not over, so the rule waits for it.
UNPACKS   The store of this claim has only the archive of zig, so a fetch unpacks
          it there. The usual store has zig, and no fetch reads a list there.
"""
import os
import re
import shutil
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
LATER, LOCKED = 'a source with a time that is not over stays as it is', 'a list with a lock stays as it is'
FORM, VERSION = 'a list with another form stays as it is', 'the lists of another zig stay as they are'
BESIDE = 'only the number and the time of a list change'
UNPACKS, WARM = 'a fetch that unpacks zig renews the lists', 'a fetch with the zig of the store reads no list'
NUMBER = 'the number of a file goes into a list whole, or the list stays as it is'
MEANWHILE = 'a source that changes while fetch reads the lists gives the object of its new bytes'
CLAIMS = AGAIN, LIBRARY, OTHER, LATER, LOCKED, FORM, VERSION, BESIDE, NUMBER, MEANWHILE, UNPACKS, WARM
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
    'a list can end with any byte': (OWN, ' and not data[-1]', '', FORM),
    'a list of 1 byte is whole': (OWN, 'return 0 < end ==', 'return end ==', 'struct.error: ', FORM),
    'each name in a list is a text': (OWN, "'utf-8', 'surrogateescape'", "'utf-8'", 'UnicodeDecodeError: ', FORM),
    'the number of a file has a sign': (OWN, "struct.Struct('<Qq')", "struct.Struct('<qq')", 'struct.error: ', NUMBER),
    'each number of a file has a place': (OWN, ' and found.st_ino <= MASK', '', 'struct.error: ', NUMBER),
    'each zig has the same lists': (OWN, 'if version != FORM:', 'if False:', VERSION),
    'the digest changes too': (
        OWN, 'put_data(opened, found)', 'put_data(opened, found + bytes(16))', BESIDE),
    'fetch leaves the lists as they are': (FETCH, '    if unpacks:\n', '    if False:\n', UNPACKS),
    'each fetch reads the lists': (FETCH, '    if unpacks:\n', '    if True:\n', WARM)}
TAKES = OWN, 'if not SYSTEM.take_lock(opened.fileno()):', 'if False:'
FAULTS_OF = {'Linux': {'a list with a lock changes': (*TAKES, LOCKED)},
             'Windows': {'fetch stops at a list with a lock': (*TAKES, 'PermissionError: ', LOCKED)}}
HERE, STAT, PARTS, SETTLED = '0.17.1', slice(8, 24), ('one', 'two'), 0.3
OLDER = (b'\1' + bytes(7)) * 2
PLAIN = 'libc', 'musl', 'src', 'stdlib', 'atof.c'
SAYS = re.compile(r'(?m)^zig keeps the objects of (\d+) sources$')
RENEWS = '''import os
import sys

sys.path.insert(0, sys.argv[1])
from core.machine import SYSTEM
from fetching import same_sources

root, zig, version, kind, given = sys.argv[2:]
put = same_sources.put_data


class Large:
    path = os.path

    def stat(path):
        found = os.stat(path)
        return type('Found', (), {
            'st_mode': found.st_mode, 'st_mtime_ns': found.st_mtime_ns, 'st_ino': int(given)})


def put_data(opened, data):
    put(opened, data)
    same_sources.put_data = put
    with open(root + '/src/parts/one/same.c', 'w', newline='') as out:
        print(given, file=out)
    same_sources.time.sleep(%s)


held = [open(one.path, 'r+b') for one in os.scandir(root + '/build/zig-cache/h') if kind == 'lock']
if not all([SYSTEM.take_lock(one.fileno()) for one in held]):
    sys.exit('another program has the lock')
if kind == 'number':
    same_sources.os = Large
if kind == 'change':
    same_sources.put_data = put_data
print(same_sources.lists_renewed(root, zig, version))
''' % SETTLED
SOURCE = 'const char g_word[] = "%s";'
LEVELS = '-O0', '-O2'
NUMBERS = (1 << 63) + 1, 1 << 64


class Sources:
    def __init__(self, draw, world, name, words):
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
            put_text(folder / 'same.c', SOURCE % word + '\n')
        time.sleep(SETTLED)

    def compiled(self, *more, level='-O1'):
        made = []
        out, store = self.root / 'build' / 'same.o', self.world.tools.store
        caches = {'ZIG_LOCAL_CACHE_DIR': str(self.cache), 'ZIG_GLOBAL_CACHE_DIR': str(store / 'zig-cache')}
        for source in more or [self.root / 'src' / 'parts' / part / 'same.c' for part in PARTS]:
            done = subprocess.run([self.zig, 'cc', '-c', '-target', 'x86_64-linux-musl', level, source, '-o', out],
                                  cwd=self.root, env={**os.environ, **caches})
            self.world.tools.need_stand(done.returncode, 'zig cc', (0,))
            made.append(out.read_bytes())
        return made

    def times(self):
        return {path.relative_to(self.cache).as_posix(): path.stat().st_mtime_ns
                for path in (self.cache / 'o').rglob('*.o')}

    def lists(self):
        return {path.name: path.read_bytes() for path in (self.cache / 'h').iterdir()}

    def renew(self, name, version=HERE, kind='', given=''):
        tools = self.world.tools
        done = tools.stand(RENEWS, tools.home / 'src' / 'code', self.root, self.zig, version, kind, given,
                           env=tools.env(self.root))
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
            bytes(41) + b'\xff' + drawn[0] + bytes(2), *drawn]


def left_lists(draw, sources, name):
    sources.compiled()
    sources.checkout(sources.words)
    if name == LATER:
        for part in PARTS:
            os.utime(sources.root / 'src' / 'parts' / part / 'same.c', (time.time() + 9000,) * 2)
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
    tools = sources.world.tools
    if name == UNPACKS:
        pins, shared = tools_table(), tools.store / 'archives'
        named = pins['pins']['zig']['archives'][this_target(pins['targets'])]['digest'][:64]
        tools = Tools(sources.world.place / 'store', tools.home)
        put_folder(shared / named, tools.store / 'archives' / named)
    said = tools.run(sources.root, 'fetch')
    counts = [int(count) for count in SAYS.findall(said.text)]
    claim(not said.status and counts == [len(PARTS)] * (name == UNPACKS), '%s: %d: %s' % (
        name, said.status, said.text[-900:]))


def holds(draw, world):
    parts = {AGAIN: same_bytes, LIBRARY: same_library, OTHER: other_bytes, BESIDE: only_stat, NUMBER: large_numbers,
             MEANWHILE: changed_meanwhile}
    words = ['%012d' % draw.below(10 ** 12) for _ in PARTS]
    for at, name in enumerate(CLAIMS):
        if world.aimed in ('', name):
            sources = Sources(draw.inner(name), world, 'p%d' % at, words)
            if name in parts:
                parts[name](sources)
            elif name in (UNPACKS, WARM):
                fetched_lists(sources, name)
            else:
                left_lists(draw.inner('left'), sources, name)
    return ' '.join(words)
