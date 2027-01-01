# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""whole_stores: what fetch puts into a folder is what the settings name now, and
not what they named before.

The rule gives the tools a pin with a drawn archive, and a project with a source
that has a patch. Then it changes the settings and fetches after each change. The
folder must have the files that a fetch into an empty one would give. After each
step it also fetches with no change, and then no file can be new.

form      A zip or a tar, since fetch unpacks each in a way of its own.
KEEPS     The files that the pin keeps: more of them, then less, then other ones,
          then all.
tops      The archive of the source has 2 folders with the same file. The patch
          changes the one that `top` names.
stamped   The time and the size of each file. A file that fetch writes again has
          a new time.
BLOCK     The pin of the analyzers of C#, which the rule replaces. Each project
          with C# fetches it.
gone_back The source gets another archive, and fetch stops at each file that it
          removes. Each time, the settings name the first one again. The store
          loses the new archive first, so fetch also stops in its download.
machines  The tool has an archive for each target. The folder gets the tool and
          the stamp of another one, as in a store that 2 machines share.
          Then the folder is away, with its lock held, until a build asks for
          the lock (ASKS). A build that does not ask ends at once, and says that
          the tool is not fetched.
TELLS     Says each time that fetch reads the names in an archive. To read those
          of a large one takes a minute.
stopped   fetch starts in empty folders and stops in the middle of a write, for
          each kind of file that it writes. The next fetch must give all files.
