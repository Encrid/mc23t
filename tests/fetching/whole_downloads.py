# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""whole_downloads: a download or a patch with 1 wrong or missing byte is never
used, also not when the download stopped in the middle. A stopped download does
not end fetch: it takes the rest.

The rule starts a server on this machine that gives the archives of a project.
For each request it draws what goes wrong. fetch then ends well with the right
files, or it ends with an error and gives no source at all. After that the server
is good, and the next fetch must give the right files.

ACTS     What a request gets. `cut` sends the length of the whole file and then
         stops. `again` takes no notice of the range that fetch asks for.
PATCH    A patch loses its end inside a hunk, or a line that it only reads
         differs from the source.
useless  In `more`, a hunk has a line more than its counts say, and nobody would
         read that line. The good patch ends with the signature of git.
RESTS    fetch must go on after each of these.
KINDS    The 3 sources of a project, in their order: what the first request
         gets, what the others can get, the forms and the patches. A wrong byte
         in a plain archive changes only a file, so nothing but the digest
         tells it. A source with a wrong patch comes last, since fetch ends
         there.
STORES   The archives of the rule are in a store of its own, since a download
         writes there. An archive of an earlier run goes first.
mirrored A pin with 3 mirrors and its maker. Each of them can fail, but for 1. In
         1 round it is the last mirror, in the other one the maker. An address
         of a mirror must start with https, so AWAY brings it to this machine,
         and also keeps the order of the list. The seeds share a store, so each
         one has its own name of the list.
TAKES    Opens each file of a download, and gives a full disk: at once, or at
         the first byte.
OUTSIDE  An archive with a file that would land beside the folder of its source:
         by its name, by a whole path, or through a link. Nothing may be there.
