# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""build_graph writes the graph of the steps of a build, and runs it with zig
build. zig runs a step only when its inputs changed, and runs the steps that
do not wait for each other at the same time.

own_modules     The files of the tools that a step reads. Each is an input of
                the step, so a change of a tool runs the step again.
modules_run     A tool of ours that a step starts, by its file or by its name,
                is an input too, with each module that it reads.
runtime_files   The sources that the toolchain gives a binary, and each header
                beside them. They are compiled in the step that links.
named_files     The files that a step names, and the files of Python that they
                import. A file that a script opens by a path of its own is not
                here, so its change runs no step again.
always_of       A kind whose steps write outside {out} runs on each build. zig
                cannot see that the result of a different folder is there now.
artifact_step   The step that makes 1 artifact from its objects. The files of
                {sources} are inputs and no arguments, for the reason of
                LONGEST in build_steps.
FEW             zig reads a file again if it is as new as its own record, and
                then runs the step again. A list of the objects is written just
                before its step, so only an artifact with more objects has one.
graphed         Holds the folder of the outputs until the process ends.
                Writes the graph only if its text changed, since zig reads the
                time of a file too.
staged          Moves the outputs into {out} after the last step. A host that
                loads a module again sees all of them within milliseconds. An
                output that is a source goes there at once, for its compile.
name_free       A language with its own tools can have libraries. An output
                with the name of one of them would never be loaded.
clashed         2 artifacts must not make the same file. 2 parts can, because
                each part has a package of its own.
TAKEN, PACKED   The names that the tools themselves use beside the outputs, and
                in the deliverable. A program has no ending on some targets,
                so it could take the place of such a file or folder.
