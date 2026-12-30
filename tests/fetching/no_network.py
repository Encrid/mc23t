# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""no_network: after `fetch --tests`, no other command needs the network. A
command that misses something says so, and does not get it itself.

Each program gets a proxy on this machine, so each request comes to the rule and
gets no answer. The rule takes 1 tool out of the store at a time, and looks if
fetch asks for it. If fetch does not, each command must work with no such tool
and with no request.

COMMANDS  Each command that works on a project that is fetched.
SOURCE    An archive that nobody fetched. A build must stop and tell its name.
          Its store has a folder of its own for archives, so a build that
          fetches can also write there.
"""
import http.server
import threading

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import draw_project
from projects.tools import SHARED

ASKS, LATER = 'a build asks the network for nothing', 'nothing asks the network after fetch --tests'
CLAIMS = (ASKS, LATER, 'a build names the source that is not fetched',
          'fetch --tests asks the network only for what is not there')
FAULTS = {
    'fetch --tests gets no tool of the tests': (
        'fetching/fetch.py', "row.get('tests', []) * args.tests", '[]', LATER),
    'a build fetches a source': (
        'fetching/fetch.py', '        if not fetching:', '        if False:', ASKS)}
LACKS = {'no_' + name: ('archives', name) for name in SHARED[1:]}
STORES = {'own_archives': ('archives',), **LACKS}
COMMANDS = ('build', 'test', 'check', 'pack')
SOURCE = '''[[source]]
name = "far"
url = "https://example.invalid/far.zip"
sha256 = "%064d"
into = "{build}/far"
license = "{far}/license"
'''


class Refused(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self):
        self.server.asked.append(self.path)
        self.send_error(502)

    do_CONNECT = do_GET = do_HEAD = do_POST = answer


class Proxy(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(('127.0.0.1', 0), Refused)
        self.asked = []
        address = 'http://127.0.0.1:%d' % self.server_port
        self.names = {'HTTP_PROXY': address, 'HTTPS_PROXY': address, 'ALL_PROXY': address, 'NO_PROXY': ''}

    def run(self, tools, root, *words):
        self.asked = []
        return tools.run(root, *words, more=self.names), self.asked


def not_fetched(proxy, world, root):
    for name in LACKS:
        said, asked = proxy.run(world.tools.with_store(name), root, 'fetch', '--tests')
        claim(bool(asked) == bool(said.status), '%s: with no %s: %d after %s: %s' % (
            CLAIMS[-1], name[3:], said.status, asked, said.text))
        if not asked:
            yield name


def holds(draw, world):
    project = draw_project(draw, least=len(LANGUAGES))
    proxy = Proxy()
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    try:
        root = world.folder('project', project.changed(more=(('.toolchain/config/sources.toml', SOURCE % 0),)))
        said, asked = proxy.run(world.tools.with_store('own_archives'), root, 'build')
        claim(not asked, '%s: not %s' % (ASKS, asked))
        claim(said.status and 'far is not fetched' in said.text,
              'a build names the source that is not fetched: %s' % said.text)
        world.folder('project', project)
        names = list(not_fetched(proxy, world, root))
        for name, word in [(name, word) for name in names for word in draw.order(COMMANDS)]:
            said, asked = proxy.run(world.tools.with_store(name), root, word)
            claim(not asked and not said.status,
                  '%s: with %s, %s ends with %d and asks for %s: %s' % (
                      LATER, name, word, said.status, asked, said.text[-2000:]))
    finally:
        proxy.shutdown()
        proxy.server_close()
    return repr((names, project))
