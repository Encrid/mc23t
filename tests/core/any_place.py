# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""any_place: the place of the project changes nothing: a space in the path, a
long path, another working folder.

The rule builds 1 project in 2 places. The first one is a short folder, and each
command starts in it. The second one has a long name with a space, and each
command starts in another folder. The outputs are then the same bytes.

The tools have a place too. They check a different version of my_toolchain in
another folder as its own project. If the files of a check have a new place, that
check must stop, or it reads nothing and passes.

COMMANDS  What runs in both places. The commands of the languages come with it.
LONG      The parts of the second place. Windows takes at most 260 letters in a
          path of an old program, so the place leaves room for the build.
version   The files of my_toolchain in a new folder. A planted fault stands in
          the copy of the tools, so these files come from the copy if it has them.
OWN       The checks that treat the tools as a different kind of project.
settings  One more of them asks GitHub, so a file gives the answers.
"""
import json
import os
import re
import tomllib

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.put_files import put_copy, put_text
from projects.small_projects import draw_project
from projects.tools import HERE as OURS
from projects.tools import Tools
from setup.git_repository import GIT, git_done, need_git
from setup.server_settings import right_answers

HERE = 'a command works in the folder of the project'
THERE = 'a command works from another folder'
OTHER, MOVED = 'the tools check another version of themselves', 'the tools stop if their own files moved'
CLAIMS = (HERE, THERE, 'the folder of the start stays empty', 'the place of the project changes no output', OTHER,
          MOVED, GIT)
FAULTS = {
    'a file is read from the folder of the start': (
        'core/settings.py', "toml_of(root / path, path)[0], 'file of cases'",
        "toml_of(type(root)(path), path)[0], 'file of cases'",
        THERE),
    'a program in C# takes the language of the user': (
        'testing/runtime/csharp/program.json', 'Invariant": true', 'Invariant": false',
        HERE),
    'the tools know only their own folder': (
        'core/folders.py', 'return (Path(root) / DEFAULTS.relative_to(HERE)).is_file()',
        'return Path(root).resolve() == HERE', OTHER),
    'a pattern with no file is no fault': (
        'core/files.py', 'if HERE == Path(root).resolve() else []', 'if False else []', MOVED)}
COMMANDS = (('test',), ('pack',), ('check', '--only', 'stated_names', '--only', 'compiler_flags'))
LONG = 'a place with a space', 'and a long name'
OWN = [word for one in ('copied_tools', 'given_files', 'github_workflows') for word in ('--only', one)]


def version(world, name):
    place = world.place / name
    for path in git_done(OURS, 'ls-files', '-z', '-co', '--exclude-standard').split('\0'):
        source = next((home / path for home in (world.tools.home, OURS) if (home / path).is_file()), None)
        if path and source:
            (place / path).parent.mkdir(parents=True, exist_ok=True)
            put_copy(source, place / path)
    need_git(place, 'init', '-q')
    need_git(place, 'add', '-A')
    return place


def settings(draw, world, root):
    branches = tomllib.loads((root / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8'))['branches']
    jobs = (root / '.github' / 'workflows' / 'toolchain.yml').read_text(encoding='utf-8')
    checks = ['toolchain (%s)' % target for target in re.findall(r'^ *- target: (\S+)$', jobs, re.M)]
    answers = world.place / 'answers.json'
    put_text(answers, json.dumps(right_answers(draw, branches, [*checks, 'description', 'cla'])))
    return world.run(root, 'github_settings', '--answers', str(answers))


def own_place(draw, world):
    root = version(world, draw.word())
    if world.aimed != MOVED:
        for said in (world.run(root, 'check', *OWN), settings(draw, world, root)):
            claim(said.status == 0, '%s: it ends with %d: %s' % (OTHER, said.status, said.text[-2000:]))
    if world.aimed != OTHER:
        os.rename(root / 'tests' / 'cases', root / 'tests' / draw.word())
        said = Tools(world.tools.store, root, world.tools.told).run(root, 'case_files')
        claim(said.status != 0 and 'names no file of the toolchain' in said.text, '%s: it ends with %d: %s' % (
            MOVED, said.status, said.text[-2000:]))


def holds(draw, world):
    if world.aimed in ('', OTHER, MOVED):
        own_place(draw.inner('own'), world)
    return '' if world.aimed in (OTHER, MOVED) else any_project(draw, world)


def any_project(draw, world):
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