"""
import json
import os
import sys
import time
from pathlib import Path

from building.made_sources import ask_again, keep, made_of, wait_for, wanted_by, word_of
from building.project_parts import artifacts
from building.sanitizers import sanitized
from building.step_inputs import (INPUT, MARKS, arg, copy_file, files_beside, makers_of, marked, links_of,
                                  object_names, output_of, rooted, searched, shaped, specified)
from core.folders import SOURCE
from core.languages import language_module, language_named, title_of
from core.locks import folder_held
from core.own_writes import put_whole, text_written
from core.report import die
from core.tool_commands import compiler_env, run
from core.variables import NAME, expand, expanded, flat_items
from syntax.python.imports import reached_modules

FEW = 100
STAGE, COMMANDS = 'stage', SOURCE / 'commands.py'
TAKEN = ('obj', STAGE, 'proof', 'proof.txt', 'cases', 'failed', 'times.json', 'times_broken.json', 'passed.json')
PACKED = ('scratch', 'license', 'readme.md', 'third_party', 'package.txt')


def compile_steps(kind_name, kind, mine, inputs, index, values, root, memo):
    steps, objects = [], []
    marks = dict(mine, inputs=searched([INPUT + maker for maker in inputs], kind_name), **MARKS)
    names = object_names(mine['plain'])
    for number in range(len(mine['sources']) if 'each' in kind else 0):
        source, include, defines = shaped(mine, number, memo)
        argv = sanitized(expanded(kind['each']['run'], dict(marks, include=include, defines=defines)), values)
        steps.append({'name': 'c%d_%d' % (index, number), 'program': argv[0], 'cwd': root.as_posix(),
                      'args': [marked(item, source, names[number]) for item in argv[1:]]
                      + [arg('input', path) for path in files_beside(mine, [source], include, memo)]
                      + [arg('input', module) for module in modules_run(argv[1:])]})
        objects.append('c%d_%d' % (index, number))
    return steps, [arg('made', one) for one in objects] if len(objects) <= FEW else [arg('list', ' '.join(objects))]


def modules_run(items):
    found = []
    for item, after in zip(items, [*items[1:], '']):
        if Path(item) == COMMANDS:
            found += reached_modules(next(SOURCE.rglob(after + '.py')).as_posix(), SOURCE)
        if item.endswith('.py'):
            found += reached_modules(item)
    return list(dict.fromkeys(found))


def own_modules():
    return reached_modules((SOURCE / 'building' / 'build.py').as_posix(), SOURCE)


def filled(whole, values):
    left = [(whole, ())]
    while left:
        text, seen = left.pop()
        for name, between in (m.groups() for m in NAME.finditer(text)):
            value = values.get(name)
            if value is None or name in seen or isinstance(value, list) and between is None:
                return False
            left += [(str(one), (*seen, name)) for one in (value if isinstance(value, list) else [value])]
    return True


def filled_items(items, values):
    return [expand(item, values) for item, _ in flat_items(items, values, ()) if filled(item, values)]


def runtime_files(mine):
    found = [Path(one) for one in expanded(mine.get('runtime', []) + mine.get('guard', []), mine) if one.endswith('.c')]
    return [path.as_posix() for one in found for path in [one, *sorted(
        one.parent.glob('*.h'), key=Path.as_posix)]]


def named_files(steps, mine, root, out, given):
    found = []
    for step in steps:
        if 'run' not in step or not filled(step.get('cwd', ''), mine):
            continue
        folder, values = root / expand(step.get('cwd', ''), mine), rooted(mine) if 'cwd' in step else mine
        for item in filled_items(step['run'][:1], values)[1:] + filled_items(step['run'][1:], values):
            near = Path(os.path.normpath(folder / item)).as_posix()
            if near in given:
                found.append(near)
                continue
            if not os.path.isfile(near):
                continue
            path = Path(near).resolve()
            if not path.is_relative_to(out):
                found.append(path.as_posix())
    return list(dict.fromkeys(found))


def always_of(artifact, kind):
    if not isinstance(kind.get('always', False), bool):
        die('the kind %s states always = %r, and it must be true or false' % (artifact['kind'], kind['always']))
    return kind.get('always', False)


def artifact_step(plan, index, makers, values, placed, memo):
    artifact, kind, mine, spec = plan
    root, out = Path(values['root']).resolve(), Path(values['out']).resolve()
    links = links_of(mine, makers)
    inputs = makers_of(artifact, mine, makers, index)
    steps, objects = compile_steps(artifact['kind'], kind, mine, inputs, index, values, root, memo)
    waits = wait_for(steps, mine, made_of(values, artifact, mine), inputs)
    args = [*waits, arg('file', COMMANDS.as_posix()), arg('text', 'build'), arg('text', '--one'),
            arg('file', spec.resolve().as_posix()), *word_of(mine)]
    args += [arg('input', module) for module in own_modules()]
    args += objects
    args += [arg('made', makers[path]) if path in makers else arg('file', path.as_posix())
             for path in links]
    args += [arg('folder', maker) for maker in inputs]
    read_files = [(root / source).as_posix() for source in mine['sources']]
    read_files += runtime_files(mine)
    read_files += [] if 'each' in kind else files_beside(mine, mine['sources'], mine['include'], memo)
    args += [arg('input', Path(root / item).as_posix()) for item in read_files]
    given = {item['value'] for item in args}
    named = named_files(kind.get('steps', []), mine, root, out, given)
    named += [module for path in named if path.endswith('.py') for module in reached_modules(path)
              if not Path(module).is_relative_to(out)]
    args += [arg('input', path) for path in dict.fromkeys(named) if path not in given]
    args += [arg('output', Path(mine['output']).name)]
    step = {'name': 'a%d' % index, 'program': Path(sys.executable).as_posix(), 'cwd': root.as_posix(), 'args': args}
    if always_of(artifact, kind):
        step['always'] = True
    output = Path(mine['output']).resolve()
    place = output.relative_to(out).as_posix()
    step['install'] = place if placed is None or output in placed else STAGE + '/' + place
    return steps + [step], (artifact, mine)


def run_graph(values, steps, out):
    graph = out / 'obj' / 'graph.json'
    graph.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({'steps': steps}, sort_keys=True)
    if not graph.is_file() or graph.read_text(encoding='utf-8') != text:
        text_written(graph, text)
    run([values['zig'], 'build', '-j%d' % values['jobs'], '--build-file',
         (SOURCE / 'building' / 'graph.zig').as_posix(), '--prefix', out.as_posix(),
         '-Dgraph=' + graph.as_posix()], values['root'], compiler_env())


def besides_of(artifact, mine):
    return [Path(mine['root'], file) for file in expanded(artifact.get('beside', []), mine)]


def finish(done):
    for artifact, mine in done:
        said = Path(mine['work'] + '.said')
        if said.is_file():
            print(said.read_text(encoding='utf-8'), end='')
        for file in besides_of(artifact, mine):
            copy_file(Path(mine['output']).parent / file.name, file)


def results_of(done):
    return [(mine['name'], [output] + [output.parent / file.name for file in besides_of(artifact, mine)])
            for artifact, mine in done for output in [Path(mine['output'])]]


def build_now(config, values, chosen, tree=None):
    if not chosen:
        return []
    folder_held(Path(values['build']).resolve())
    root, out = Path(values['root']).resolve(), Path(values['out']).resolve()
    staging = config['build'].get('staged', False)
    plans = [(artifact,) + specified(config, values, artifact, tree) for artifact in chosen]
    makers = {Path(mine['output']).resolve(): 'a%d' % index for index, (_, _, mine, _) in enumerate(plans)}
    steps, done, memo, sources = [], [], {}, wanted_by(plans, makers, values)
    for index, (_, _, mine, _) in enumerate(plans):
        ask_again(mine, sources.beside.get('a%d' % index, ()))
    for index, plan in enumerate(plans):
        more, one_done = artifact_step(plan, index, makers, values, sources.placed if staging else None, memo)
        steps += more
        done.append(one_done)
    run_graph(values, steps, out)
    for index, (_, mine) in enumerate(done):
        keep(mine, sources.beside.get('a%d' % index, ()))
    if staging:
        staged(out, [one for one in done if Path(one[1]['output']).resolve() not in sources.placed])
    return done


def graphed(config, values, chosen, tree=None):
    done = build_now(config, values, chosen, tree)
    finish(done)
    return results_of(done)


def staged(out, done):
    moves = []
    for _, mine in done:
        output = Path(mine['output'])
        stage = out / STAGE / output.resolve().relative_to(out)
        if (stage.is_file() and stage not in [one for one, _ in moves]
                and (not output.is_file() or output.read_bytes() != stage.read_bytes())):
            moves.append((stage, output))
    times = []
    for stage, output in moves:
        output.parent.mkdir(parents=True, exist_ok=True)
        put_whole(stage, output)
        times.append(time.perf_counter())
    if len(times) > 1:
        print('build.py: moved %d files into place, %.2f ms from the first to the last'
              % (len(times), (times[-1] - times[0]) * 1000))


def has_libraries(language):
    return hasattr(language_module(language, 'tool_values'), 'taken_names')


def name_free(config, language, name):
    if has_libraries(language) and name.lower() in language_module(language, 'tool_values').taken_names(config):
        die('the tools of %s have a file with the name %s, and a program would load that one: give the artifact a '
            'different name' % (title_of(language), name))


def clashed(config, values, chosen):
    makers = {}
    for artifact in chosen:
        mine, output = output_of(config, values, artifact)
        taken = {output.relative_to(values['out']).parts[0]}.intersection(TAKEN)
        taken |= set() if artifact.get('test') else {output.name}.intersection(PACKED)
        if taken:
            die('the artifact %s makes %s, and the tools have an output with that name: give it a different name'
                % (mine['name'], ' and '.join(sorted(taken))))
        for language in sorted({language_named(path) for path in artifact['sources']} - {None}):
            name_free(config, language, output.stem)
        makers.setdefault(output, []).append((mine['name'], artifact))
    for output, same in makers.items():
        parts = [artifact.get('part') for _, artifact in same]
        if len(same) > 1 and (any(artifact.get('test') for _, artifact in same) or len(set(parts)) < len(parts)):
            die('the artifacts %s make the same file %s' % (', '.join(
                '%s of %s' % (name, artifact.get('part') or 'the project') for name, artifact in same),
                output.relative_to(values['out']).as_posix()))


def made(config, values, tree=None, tests=True):
    chosen = [artifact for artifact in artifacts(config) if tests or not artifact.get('test')]
    clashed(config, values, chosen)
    return graphed(config, values, chosen, tree)
