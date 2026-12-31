# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""no_network: after `fetch --tests`, no other command needs the network. A
command that misses something says so, and does not get it itself. After
`fetch --toolchain --llvm`, no rule needs it.

Each program gets a proxy on this machine, so each request comes to the rule and
gets no answer. The rule takes 1 tool out of the store at a time, and looks if
fetch asks for it. Each command must work with none of the tools that fetch does
not ask for, and with no request. `fetch --toolchain` must ask for each tool,
also from a folder that has no code.

EXTRA     The tools that no project gets with `fetch --tests`. 1 store lacks both,
          so each command runs 1 time.
COMMANDS  Each command that works on a project that is fetched.
SOURCE    An archive that nobody fetched. A build must stop and tell its name.
          Its store has a folder of its own for archives, so a build that
          fetches can also write there. The guard of the rules must stop the
          request of a fetch for it, since it stops each request of a rule.
"""
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.proxy import Proxy
from projects.small_projects import draw_project
from projects.tools import SHARED

ASKS, LATER = 'a build asks the network for nothing', 'nothing asks the network after fetch --tests'
EACH, STOPS = 'fetch --toolchain gets each tool that a rule can use', 'the guard stops each request of a rule'
OURS = 'a project gets no tool that only the tests of the tools need'
CLAIMS = (ASKS, LATER, EACH, STOPS, OURS, 'a build names the source that is not fetched',
          'fetch --tests asks the network only for what is not there')
FAULTS = {
    'fetch --tests gets no tool of the tests': (
        'fetching/fetch.py', "row.get('tests', []) * args.tests", '[]', LATER),
    'fetch --toolchain gets only the tools of the languages that are there': (
        'fetching/fetch.py', 'if every or language in here', 'if language in here', EACH),
    'each project gets the tools of each option': (
        'fetching/fetch.py', "'option' in pin and getattr(args, pin['option'])", "'option' in pin", OURS),
    'a build fetches a source': (
        'fetching/fetch.py', '        if not fetching:', '        if False:', ASKS)}
EXTRA = 'llvm', 'wasmtime'
LACKS = {'no_' + name: ('archives', name) for name in SHARED[1:]}
STORES = {'own_archives': ('archives',), 'no_extra': ('archives', *EXTRA), **LACKS}
COMMANDS = ('build', 'test', 'check', 'pack')
SOURCE = '''[[source]]
name = "far"
url = "http://example.invalid/far.zip"
sha256 = "%064d"
into = "{build}/third_party/far"
license = "{far}/license"
'''


def asked_by(world, root, store, *words):
    asked = []
    proxy = Proxy(asked.append)
    try:
        return world.tools.with_store(store).run(root, *words, more=proxy.names), asked
    finally:
        proxy.shutdown()
        proxy.server_close()


def source_not_fetched(world, project):
    root = world.folder('project', project.changed(more=(('.toolchain/config/sources.toml', SOURCE % 0),)))
    said, asked = asked_by(world, root, 'own_archives', 'build')
    claim(not asked, '%s: not %s' % (ASKS, asked))
    claim(said.status and 'far is not fetched' in said.text,
          'a build names the source that is not fetched: %s' % said.text)
    said = world.tools.with_store('own_archives').run(root, 'fetch')
    claim(said.status and 'the server answers 502' in said.text, '%s: %s' % (STOPS, said.text))


def tools_of_rules(world):
    left = [name for name in SHARED[1:] if not asked_by(
        world, world.folder('bare'), 'no_' + name, 'fetch', '--toolchain', *['--llvm'] * (name == 'llvm'))[1]]
    claim(not left, '%s: not %s' % (EACH, ' '.join(left)))


def never_asked(world, root):
    for name in SHARED[1:]:
        said, asked = asked_by(world, root, 'no_' + name, 'fetch', '--tests')
        claim(bool(asked) == bool(said.status), '%s: with no %s: %d after %s: %s' % (
            CLAIMS[-1], name, said.status, asked, said.text))
        if not asked:
            yield name


def holds(draw, world):
    project = draw_project(draw, least=len(LANGUAGES))
    if world.aimed in ('', EACH):
        tools_of_rules(world)
    if world.aimed in ('', ASKS):
        source_not_fetched(world, project)
    if world.aimed not in (ASKS, EACH):
        root = world.folder('project', project)
        never = {*never_asked(world, root)}
        claim({*EXTRA} <= never, '%s: only %s' % (OURS, sorted(never)))
        stores = ['no_' + name for name in sorted(never - {*EXTRA})] or ['no_extra']
        for store, word in [(store, word) for store in stores for word in draw.order(COMMANDS)]:
            said, asked = asked_by(world, root, store, word)
            claim(not asked and not said.status, '%s: with %s, %s ends with %d and asks for %s: %s' % (
                LATER, store, word, said.status, asked, said.text[-2000:]))
    return repr(project)
