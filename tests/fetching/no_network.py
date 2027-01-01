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
NEEDS     1 drawn case states that it needs LLVM, and each share has 1 case.
          On Linux, `fetch --share` asks for LLVM for that share alone,
          and without it the run of that share stops. Windows has no
          sanitizers, so no share asks there. The share of that case has
          nothing to test on Windows, and its run is a fault for that reason.
SOURCE    An archive that nobody fetched. A build must stop and tell its name.
          Its store has a folder of its own for archives, so a build that
          fetches can also write there. The guard of the rules must stop the
          request of a fetch for it, since it stops each request of a rule.
SETTING   Gives Windows another value for its long paths, or none.
"""
import sys

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.proxy import Proxy
from projects.put_files import put_text
from projects.small_projects import draw_project, files_of
from projects.toml_text import toml_text
from projects.tools import SHARED

ASKS, LATER = 'a build asks the network for nothing', 'nothing asks the network after fetch --tests'
EACH, STOPS = 'fetch --toolchain gets each tool that a rule can use', 'the guard stops each request of a rule'
OURS = 'a project gets no tool that only the tests of the tools need'
NEEDS = 'fetch gets LLVM for the share with a case that needs it, and for no other one'
STOPPED = 'a share with a case that needs LLVM stops without it'
PATHS = 'fetch says if Windows has no long paths'
CLAIMS = (*([PATHS] if sys.platform == 'win32' else []), ASKS, LATER, EACH, STOPS, OURS, NEEDS, STOPPED,
          'a build names the source that is not fetched',
          'fetch --tests asks the network only for what is not there')
MAIN = 'tests/cases/main.toml'
FAULTS = {
    'fetch --tests gets no tool of the tests': (
        'fetching/fetch.py', "row.get('tests', []) * args.tests", '[]', LATER),
    'fetch --toolchain gets only the tools of the languages that are there': (
        'fetching/fetch.py', 'if every or language in here', 'if language in here', EACH),
    'each project gets the tools of each option': (
        'fetching/fetch.py', "'option' in pin and getattr(args, pin['option'])", "'option' in pin", OURS),
    'a build fetches a source': (
        'fetching/fetch.py', '        if not fetching:', '        if False:', ASKS),
    'each share gets LLVM': (
        'fetching/fetch.py', 'args.share is not None and llvm_needed(',
        'args.share is not None or llvm_needed(', NEEDS)}
FAULTS_OF = {'Windows': {'fetch says nothing of the paths': (
    'core/systems/windows.py', "'LongPathsEnabled')[0] == 1", "'LongPathsEnabled')[0] is not None", PATHS)}, 'Linux': {
    'no share gets LLVM': ('core/shares.py', "return bool(target.get('sanitize')) and", 'return False and', NEEDS),
    'a share without LLVM leaves the case out': (
        'testing/cases.py', "and not pin_found(config, 'llvm'):", 'and False:', STOPPED)}}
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


SETTING = """import os
import runpy
import sys
import winreg

given, ask = sys.argv[1], winreg.QueryValueEx


def told(key, name):
    if name != 'LongPathsEnabled':
        return ask(key, name)
    if not given:
        raise FileNotFoundError(name)
    return int(given), winreg.REG_DWORD


winreg.QueryValueEx = told
sys.argv = sys.argv[2:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
"""


def group_of(draw, needs):
    word = draw.word()
    return toml_text({'case': [{
        'name': draw.word(), 'run': ['{python}', '-c', "print('%s')" % word], 'claims': {'line': [word]},
        'process': 'command', 'cost': [1, 1], 'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'},
        **({'needs': [needs]} if needs else {})}]})


def shares_with_llvm(draw, world):
    names = [draw.word() for _ in range(2)]
    needing = draw.pick(names)
    project = draw_project(draw, languages=('python',))
    own = files_of(project)[MAIN].replace('[[case]]\n', '[[case]]\ncost = [1, 1]\n')
    root = world.folder('shares', project.changed(more=((MAIN, own), *(
        ('tests/cases/%s.toml' % name, group_of(draw, draw.pick(('llvm', 'sanitize')) if name == needing else ''))
        for name in names))))
    shares = ['%d/3' % at for at in (1, 2, 3)]
    asks = [share for share in shares if asked_by(world, root, 'no_llvm', 'fetch', '--share', share)[1]]
    claim(len(asks) == (sys.platform != 'win32'), '%s: %s ask' % (NEEDS, asks))
    runs = {share: asked_by(world, root, 'no_llvm', 'test', '--share', share)[0] for share in shares}
    stopped = [share for share, said in runs.items() if said.status and 'needs LLVM' in said.text]
    empty = [share for share, said in runs.items() if said.status and 'has no case for this machine' in said.text]
    good = [share for share, said in runs.items() if not said.status]
    claim(stopped == asks and len(stopped + empty) == 1 and len(good) == 2, '%s: %s, and %s asks: %s' % (
        STOPPED, stopped, asks, [said.text[-700:] for said in runs.values()]))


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


def says_paths(draw, world):
    root, script = world.folder('paths', draw_project(draw, languages=('python',))), world.place / 'setting.py'
    put_text(script, SETTING)
    for value in ('1', '0', ''):
        said = world.run(root, 'fetch', hook=(str(script), value))
        claim(said.status == 0 and ('LongPathsEnabled' in said.text) == (value != '1'), '%s: with "%s": %d: %s' % (
            PATHS, value, said.status, said.text[-900:]))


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
    if PATHS in CLAIMS and world.aimed in ('', PATHS):
        says_paths(draw.inner('paths'), world)
    if world.aimed in ('', EACH):
        tools_of_rules(world)
    if world.aimed in ('', ASKS):
        source_not_fetched(world, project)
    if world.aimed in ('', NEEDS, STOPPED):
        shares_with_llvm(draw.inner('shares'), world)
    if world.aimed not in (PATHS, ASKS, EACH, NEEDS, STOPPED):
        root = world.folder('project', project)
        never = {*never_asked(world, root)}
        claim({*EXTRA} <= never, '%s: only %s' % (OURS, sorted(never)))
        stores = ['no_' + name for name in sorted(never - {*EXTRA})] or ['no_extra']
        for store, word in [(store, word) for store in stores for word in draw.order(COMMANDS)]:
            said, asked = asked_by(world, root, store, word)
            claim(not asked and not said.status, '%s: with %s, %s ends with %d and asks for %s: %s' % (
                LATER, store, word, said.status, asked, said.text[-2000:]))
    return repr(project)
