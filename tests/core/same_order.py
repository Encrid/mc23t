# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""same_order: a command tells the same in each run. Python orders the texts of
a set in a new way each time, and a set in the tools would show that.

2 folders hold the same project. Each command runs 1 time in each of them, with
2 drawn values of PYTHONHASHSEED. The 2 texts must be equal, and the 2 folders
must hold the same outputs. The folder and the times are no part of a text.

project  It has faults, since most of these texts come from a fault: MANY folders
         of others with no license, files with no notice, and outputs that go
         away. A set of MANY texts almost never has 1 order in 2 runs.
NAMED    An output that has 2 names of the tools. With 2 names, 2 runs can agree
         by chance, so it runs with 8 values.
parted   A part whose artifacts read the folders of others that it does not name.
No run here shows 3 of the places that had such a set: the names in an include of
an old header, the forms of a path of the machine, and the groups that end_all
stops. Somebody only read those.
"""
import re

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import draw_project, files_of, write

MANY = 6
CHECKED, BUILT, NAMED, PACKED, TESTED = (
    'a %s tells the same in each run' % one for one in ('check', 'build', 'refusal', 'pack', 'test'))
CLAIMS = CHECKED, BUILT, NAMED, PACKED, TESTED
FAULTS = {
    'the folders of others come from a set': (
        'building/code_of_others.py', "return sorted({path.split('/')[1]", "return set({path.split('/')[1]", CHECKED),
    'the files of a check come from a set': (
        'checks/project/license.py', 'for path in sorted(files):', 'for path in set(files):', CHECKED),
    'the cases that fail come from a set': ('testing/test.py', "', '.join(wrong))", "', '.join(set(wrong)))", TESTED),
    'the outputs that go come from a set': (
        'building/old_outputs.py', 'for name in sorted(set(', 'for name in set(set(', BUILT),
    'the names of the tools come from a set': (
        'building/build_graph.py', "' and '.join(sorted(taken))", "' and '.join(taken)", NAMED)}
TIME = re.compile(r'\d+(?:\.\d+)? ?m?s\b')
ARTIFACTS = '.toolchain/config/artifacts.toml'
BUSY = 'waits for', 'waited', 'at a time', 'took'
SLOWEST = re.compile(r' +\d+\.\d s ')
FILE = '[[artifact]]\nname = "{}"\nkind = "file"\nfolder = "{}"\nsources = ["readme.md"]\n'
CASE = '[[case]]\nname = "{}"\nprocess = "status"\nrun = ["{{python}}", "-c", "print()"]\nclaims = {{ status = 1 }}\n' \
    'false = {{ run = ["{{python}}", "-c", "print(1)"], breaks = "status" }}\n'
PARTS = '[parts.one]\nname = "one"\nfolder = "one"\nthird_party = []\nuses = []\n'


def told(root, said):
    lines = said.text.replace(root.as_posix(), '').replace(str(root), '').splitlines()
    return [TIME.sub('', line) for line in lines if not (
        SLOWEST.match(line) or any(word in line for word in BUSY))]


def compared(world, name, turns, texts, word):
    every = []
    for turn in turns:
        root = world.folder('of_%d' % turn)
        write(root, texts)
        said = world.run(root, word, more={'PYTHONHASHSEED': str(turn)})
        claim(said.status in (0, 1) and 'Traceback' not in said.text, '%s: %s' % (name, said.text[-900:]))
        every.append((said.status, told(root, said), sorted(world.outputs(root).items())))
    first, other = every[0], next((one for one in every if one != every[0]), None)
    if other:
        lines = [pair for pair in zip(first[1], other[1]) if pair[0] != pair[1]]
        claim(False, '%s: with %s, %s' % (name, word, lines[:4] or 'the outputs differ'))
    return first[1]


def holds(draw, world):
    project = draw_project(draw, languages=[name for name in LANGUAGES if name != 'csharp'])
    texts, more = files_of(project), ['%s_%d' % (draw.word(), at) for at in range(MANY)]
    turns = [draw.below(2 ** 32) for _ in range(8)]
    whole = {**texts, ARTIFACTS: texts[ARTIFACTS] + ''.join(FILE.format(one, 'more') for one in more)}
    whole.update({'third_party/%s/a.h' % one: 'int a;\n' for one in more})
    whole.update({'tools/%s.py' % one: '"""It has no notice.\n"""\n' for one in more})
    refused = {**texts, ARTIFACTS: FILE.format('license', 'obj')}
    fewer = {**whole, ARTIFACTS: texts[ARTIFACTS]}
    red = {**texts, **{'tests/cases/%s.toml' % one: CASE.format(one) for one in more}}
    parted = {**whole, '.toolchain/config/parts.toml': PARTS, ARTIFACTS: ''.join(FILE.format(
        one, 'more') + 'part = "one"\ninclude = ["third_party/%s"]\n' % one for one in more)}
    said = []
    for name, count, steps in (
            (NAMED, 8, [('build', refused)]), (CHECKED, 2, [('check', whole), ('license', parted)]),
            (BUILT, 2, [('build', whole), ('build', fewer)]), (TESTED, 2, [('test', red)]),
            (PACKED, 2, [('pack', whole)])):
        for word, given in steps if world.aimed in ('', name) else ():
            said += compared(world, name, turns[:count], given, word)
    return repr(said)
