# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import types
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'shared'))

import rules
import digests
import guard

DIGEST, OTHER, HOME = 'd' * 64, 'e' * 64, 'home'
STATES = ('none', 'whole', 'whole', 'stamped', 'half', 'short', 'other', 'broken')
ZIG = {'zig-1/zig.exe': '1.0', 'zig-1/LICENSE': 'free', 'zig-1/lib/std.zig': 'const a = 1;', 'zig-1/lib/a/b.h': 'b;'}
LLVM = {'llvm-1/bin/clang-1': 'clang', 'llvm-1/bin/clang': 'clang', 'llvm-1/bin/clang++': 'clang', 'llvm-1/lib/x.h': 'x;',
        'llvm-1/doc/a.txt': 'a'}
# An archive has an entry for a folder too, and one of them holds nothing. The size of a folder says nothing.
FOLDERS = ('', 'lib/', 'lib/none/')
LINKS = ('llvm-1/bin/clang', 'llvm-1/bin/clang++')
KEEP = ['bin/*', 'lib/*']
MAKE = """    fresh.mkdir()
    unpacked(archive, fresh, keep)
    (fresh / STAMP).write_text(digest, encoding='utf-8')
    if folder.exists():
        given_name(folder, old)
    given_name(fresh, folder)
    shutil.rmtree(old, ignore_errors=True)
"""
PLACE = """    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    unpacked(archive, folder, keep)
    (folder / STAMP).write_text(digest, encoding='utf-8')
"""
LOCK, LOOK = '        lock_file(lock)\n        yield', '    if is_whole(archive, folder, keep):'
CUTS = {'as-before': ((LOCK, '        yield'), (LOOK, '    if False:'), (MAKE, PLACE)),
        'no-lock': ((LOCK, '        yield'),),
        'no-look': ((LOOK, '    if False:'),),
        'in-place': ((MAKE, PLACE),),
        'no-size': ((' and path.stat().st_size == size', ''),),
        'any-folder': (('folder.is_dir() and all(', 'folder.is_dir() or all('),),
        'no-links': (('for member in packed if not member.isdir()]', 'for member in packed if member.isreg()]'),),
        'zip-folders': ((' if not member.is_dir()]', ']'),),
        'tar-folders': ((' for member in packed if not member.isdir()]', ' for member in packed]'),),
        'stamp-only': (('        if found():\n            return\n', '        return\n'),),
        'every-file': ((' in packed_files(archive)\n                                   if wanted(name, keep))', ' in packed_files(archive))'),),
        'asks-again': (('        if not zig_found(zig):', '        if True:'),
                       ('        if not llvm_found(llvm):', '        if True:')),
        'left-stays': (('    for left in (fresh, old):', '    for left in ():'),),
        'old-stays': (('    shutil.rmtree(old, ignore_errors=True)', '    pass'),),
        'one-try': (('            if time.monotonic() > end:', '            if True:'),),
        'goes-on': (("                die('%s cannot get", "                return print('%s cannot get"),)}


# The functions of fetch.py that only read. A look at each line of them sees no more than the next line of the caller.
READS = {'is_whole', 'has_size', '<lambda>', 'packed_files', 'wanted', 'zig_found', 'llvm_found', '<genexpr>', '<listcomp>'}


class Dead(BaseException):
    pass


def scene(draw):
    count = 1 + next(draw) % 3
    runs = [{'dies': next(draw) % 90 if next(draw) % 3 == 0 else None, 'next': next(draw) % 90} for _ in range(count)]
    return {'tool': rules.pick(draw, ('zig', 'llvm')), 'state': rules.pick(draw, STATES), 'runs': runs,
            'gone': next(draw) % 20, 'held': rules.pick(draw, (0, 0, 0, 1, 3, 1000))}


def packed(path, files):
    if path.suffix == '.zip':
        with zipfile.ZipFile(path, 'w') as out:
            for name in FOLDERS:
                out.writestr('zig-1/' + name, '')
            for name, text in files.items():
                out.writestr(name, text)
        return path
    with tarfile.open(path, 'w:gz') as out:
        for name in FOLDERS:
            member = tarfile.TarInfo('llvm-1/' + name.rstrip('/'))
            member.type, member.mode = tarfile.DIRTYPE, 0o755
            out.addfile(member)
        for name, text in files.items():
            member = tarfile.TarInfo(name)
            member.size, member.mtime = len(text), 100000
            if name in LINKS:
                member.size, member.type, member.linkname = 0, tarfile.SYMTYPE, 'clang-1'
            out.addfile(member, io.BytesIO(text.encode() if member.size else b''))
    return path


def size_of(path):
    # A file with the time 1 has the right size and other bytes. Its size counts as less than 0.
    try:
        told = os.stat(path)
        return -told.st_size if told.st_mtime == 1 else told.st_size
    except OSError:
        return None


