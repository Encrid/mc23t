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
          Only the order of the outputs in package.txt comes from the files.
options   Options that exclude each other stop before a build.
floats    A processor with a joined instruction gives other bits for 1 of these
          products and sums. Only the flag of an artifact asks for it.
STORES    fetch keeps the drawn archives in a store of the rules.
MAKE      A script of a drawn project. It counts its runs beside the output, so
          the rule sees a step that runs again.
"""
import os
import platform
import re
import subprocess
from fractions import Fraction

from building.no_second_work import STORE, STORES, with_libraries
from core.tool_commands import COMMANDS
from projects.claims import claim
from projects.languages import C_NOTICE
from projects.rule import GOOD
from projects.small_projects import HERE, draw_project, files_of
from projects.toml_text import toml_text

SETTINGS, ARTIFACTS = '.toolchain/project.toml', '.toolchain/config/artifacts.toml'
WORDS, UNKNOWN = 'the page names each command', 'a word that is no command names the commands'
KEPT, GONE = 'clean keeps the sources and the failed seeds', 'distclean leaves nothing'
STEPS, ALWAYS = 'a step does what the page states', 'a kind runs its steps as often as it states'
SET, PLACES = 'a value of 1 run is for that run', 'each form of a build has its own folder'
DIVIDED, TWICE = 'the settings can stand in each file', 'a key in 2 files is a fault'
APART, JOINED = 'options that exclude each other stop', 'a product and a sum stay apart'
CLAIMS = WORDS, UNKNOWN, KEPT, GONE, STEPS, ALWAYS, SET, PLACES, DIVIDED, TWICE, APART, JOINED, GOOD
FAULTS = {
    'an unknown word starts nothing and is good': (
        'commands.py', "or sys.exit('project.py: name a command: ' + ' '.join(COMMANDS))", 'or sys.exit(0)', UNKNOWN),
    'clean removes the failed seeds': (
        'building/clean.py', "        kept |= {build / 'tmp' / 'seeds' / 'failed'}\n", '', KEPT),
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
        'core/settings.py', '            merged(into[key], value, name, whence, at)\n', '            into[key] = value\n',
        DIVIDED),
    'the last value of a key counts': (
        'core/settings.py', "            die('%s states %s, and %s states it too' % (name, '.'.join(at), first))",
        '            into[key] = value', TWICE),
    'an option that has no effect is taken': (
        'testing/test.py', "        die('--masks sets the worlds of the tables of --break: give --break too')",
        '        pass', APART),
    'a product and a sum are joined': (
        'toolchain.toml', '"-ffp-contract=off"', '"-ffp-contract=fast"', JOINED)}
ROW = re.compile(r'^\| `([a-z]+)(?: <\w+>)?` \|', re.M)
TOOLS = 'new', 'pin', 'gate'
EXCLUDED = (('--masks', '2'), ('--branches', '--break'), ('--leaks', '--copies', '2'), ('--seeds', '2', '--break'),
            ('--build', '--break'), ('--branches', '--rounds', '2'))
MAKE = '''import sys
from pathlib import Path

output, text = sys.argv[1:]
count = Path(output).parents[1] / 'runs.txt'
runs = int(count.read_text()) + 1 if count.is_file() else 1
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
    world.good(root, 'fetch')
    world.good(root, 'build')
    sources = {name for name in below(root) if name.startswith('build/third_party/')}
    seeds, locked = root / 'build/tmp/seeds/failed' / draw.word(), root / 'build' / draw.word() / 'odd.txt'
    for path in (seeds, locked):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('1\n', encoding='utf-8')
    locked.chmod(0o444)
    world.good(root, 'clean')
    kept = {*sources, seeds.relative_to(root).as_posix(), 'build/folder.lock'}
    claim(sources and below(root) == kept, '%s: %s differ' % (KEPT, sorted(below(root) ^ kept)[:20]))
    seeds.chmod(0o444)
    world.good(root, 'distclean')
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
        (root / path).write_bytes(text if isinstance(text, bytes) else text.encode())
    return root


def made(root, table, form=''):
    folder = next(path for path in (root / 'build').glob('*-*-*') if path.name.endswith(form or 'gnu'))
    return (folder / 'scratch' / (table['artifact'][0]['name'] + '.bin')).read_bytes()


def runs(root):
    return [int(path.read_text()) for path in (root / 'build').rglob('runs.txt')]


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
    world.good(root, 'build')
    content = bytes([len(name)]) + name.encode() + more.encode()
    size = [len(content)] if len(content) < 128 else [len(content) & 127 | 128, len(content) >> 7]
    wanted = text.encode() + b'\0' + bytes(size) + content
    copied = next((root / 'build').rglob(copy.rpartition('/')[2])).read_bytes()
    claim(made(root, table) == wanted == copied, '%s: %r, and not %r' % (STEPS, made(root, table)[:80], wanted[:80]))
    world.good(root, 'build')
    claim(runs(root) == [1 + always], '%s: %s runs, and always is %s' % (ALWAYS, runs(root), always))
    script = root / 'tools' / 'make.py'
    script.write_text(script.read_text().replace('text.encode()', 'text.upper().encode()'))
    world.good(root, 'build')
    claim(made(root, table).startswith(text.upper().encode()), '%s: a changed script changes nothing' % ALWAYS)


def variable(draw, world):
    table, value = kind_of(draw, draw.word(), [step_of('{spoken}')]), draw.word()
    root = own_project(world, 'variable', draw, table)
    found = []
    for more in ((), ('--set', 'spoken=' + value), ()):
        world.good(root, 'build', *more)
        found.append(made(root, table).decode())
    claim(found == ['as_stated', value, 'as_stated'], '%s: %s' % (SET, found))
    said = world.run(root, 'build', '--set', '%s=1' % draw.word())
    claim(said.status == 1 and '[variables] has no' in said.text, '%s: an unknown name: %s' % (SET, said.text))


def places(draw, world):
    table, out = kind_of(draw, draw.word(), [step_of('{spoken}')]), draw.word()
    root = own_project(world, 'places', draw, table)
    world.good(root, 'build')
    before = made(root, table)
    world.good(root, 'build', '--debug', '--set', 'spoken=' + out)
    apart = [path.name for path in (root / 'build').glob('*-*-debug')]
    claim(apart and made(root, table) == before and made(root, table, '-debug') == out.encode(),
          '%s: --debug has %s' % (PLACES, apart))
    world.good(root, 'build', '--out', str(root / 'build' / out), '--set', 'spoken=' + out)
    claim(made(root, table) == before and list((root / 'build' / out).glob('*/scratch/*.bin')),
          PLACES + ', also with --out')


def files_made(world, root):
    return {name: data for name, data in world.outputs(root).items() if not name.endswith('package.txt')}


def divided(draw, world):
    project = draw_project(draw, least=2)
    root = world.folder('divided', project)
    world.good(root, 'build')
    before, artifacts = files_made(world, root), files_of(project)[ARTIFACTS].split('[[artifact]]')
    own, check = files_of(project)[SETTINGS].split('[check]\n')
    check, test = check.split('[test]\n')
    own, targets = own.split('targets = ')
    texts = {SETTINGS: own, ARTIFACTS: artifacts[0]}
    parts = ['[check]\n' + check, '[test]\n' + test, '[test]\nworkers = 2\n',
             '[project]\ntargets = ' + targets]
    parts += ['[[artifact]]' + one for one in artifacts[1:]]
    texts.update({'.toolchain/config/%s.toml' % draw.word(): part for part in parts})
    texts[ARTIFACTS] = texts[ARTIFACTS] or '\n'
    world.folder('divided', project.changed(more=tuple(texts.items())))
    said = world.run(root, 'build')
    claim(said.status == 0 and files_made(world, root) == before, '%s: %s' % (DIVIDED, said.text[-2000:]))
    said = world.run(root, 'test', '--build')
    claim(said.status == 0, '%s: test: %s' % (DIVIDED, said.text[-2000:]))
    again = '.toolchain/config/%s.toml' % draw.word()
    texts[again] = '[test]\nworkers = 3\n'
    world.folder('divided', project.changed(more=tuple(texts.items())))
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
    (root / 'src/kept/sum.c').write_text(SUM, encoding='utf-8', newline='\n')
    world.good(root, 'build')
    end = '.exe' if os.name == 'nt' else ''
    found = [float.fromhex(subprocess.run([str(next((root / 'build').glob('*-*/scratch/' + name + end))), *map(float.hex, (a, b, c))],
                                          capture_output=True, text=True).stdout) for name in names]
    claim(found == wanted and wanted[0] != wanted[1], '%s: %s, and not %s' % (JOINED, found, wanted))


PARTS = {words: (WORDS, UNKNOWN), cleaned: (KEPT, GONE), kind: (STEPS, ALWAYS), variable: (SET,), places: (PLACES,),
         divided: (DIVIDED, TWICE), options: (APART,), floats: (JOINED,)}


def holds(draw, world):
    world.tools = world.tools.with_store(STORE)
    for part, claims in PARTS.items():
        if world.aimed in ('', *claims):
            part(draw.inner(part.__name__), world)
    return draw.word()
