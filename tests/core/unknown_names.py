# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unknown_names: a name that means nothing stops the command. `check` refuses it
too, before anything is built.

The rule puts 1 such name into a good project. Each row of NAMES is a place where
a name can stand: a file, the way to the value, and the value.

NAMES    `none_a` is the name that means nothing, and {end} is the end of a source
         of the language. `*` in the way stands for a drawn item of a list. `+`
         puts 1 more item at the end. A row starts with the commands that
         must refuse the name. `case_files` is the part of check that reads
         the cases.
FORCED   Each seed has these: a key, a source, and a list of exceptions, since no
         rule has one.
TAKEN    The debug build cannot turn a flag or a sanitizer of the tools off. A
         source and a program of the project cannot stand for a program of the
         tools. Each seed has all of these rows.
READERS  The checks that read names. The others need no run here.
"""
import sys
import tomllib
from pathlib import Path

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import draw_project, files_of
from projects.toml_text import toml_text

TAKEN, OWN = 'a name of the tools keeps its value', 'the debug build changes a variable of the project'
KEY, FILE, NAME = 'an unknown key is refused', 'a source that is not there is refused', 'an unknown name is refused'
PLACE = 'a wrong root stops a command before it makes a folder'
CLAIMS = PLACE, KEY, FILE, NAME, TAKEN, OWN, 'a project with an unknown key has no outputs'
FAULTS = {
    'an unknown key is taken': (
        'core/forms.py', "    if unknown:\n        return", "    if False:\n        return", KEY),
    'a pattern that no file matches is taken': (
        'building/step_inputs.py', "die('%s: no file matches its sources %s'",
        "print('%s: no file matches its sources %s'",
        FILE),
    'a wrong root gets a folder': ('commands.py', '        need_project(stated.resolve())\n', '        pass\n', PLACE),
    'the debug build changes each variable': (
        'core/settings.py', "if name not in tools['debug'] and (", 'if False and (', 'TypeError: ', TAKEN),
    'a source or a program gets each name': (
        'core/variables.py', 'if values.setdefault(name, value) != value:', 'if values.update({name: value}):', TAKEN)}
PROJECT, ARTIFACTS, CASES = '.toolchain/project.toml', '.toolchain/config/artifacts.toml', 'tests/cases/main.toml'
NAMES = (
    ('check build', ARTIFACTS, ('artifact', '*', 'sources', '+'), 'src/none_a.{end}'),
    ('check build', ARTIFACTS, ('artifact', '*', 'kind'), 'none_a'),
    ('check build', ARTIFACTS, ('artifact', '*', 'target'), 'none_a'),
    ('check build', ARTIFACTS, ('artifact', '*', 'none_a'), 'src'),
    ('check build', ARTIFACTS, ('artifact', '*', 'inputs'), ['none_a.h']),
    ('check build', ARTIFACTS, ('artifact', '*', 'beside'), ['none_a.txt']),
    ('check build', ARTIFACTS, ('none_a', 'key'), 1),
    ('check build', PROJECT, ('project', 'targets', '+'), 'none_a'),
    ('check', ARTIFACTS, ('artifact', '*', 'include'), ['src/none_a']),
    ('check', PROJECT, ('check', 'layers', '+'), ['src/none_a']),
    ('check build', PROJECT, ('check', 'exception'), {'none_a': 'a reason'}),
    ('check build', ARTIFACTS, ('paths', 'exception'), {'none_a': 'a reason'}),
    ('check', PROJECT, ('check', 'refuse'), ['none_a.txt']),
    ('check', PROJECT, ('check', 'more'), ['tools/none_a.py']),
    ('check', PROJECT, ('branch_coverage', 'cuts'), ['src/none_a.h']),
    ('check', PROJECT, ('compose', 'base', 'headers'), ['include/none_a.h']),
    ('check', PROJECT, ('leaks', 'memory'), ['none_a']),
    ('check', PROJECT, ('fail', 'calls', 'none_a'), '1'),
    ('check pack', PROJECT, ('package', 'proof'), 'tests/none_a.c'),
    ('check test', PROJECT, ('test', 'uses', 'gpu'), ['none_a/*']),
    ('case_files test', CASES, ('case', '*', 'none_a'), 1),
    ('case_files test', CASES, ('case', '*', 'claims', 'none_a'), ['a']),
    ('test', CASES, ('case', '*', 'run', '0'), '{out}/none_a'),
    ('check test', CASES, ('case', '*', 'folders'), {'{case}/held': ['none_a']}),
    ('case_files test', CASES, ('case', '*', 'fail'), {'none_a': 1}),
    ('case_files test', CASES, ('case', '*', 'needs'), ['none_a']),
    ('case_files test', CASES, ('case', '*', 'systems'), ['none_a']),
    ('check', CASES, ('code', '+'), 'src/none_a/*'))
SOURCE = {'url': 'https://none.invalid/a.zip', 'sha256': '0' * 64, 'into': '{build}/third_party/a', 'license': 'a'}
NAMED = (*(('debug', {name: ['a']}) for name in ('out', 'zig', 'sanitize', 'c', 'cxx', 'undefined', 'jobs', 'lost')),
         *(('source', [{'name': name, **SOURCE}]) for name in ('zig', 'out', 'optimize')),
         *(('tools', {name: Path(sys.executable).as_posix()}) for name in ('zig', 'dist', 'cxx')))
BUILT = [name for name, row in LANGUAGES.items() if row.built]
READERS = ('stated_names', 'compiler_flags', 'layers', 'forbidden_text')
TURNS = 3
FORCED = NAMES[0], NAMES[3], *(row for row in NAMES if 'exception' in row[2])


def put(draw, table, way, value):
    *before, last = way
    for key in before:
        if key == '*':
            table = draw.pick(table)
        elif isinstance(table, list):
            table = table[int(key)]
        else:
            table[key] = table.get(key, {})
            table = table[key]
    if last == '+':
        table.append(value)
    else:
        table[int(last) if isinstance(table, list) else last] = value


def claim_of(way):
    return KEY if {'none_a', 'exception'} & set(way) else FILE if 'sources' in way else NAME


def kept_names(world, project):
    wrong = []
    for key, value in NAMED:
        root = world.folder('named', project.changed(more=(('.toolchain/config/named.toml', toml_text({key: value})),)))
        name = value[0]['name'] if key == 'source' else next(iter(value))
        said = world.run(root, 'build', '--debug')
        if said.status != 1 or name not in said.text or 'Traceback' in said.text or 'variable' not in said.text:
            wrong.append('%s: %s %s: %d: %s' % (TAKEN, key, name, said.status, said.text[-700:]))
    root = world.folder('named', project.changed(more=(('.toolchain/config/named.toml', toml_text({
        'variables': {'own_word': '1'}, 'debug': {'own_word': '2'}})),)))
    said = world.run(root, 'build', '--debug')
    return wrong + (['%s: %d: %s' % (OWN, said.status, said.text[-700:])] if said.status else [])


def wrong_root(draw, world):
    none = world.place / draw.word()
    world.place.mkdir(parents=True, exist_ok=True)
    said = world.run(world.place, draw.pick(('build', 'check', 'clean', 'fetch', 'test')), '--root', str(none))
    return [] if said.status == 1 and 'is no project' in said.text and not none.exists() else [
        '%s: %s, %d: %s' % (PLACE, none.exists(), said.status, said.text[-700:])]


def holds(draw, world):
    language, wrong = draw.pick(BUILT), []
    wrong += wrong_root(draw.inner('root'), world) if world.aimed in ('', PLACE) else []
    end = LANGUAGES[language].source[0].rpartition('.')[2]
    project = draw_project(draw, 2, (language, 'python'))
    texts = files_of(project)
    checks = [word for one in READERS for word in ('--only', one)]
    wrong += kept_names(world, project) if world.aimed in ('', TAKEN, OWN) else []
    for turn, (commands, file, way, value) in enumerate([] if world.aimed in (TAKEN, PLACE)
        else [*FORCED, *draw.order(NAMES)[:TURNS]]):
        value = value.replace('{end}', end) if isinstance(value, str) else value
        table = tomllib.loads(texts[file])
        put(draw, table, way, value)
        root = world.folder('project%d' % turn, project.changed(more=((file, toml_text(table)),)))
        for words in [('check', *checks) if word == 'check' else (word,) for word in commands.split()]:
            said = world.run(root, *words)
            if said.status != 1 or ('none_a' not in said.text and way[-1] != 'exception') or 'Traceback' in said.text:
                wrong.append('%s: %s takes %s = %r: it ended with %d: %s' % (
                    claim_of(way), words[0], '.'.join(way), value, said.status, said.text[-700:]))
        built = sorted(world.outputs(root)) if claim_of(way) == KEY else []
        wrong += ['a project with an unknown key has no outputs: %s: %s' % ('.'.join(way), built)] if built else []
    claim(not wrong, *wrong)
    return repr(sorted(texts))
