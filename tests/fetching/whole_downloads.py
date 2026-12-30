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
RESTS    fetch must go on after each of these.
KINDS    The 3 sources of a project, in their order: what the first request
         gets, what the others can get, the forms and the patches. A wrong byte
         in a plain archive changes only a file, so nothing but the digest
         tells it. A source with a wrong patch comes last, since fetch ends
         there.
STORES   The archives of the rule are in a store of its own, since a download
         writes there. An archive of an earlier run goes first.
"""
import hashlib
import http.server
import io
import re
import shutil
import tarfile
import threading
import zipfile

from projects.claims import claim
from projects.small_projects import draw_project

BYTES, REST = 'a source has its right bytes', 'fetch takes the rest of a stopped download'
END = 'a patch with no end is refused'
CLAIMS = (BYTES, REST, END, 'a patch of another file is refused', 'a source from a good server is there',
          'fetch has no error of its own', 'fetch ends with 1 for a refused patch')
FAULTS = {
    'no digest is compared': (
        'fetching/download.py', "            if found != digest:\n                part.unlink()",
        "            if False:\n                part.unlink()", BYTES),
    'a stopped download ends fetch': (
        'fetching/download.py', 'if now == had:', 'if True:', REST),
    'a patch that ends inside a hunk is whole': (
        'fetching/patches.py', '            if not whole:', '            if False:', END)}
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
into = "{build}/sources/%s"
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


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(('127.0.0.1', 0), Answer)
        self.files, self.acts = {}, {}


class Answer(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        data, acts = self.server.files[self.path], self.server.acts[self.path]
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
        self.wfile.write(rest[:max(1, act[1] % len(rest))] if act[0] == 'cut' else b'' if act[0] == 'none' else rest)
        self.close_connection = True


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
        name, folder = source['name'], root / 'build' / 'sources' / source['name']
        there = {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob('*')
                 if path.is_file() and path.name != 'fetched.txt'} if (folder / 'fetched.txt').is_file() else None
        claim(there is None or not is_refused(source), '%s: not of %s: %s' % (
            'a patch of another file is refused' if source['patch'] == 'other' else END, name, said.text))
        claim(there in (None, wanted_of(source)), '%s: not %s: %s' % (BYTES, name, said.text))
        claim(there is not None or not healthy or is_refused(source),
              'a source from a good server is there: not %s: %s' % (name, said.text))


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
        claim((root / 'build' / 'sources' / sources[0]['name'] / 'fetched.txt').is_file(),
              '%s: %s' % (REST, said.text))
        server.acts = dict.fromkeys(server.acts, [])
        said = tools.run(root, 'fetch')
        compared(root, sources, said, True)
        claim(said.status == 1, 'fetch ends with 1 for a refused patch: %d: %s' % (said.status, said.text))
    finally:
        server.shutdown()
        server.server_close()
    return repr([(one['name'], one['sha256'], one['patch']) for one in sources])
