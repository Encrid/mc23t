# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""stated_results: a command, a setting or an option does what its page states,
and the command ends with the right status.

Each part of PARTS takes 1 statement of docs/toolchain.md or docs/settings.md.
It makes a small project with drawn names, and reads the files and the status.

words     The page and the tools name the same commands. A word that is no
          command stops, and the text names each command.
cleaned   clean keeps the sources and the failed seeds. distclean keeps nothing.
          A file that is read only goes too.
kind      A kind of the project does its steps in their stated order. The bytes
          come from the page: a section is 0, a size, the size of the name, the
          name and the text.
variable  A value of 1 run changes the output, and the next run has the value of
          the settings again.
places    Each form of a build has a folder of its own, and leaves the others.
divided   The settings can stand in any files. 2 files with 1 key are a fault.
options   Options that exclude each other stop before a build.
floats    A processor with a joined instruction gives other bits for 1 of these
          products and sums. Only the flag of an artifact asks for it.
targets   A list with no target, 2 times the same one or an unknown one is refused.
          So is a target that the project does not list.
unstarted A system with no memory starts no thread, and then Python waits. LATE does
          the same for the thread of 1 name. The run must end and name it. No
          real time passes: the limit of that thread is over at once, if it has
          the seconds of the settings. So a slow start of another thread is no
          fault here.
unfed     SHUT gives a program an input that stops its writer with the words
          UNFED. No tool says them, so they come only from that thread. The run
          must end with them. An error that leaves its thread ends the run with
          STAYED, since nobody else gets it and the run would wait for ever.
STORES    fetch keeps the drawn archives in a store of the rules.
MAKE      A script of a drawn project. It counts its runs beside the output, so
          the rule sees a step that runs again.