"""
import hashlib
import http.server
import io
import re
import shutil
import tarfile
import threading
import zipfile

from projects.claims import claim, need_refusal
from projects.put_files import put_text, send_data
from projects.small_projects import draw_project
from projects.toml_text import toml_text

BYTES, REST = 'a source has its right bytes', 'fetch takes the rest of a stopped download'
END, SECOND = 'a patch with no end is refused', 'fetch asks each address until 1 is good'
OUT = 'an archive writes only into its folder'
USELESS, LETTERS = 'a patch that changes nothing stops fetch', 'a patch keeps the bytes of a file in any encoding'
FULL = 'fetch names a disk that takes no more bytes'
MORE = 'a patch with more lines than its counts is refused'
REFUSES = 'fetch ends with 1 for a refused patch'
CLAIMS = (BYTES, MORE, REST, END, SECOND, OUT, USELESS, LETTERS, FULL, 'a patch of another file is refused',
          'a source from a good server is there',
          'fetch has no error of its own', REFUSES)
FAULTS = {
    'no digest is compared': (
        'fetching/download.py', "            if found != digest:\n                cleared(part)",
        "            if False:\n                cleared(part)", BYTES),
    'a full disk is a fault of the network': (
        'fetching/download.py', '    except OSError as error:\n        die(',
        '    except ZeroDivisionError as error:\n        die(', FULL),
    'a stopped download ends fetch': (
        'fetching/download.py', 'if now == had:', 'if True:', REST),
    'a patch that ends inside a hunk is whole': (
        'fetching/patches.py', '            if not whole:', '            if False:', END),
    'a line after the counts of a hunk is left out': (
        'fetching/patches.py', '== counts and not lines_after(bodies[at:])', '== counts', MORE),
    'only the first mirror is asked': (
        'fetching/download.py', 'for address in addresses:', 'for address in addresses[:1]:', SECOND),
    'a patch with no line of git is whole': (
        'fetching/patches.py', '    if not parts:', '    if False:', USELESS),
    'a file is read as UTF-8': (
        'fetching/patches.py', "read_bytes().decode('latin-1').split(",
        "read_bytes().decode('utf-8', 'replace').split(",
        LETTERS),
    'an archive can write outside': (
        'fetching/unpack.py', "filter='data',", "filter='fully_trusted',", OUT)}
STORES = {'archives': ('archives',)}
RESTS = ('cut', 'whole', 'again')
ACTS = (*RESTS, 'cut', 'wrong', 'gone', 'none')
KINDS = (('cut', RESTS, ('zip', 'tar.gz', 'tar'), ('', 'good')), ('wrong', ACTS, ('tar',), ('', 'good')),
         ('whole', ACTS, ('zip', 'tar.gz', 'tar'), ('cut',)),
         ('whole', ACTS, ('zip', 'tar.gz', 'tar'), ('torn', 'other')))
SOURCE = '''
[[source]]
name = "%s"
url = "http://127.0.0.1:%d/%s"
sha256 = "%s"
into = "{build}/third_party/%s"
license = "{%s}/%s"
%s'''
PATCH = '''diff --git a/{name} b/{name}
--- a/{name}
+++ b/{name}
@@ -1,3 +1,4 @@
 first
-second
+changed
+more
 third
'''


AWAY = '''import os, random, runpy, sys, urllib.request
real, sys.argv = urllib.request.urlopen, sys.argv[1:]
random.sample = lambda items, count: list(items)


def opened(asked, **how):
    asked.full_url = asked.full_url.replace('https://mirror.example.org', 'http://127.0.0.1:%d')
    return real(asked, **how)


urllib.request.urlopen = opened
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
'''
TAKES = '''import builtins, errno, io, os, runpy, sys
real, most, sys.argv = open, int(sys.argv[1]), sys.argv[2:]


class Small(io.FileIO):
    def write(self, data):
        if self.tell() + len(data) > most:
            raise OSError(errno.ENOSPC, 'the disk is full')
        return super().write(data)


def opened(path, mode='r', *more, **how):
    if not str(path).endswith('.part') or 'r' in mode:
        return real(path, mode, *more, **how)
    if most < 0:
        raise OSError(errno.ENOSPC, 'the disk is full')
    return Small(path, mode.replace('b', ''))


builtins.open = opened
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
'''
BLOCK = re.compile(r'\[pins\.csharp_guidelines\]\n(?:.+\n)+')
PIN = '''[pins.csharp_guidelines]
title = "a drawn archive"
version = "1"
folder = "%s/{version}"
file = "%s"
url = "http://127.0.0.1:%d%s"
mirrors = "http://127.0.0.1:%d/mirrors.txt"
source = "drawn"
digest = "%s"
'''
FAILS = (('gone',), ('wrong', 40), ('none',), ('cut', 50))
LOCAL = '''[[source]]
name = "%s"
url = "third_party/drawn.%s"
sha256 = "%s"
into = "{build}/third_party/%s"
license = "license"
'''


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(('127.0.0.1', 0), Answer)
        self.files, self.acts = {}, {}


class Answer(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self):
        path = self.path.partition('?')[0]
        data, acts = self.server.files[path], self.server.acts[path]
        act = acts.pop(0) if acts else ('whole',)
        asked = re.fullmatch(r'bytes=(\d+)-', self.headers.get('Range', ''))
        start = int(asked.group(1)) if asked and act[0] != 'again' else 0
        if act[0] == 'gone' or start >= len(data):
            return self.send_error(404 if act[0] == 'gone' else 416)
        self.send_response(206 if start else 200)
        rest = data[start:]
        self.send_header('Content-Length', str(len(rest)))
        self.end_headers()
        if act[0] == 'wrong':
            rest = bytes(byte ^ (at == act[1]) for at, byte in enumerate(rest, start))
        send_data(self.wfile, rest[:max(1, act[1] % len(rest))] if act[0] == 'cut' else
                  b'' if act[0] == 'none' else rest)
        self.close_connection = True

    do_GET = answer


def packed(form, files):
    out = io.BytesIO()
    if form == 'zip':
        with zipfile.ZipFile(out, 'w') as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        return out.getvalue()
    with tarfile.open(fileobj=out, mode='w:gz' if form == 'tar.gz' else 'w') as archive:
        for name, data in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    return out.getvalue()


def drawn_source(draw, server, place, at):
    begin, among, forms, patches = KINDS[at]
    name, inner, form = draw.word(), 'in/%s.bin' % draw.word(), draw.pick(forms)
    files = {'%s.txt' % draw.word(): b'first\nsecond\nthird\n',
             inner: bytes(draw.below(256) for _ in range(300 + draw.below(3000)))}
    path, data = '/%s.%s' % (name, form), packed(form, files)
    server.files[path] = data
    shutil.rmtree(place / hashlib.sha256(data).hexdigest(), ignore_errors=True)
    spot = data.index(files[inner]) if form == 'tar' else 0
    acts = [begin] + [draw.pick(among) for _ in range(draw.below(4))]
    server.acts[path] = [(act, spot + draw.below(300) if act == 'wrong' else 1 + draw.below(len(data)))
                         for act in acts]
    return {'name': name, 'path': path, 'sha256': hashlib.sha256(data).hexdigest(), 'files': files,
            'patch': draw.pick(patches)}


def stated(source, port):
    name, patch = source['name'], 'patches = ["patches/%s.patch"]\n' % source['name'] if source['patch'] else ''
    return SOURCE % (name, port, source['path'][1:], source['sha256'], name, name, next(iter(source['files'])), patch)


def is_refused(source):
    return source['patch'] in ('cut', 'torn', 'other')


def patch_of(draw, source):
    text = PATCH.format(name=next(iter(source['files'])))
    if source['patch'] in ('cut', 'torn'):
        return text[:-draw.pick((7, 13) if source['patch'] == 'cut' else range(3, 7))]
    return text.replace(' first', ' other') if source['patch'] == 'other' else text


def wanted_of(source):
    if source['patch'] != 'good':
        return source['files']
    first, *_ = source['files']
    return {**source['files'], first: b'first\nchanged\nmore\nthird\n'}


def compared(root, sources, said, healthy):
    for source in sources:
        name, folder = source['name'], root / 'build' / 'third_party' / source['name']
        there = {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob('*')
                 if path.is_file() and path.name != 'fetched.txt'} if (folder / 'fetched.txt').is_file() else None
        claim(there is None or not is_refused(source), '%s: not of %s: %s' % (
            'a patch of another file is refused' if source['patch'] == 'other' else END, name, said.text))
        claim(there in (None, wanted_of(source)), '%s: not %s: %s' % (BYTES, name, said.text))
        claim(there is not None or not healthy or is_refused(source),
              'a source from a good server is there: not %s: %s' % (name, said.text))


def mirrored(draw, world, server):
    for at in range(2):
        inner, made, name = 'in/%s.bin' % draw.word(), bytes(draw.below(256) for _ in range(400)), draw.word()
        data, form = packed('tar', {inner: made}), '/%s.tar' % name
        rows, good = ['/%s%d' % (draw.word(), one) for one in range(3)], 2 if at == 0 else 3
        for one, path in enumerate([row + form for row in rows] + [form]):
            server.files[path], server.acts[path] = data, [('whole',) if one == good else draw.pick(FAILS)] * 9
        server.files['/mirrors.txt'] = ''.join('https://mirror.example.org%s\n' % row for row in rows).encode()
        server.acts['/mirrors.txt'] = []
        tools = world.tools.with_store('archives').copied(world.place / ('tools%d' % at))
        table = tools.home / 'src' / 'code' / 'toolchain.toml'
        pin = PIN % (name, inner, server.server_port, form, server.server_port, hashlib.sha256(data).hexdigest())
        put_text(table, BLOCK.sub(lambda _, pin=pin: pin, table.read_text(encoding='utf-8')))
        mirrors = name + '-mirrors.txt'
        tools.put_change('fetching/download.py', "MIRRORS = 'zig-mirrors.txt'", "MIRRORS = '%s'" % mirrors)
        (tools.store / 'archives' / mirrors).unlink(missing_ok=True)
        shutil.rmtree(tools.store / 'archives' / hashlib.sha256(data).hexdigest(), ignore_errors=True)
        shutil.rmtree(tools.store / name, ignore_errors=True)
        root = world.folder('mirrored%d' % at, draw_project(draw, languages=('csharp',)))
        said = tools.run(root, 'fetch', hook=('-c', AWAY % server.server_port))
        there = tools.store / name / '1' / inner
        claim(said.status == 0 and there.is_file() and there.read_bytes() == made,
              '%s: not %s, with the good one at %d: %s' % (SECOND, name, good, said.text[-2000:]))


def outside_of(draw, root):
    for form in ('zip', 'tar'):
        near, far = draw.word(), draw.word()
        yield form, near, [('../%s.txt' % near, None)]
        yield form, far, [((root / 'far' / far).as_posix() + '.txt', None)]
    word = draw.word()
    yield 'tar', word, [('door', '../..'), ('door/%s.txt' % word, None)]


def with_members(form, members):
    if form == 'zip':
        return packed(form, {name: b'far' for name, _ in members})
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w') as archive:
        for name, link in members:
            member = tarfile.TarInfo(name)
            member.type, member.linkname, member.size = (tarfile.SYMTYPE, link, 0) if link else (
                tarfile.REGTYPE, '', 3)
            archive.addfile(member, None if link else io.BytesIO(b'far'))
    return out.getvalue()


def useless(draw, world, tools):
    name, file, line = draw.word(), draw.word() + '.txt', draw.word().encode()
    old, new = b'%s\n\xe9 of it\nlast\n' % line, b'%s\n\xe9 of it\nother\n' % line
    data, body = packed('zip', {file: old}), '@@ -1,3 +1,3 @@\n %s\n \xe9 of it\n-last\n+other\n' % line.decode()
    git, near = 'diff --git a/{0} b/{0}\n'.format(file), '--- a/{0}\n+++ b/{0}\n'.format(file)
    forms = {'good': git + near + body + '-- \n2.50.1\n', 'more': git + near + body + '+other\n',
             'more after a mark': git + near + body + '-- \n+other\n',
             'more after a mark and a version': git + near + body + '-- \n2.50.1\n+other\n',
             'less and a mark': git + near + body.replace('-1,3', '-1,4') + '-- \n2.50.1\n',
             'plain': near + body, 'empty': '', 'words': 'It changes nothing.\n',
             'no prefix': git + near.replace('a/', '').replace('b/', '') + body,
             'mode': git + 'old mode 1\nnew mode 2\n',
             'new file': git + '--- /dev/null\n+++ b/%s\n@@ -0,0 +1 @@\n+one\n' % draw.word(),
             'gone file': git + near.replace('b/' + file, '/dev/null') + '@@ -1,3 +0,0 @@\n-one\n',
             'no hunk': git + near, 'same': git + near + '@@ -1 +1 @@\n %s\n' % line.decode()}
    table = toml_text({'source': [{'name': name, 'url': 'third_party/of_it.zip', 'into': '{build}/third_party/' + name,
                                    'license': '{build}/third_party/%s/%s' % (name, file),
                                    'sha256': hashlib.sha256(data).hexdigest(),
                                    'patches': ['third_party/of_it.patch']}]})
    start = draw_project(draw.inner('useless'), languages=('c',))
    for form, text in forms.items():
        root = world.folder('useless', start.changed(more=(
            ('.toolchain/config/sources.toml', table), ('third_party/of_it.zip', data),
            ('third_party/of_it.patch', text.encode('latin-1')))))
        shutil.rmtree(root / 'build' / 'third_party', ignore_errors=True)
        said, place = tools.run(root, 'fetch'), root / 'build' / 'third_party' / name
        if form == 'good':
            claim(said.status == 0 and (place / file).read_bytes() == new, '%s: %s' % (LETTERS, said.text[-900:]))
            continue
        claim(said.status == 1 and 'of_it.patch' in said.text and 'Traceback' not in said.text
              and not (place / 'fetched.txt').exists(),
              '%s: %s: %d: %s' % (
                  MORE if form.startswith(('more', 'less')) else USELESS, form, said.status, said.text[-900:]))


def full_disk(draw, world, tools):
    name = draw.word()
    data = packed('tar', {'license': bytes(draw.below(256) for _ in range(900))})
    root = world.folder('full', draw_project(draw, languages=('c',)).changed(more=(
        ('.toolchain/config/sources.toml', LOCAL % (name, 'tar', hashlib.sha256(data).hexdigest(), name)),
        ('third_party/drawn.tar', data))))
    for most in (-1, 0):
        shutil.rmtree(tools.store / 'archives' / hashlib.sha256(data).hexdigest(), ignore_errors=True)
        said = tools.run(root, 'fetch', hook=('-c', TAKES, str(most)))
        claim(said.status == 1 and 'the disk is full' in said.text and 'network' not in said.text
              and 'Traceback' not in said.text, '%s: it takes %d: %s' % (FULL, most, said.text[-900:]))


def outside(draw, world, tools):
    start = draw_project(draw.inner('outside'), languages=('c',))
    for at, (form, word, members) in enumerate(outside_of(draw, world.place)):
        name, data = draw.word(), with_members(form, members)
        root = world.folder('outside%d' % at, start.changed(more=(
            ('.toolchain/config/sources.toml', LOCAL % (name, form, hashlib.sha256(data).hexdigest(), name)),
            ('third_party/drawn.' + form, data))))
        said, into = tools.run(root, 'fetch'), root / 'build' / 'third_party' / name
        out = [path.as_posix() for path in world.place.rglob(word + '.txt') if not path.is_relative_to(into)]
        claim(not out and 'Traceback' not in said.text, '%s: with %s, there is %s: %s' % (
            OUT, members, out, said.text[-2000:]))


def holds(draw, world):
    server = Server()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    tools = world.tools.with_store('archives')
    sources = [drawn_source(draw, server, tools.store / 'archives', at) for at in range(len(KINDS))]
    more = {'patches/%s.patch' % one['name']: patch_of(draw, one) for one in sources if one['patch']}
    text = ''.join(stated(one, server.server_port) for one in sources)
    root = world.folder('project', draw_project(draw, languages=('c',)).changed(
        more=(('.toolchain/config/sources.toml', text), *more.items())))
    try:
        said = tools.run(root, 'fetch')
        claim('Traceback' not in said.text, 'fetch has no error of its own: %s' % said.text)
        compared(root, sources, said, False)
        claim((root / 'build' / 'third_party' / sources[0]['name'] / 'fetched.txt').is_file(),
              '%s: %s' % (REST, said.text))
        server.acts = dict.fromkeys(server.acts, [])
        said = tools.run(root, 'fetch')
        compared(root, sources, said, True)
        need_refusal(said, REFUSES, '/%s.patch' % next(one['name'] for one in sources if is_refused(one)))
        mirrored(draw, world, server)
        outside(draw, world, tools)
        useless(draw, world, tools)
        full_disk(draw.inner('full'), world, tools)
    finally:
        server.shutdown()
        server.server_close()
    return repr([(one['name'], one['sha256'], one['patch']) for one in sources])
