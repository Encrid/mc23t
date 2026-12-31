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
READERS  The checks that read names. The others need no run here.
"""
import tomllib

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import draw_project, files_of
from projects.toml_text import toml_text

KEY, FILE, NAME = 'an unknown key is refused', 'a source that is not there is refused', 'an unknown name is refused'
CLAIMS = KEY, FILE, NAME, 'a project with an unknown key has no outputs'
FAULTS = {
    'an unknown key is taken': (
        'core/forms.py', "    if unknown:\n        return", "    if False:\n        return", KEY),
    'a pattern that no file matches is taken': (
        'building/step_inputs.py', "die('%s: no file matches its sources %s'",
        "print('%s: no file matches its sources %s'",
        FILE)}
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
BUILT = [name for name, row in LANGUAGES.items() if row.built]
READERS = ('stated_names', 'compiler_flags', 'layers', 'forbidden_text')
TURNS = 3
FORCED = NAMES[0], NAMES[3], *(row for row in NAMES if 'exception' in row[2])


def put(draw, table, way, value):
    key, *rest = way
    if key == '*':
        return put(draw, draw.pick(table), rest, value)
    if key == '+':
        return table.append(value)
    if rest:
        return put(draw, table[int(key)] if isinstance(table, list) else table.setdefault(key, {}), rest, value)
    table[int(key) if isinstance(table, list) else key] = value


def claim_of(way):
    return KEY if {'none_a', 'exception'} & set(way) else FILE if 'sources' in way else NAME


def holds(draw, world):
    language, wrong = draw.pick(BUILT), []
    end = LANGUAGES[language].source[0].rpartition('.')[2]
    project = draw_project(draw, 2, (language, 'python'))
    texts = files_of(project)
    checks = [word for one in READERS for word in ('--only', one)]
    for turn, (commands, file, way, value) in enumerate([*FORCED, *draw.order(NAMES)[:TURNS]]):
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