class World:
    # The folder that the runs share. Each line of fetch.py that a run starts is 1 step, and looked is called there.
    def __init__(self, fetch, base, one):
        self.fetch, self.one, self.faults, self.asked, self.held = fetch, one, [], 0, one['held']
        # A look reads file by file, thus no other run looks or gives a folder a new name at that time.
        self.folder, self.lock = base / 'tools' / 'one', threading.Lock()
        files = ZIG if one['tool'] == 'zig' else LLVM
        self.archive = packed(base / ('a.zip' if one['tool'] == 'zig' else 'a.tar.gz'), files)
        self.files = {name: len(text) for name, text in files.items() if name != 'llvm-1/doc/a.txt'}
        self.paths = [(name, str(self.folder / name)) for name in [*self.files, 'zig-0/zig.exe']]
        self.made(files)
        self.first, self.good = self.seen(), self.whole()

    def made(self, files):
        state, names = self.one['state'], sorted(self.files)
        if state == 'none':
            return
        texts = {name: files[name] for name in names}
        if state == 'half':
            del texts[names[self.one['gone'] % len(names)]]
        if state == 'short':
            name = [name for name in names if name not in LINKS][self.one['gone'] % (len(names) - 2 * (LINKS[0] in names))]
            texts[name] = texts[name][:-1]
        if state == 'broken':
            texts.pop(LINKS[0], None)
        if state == 'other':
            texts = {'zig-0/zig.exe': '0.9', 'fetched.txt': OTHER}
        if state == 'stamped':
            texts['fetched.txt'] = DIGEST
        for name, text in texts.items():
            (self.folder / name).parent.mkdir(parents=True, exist_ok=True)
            (self.folder / name).write_text(text, encoding='utf-8')
        if state == 'broken' and 'zig-1/zig.exe' in texts:
            (self.folder / 'zig-1/zig.exe').write_text('9.9', encoding='utf-8')
            os.utime(self.folder / 'zig-1/zig.exe', (1, 1))

    def seen(self):
        if size_of(self.folder) is None:
            return None
        sizes = [(name, size_of(path)) for name, path in self.paths]
        return {name: size for name, size in sizes if size is not None}

    def whole(self):
        return self.seen() == self.files

    def looked(self, line):
        with self.lock:
            if self.faults:
                return
            now = self.seen()
            if self.good and now != self.files:
                self.faults.append('line %d: the whole folder is not whole any more' % line)
            elif now is not None and now not in (self.first, self.files):
                self.faults.append('line %d: the folder has its name before it is whole' % line)
            self.good = self.good or now == self.files

    def given(self):
        fetch, table = self.fetch, {'version': '1.0', 'folder': self.folder.as_posix(), 'url': 'https://localhost/a'}
        if self.one['tool'] == 'zig':
            table['archives'] = {HOME: {'sha256': DIGEST, 'host': 'h', 'format': 'zip'}}
            return fetch.zig_found(table) or fetch.fetch_zig({'zig': table, 'fetch': {}}, HOME)
        table.update(archives={HOME: {'sha256': DIGEST, 'file': 'a'}}, keep=KEEP)
        return fetch.llvm_found(table) or fetch.fetch_llvm({'llvm': table, 'fetch': {}}, HOME)


class Run:
    def __init__(self, world, number):
        self.world, self.number, self.steps, self.end = world, number, 0, None
        self.moved = threading.Event()
        self.thread, self.child = threading.Thread(target=self.work, daemon=True), None
        plan = world.one['runs']
        self.plan = plan[number] if number < len(plan) else {'dies': None, 'next': None}

    def begin(self):
        self.thread.start()
        if not self.moved.wait(20):
            self.world.faults.append('the run %d waits with no lock' % self.number)

    def follow(self):
        if self.child is None and self.number + 1 < len(self.world.one['runs']):
            self.child = Run(self.world, self.number + 1)
            self.child.begin()

    def traced(self, frame, event, _):
        if not frame.f_code.co_filename.endswith('fetch.py'):
            return None
        if event == 'line':
            self.steps += 1
            if frame.f_code.co_name not in READS:
                self.world.looked(frame.f_lineno)
            if self.steps == self.plan['next']:
                self.follow()
            if self.steps == self.plan['dies']:
                raise Dead
        return self.traced

    def work(self):
        LOCAL.run = self
        sys.settrace(self.traced)
        try:
            self.end = rules.stopped(self.world.given)
        except Dead:
            self.end = 'dies', self.steps
        finally:
            sys.settrace(None)
            self.moved.set()
            self.world.looked(0)
            self.follow()

    def ends(self):
        self.thread.join(20)
        return [self.end or ('is not at its end after', '20 s')] + (self.child.ends() if self.child else [])


LOCAL = threading.local()


def system_lock(file):
    if sys.platform == 'win32':
        import msvcrt
        file.seek(0)
        return msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    import fcntl
    return fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)


def lock_file(file):
    while True:
        try:
            return system_lock(file)
        except OSError:
            LOCAL.run.moved.set()
            time.sleep(0.001)


