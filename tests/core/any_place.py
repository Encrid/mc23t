# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""any_place: the place of the project changes nothing: a space in the path, a
long path, another working folder.

The rule builds 1 project in 2 places. The first one is a short folder, and each
command starts in it. The second one has a long name with a space, and each
command starts in another folder. The outputs are then the same bytes.

COMMANDS  What runs in both places. The commands of the languages come with it.
LONG      The parts of the second place. Windows takes at most 260 letters in a
          path of an old program, so the place leaves room for the build.
"""
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import draw_project

HERE = 'a command works in the folder of the project'
THERE = 'a command works from another folder'
CLAIMS = HERE, THERE, 'the folder of the start stays empty', 'the place of the project changes no output'
FAULTS = {
    'a file is read from the folder of the start': (
        'core/settings.py', "toml_of(root / path, path)[0], 'file of cases'",
        "toml_of(type(root)(path), path)[0], 'file of cases'",
        THERE),
    'a program in C# takes the language of the user': (
        'testing/runtime/csharp/program.json', 'Invariant": true', 'Invariant": false',
        HERE)}
COMMANDS = (('test',), ('pack',), ('check', '--only', 'stated_names', '--only', 'compiler_flags'))
LONG = 'a place with a space', 'and a long name'


def holds(draw, world):
    project = draw_project(draw, 2, ('csharp', draw.pick(one for one in LANGUAGES if one != 'csharp')))
    first, second, ends = world.folder('one', project), world.folder('/'.join(LONG), project), []
    away = world.place / 'away'
    away.mkdir()
    for words in COMMANDS:
        here = world.run(first, *words)
        claim(here.status == 0, '%s: not %s: %s' % (HERE, ' '.join(words), here.text[-2000:]))
        there = world.run(second, *words, '--root', str(second), place=away)
        claim(there.status == 0, '%s: not %s: %s' % (THERE, ' '.join(words), there.text[-2000:]))
        ends.append((here.status, there.status))
    left = sorted(path.name for path in away.iterdir())
    claim(not left, 'the folder of the start stays empty: not %s' % left)
    one, other = world.outputs(first), world.outputs(second)
    differ = sorted(name for name in {*one, *other} if one.get(name) != other.get(name))
    claim(not differ, 'the place of the project changes no output: not %s' % differ)
    return repr(sorted((name, len(data)) for name, data in one.items())) + repr(ends)