"""
import os
import platform
import re
import subprocess
from fractions import Fraction

from core.tool_commands import COMMANDS
from projects import drawn_libraries
from projects.claims import claim, run_part
from projects.drawn_libraries import STORE, with_libraries
from projects.languages import C_NOTICE
from projects.put_files import put_data, put_text
from projects.rule import GOOD
from projects.small_projects import HERE, draw_project, files_of
from projects.toml_text import toml_text
from projects.tools import LIMIT

SETTINGS, ARTIFACTS = '.toolchain/project.toml', '.toolchain/config/artifacts.toml'
WORDS, UNKNOWN = 'the page names each command', 'a word that is no command names the commands'
KEPT, GONE = 'clean keeps the sources and the failed seeds', 'distclean leaves nothing'
STEPS, ALWAYS = 'a step does what the page states', 'a kind runs its steps as often as it states'
SET, PLACES = 'a value of 1 run is for that run', 'each form of a build has its own folder'
DIVIDED, TWICE = 'the settings can stand in each file', 'a key in 2 files is a fault'
APART, JOINED = 'options that exclude each other stop', 'a product and a sum stay apart'
TARGETS = 'only a known target of the project is built, and each one stands 1 time'
STARTED = 'a run names a thread that does not start'
FED = 'a run ends with the error of its input'
STORES = drawn_libraries.STORES
CLAIMS = WORDS, UNKNOWN, KEPT, GONE, STEPS, ALWAYS, SET, PLACES, DIVIDED, TWICE, APART, JOINED, GOOD, STARTED, \
    TARGETS, FED
FAULTS = {
    'an unknown word starts nothing and is good': (
        'core/tool_runs.py', "or sys.exit('project.py: name a command: ' + ' '.join(COMMANDS))", 'or sys.exit(0)',
        UNKNOWN),
    'clean removes the failed seeds': (
        'building/clean.py', "{build / 'tmp' / 'seeds' / 'failed', build / LOCK}", '{build / LOCK}', KEPT),
    'distclean does the work of clean': (
        'building/clean.py', 'if args.everything:', 'if False:', GONE),
    'the size of a section leaves out its name': (
        'building/build_steps.py', "leb(len(content)) + content)", "leb(len(content) - len(name)) + content)", STEPS),
    'each kind runs on each build': (
        'building/build_graph.py', '    if always_of(artifact, kind):', '    if True:', ALWAYS),
    'a value of 1 run has no effect': (
        'core/variables.py', '        values[name] = value\n', '', SET),
    'a build with --debug has the folder of the other one': (
        'core/variables.py', "('-debug' if args.debug else '')", "''", PLACES),
    'the second file of a table takes its place': (
        'core/settings.py',
        '            left += [(into[key], (*at, one), inner) for one, inner in reversed(value.items())]\n',
        '            into[key] = value\n',
        DIVIDED),
    'the last value of a key counts': (
        'core/settings.py', "            die('%s states %s, and %s states it too' % (name, '.'.join(at), first))",
        '            into[key] = value', TWICE),
    'an option that has no effect is taken': (
        'testing/test.py', "        die('--masks sets the worlds of the tables of --break: give --break too')",
        '        pass', APART),
    'a product and a sum are joined': (
        'toolchain.toml', '"-ffp-contract=off"', '"-ffp-contract=fast"', JOINED),
    'a target can stand 2 times': (
        'core/settings.py', "die('[project] targets: %s comes 2 times' % name)", 'pass', TARGETS),
    'a run waits for a thread that does not start': (
        'core/time_limits.py', 'limit = WATCH.watch(Limit(START, lambda', 'limit = WATCH.watch(Limit(900, lambda',
        STARTED),
    'the error of the input stays in its thread': (
        'testing/test_process.py', 'except BaseException as error:', 'except OSError as error:', FED)}
ROW = re.compile(r'^\| `([a-z]+)(?: <\w+>)?` \|', re.M)
TOOLS = 'new', 'pin', 'gate'
EXCLUDED = (('--masks', '2'), ('--branches', '--break'), ('--leaks', '--copies', '2'), ('--seeds', '2', '--break'),
            ('--build', '--break'), ('--branches', '--rounds', '2'), ('--unmeasured',))
MAKE = '''import sys
from pathlib import Path

output, text = sys.argv[1:]
count = Path(output).parents[1] / 'runs.txt'
runs = int(count.read_text(encoding='utf-8')) + 1 if count.is_file() else 1
count.write_text(str(runs))
Path(output).write_bytes(text.encode())
'''
SUM = C_NOTICE + '''#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv)
{
    if (argc == 4) {
        printf("%a\\n", strtod(argv[1], NULL) * strtod(argv[2], NULL) + strtod(argv[3], NULL));
    }
    return 0;
}
'''
JOINS = ['-mfma'] if platform.machine().lower() in ('amd64', 'x86_64') else []


def words(draw, world):
    page = (HERE / 'docs' / 'toolchain.md').read_text(encoding='utf-8').partition('## Commands')[2].partition('## ')[0]
    named = set(ROW.findall(page))
    claim(named == {*COMMANDS, *TOOLS}, '%s: %s differ' % (WORDS, sorted(named ^ {*COMMANDS, *TOOLS})))
    root, word = world.folder('words', draw_project(draw)), draw.word()
    said = world.run(root, word)
    claim(said.status == 1 and all(one in said.text.split() for one in COMMANDS), '%s: %s ended with %d: %s' % (
        UNKNOWN, word, said.status, said.text))


def below(root):
    return {path.relative_to(root).as_posix() for path in (root / 'build').rglob('*') if path.is_file()}


def cleaned(draw, world):
    root = world.folder('cleaned', with_libraries(draw, draw_project(draw, languages=('c', 'cxx'))))
    world.need_good(root, 'fetch')
    world.need_good(root, 'build')
    sources = {name for name in below(root) if name.startswith('build/third_party/')}
    seeds, locked = root / 'build/tmp/seeds/failed' / draw.word(), root / 'build' / draw.word() / 'odd.txt'
    for path in (seeds, locked):
        path.parent.mkdir(parents=True, exist_ok=True)
        put_text(path, '1\n')
    locked.chmod(0o444)
    world.need_good(root, 'clean')
    kept = {*sources, seeds.relative_to(root).as_posix(), 'build/folder.lock'}
    claim(sources and below(root) == kept, '%s: %s differ' % (KEPT, sorted(below(root) ^ kept)[:20]))
    seeds.chmod(0o444)
    world.need_good(root, 'distclean')
    claim(not (root / 'build').exists(), '%s: %s' % (GONE, sorted(below(root))[:20]))


def kind_of(draw, name, steps, **more):
    return {'variables': {'spoken': 'as_stated'},
            'kinds': {name: {'output': '{name}.bin', 'steps': steps, **more}},
            'artifact': [{'name': draw.word(), 'kind': name, 'sources': ['src/kept/kept.txt']}]}


def own_project(world, name, draw, table):
    texts = files_of(draw_project(draw, languages=('python',)))
    texts.update({ARTIFACTS: toml_text(table), 'tools/make.py': MAKE, 'src/kept/kept.txt': 'kept\n'})
    root = world.folder(name)
    for path, text in texts.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        put_data(root / path, text if isinstance(text, bytes) else text.encode())
    return root


def made(root, table, form=''):
    folder = next(path for path in (root / 'build').glob('*-*-*') if path.name.endswith(form or 'gnu'))
    return (folder / 'scratch' / (table['artifact'][0]['name'] + '.bin')).read_bytes()


def runs(root):
    return [int(path.read_text(encoding='utf-8')) for path in (root / 'build').rglob('runs.txt')]


def step_of(text):
    return {'run': ['{python}', 'tools/make.py', '{output}', text]}


def kind(draw, world):
    text, name, more, always = draw.word(), draw.word(), 'x' * (1 + draw.below(300)), draw.happens()
    copy = '{out}/%s.txt' % draw.word()
    table = kind_of(draw, draw.word(), [
        {**step_of(text), 'section': name, 'text': more, 'contains': more}, {'copy': ['{output}', copy]}],
        **({'always': True} if always and world.aimed != ALWAYS else {}))
    always = 'always' in next(iter(table['kinds'].values()))
    root = own_project(world, 'kind', draw, table)
    world.need_good(root, 'build')
    content = bytes([len(name)]) + name.encode() + more.encode()
    size = [len(content)] if len(content) < 128 else [len(content) & 127 | 128, len(content) >> 7]
    wanted = text.encode() + b'\0' + bytes(size) + content
    copied = next((root / 'build').rglob(copy.rpartition('/')[2])).read_bytes()
    claim(made(root, table) == wanted == copied, '%s: %r, and not %r' % (STEPS, made(root, table)[:80], wanted[:80]))
    world.need_good(root, 'build')
    claim(runs(root) == [1 + always], '%s: %s runs, and always is %s' % (ALWAYS, runs(root), always))
    script = root / 'tools' / 'make.py'
    put_text(script, script.read_text(encoding='utf-8').replace('text.encode()', 'text.upper().encode()'))
    world.need_good(root, 'build')
    claim(made(root, table).startswith(text.upper().encode()), '%s: a changed script changes nothing' % ALWAYS)


def variable(draw, world):
    table, value = kind_of(draw, draw.word(), [step_of('{spoken}')]), draw.word()
    root = own_project(world, 'variable', draw, table)
    found = []
    for more in ((), ('--set', 'spoken=' + value), ()):
        world.need_good(root, 'build', *more)
        found.append(made(root, table).decode())
    claim(found == ['as_stated', value, 'as_stated'], '%s: %s' % (SET, found))
    said = world.run(root, 'build', '--set', '%s=1' % draw.word())
    claim(said.status == 1 and '[variables] has no' in said.text, '%s: an unknown name: %s' % (SET, said.text))


def places(draw, world):
    table, out = kind_of(draw, draw.word(), [step_of('{spoken}')]), draw.word()
    root = own_project(world, 'places', draw, table)
    world.need_good(root, 'build')
    before = made(root, table)
    world.need_good(root, 'build', '--debug', '--set', 'spoken=' + out)
    apart = [path.name for path in (root / 'build').glob('*-*-debug')]
    claim(apart and made(root, table) == before and made(root, table, '-debug') == out.encode(),
          '%s: --debug has %s' % (PLACES, apart))
    world.need_good(root, 'build', '--out', str(root / 'build' / out), '--set', 'spoken=' + out)
    claim(made(root, table) == before and list((root / 'build' / out).glob('*/scratch/*.bin')),
          PLACES + ', also with --out')


def divided(draw, world):
    project = draw_project(draw, least=2)
    root = world.folder('divided', project)
    world.need_good(root, 'build')
    before, artifacts = world.outputs(root), files_of(project)[ARTIFACTS].split('[[artifact]]')
    own, check = files_of(project)[SETTINGS].split('[check]\n')
    check, test = check.split('[test]\n')
    own, found = own.split('targets = ')
    texts = {SETTINGS: own, ARTIFACTS: artifacts[0]}
    parts = ['[check]\n' + check, '[test]\n' + test, '[test]\nworkers = 2\n',
             '[project]\ntargets = ' + found]
    parts += ['[[artifact]]' + one for one in artifacts[1:]]
    texts.update({'.toolchain/config/%s.toml' % draw.word(): part for part in parts})
    texts[ARTIFACTS] = texts[ARTIFACTS] or '\n'
    world.put('divided', project.changed(more=tuple(texts.items())))
    said = world.run(root, 'build')
    claim(said.status == 0 and world.outputs(root) == before, '%s: %s' % (DIVIDED, said.text[-2000:]))
    said = world.run(root, 'test', '--build')
    claim(said.status == 0, '%s: test: %s' % (DIVIDED, said.text[-2000:]))
    again = '.toolchain/config/%s.toml' % draw.word()
    texts[again] = '[test]\nworkers = 3\n'
    world.put('divided', project.changed(more=tuple(texts.items())))
    said = world.run(root, 'build')
    claim(said.status == 1 and 'test.workers' in said.text and again in said.text, '%s: %d: %s' % (
        TWICE, said.status, said.text))


def options(draw, world):
    root = world.folder('options', draw_project(draw, languages=('c', 'cxx')))
    for given in EXCLUDED if world.aimed else [('--masks', '2'), draw.pick(EXCLUDED)]:
        said = world.run(root, 'test', *given)
        outputs = [name for name in below(root) if name.split('/')[1].startswith(('x86_64', 'aarch64'))]
        claim(said.status == 1 and not outputs and given[0] in said.text, '%s: %s ended with %d: %s' % (
            APART, given, said.status, outputs or said.text[-1000:]))


def floats(draw, world):
    part, names = (1 + 2 * draw.below(500)) * 2.0 ** -30, [draw.word(), draw.word()]
    a, b, c = 1 + part, 1 - part, -1.0
    wanted = [a * b + c, float(Fraction(a) * Fraction(b) + Fraction(c))]
    table = {'artifact': [
        {'name': name, 'kind': 'program', 'sources': ['src/kept/sum.c'], 'flags': JOINS + more}
        for name, more in zip(names, ([], ['-ffp-contract=fast']))]}
    root = own_project(world, 'floats', draw, table)
    put_text(root / 'src/kept/sum.c', SUM)
    world.need_good(root, 'build')
    end = '.exe' if os.name == 'nt' else ''
    found = [float.fromhex(subprocess.run([str(next((root / 'build').glob('*-*/scratch/' + name + end))),
        *map(float.hex, (a, b, c))],
                                          capture_output=True, encoding='utf-8').stdout) for name in names]
    claim(found == wanted and wanted[0] != wanted[1], '%s: %s, and not %s' % (JOINED, found, wanted))


def targets(draw, world):
    project = draw_project(draw, languages=('python',))
    text = files_of(project)[SETTINGS]
    line = re.search(r'targets = \[.*\]\n', text).group()
    known = re.findall('"(.*?)"', line)
    two, other = draw.order(known)[:2], draw.word()
    for at, (listed, given, said) in enumerate((
            ([], (), 'targets'), ([two[0], *two], (), two[0] + ' comes 2 times'),
            ([*two, other], (), other + ' is not a target'),
            (two, ('--target', next(one for one in known if one not in two)), two[1]),
            (two, ('--target', other), other))):
        new = 'targets = [%s]\n' % ', '.join('"%s"' % one for one in listed)
        root = world.folder('targets%d' % at, project.changed(more=((SETTINGS, text.replace(line, new)),)))
        end = world.run(root, 'build', *given)
        claim(end.status == 1 and said in end.text and 'Traceback' not in end.text and not world.outputs(root),
              '%s: not %s with %s: %d: %s' % (TARGETS, listed, given, end.status, end.text[-900:]))


HOOK = '''import os, runpy, sys, threading, time
real, sys.argv = threading.Thread.start, sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))


def begun(thread):
    if getattr(thread._target, '__name__', '') == '%s':
        changed(thread)
    real(thread)


%s
threading.Thread.start = begun
runpy.run_path(sys.argv[0], run_name='__main__')
'''
LATE = '''from core.time_limits import Limit, WATCH
own, made = threading.local(), Limit.__init__


def noted(limit, seconds, stop):
    made(limit, seconds, stop)
    own.limit = limit


def changed(thread):
    if own.limit.seconds == %d:
        with WATCH.gate:
            own.limit.end = time.monotonic()
            WATCH.gate.notify()
        time.sleep(%d)


Limit.__init__ = noted
'''
STAYED, UNFED = 9, 'the rule stops the writer of this input'
SHUT = '''class Input:
    def __init__(self, given):
        self.close = given.close

    def write(self, data):
        sys.exit(%r)


def changed(thread):
    program = thread._args[0]['proc']
    program.stdin = Input(program.stdin)


def stayed(given):
    print('the error stays in its thread: %%r' %% given.exc_value, flush=True)
    os._exit(%d)


threading.excepthook = stayed
''' % (UNFED, STAYED)
THREADS = {'fed': 'the input of a command', '_worker': 'a worker'}


def unstarted(draw, world):
    project = draw_project(draw, languages=('python',))
    seconds = LIMIT + draw.below(LIMIT)
    settings = files_of(project)[SETTINGS] + 'thread_start = %d\n' % seconds
    root = world.folder('unstarted', project.changed(more=((SETTINGS, settings),)))
    for name, what in THREADS.items():
        said = world.run(root, 'test', hook=('-c', HOOK % (name, LATE % (seconds, LIMIT))))
        claim(said.status == 1 and 'the thread of %s did not start in %d seconds' % (what, seconds) in said.text,
              '%s: not %s: %d: %s' % (STARTED, name, said.status, said.text[-1500:]))


def unfed(draw, world):
    root = world.folder('unfed', draw_project(draw, languages=('python',)))
    said = world.tools.end(world.tools.begin(root, 'test', hook=('-c', HOOK % ('fed', SHUT))), late=FED)
    claim(said.status == 1 and UNFED in said.text, '%s: %d: %s' % (FED, said.status, said.text[-1500:]))


PARTS = {words: (WORDS, UNKNOWN), cleaned: (KEPT, GONE), kind: (STEPS, ALWAYS), variable: (SET,), places: (PLACES,),
         divided: (DIVIDED, TWICE), options: (APART,), floats: (JOINED,), unstarted: (STARTED,),
         unfed: (FED,), targets: (TARGETS,)}


def holds(draw, world):
    world.tools = world.tools.with_store(STORE)
    for part, claims in PARTS.items():
        if world.aimed in ('', *claims):
            run_part(part, draw.inner(part.__name__), world)
    return draw.word()