"""
import hashlib
import io
import os
import re
import shutil
import tarfile
import tomllib
import zipfile

from core.settings import tools_table
from core.variables import this_target
from fetching.unpack import lock_of, one_run
from projects.claims import claim
from projects.put_files import put_data, put_text
from projects.small_projects import HERE, draw_project
from projects.states import until, with_stand_ins

LACKS, SURPLUS = 'the folder has each file that keep names', 'a file that keep no longer names is gone'
PATCHED, AGAIN = 'the patch is in the folder that top names', 'a fetch with no change writes no file'
STOPPED = 'a fetch after a stopped one gives all files'
BACK = 'a stopped change of a source leaves the old one or the new one whole'
MACHINE = 'a tool of another machine is no tool of this one'
MOMENT = 'a command waits for a tool that gets a new folder'
NAMES = 'fetch reads the names in an archive only for a folder that is there'
CLAIMS = LACKS, SURPLUS, PATCHED, AGAIN, STOPPED, BACK, MACHINE, MOMENT, NAMES
STOP, WHOLE = 86, ('none', 'removes')
STOPPER = (HERE / 'tests' / 'projects' / 'stopper.py').as_posix()
FAULTS = {
    'the stamp does not state what keep names': (
        'fetching/unpack.py', "if pack.keep else ''", "if False else ''", LACKS),
    'a file that keep does not name stays': (
        'fetching/unpack.py', 'else name in kept or not os.path.lexists(\n        folder / name)', 'else True',
        SURPLUS),
    'the stamp does not state the folder of the patches': (
        'fetching/fetch.py', "if 'top' in source else []", "if '{' in source.get('top', '') else []", PATCHED),
    'a source that is there is fetched again': (
        'fetching/fetch.py', "return (into / STAMP).is_file() and", 'return False and', AGAIN),
    'a source gets its name before its patch and its stamp': (
        'fetching/fetch.py', '''\
        finish_source(source, fresh, fresh / tree.relative_to(into), patches, stamp)
        put_in_place(into, fresh)
''', '''\
        put_in_place(into, fresh)
        finish_source(source, into, tree, patches, stamp)
''', BACK),
    'a source is removed before the new one is whole': (
        'fetching/unpack.py', '''\
    fresh = emptied(folder)
    fresh.mkdir(parents=True)
''', '''\
    cleared(folder)
    fresh = emptied(folder)
    fresh.mkdir(parents=True)
''', BACK),
    'the stamp of each machine is right': (
        'fetching/pins.py', '!= folder_stamp(packs_of(config, name, home)):',
        "not in [folder_stamp(packs_of(config, name, one)) for one in pin.get('archives', {home: pin})]:", MACHINE),
    'all machines of a store have 1 folder': (
        'core/settings.py', "target=this_target(",
        "target='any' if pin['title'] == 'a drawn archive' else this_target(", MACHINE),
    'the names are read for a folder that is not there': (
        'fetching/unpack.py', 'if not folder.is_dir():', 'if False:', NAMES),
    'nobody waits for the new folder': ('fetching/pins.py', ' or found_later(config, name)', '', MOMENT),
    'a tool is unpacked in its place': (
        'fetching/unpack.py', '''\
    fresh.mkdir()
    for archive, keep in archives:
        unpacked(archive, fresh, keep)
    text_written(fresh / STAMP, folder_stamp(packs))
''', '''\
    fresh = cleared(folder) or folder
    fresh.mkdir()
    text_written(fresh / STAMP, folder_stamp(packs))
    for archive, keep in archives:
        unpacked(archive, fresh, keep)
    return
''', STOPPED)}
TARGETS = [name for name in tools_table()['targets']]
STORES = {'archives': ('archives',)}
BLOCK = re.compile(r'\[pins\.csharp_guidelines\]\n(?:.+\n)+')
PIN = '''[pins.csharp_guidelines]
title = "a drawn archive"
version = "1"
folder = "{name}/{{version}}"
file = "in/{first}"
url = "{url}"
digest = "{digest}"
{keep}'''
SOURCE = '''
[[source]]
name = "%s"
url = "third_party/drawn.zip"
sha256 = "%s"
into = "{build}/third_party/%s"
top = "%s"
patches = ["third_party/drawn.patch"]
license = "license"
'''
PATCH = '''diff --git a/text.txt b/text.txt
--- a/text.txt
+++ b/text.txt
@@ -1,2 +1,2 @@
 first
-second
+changed
'''
ARCHIVES = '''
[pins.csharp_guidelines.archives]
%s
'''
KEEPS = ('ab', 'abc', 'ac', 'ad', None)
ASKS = '''from fetching import unpack
take = unpack.lock_file


def lock_file(lock):
    if Path(lock.name).parts[-2:] == %r:
        Path(%r).touch()
    take(lock)


unpack.lock_file = lock_file
'''
TELLS = '''from fetching import unpack
names = unpack.packed_files


def packed_files(archive):
    print('the names are read')
    return names(archive)


unpack.packed_files = packed_files
'''


def packed(files, form='zip'):
    out = io.BytesIO()
    if form == 'tar':
        with tarfile.open(fileobj=out, mode='w') as archive:
            for name, data in files.items():
                member = tarfile.TarInfo(name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        return out.getvalue()
    with zipfile.ZipFile(out, 'w') as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


def stamped(*folders):
    return {path: (path.stat().st_mtime_ns, path.stat().st_size)
            for folder in folders for path in folder.rglob('*') if path.is_file()}


def need_fetched(tools, root, claimed, kind='', **how):
    said = tools.run(root, 'fetch', **how)
    claim(said.status == (STOP if kind and kind not in WHOLE else 0), '%s: fetch%s ended with %d: %s' % (
        claimed, kind and ' with the stop ' + kind, said.status, said.text[-900:]))


def fetched(tools, root, *folders):
    said = tools.run(root, 'fetch')
    claim(said.status == 0, 'a good project gives no error: fetch ended with %d: %s' % (said.status, said.text))
    before = stamped(*folders)
    need_fetched(tools, root, AGAIN)
    after = stamped(*folders)
    claim(before == after, '%s: %s' % (AGAIN, sorted(str(path) for path in after if after[path] != before.get(path))))


def names_read(tools, root, folder):
    for path in (folder / 'fetched.txt', folder):
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        said = tools.run(root, 'fetch', hook=with_stand_ins(TELLS))
        claim(said.status == 0 and ('the names are read' in said.text) == (path != folder), '%s: with no %s: %d: %s' % (
            NAMES, path.name, said.status, said.text[-900:]))


def files_in(folder):
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob('*') if path.is_file()}


def stopped(draw, tools, root, *folders):
    whole, record = [files_in(folder) for folder in folders], root.with_name('writes.txt')

    def run(kind):
        for folder in folders:
            shutil.rmtree(folder)
        need_fetched(tools, root, STOPPED, kind, hook=(STOPPER, record, kind))
        return dict.fromkeys(record.read_text(encoding='utf-8').splitlines())
    found = {(kind.rpartition('/')[0], kind.partition(' ')[2]): kind for kind in draw.order(run('none'))
             if not kind.startswith('*/')}
    for kind in found.values():
        claim(kind in run(kind), '%s: the run writes no %s' % (STOPPED, kind))
        said = tools.run(root, 'fetch')
        differ = [name for folder, old in zip(folders, whole)
                  for name in old if not (folder / name).is_file() or (folder / name).read_bytes() != old[name]]
        claim(said.status == 0 and not differ, '%s: after a stop in %s, it ended with %d, and these differ: %s: %s' % (
            STOPPED, kind, said.status, differ, said.text[-900:]))


def gone_back(draw, tools, root, into, texts):
    whole, record = files_in(into), root.with_name('writes.txt')
    settings = root / '.toolchain' / 'config' / 'sources.toml'
    old, digest = settings.read_text(encoding='utf-8'), hashlib.sha256(texts).hexdigest()
    top = into / tomllib.loads(old)['source'][0]['top']
    fresh = packed({'%s/%s' % (top.name, name): data for name, data in (
        ('text.txt', b'first\nsecond\n'), (draw.word() + '.txt', b'new'))})
    named = hashlib.sha256(fresh).hexdigest()
    new = old.replace(digest, named).replace('drawn.zip', 'fresh.zip')
    put_data(root / 'third_party' / 'fresh.zip', fresh)

    def run(kind):
        put_text(settings, new)
        shutil.rmtree(tools.store / 'archives' / named, ignore_errors=True)
        need_fetched(tools, root, BACK, kind, hook=(STOPPER, record, kind))
        left = files_in(into)
        put_text(settings, old)
        need_fetched(tools, root, BACK)
        return left
    good = whole, run('removes')
    for kind in dict.fromkeys(record.read_text(encoding='utf-8').splitlines()):
        left = run(kind)
        claim(left in good, '%s: after a stop at %s, there is only %s' % (BACK, kind, sorted(left)))


def machines(draw, world, tools, root, settings, pin):
    (table, text), here = settings, this_target(tools_table()['targets'])
    other, rows, found = draw.pick([one for one in TARGETS if one != here]), [], {}
    for target in TARGETS:
        found[target] = packed({'in/tool.bin': target.encode()})
        path = world.place / ('%s.zip' % target)
        put_data(path, found[target])
        rows.append('%s = { host = "%s", digest = "%s" }' % (target, target, hashlib.sha256(found[target]).hexdigest()))
    put_text(table, BLOCK.sub(lambda _: PIN.format(
        name=pin, first='tool.bin', url=world.place.as_uri() + '/{host}.zip', digest='', keep='').replace(
            'digest = ""\n', '').replace('{version}', '{version}-{target}') + ARCHIVES % '\n'.join(rows), text))
    folder = tools.store / pin / ('1-' + here)
    need_fetched(tools, root, MACHINE)
    tool, stamp = folder / 'in' / 'tool.bin', folder / 'fetched.txt'
    claim(tool.is_file() and tool.read_bytes() == here.encode(), '%s: %s has no tool of %s' % (MACHINE, folder, here))
    put_data(tool, other.encode())
    put_text(stamp, hashlib.sha256(found[other]).hexdigest())
    said = tools.run(root, 'fetch')
    claim(tool.read_bytes() == here.encode(), '%s: it is that of %s: %s' % (MACHINE, other, said.text[-900:]))
    if world.aimed in ('', MOMENT):
        away, waits = folder.with_name('away'), world.place / 'waits.txt'
        with one_run(folder):
            os.rename(folder, away)
            running = tools.begin(root, 'build', hook=with_stand_ins(
                ASKS % (lock_of(folder).parts[-2:], waits.as_posix())))
            until(MOMENT, waits.is_file, running)
            os.rename(away, folder)
        said = tools.end(running)
        claim(waits.is_file() and 'is not fetched' not in said.text, '%s: it waited: %s: %s' % (
            MOMENT, waits.is_file(), said.text[-900:]))


def holds(draw, world):
    form = ('zip', 'tar')[int(draw.seed) % 2]
    names = {letter: '%s_%s.bin' % (letter, draw.word()) for letter in 'abcd'}
    files = packed({'in/' + name: bytes(draw.below(256) for _ in range(50 + draw.below(900)))
                    for name in names.values()}, form)
    pin, source, tops = draw.word() + '_pin', draw.word(), draw.order(['one', 'two'])
    archive, digest = world.place / ('drawn.' + form), hashlib.sha256(files).hexdigest()
    archive.parent.mkdir(parents=True, exist_ok=True)
    put_data(archive, files)
    tools = world.tools.with_store('archives').copied(world.place / 'tools')
    folder, table = tools.store / pin / '1', tools.home / 'src' / 'code' / 'toolchain.toml'
    shutil.rmtree(folder.parent, ignore_errors=True)
    text = table.read_text(encoding='utf-8')
    texts = packed({'%s/text.txt' % top: b'first\nsecond\n' for top in tops})
    start = draw_project(draw, languages=('csharp',))
    for at, keep in enumerate(KEEPS):
        kept, top = {names[letter] for letter in keep or names}, tops[at % 2]
        put_text(table, BLOCK.sub(lambda _: PIN.format(
            name=pin, first=names['a'], url=archive.as_uri(), digest=digest,
            keep='keep = [%s]\n' % ', '.join('"%s"' % one for one in sorted(kept)) if keep else ''), text))
        root = world.folder('project', start.changed(more=(
            ('.toolchain/config/sources.toml', SOURCE % (source, hashlib.sha256(texts).hexdigest(), source, top)),
            ('third_party/drawn.zip', texts), ('third_party/drawn.patch', PATCH))))
        into = root / 'build' / 'third_party' / source
        fetched(tools, root, folder, into)
        there = {path.name for path in (folder / 'in').iterdir()}
        claim(kept <= there, '%s: with keep %s, not there: %s' % (LACKS, keep, sorted(kept - there)))
        claim(there <= kept, '%s: with keep %s, there: %s' % (SURPLUS, keep, sorted(there - kept)))
        changed = [one for one in tops if b'changed' in (into / one / 'text.txt').read_bytes()]
        claim(changed == [top], '%s: top is %s, and these have the patch: %s' % (PATCHED, top, changed))
    if world.aimed in ('', NAMES):
        names_read(tools, root, folder)
    if world.aimed in ('', STOPPED):
        stopped(draw, tools, root, folder, into)
    if world.aimed in ('', BACK):
        gone_back(draw, tools, root, into, texts)
    if world.aimed in ('', MACHINE, MOMENT):
        machines(draw, world, tools, root, (table, text), pin)
    return repr((digest, tops))
