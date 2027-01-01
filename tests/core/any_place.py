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
OWN       The checks that treat the tools as a different kind of project, or that
          read the files which the tools give to a test program. Each claim has
          its own, so a run with a fault does not wait for the others. Each check
          is 1 command, and the first red one ends the run.
MEASURED  It builds everything, so 1 of 2 seeds is enough if no fault is there.
renamed   The other version has different names for 2 files of its counting code.
settings  One more of them asks GitHub, so a file gives the answers.
USER      The user wants .NET with the language of the user, and with no second
          thread for the garbage. A program must get neither. Without the library
          for languages, no program starts with the first one. So the faults about
          the language are for Windows, which always has it.
asking    The line of the program in C# has another last word if the second one
          came through.
"""
import json
import os
import tomllib

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.put_files import put_copy, put_text
from projects.small_projects import draw_project, files_of
from projects.tools import HERE as OURS
from projects.tools import Tools
from setup.git_repository import GIT, git_done, need_git
from setup.server_settings import right_answers

HERE = 'a command works in the folder of the project'
THERE = 'a command works from another folder'
COMPILED = 'the tools find what compiles each file of another version'
STATED = 'the tools know the counting code of another version'
ANALYZED = 'the runtime of another version is a part of a test program'
MEASURED = 'the tools count their own code'
OTHER, MOVED = 'the tools check another version of themselves', 'the tools stop if their own files moved'
CLAIMS = (HERE, THERE, 'the folder of the start stays empty', 'the place of the project changes no output', OTHER,
          MOVED, COMPILED, STATED, ANALYZED, MEASURED, GIT)
FAULTS = {
    'a file is read from the folder of the start': (
        'core/settings.py', "toml_of(root / path, path)[0], 'file of cases'",
        "toml_of(type(root)(path), path)[0], 'file of cases'",
        THERE),
    'a program in C# takes its memory as the user wants': (
        'toolchain.toml', 'hides = ["DOTNET_", ', 'hides = ["DOTNET_SYSTEM_", ', HERE),
    'the tools know only their own folder': (
        'core/folders.py', 'return (Path(root) / DEFAULTS.relative_to(HERE)).is_file()',
        'return Path(root).resolve() == HERE', OTHER),
    'only the counting code of the tools that run is counting code': (
        'instrumenting/counting_code.py', 'Path(root).resolve() if holds_tools(root) else HERE', 'HERE', STATED),
    'the tools that run name the counting code of each version': (
        'instrumenting/counting_code.py', '(home / DEFAULTS.relative_to(HERE))', 'DEFAULTS', STATED),
    'a library that is only for the tests goes to others': (
        'checks/csharp/csharp_analyzers.py', "'module' if", "'library' if", ANALYZED),
    'the runtime of C# gets the probes of a copy a second time': (
        '../../.toolchain/config/csharp.toml', 'kind = "csharp_runtime"', 'kind = "library"', MEASURED),
    'only the tools that run compile the runtime of C#': (
        '../../.toolchain/config/csharp.toml', '["src/code/*/runtime/csharp/*.cs"]',
        '["src/code/*/runtime/csharp/Probe.cs"]', COMPILED),
    'a pattern with no file is no fault': (
        'core/files.py', 'if HERE == Path(root).resolve() else []', 'if False else []', MOVED)}
FAULTS_OF = {'Windows': {
    'a program in C# takes the language of the user': (
        'testing/runtime/csharp/program.json', 'Invariant": true', 'Invariant": false', HERE),
    'the user has more power over the language than the tools': (
        'toolchain.toml', 'hides = ["DOTNET_", ', 'hides = ["DOTNET_GC", ', HERE)}}
COUNTS = 'src/code/instrumenting/runtime/csharp/Probe.cs', 'src/code/instrumenting/runtime/c/area.c'
COMMANDS = (('test',), ('pack',), ('check', '--only', 'stated_names', '--only', 'compiler_flags'))
LONG = 'a place with a space', 'and a long name'
USER = {'DOTNET_SYSTEM_GLOBALIZATION_INVARIANT': '0', 'DOTNET_gcConcurrent': '0'}
WRITES = '\t\tConsole.WriteLine('
ASKS = '''\t\tif ( System.Runtime.GCSettings.LatencyMode == System.Runtime.GCLatencyMode.Batch )
\t\t{
\t\t\twords[0] = "of the user";
\t\t}
'''
OWN = {OTHER: ('copied_tools', 'given_files', 'github_workflows'), COMPILED: ('compiler_flags',),
       STATED: ('csharp_style', 'tree_rules'), ANALYZED: ('csharp_analyzers',)}
OWNS = *OWN, MOVED, MEASURED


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


def renamed(root, old, word):
    for path in root.glob('**/*.toml'):
        text = path.read_text(encoding='utf-8')
        if old.name in text:
            put_text(path, text.replace(old.name, word + old.suffix))
    os.rename(old, old.with_name(word + old.suffix))
    need_git(root, 'add', '-A')


def settings(draw, world, root):
    branches = tomllib.loads((root / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8'))['branches']
    answers = world.place / 'answers.json'
    only = dict.fromkeys(branches, branches['release'])
    put_text(answers, json.dumps(right_answers(draw, only, ['toolchain', 'description', 'cla'])))
    return world.run(root, 'github_settings', '--answers', str(answers))


def own_place(draw, world):
    root = version(world, draw.word())
    for path, word in zip(COUNTS, (draw.word().title().replace('_', ''), draw.word())):
        renamed(root, root / path, word)
    if world.aimed == MEASURED or not world.aimed and int(draw.seed) % 2:
        said = world.run(root, 'test', '--build', '--branches', '--leaks')
        claim(said.status == 0, '%s: it ends with %d: %s' % (MEASURED, said.status, said.text[-2000:]))
    for name, checks in OWN.items():
        for one in checks if world.aimed in ('', name) else ():
            said = world.run(root, 'check', '--only', one)
            claim(said.status == 0, '%s: %s ends with %d: %s' % (name, one, said.status, said.text[-2000:]))
    if world.aimed in ('', OTHER):
        said = settings(draw, world, root)
        claim(said.status == 0, '%s: it ends with %d: %s' % (OTHER, said.status, said.text[-2000:]))
    if world.aimed in ('', MOVED):
        os.rename(root / 'tests' / 'cases', root / 'tests' / draw.word())
        said = Tools(world.tools.store, root, world.tools.told).run(root, 'case_files')
        claim(said.status != 0 and 'names no file of the toolchain' in said.text, '%s: it ends with %d: %s' % (
            MOVED, said.status, said.text[-2000:]))


def holds(draw, world):
    if world.aimed in ('', *OWNS):
        own_place(draw.inner('own'), world)
    return '' if world.aimed in OWNS else any_project(draw, world)


def asking(project):
    words = next(one.words() for one in project.programs if one.language == 'csharp')
    path = LANGUAGES['csharp'].source[0].format(**words)
    return project.changed(more=((path, files_of(project)[path].replace(WRITES, ASKS + WRITES)),))


def any_project(draw, world):
    project = asking(draw_project(draw, 2, ('csharp', draw.pick(one for one in LANGUAGES if one != 'csharp'))))
    first, second, ends = world.folder('one', project), world.folder('/'.join(LONG), project), []
    away = world.place / 'away'
    away.mkdir()
    for words in COMMANDS:
        here = world.run(first, *words, more=USER)
        claim(here.status == 0, '%s: not %s: %s' % (HERE, ' '.join(words), here.text[-2000:]))
        there = world.run(second, *words, '--root', str(second), place=away, more=USER)
        claim(there.status == 0, '%s: not %s: %s' % (THERE, ' '.join(words), there.text[-2000:]))
        ends.append((here.status, there.status))
    left = sorted(path.name for path in away.iterdir())
    claim(not left, 'the folder of the start stays empty: not %s' % left)
    one, other = world.outputs(first), world.outputs(second)
    differ = sorted(name for name in {*one, *other} if one.get(name) != other.get(name))
    claim(not differ, 'the place of the project changes no output: not %s' % differ)
    return repr(sorted((name, len(data)) for name, data in one.items())) + repr(ends)
