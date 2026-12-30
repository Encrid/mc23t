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
"""
import hashlib
import io
import re
import shutil
import tarfile
import zipfile

from projects.claims import claim
from projects.small_projects import draw_project

LACKS, SURPLUS = 'the folder has each file that keep names', 'a file that keep no longer names is gone'
PATCHED, AGAIN = 'the patch is in the folder that top names', 'a fetch with no change writes no file'
CLAIMS = LACKS, SURPLUS, PATCHED, AGAIN
FAULTS = {
    'the stamp does not state what keep names': (
        'fetching/unpack.py', "if pack.keep else ''", "if False else ''", LACKS),
    'a file that keep does not name stays': (
        'fetching/unpack.py', 'else name in kept or not os.path.lexists(\n        folder / name)', 'else True',
        SURPLUS),
    'the stamp does not state the folder of the patches': (
        'fetching/fetch.py', "if 'top' in source else []", "if '{' in source.get('top', '') else []", PATCHED),
    'a source that is there is fetched again': (
        'fetching/fetch.py', "return (into / 'fetched.txt').is_file() and", 'return False and', AGAIN)}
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
into = "{build}/sources/%s"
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
KEEPS = ('ab', 'abc', 'ac', 'ad', None)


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


def fetched(tools, root, *folders):
    said = tools.run(root, 'fetch')
    claim(said.status == 0, 'a good project gives no error: fetch ended with %d: %s' % (said.status, said.text))
    before = stamped(*folders)
    tools.run(root, 'fetch')
    after = stamped(*folders)
    claim(before == after, '%s: %s' % (AGAIN, sorted(str(path) for path in after if after[path] != before.get(path))))


def holds(draw, world):
    form = ('zip', 'tar')[int(draw.seed) % 2]
    names = {letter: '%s_%s.bin' % (letter, draw.word()) for letter in 'abcd'}
    files = packed({'in/' + name: bytes(draw.below(256) for _ in range(50 + draw.below(900)))
                    for name in names.values()}, form)
    pin, source, tops = draw.word() + '_pin', draw.word(), draw.order(['one', 'two'])
    archive, digest = world.place / ('drawn.' + form), hashlib.sha256(files).hexdigest()
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_bytes(files)
    tools = world.tools.with_store('archives').copied(world.place / 'tools')
    folder, table = tools.store / pin / '1', tools.home / 'src' / 'code' / 'toolchain.toml'
    shutil.rmtree(folder.parent, ignore_errors=True)
    text = table.read_text(encoding='utf-8')
    texts = packed({'%s/text.txt' % top: b'first\nsecond\n' for top in tops})
    start = draw_project(draw, languages=('csharp',))
    for at, keep in enumerate(KEEPS):
        kept, top = {names[letter] for letter in keep or names}, tops[at % 2]
        table.write_text(BLOCK.sub(lambda _: PIN.format(
            name=pin, first=names['a'], url=archive.as_uri(), digest=digest,
            keep='keep = [%s]\n' % ', '.join('"%s"' % one for one in sorted(kept)) if keep else ''), text),
            encoding='utf-8', newline='\n')
        root = world.folder('project', start.changed(more=(
            ('.toolchain/config/sources.toml', SOURCE % (source, hashlib.sha256(texts).hexdigest(), source, top)),
            ('third_party/drawn.zip', texts), ('third_party/drawn.patch', PATCH))))
        into = root / 'build' / 'sources' / source
        fetched(tools, root, folder, into)
        there = {path.name for path in (folder / 'in').iterdir()}
        claim(kept <= there, '%s: with keep %s, not there: %s' % (LACKS, keep, sorted(kept - there)))
        claim(there <= kept, '%s: with keep %s, there: %s' % (SURPLUS, keep, sorted(there - kept)))
        changed = [one for one in tops if b'changed' in (into / one / 'text.txt').read_bytes()]
        claim(changed == [top], '%s: top is %s, and these have the patch: %s' % (PATCHED, top, changed))
    return repr((digest, tops))
