# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""pinned_tools: a project runs the tools of the commit that it names, byte for
byte.

The rule makes a repository with some commits of drawn tools. Such a tool prints
the digest of each file that it has, so the rule compares it with what git holds
of that commit. The project then names the commits in a drawn order.

TOOL     The first file of the tools. It gets the root and the words of the
         command.
gone     After the first run of a commit, the project needs no repository.
wrong    What is no whole commit: a name, a short hash and one with other
         letters. The project stops before it asks the repository. No
         repository has the commit NONE.
SERVED   git gives the repository through http, as a real one does. git starts a
         shell for a repository in a folder, and the shell of Windows does not
         start inside the guard.
local    A setting of 1 machine with a wrong text stops the project.
STORE    The run of the rule has no variable of the tools, as a person at a
         prompt. So a program that forgets one finds no value.
KEPT     Each run has the variable that switches the compiled form off. Such a
         run would compile all tools again.
2 runs   They get the same commit at the same time, and both must work.
"""
import contextlib
import hashlib
import http.server
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from projects.claims import claim
from projects.tools import fresh_variables

OWN, WHOLE = 'a project runs the tools of its commit', 'only a whole commit is a commit'
LOCAL = 'the settings of 1 machine hold whole paths'
KEPT = 'Python keeps the compiled form of each commit in the store'
STORE = 'the tools get the store of their project'
CLAIMS = STORE, OWN, WHOLE, LOCAL, KEPT, 'git works', 'a run with a commit ends well'
FAULTS = {
    'the tools of 1 commit serve each other one': (
        '../../project.py', "place = store / 'commits' / commit", "place = store / 'commits' / 'now'",
        OWN),
    'the name of a branch is a commit': (
        '../../project.py', "re.fullmatch('[0-9a-f]{40}', stated.get('commit', ''))", "stated.get('commit', '')",
        WHOLE),
    'the store can be a part of a path': (
        '../../project.py', 'if not folder.is_absolute():', 'if False:', LOCAL),
    'a person can switch off the compiled form': (
        '../../project.py', "str(store / 'python'), False", "str(store / 'python'), sys.dont_write_bytecode", KEPT),
    'the tools find the store by themselves': (
        '../../project.py', ', C23_STORE=str(store))', ')', STORE)}
COMMITS = 3
TOOL = '''import hashlib
import os
import sys
from pathlib import Path


def main(root):
    here = Path(__file__).resolve().parent
    for path in sorted(here.rglob('*')):
        if path.is_file() and path.suffix != '.pyc':
            print(path.relative_to(here).as_posix(), hashlib.sha256(path.read_bytes()).hexdigest())
    print('words', *sys.argv[1:])
    print('store', {**os.environ}.get('C23_STORE'))
'''
PIN = '[toolchain]\nrepository = "%s"\ncommit = "%s"\n'
NONE = '0' * 40


class Served(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self):
        self.server.asked.append(self.path)
        path, _, query = self.path.partition('?')
        env = {**os.environ, 'GIT_PROJECT_ROOT': str(self.server.folder), 'GIT_HTTP_EXPORT_ALL': '1',
               'PATH_INFO': path, 'QUERY_STRING': query, 'REQUEST_METHOD': self.command,
               'CONTENT_TYPE': self.headers.get('Content-Type', ''), 'GIT_PROTOCOL': self.headers.get('Git-Protocol', ''),
               'HTTP_CONTENT_ENCODING': self.headers.get('Content-Encoding', '')}
        given = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        said = subprocess.run(['git', 'http-backend'], input=given, capture_output=True, env=env).stdout
        head, _, body = said.partition(b'\r\n\r\n')
        lines = dict(line.split(': ', 1) for line in head.decode().split('\r\n') if ': ' in line)
        self.send_response(int(lines.pop('Status', '200').split()[0]))
        for name, value in lines.items():
            self.send_header(name, value)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = answer


@contextlib.contextmanager
def served(folder):
    with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Served) as server:
        server.folder, server.asked = folder, []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield 'http://127.0.0.1:%d/origin' % server.server_port, server.asked
        finally:
            server.shutdown()


def git(root, *words):
    done = subprocess.run(['git', '-C', str(root), '-c', 'user.name=a', '-c', 'user.email=a@example.org',
                           '-c', 'core.hooksPath=none', *words], capture_output=True)
    claim(done.returncode == 0, 'git works: not %s: %s' % (words[0], done.stderr.decode('utf-8', 'replace')))
    return done.stdout


def commits_of(draw, world, origin):
    origin.mkdir(parents=True)
    git(origin, 'init', '-q', '-b', 'main')
    git(origin, 'config', 'uploadpack.allowAnySHA1InWant', 'true')
    for name in ('project.py', 'license', '.gitattributes', '.gitignore'):
        (origin / name).write_bytes((world.tools.home / name).read_bytes())
    found = {}
    for _ in range(COMMITS):
        code = origin / 'src' / 'code'
        code.mkdir(parents=True, exist_ok=True)
        (code / 'commands.py').write_bytes(TOOL.encode() + b'# %s\n' % draw.word().encode())
        (code / 'toolchain.toml').write_bytes(b'[none]\n')
        end = draw.pick((b'\n', b'\r\n', b''))
        (code / ('%s.py' % draw.word())).write_bytes(b'NAME = 1' + end)
        (code / ('%s.bin' % draw.word())).write_bytes(bytes(draw.below(256) for _ in range(40)))
        git(origin, 'add', '-A')
        git(origin, 'commit', '-q', '-m', draw.word())
        commit = git(origin, 'rev-parse', 'HEAD').decode().strip()
        names = git(origin, 'ls-tree', '-r', '--name-only', commit, 'src/code').decode().split()
        found[commit] = {name.removeprefix('src/code/'): hashlib.sha256(
            git(origin, 'show', '%s:%s' % (commit, name))).hexdigest() for name in names}
    return found


def started(root, *words):
    running = subprocess.Popen([sys.executable, 'project.py', *words], cwd=root, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               env={**fresh_variables(), 'PYTHONDONTWRITEBYTECODE': '1'})
    running.since = time.time(), root
    return running


def ended(tools, running):
    said, errors = (text.decode('utf-8', 'replace').replace('\r', '') for text in running.communicate())
    tools.tell(running, said + errors)
    return running.returncode, said, errors


def named(root, origin, commit):
    (root / '.toolchain' / 'project.toml').write_text(PIN % (origin, commit), encoding='utf-8')


def holds(draw, world):
    with served(world.place) as (address, asked):
        return pinned(draw, world, address, asked)


def local(root, world, word, asked):
    path, store = root / '.toolchain' / 'config' / 'toolchain.local.toml', (world.place / 'store').as_posix()
    good = path.read_text(encoding='utf-8')
    for text in (*('%s = "%s"' % (key, value) for key in ('store', 'folder') for value in ('here', '', '~/here')),
                 'store = 1', 'cache = "%s"' % store, 'store = "%s' % store):
        path.write_text('[toolchain]\n%s\n' % text, encoding='utf-8')
        status, said, errors = ended(world.tools, started(root, word))
        claim(status and not said and not asked and errors.startswith('project.py: ') and path.name in errors,
              '%s: %s: %s%s' % (LOCAL, text, said, errors))
    path.write_text(good, encoding='utf-8')


def pinned(draw, world, address, asked):
    origin, root = world.place / 'origin', world.place / draw.pick(('project', 'my project'))
    commits, word = commits_of(draw, world, origin), draw.word()
    (root / '.toolchain' / 'config').mkdir(parents=True)
    (root / 'project.py').write_bytes((world.tools.home / 'project.py').read_bytes())
    (root / '.toolchain' / 'config' / 'toolchain.local.toml').write_text(
        '[toolchain]\nstore = "%s"\n' % (world.place / 'store').as_posix(), encoding='utf-8')
    local(root, world, word, asked)
    commit = draw.pick(list(commits))
    for name in ('main', 'HEAD', commit[:12], commit[:39] + 'A', NONE):
        named(root, address, name)
        status, said, errors = ended(world.tools, started(root, word))
        claim(status and not said and errors.startswith('project.py: ') and 'Traceback' not in errors,
              '%s: %s is taken: %s%s' % (WHOLE, name, said, errors))
        claim(name == NONE or not asked, '%s: the repository is asked for %s' % (WHOLE, name))
    order = draw.order(commits)
    for at, commit in enumerate([*order, order[0]]):
        if at == len(order):
            origin.rename(world.place / 'gone')
        named(root, address, commit)
        for status, said, errors in [ended(world.tools, one) for one in [started(root, word, 'more') for _ in range(2)]]:
            wanted = ['%s %s' % one for one in sorted(commits[commit].items())] + ['words %s more' % word]
            stored = said.partition('\nstore ')[2].strip()
            claim(Path(stored or '.') == world.place / 'store', '%s: %s' % (STORE, stored))
            wanted.append('store ' + stored)
            claim(status == 0, 'a run with a commit ends well: %d ends with %d: %s' % (at, status, errors))
            claim(sorted(said.splitlines()) == sorted(wanted), '%s: commit %d runs %s, and not %s'
                  % (OWN, at, said, wanted))
    kept = [part for path in (world.place / 'store' / 'python').rglob('commands.*.pyc') for part in path.parts]
    claim(set(commits) <= set(kept), '%s: only %s' % (KEPT, sorted(set(commits) & set(kept))))
    return repr([sorted(files.items()) for files in commits.values()])
