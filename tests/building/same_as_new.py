# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""same_as_new: a build or a check after any change gives the same as one from
nothing, also after a change of a tool.

The rule builds a project, changes it 3 times, and builds after each change.
Then it builds the last state in an empty folder. Both have the same files with
the same bytes, and the checks give the same answer. Each build also makes the
programs that its state says.

CHANGES  What a person does between 2 builds. Each gives the next project.
READER   The change of the reader of C#. It comes with each change of the tools,
         and such a project has a program in C# to its end. The other inputs of
         a check are also those of a build. The new reader names each header as a
         comment, so its answer SHOWN must be there.
TOOLS    What a new version of the tools changes. A seed with such a change
         takes a copy of the tools, and changes it in its place.
CHECKS   The checks that keep an answer for a language.
"""
import dataclasses

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import draw_program, draw_project

NOT_NEW = 'are not those of a new build'
FAULTS = {
    'a new header that hides an old one is no input': (
        'building/step_inputs.py',
        'return sorted(path.as_posix() for path in found.union(headers) - set(own) if path.is_file())', 'return []',
        NOT_NEW),
    'the output of a gone artifact stays': (
        'building/old_outputs.py', '(Path(values[place]) / name).unlink(missing_ok=True)', 'pass', NOT_NEW),
    'a change of the reader of C# is no input': (
        'syntax/csharp/csharp_program.py', '[sha256(path.read_bytes()) for path in sources]', '[]',
        'gives another answer')}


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
    sharp = all(one.language == 'csharp' for one in project.programs)
    language = 'csharp' if sharp else draw.pick([one for one in LANGUAGES])
    return dataclasses.replace(project, programs=(*project.programs, draw_program(draw, language, sharp)))


def no_program(draw, project):
    left = draw.order(project.programs)[1:]
    programs = tuple(one for one in project.programs if one in left)
    return dataclasses.replace(project, programs=programs or project.programs)


CHANGES = (new_number, new_part, new_program, no_program)


READER = 'syntax/csharp/check/Comments.cs', 'return one.Span.End;', 'return 0;'
SHOWN = 'a comment in the code'
TOOLS = (('toolchain.toml', 'optimize = ["-O2", "-DNDEBUG"', 'optimize = ["-O1", "-DNDEBUG"'),
         ('toolchain.toml', 'slang_optimize = ["-O2"', 'slang_optimize = ["-O1"'),
         ('building/runtime/windows_guard.c', 'WINDOWS_GUARD = 0x2b992ddfa232u', 'WINDOWS_GUARD = 0x2b992ddfa233u'),
         READER)
CHECKS = {'csharp': 'csharp_style'}


def with_sharp(draw, project):
    if any(one.language == 'csharp' for one in project.programs):
        return project
    return dataclasses.replace(project, programs=(*project.programs, draw_program(draw, 'csharp', False)))


def answers(world, root, project):
    world.good(root, 'build')
    languages = {one.language for one in project.programs}
    return [world.run(root, check).text for language, check in CHECKS.items() if language in languages]


def holds(draw, world):
    tool = world.own_tools() if draw.happens() else None
    project = with_sharp(draw, draw_project(draw)) if tool else draw_project(draw)
    root, made = world.folder('changed', project), []
    answers(world, root, project)
    for change in draw.order(one for one in CHANGES if not tool or one is not no_program)[:3 - bool(tool)]:
        project = change(draw, project)
        world.folder('changed', project)
        world.good(root, 'build')
        made.append(change.__name__)
    if tool:
        for change in dict.fromkeys((READER, draw.pick(TOOLS))):
            tool.changed(*change)
            made.append('the change of a tool to %s' % change[2])
    said = answers(world, root, project)
    new = world.folder('new', project)
    fresh_said = answers(world, new, project)
    old, fresh = world.outputs(root), world.outputs(new)
    differ = sorted(name for name in {*old, *fresh} if old.get(name) != fresh.get(name))
    claim(not differ, 'after %s, these outputs %s: %s' % (', '.join(made), NOT_NEW, ' '.join(differ)))
    claim(said == fresh_said, 'after %s, a check gives another answer than one from nothing: %s and %s' % (
        ', '.join(made), said, fresh_said))
    claim(not tool or SHOWN in str(fresh_said), 'the changed reader of C# shows no change: %s' % fresh_said)
    built = [one for one in project.programs if LANGUAGES[one.language].built]
    claim(len(fresh) > len(built), 'the build made only %s' % sorted(fresh))
    return repr(sorted((name, len(data)) for name, data in fresh.items())) + repr(made)
