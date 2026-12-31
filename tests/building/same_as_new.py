# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""same_as_new: a build or a check after any change gives the same as one from
nothing, also after a change of a tool.

The rule builds a project, makes each of the CHANGES in a drawn order, and builds
after each one. Then it builds the last state in an empty folder. Both have the
same files with the same bytes, and the checks give the same answer. Each build
also makes the programs that its state says. After that, the tools change, and
the 2 builds are compared 1 more time. A change of the tools builds much again
and so hides an old file. For this reason it comes after the first comparison.

CHANGES  What a person does between 2 builds. Each gives the next project.
NEEDED   What a project has to its end: a program in C# for the change of the
         reader, and one with a header that can hide another one.
READER   The change of the reader of C#. It comes in each seed. The other inputs
         of a check are also those of a build. The new reader names each header
         as a comment, so its answer SHOWN must be there.
TOOLS    What a new version of the tools changes. Each seed takes a copy of the
         tools, and changes it in its place.
CHECKS   The checks that keep an answer for a language.
aimed    A planted fault runs only the part of its claim: the changes of a project
         with no check, or the change of the reader with no other change.
"""
import dataclasses

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import Program, draw_program, draw_project
from projects.toml_text import toml_text

FILES, ANSWER = 'the files are those of a new build', 'a check answers as in a new build'
READS = 'the changed reader of C# shows its change'
FAULTS = {
    'a new header that hides an old one is no input': (
        'building/step_inputs.py',
        'return sorted(path.as_posix() for path in found.union(headers) - set(own) if path.is_file())', 'return []',
        FILES),
    'the output of a gone artifact stays': (
        'building/old_outputs.py', 'cleared(Path(values[place]) / name, inside=values[place])', 'pass', FILES),
    'a change of the reader of C# is no input': (
        'syntax/csharp/csharp_program.py', 'for path in [*own, *sources]]', 'for path in own]',
        READS)}


def one_changed(draw, project, change, among=None):
    at = draw.pick([number for number, one in enumerate(project.programs) if not among or among(one)] or [0])
    programs = list(project.programs)
    programs[at] = change(programs[at])
    return dataclasses.replace(project, programs=tuple(programs))


def new_number(draw, project):
    return one_changed(draw, project, lambda one: dataclasses.replace(one, number=1000 + draw.below(1000)))


def new_part(draw, project):
    return one_changed(draw, project, lambda one: dataclasses.replace(
        one, number=2000 + draw.below(1000), hidden=one.number if LANGUAGES[one.language].near else None),
        lambda one: LANGUAGES[one.language].near and one.hidden is None)


def new_program(draw, project):
    return with_program(draw, project, LANGUAGES)


def with_program(draw, project, languages):
    program = draw_program(draw, draw.pick(languages), False)
    return dataclasses.replace(project, programs=(*project.programs, program))


def is_sharp(program):
    return program.language == 'csharp'


def is_near(program):
    return bool(LANGUAGES[program.language].near)


NEEDED = is_sharp, is_near


def no_program(draw, project):
    programs = project.programs
    needed = [[one for one in programs if test(one)] for test in NEEDED]
    needed.append([one for one in programs if one.hidden is not None])
    gone = draw.pick(one for one in programs if LANGUAGES[one.language].built and [one] not in needed)
    return dataclasses.replace(project, programs=tuple(one for one in programs if one is not gone))


def with_made(draw, project):
    kept = tuple(row for row in project.more if row[0] != DATA)
    return project.changed(more=(*kept, (DATA, '#pragma once\n\n#define MADE %d\n' % (1 + draw.below(9999)))))


def started_made(draw, project):
    name = draw.word()
    return with_made(draw, project.changed(more=(
        ('src/%s/%s.c' % (name, name), '#include "%s_made.h"\n\nint main(void)\n{\n    return (MADE);\n}\n' % name),
        ('.toolchain/config/made.toml', toml_text({'artifact': [
            {'name': name + '_made.h', 'kind': 'file', 'sources': [DATA]},
            {'name': name, 'kind': 'program', 'sources': ['src/%s/%s.c' % (name, name)], 'include': ['{out}'],
             'inputs': ['{out}/%s_made.h' % name]}]})))))


DATA = 'data/made.h'
CHANGES = (new_number, new_part, new_program, no_program, with_made)


READER = 'syntax/csharp/check/Comments.cs', 'return one.Span.End;', 'return 0;'
SHOWN = 'a comment in the code'
TOOLS = (('toolchain.toml', 'optimize = ["-O2", "-DNDEBUG"', 'optimize = ["-O1", "-DNDEBUG"'),
         ('toolchain.toml', 'slang_optimize = ["-O2"', 'slang_optimize = ["-O1"'),
         ('building/runtime/windows_guard.c', 'WINDOWS_GUARD = 0x2b992ddfa232u', 'WINDOWS_GUARD = 0x2b992ddfa233u'),
         READER)
CHECKS = {'csharp': 'csharp_style'}
CLAIMS = FILES, ANSWER, 'each program is built', READS


def started(draw):
    project = draw_project(draw)
    for test in NEEDED:
        if not any(test(one) for one in project.programs):
            project = with_program(draw, project, [name for name in LANGUAGES if test(Program('', name, '', 0))])
    return with_program(draw, project, [name for name, row in LANGUAGES.items() if row.built])


def answers(world, root, project):
    world.good(root, 'build')
    languages = {one.language for one in project.programs} if world.aimed != FILES else ()
    return [world.checked(root, check).text for language, check in CHECKS.items() if language in languages]


def same(world, root, project, name, made):
    said, new = answers(world, root, project), world.folder(name, project)
    fresh_said = answers(world, new, project)
    old, fresh = world.outputs(root), world.outputs(new)
    differ = sorted(name for name in {*old, *fresh} if old.get(name) != fresh.get(name))
    claim(not differ, '%s: after %s, these differ: %s' % (FILES, ', '.join(made), ' '.join(differ)))
    claim(said == fresh_said, '%s: after %s, it gives %s and not %s' % (
        ANSWER, ', '.join(made), said, fresh_said))
    built = [one for one in project.programs if LANGUAGES[one.language].built]
    claim(len(fresh) > len(built), 'each program is built: only %s' % sorted(fresh))
    return fresh, fresh_said


def shown(said, inputs):
    claim(SHOWN in str(said), '%s: not in %s' % (READS, said))
    return inputs


def holds(draw, world):
    tool, project, made = world.own_tools(), started_made(draw, started(draw)), []
    root = world.folder('changed', project)
    first = answers(world, root, project)
    if world.aimed == READS:
        tool.changed(*READER)
        return shown(answers(world, root, project), repr(first))
    for change in draw.order(CHANGES):
        project = change(draw, project)
        world.folder('changed', project)
        world.good(root, 'build')
        made.append(change.__name__)
    fresh, _ = same(world, root, project, 'new', made)
    if world.aimed == FILES:
        return repr(sorted(fresh))
    for change in dict.fromkeys((READER, draw.pick(TOOLS))):
        tool.changed(*change)
        made.append('the change of a tool to %s' % change[2])
    fresh, said = same(world, root, project, 'new_tools', made)
    return shown(said, repr(sorted((name, len(data)) for name, data in fresh.items())) + repr(made))
