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
                loads a module again sees all of them within milliseconds.
packaged        package.txt, with the sha256 of each output. Each part has its
                own, in packages/<part>. 1 for all parts would change with the
                parts that a command builds. An old one goes, since an asset
                could still take it.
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

from building.project_parts import artifacts
from building.sanitizers import sanitized
from building.step_inputs import (INPUT, MARKS, arg, copy_file, files_beside, makers_of, marked, links_of,
                                  object_names, output_of, rooted, searched, shaped, specified)
from core.files import sha256, write_whole
from core.folders import SOURCE
from core.locks import folder_held
from core.report import die
from core.settings import project_name
from core.tool_commands import compiler_env, run
from core.variables import NAME, expand, expanded
from syntax.python.imports import reached_modules

FEW = 100
STAGE, COMMANDS = 'stage', SOURCE / 'commands.py'
TAKEN = ('obj', STAGE, 'packages', 'package.txt', 'cases', 'failed', 'times.json', 'times_broken.json', 'passed.json')
PACKED = ('scratch', 'license', 'readme.md', 'third_party')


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


def filled(text, values, seen=()):
    for m in NAME.finditer(text):
        value = values.get(m.group(1))
        if value is None or m.group(1) in seen or isinstance(value, list) and m.group(2) is None:
            return False
        if not all(filled(str(one), values, seen + (m.group(1),)) for one in
                   (value if isinstance(value, list) else [value])):
            return False
    return True


def filled_items(items, values):
    out = []
    for item in items:
        whole = NAME.fullmatch(item)
        if whole and whole.group(2) is None and isinstance(values.get(whole.group(1)), list):
            out += filled_items(values[whole.group(1)], values)
        elif filled(item, values):
            out.append(expand(item, values))
    return out


def runtime_files(mine):
    found = [Path(one) for one in expanded(mine.get('runtime', []) + mine.get('guard', []), mine) if one.endswith('.c')]
    return [path.as_posix() for one in found for path in [one, *sorted(one.parent.glob('*.h'))]]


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


def artifact_step(plan, index, makers, values, staging, memo):
    artifact, kind, mine, spec = plan
    root, out = Path(values['root']).resolve(), Path(values['out']).resolve()
    links = links_of(mine, makers)
    inputs = makers_of(artifact, mine, makers, index)
    steps, objects = compile_steps(artifact['kind'], kind, mine, inputs, index, values, root, memo)
    args = [arg('file', COMMANDS.as_posix()), arg('text', 'build'), arg('text', '--one'),
            arg('file', spec.resolve().as_posix())]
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
    place = Path(mine['output']).resolve().relative_to(out).as_posix()
    step['install'] = STAGE + '/' + place if staging else place
    return steps + [step], (artifact, mine)


def run_graph(values, steps, out):
    graph = out / 'obj' / 'graph.json'
    graph.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({'steps': steps}, sort_keys=True)
    if not graph.is_file() or graph.read_text(encoding='utf-8') != text:
        graph.write_text(text, encoding='utf-8')
    run([values['zig'], 'build', '-j%d' % values['jobs'], '--build-file',
         (SOURCE / 'building' / 'graph.zig').as_posix(), '--prefix', out.as_posix(),
         '-Dgraph=' + graph.as_posix()], values['root'], compiler_env())


def results_of(done):
    found = []
    for artifact, mine in done:
        said = Path(mine['work'] + '.said')
        if said.is_file():
            sys.stdout.write(said.read_text(encoding='utf-8'))
        output = Path(mine['output'])
        besides = [Path(mine['root'], file) for file in expanded(artifact.get('beside', []), mine)]
        for file in besides:
            copy_file(output.parent / file.name, file)
        found.append((mine['name'], [output] + [output.parent / file.name for file in besides]))
    return found


def graphed(config, values, chosen, tree=None):
    if not chosen:
        return []
    folder_held(Path(values['build']).resolve())
    root, out = Path(values['root']).resolve(), Path(values['out']).resolve()
    staging = config['build'].get('staged', False)
    plans = [(artifact,) + specified(config, values, artifact, tree) for artifact in chosen]
    makers = {Path(mine['output']).resolve(): 'a%d' % index for index, (_, _, mine, _) in enumerate(plans)}
    steps, done, memo = [], [], {}
    for index, plan in enumerate(plans):
        more, one_done = artifact_step(plan, index, makers, values, staging, memo)
        steps += more
        done.append(one_done)
    run_graph(values, steps, out)
    if staging:
        staged(out, done)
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
        os.replace(stage, output)
        times.append(time.perf_counter())
    if len(times) > 1:
        print('build.py: moved %d files into place, %.2f ms from the first to the last'
              % (len(times), (times[-1] - times[0]) * 1000))


def packaged(config, values, built):
    out, files = Path(values['out']), {} if config.get('parts') else {None: {}}
    for artifact, paths in built:
        files.setdefault(artifact.get('part') if config.get('parts') else None, {}).update(dict.fromkeys(paths))
    for part, paths in files.items():
        name = config['parts'][part]['name'] if part else project_name(config)
        lines = ['package %s' % name, 'target %s' % values['target']]
        lines += ['%s  %s' % (sha256(path.read_bytes()), path.relative_to(out).as_posix()) for path in paths]
        write_whole(out / ('packages/%s' % part if part else '') / 'package.txt', '\n'.join(lines) + '\n')
    if config.get('parts'):
        (out / 'package.txt').unlink(missing_ok=True)


def clashed(config, values, chosen):
    makers = {}
    for artifact in chosen:
        mine, output = output_of(config, values, artifact)
        taken = {output.relative_to(values['out']).parts[0]}.intersection(TAKEN)
        taken |= set() if artifact.get('test') else {output.name}.intersection(PACKED)
        if taken:
            die('the artifact %s makes %s, and the tools have an output with that name: give it a different name'
                % (mine['name'], *taken))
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
    done = graphed(config, values, chosen, tree)
    packaged(config, values, [(artifact, paths) for artifact, (_, paths) in zip(chosen, done)
                              if not artifact.get('test')])
    return done