def stubbed(world, clock):
    def asked(*_):
        world.asked += 1
        return world.archive

    def renamed(path, new):
        with world.lock:
            if world.held:
                world.held -= 1
                raise PermissionError(13, 'Access is denied', str(path))
            return RENAME(path, new)

    def version(argv, **_):
        return types.SimpleNamespace(stdout=Path(argv[0]).read_text(encoding='utf-8'))

    def now():
        clock[0] += 1
        return clock[0]

    world.fetch.shared_archive, world.fetch.archive_folder = asked, lambda fetch: Path('archives')
    world.fetch.lock_file = lock_file
    world.fetch.subprocess = types.SimpleNamespace(run=version, PIPE=subprocess.PIPE)
    world.fetch.time = types.SimpleNamespace(monotonic=now, sleep=lambda seconds: None, time=time.time)
    Path.rename = renamed


RENAME = Path.rename


def judged(world, ends, one):
    faults, dead = list(world.faults), sum(end[0] == 'dies' for end in ends)
    held = 'or change the rights, and run fetch again'
    for number, end in enumerate(ends):
        good = end[0] in ('gives', 'dies') or (one['held'] == 1000 and end[0] == 'stops' and end[1].endswith(held))
        if not good or (end[0] == 'gives' and not end[1]):
            faults.append('the run %d %s' % (number, ' '.join(map(str, end))))
    stuck = one['held'] == 1000 and any(end[0] == 'stops' for end in ends)
    left = sorted(path.name for path in world.folder.parent.iterdir() if path.name not in ('one', 'one.lock'))
    whole = world.whole()
    if any(end[0] == 'gives' for end in ends):
        digests.gave(whole)
    if not stuck and not whole:
        faults.append('the last folder is not whole')
    if not stuck and not dead and left:
        faults.append('the runs leave %s' % left)
    if not stuck and world.asked > dead + (one['state'] != 'stamped'):
        faults.append('the runs ask %d times for the archive, and %d of them die' % (world.asked, dead))
    if one['held'] == 1000 and not dead and one['state'] in ('half', 'short', 'other', 'none', 'broken') and not stuck:
        faults.append('no run stops, and no folder can get a new name')
    return faults, stuck


def tried(fetch, base, one):
    (base / 'tools').mkdir(parents=True)
    world = World(fetch, base, one)
    stubbed(world, [0])
    try:
        first = Run(world, 0)
        first.begin()
        ends = first.ends()
        last = Run(world, len(one['runs']))
        last.begin()
        ends += last.ends()
        faults, stuck = judged(world, ends, one)
    finally:
        Path.rename = RENAME
    shutil.rmtree(base, ignore_errors=True)
    kinds = ['the folder %s' % one['state'], 'the tool %s' % one['tool'], '%d runs' % len(one['runs'])]
    kinds += ['a dead run'] * any(end[0] == 'dies' for end in ends) + ['a folder in use'] * stuck
    kinds += ['a name that comes late'] * (one['held'] in (1, 3) and not world.held)
    kinds += ['a dead run and a folder %s' % one['state']] * any(end[0] == 'dies' for end in ends)
    return kinds, faults


def loaded(root, finder, mode):
    rules.loaded(root, finder, 'kept')
    text = (root / '.toolchain' / 'tools' / 'fetch.py').read_text(encoding='utf-8')
    for old, new in CUTS.get(mode, ()):
        if text.count(old) != 1:
            print('the cut %s finds no text of fetch.py to change' % mode)
        text = text.replace(old, new)
    finder.texts['fetch.py'] = text
    return __import__('fetch')


def run_mode(fetch, made, work, mode):
    reach, failed = {}, 0
    for seed, scenes in made:
        digests.at(seed)
        found = []
        for number, one in enumerate(scenes):
            kinds, faults = tried(fetch, work / ('%d-%d' % (seed, number)), one)
            rules.counted(reach, kinds)
            found += ['%s, in %s' % (line, json.dumps(one)) for line in faults]
            if found and mode in CUTS:
                break
        for line in found[:3]:
            print('seed %d: %s' % (seed, line))
        failed += bool(found)
        if found and mode in CUTS:
            break
    print(digests.by_seed([seed for seed, _ in made], made, work))
    for name in sorted(reach):
        print('the reach of %s: %d' % (name, reach[name]))
    print('the placed tools: %d seeds, %d fail' % (len(made), failed))


def main():
    root, work = Path(sys.argv[1]), Path(sys.argv[3]).resolve()
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, told, made = rules.Tools(root / '.toolchain' / 'tools'), {}, []
    sys.meta_path.insert(0, finder)
    for seed in seeds:
        draw = rules.drawn(seed)
        made.append((seed, [scene(draw) for _ in range(24)]))
    for number, line in enumerate(sys.stdin, 1):
        mode, out = line.strip(), io.StringIO()
        print('row %d:' % number)
        if mode not in told:
            fetch = loaded(root, finder, mode)
            with contextlib.redirect_stdout(out):
                run_mode(fetch, made, work / mode, mode)
            told[mode] = out.getvalue()
        print('%srow %d done' % (told[mode], number), flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
