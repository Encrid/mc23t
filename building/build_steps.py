# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ast
import functools
import graphlib
import json
import os
import platform
import shutil
import sys
import time
from pathlib import Path

from building import dependencies, fetch
from building.step_inputs import (INPUT, MARKS, arg, copy_file, leb, makers_of, marked, missing_of, object_names,
                                  output_of, rooted, searched, shaped, specified, wrote)
from core.files import sha256
from core.folders import HERE, cache_made, caches, local
from core.report import die, known
from core.settings import config_of, project_name
from core.tool_commands import run
from core.variables import NAME, UNSET, expand, expanded, located, this_target, variables

STAGE = 'stage'
SANITIZED = 'x86_64-linux-gnu'
SANITIZERS = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
UNSANITIZED = ('-fno-sanitize=undefined', '-fsanitize=undefined')


def tools(config, values):
    for name, path in config.get('tools', {}).items():
        found = shutil.which(located(path, values)) or die('the tool %s is not at %s' % (name, expand(path, values)))
        values[name] = Path(found).as_posix()


def run_in(step, values):
    folder = located(step['cwd'], values)
    if not folder.is_dir():
        die('%s is not there, and a step of %s runs in it' % (folder.as_posix(), values['name']))
    run(sanitized(expanded(step['run'], rooted(values)), values), folder)


def do(step, values, unstamped):
    root = Path(values['root'])
    if 'run' in step and 'cwd' in step:
        run_in(step, values)
    elif 'run' in step:
        run(sanitized(expanded(step['run'], values), values), values['root'])
    if 'section' in step and not unstamped:
        name = step['section'].encode('utf-8')
        content = leb(len(name)) + name + expand(step['text'], values).encode('utf-8')
        with open(values['output'], 'ab') as f:
            f.write(b'\0' + leb(len(content)) + content)
    if 'contains' in step and expand(step['contains'],
                                     values).encode('utf-8') not in Path(values['output']).read_bytes():
        die('%s does not hold %r' % (values['output'], expand(step['contains'], values)))
    if 'copy' in step:
        shutil.copyfile(*[root / path for path in expanded(step['copy'], values)])
    if 'rename' in step:
        shutil.move(*[root / path for path in expanded(step['rename'], values)])


def compile_steps(kind, mine, inputs, index, values, root, memo):
    steps, objects = [], []
    marks = dict(mine, inputs=searched(INPUT + maker for maker in inputs), **MARKS)
    names = object_names(mine['plain'])
    for number in range(len(mine['sources']) if 'each' in kind else 0):
        source, include, defines = shaped(mine, number, memo)
        argv = sanitized(expanded(kind['each']['run'], dict(marks, include=include, defines=defines)), values)
        steps.append({'name': 'c%d_%d' % (index, number), 'program': argv[0], 'cwd': root.as_posix(),
                      'args': [marked(item, source, names[number]) for item in argv[1:]]})
        objects.append(arg('made', 'c%d_%d' % (index, number)))
    return steps, objects


def imported_names(path):
    try:
        tree = ast.parse(path.read_bytes())
    except (SyntaxError, ValueError):
        return []
    names = [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
    taken = [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module]
    return names + [node.module for node in taken] + [
        '%s.%s' % (node.module, alias.name) for node in taken for alias in node.names]


def module_files(base, name):
    parts = name.split('.')
    packages = [base.joinpath(*parts[:count], '__init__.py') for count in range(1, len(parts) + 1)]
    return [path for path in [base.joinpath(*parts[:-1], parts[-1] + '.py')] + packages if path.is_file()]


@functools.cache
def reached_modules(start, base=None):
    found, waiting, base = set(), [Path(start)], Path(base or Path(start).parent)
    while waiting:
        path = waiting.pop()
        if path.as_posix() in found or not path.is_file():
            continue
        found.add(path.as_posix())
        waiting += [file for name in imported_names(path) for file in module_files(base, name)]
    return sorted(found)


def own_modules():
    return reached_modules((HERE / 'building' / 'build.py').as_posix(), HERE)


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
    links, missing = missing_of(kind, mine, makers)
    inputs = makers_of(artifact, mine, makers, index)
    steps, objects = compile_steps(kind, mine, inputs, index, values, root, memo)
    args = [arg('file', (HERE / 'project.py').as_posix()), arg('text', 'build'), arg('text', '--one'),
            arg('file', spec.resolve().as_posix())]
    args += [arg('input', module) for module in own_modules()]
    args += objects
    args += [arg('made', makers[path]) if path in makers else arg('file', path.as_posix())
             for path in ([] if missing else links)]
    args += [arg('folder', maker) for maker in inputs]
    read_files = [(root / source).as_posix() for source in mine['sources']]
    read_files += expanded(mine.get('runtime', []) + mine.get('guard', []), mine)
    args += [arg('input', Path(root / item).as_posix()) for item in read_files]
    key = 'unlinked' if missing else 'steps'
    given = {item['value'] for item in args}
    named = named_files(kind.get(key, []), mine, root, out, given)
    named += [module for path in named if path.endswith('.py') for module in reached_modules(path)
              if not Path(module).is_relative_to(out)]
    args += [arg('input', path) for path in dict.fromkeys(named) if path not in given]
    args += [arg('text', 'unlinked' if missing else 'steps'), arg('output', Path(mine['output']).name)]
    step = {'name': 'a%d' % index, 'program': Path(sys.executable).as_posix(), 'cwd': root.as_posix(), 'args': args}
    if always_of(artifact, kind):
        step['always'] = True
    if not missing:
        place = Path(mine['output']).resolve().relative_to(out).as_posix()
        step['install'] = STAGE + '/' + place if staging else place
    return steps + [step], (artifact, mine, missing)


def run_graph(values, steps, out):
    graph = out / 'obj' / 'graph.json'
    graph.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({'steps': steps}, sort_keys=True)
    if not graph.is_file() or graph.read_text(encoding='utf-8') != text:
        graph.write_text(text, encoding='utf-8')
    run([values['zig'], 'build', '-j%d' % values['jobs'], '--build-file',
         (HERE / 'building' / 'graph.zig').as_posix(), '--prefix', out.as_posix(),
         '-Dgraph=' + graph.as_posix()], values['root'], dict(os.environ))


def results_of(done):
    found = []
    for artifact, mine, missing in done:
        said = Path(mine['work'] + '.said')
        if said.is_file():
            sys.stdout.write(said.read_text(encoding='utf-8'))
        if missing:
            found.append((mine['name'], []))
            continue
        output = Path(mine['output'])
        besides = [Path(file) for file in expanded(artifact.get('beside', []), mine)]
        for file in besides:
            copy_file(output.parent / file.name, file)
        found.append((mine['name'], [output] + [output.parent / file.name for file in besides]))
    return found


def graphed(config, values, chosen, tree=None):
    if not chosen:
        return []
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
    for _, mine, missing in done:
        output = Path(mine['output'])
        stage = out / STAGE / output.resolve().relative_to(out)
        if (not missing and stage.is_file() and stage not in [one for one, _ in moves]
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


def build_one(spec, paths_of_spec):
    held = json.loads(Path(spec).read_text(encoding='utf-8'))
    kind, mine = held['kind'], held['values']
    UNSET.update(held['unset'])
    sys.stdout = open(mine['work'] + '.said', 'w', encoding='utf-8')
    count = len(mine['sources']) if 'each' in kind else 0
    linked = 0 if paths_of_spec[-2] == 'unlinked' else len(mine['link']) + len(mine['archives'])
    folders = paths_of_spec[count + linked:count + linked + held['inputs']]
    joined = paths_of_spec[count:count + linked]
    mine.update(objects=paths_of_spec[:count], link=joined[:len(mine['link'])], archives=joined[len(mine['link']):],
                output=paths_of_spec[-1],
                inputs=searched(folders))
    for step in kind[paths_of_spec[-2]]:
        do(known(step, 'step', held['kind_name']), mine, held['unstamped'])
    if paths_of_spec[-2] == 'steps':
        wrote(mine['name'], mine['output'])


def packaged(config, values, built):
    out = Path(values['out'])
    lines = ['package %s' % project_name(config), 'target %s' % values['target']]
    lines += ['%s  %s' % (sha256(path.read_bytes()), path.relative_to(out).as_posix()) for path in dict.fromkeys(built)]
    out.mkdir(parents=True, exist_ok=True)
    (out / 'package.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')


def artifacts(config):
    defaults, found = config.get('module', {}), []
    for row in [dict(defaults, **module) for module in config.get('modules', [])] + config.get('artifact', []):
        found += [row] + [dict(row, **variant) for variant in row.get('variants', [])]
    rank = ranked(config)
    return sorted(found, key=lambda artifact: rank.get(artifact.get('part'), 0))


def clashed(config, values, chosen):
    makers = {}
    for artifact in chosen:
        mine, output = output_of(config, values, artifact)
        makers.setdefault(output, []).append((mine['name'], artifact))
    for output, same in makers.items():
        parts = [artifact.get('part') for _, artifact in same]
        if len(same) > 1 and (any(artifact.get('test') for _, artifact in same) or len(set(parts)) < len(parts)):
            die('the artifacts %s make the same file %s' % (', '.join(
                '%s of %s' % (name, artifact.get('part') or 'the project') for name, artifact in same),
                output.relative_to(values['out']).as_posix()))


def ranked(config):
    uses = {part: table.get('uses', []) for part, table in config.get('parts', {}).items()}
    try:
        return {part: rank for rank, part in enumerate(graphlib.TopologicalSorter(uses).static_order())}
    except graphlib.CycleError as cycle:
        die('the uses of the parts make a cycle: %s' % ' '.join(cycle.args[1]))


def path_defines(config):
    found = ['BUILT_DIR="{out}/built"', 'BUILT_SUFFIX="{library}"']
    for artifact in artifacts(config):
        if artifact.get('kind') != 'library' or not artifact.get('path'):
            continue
        macro = artifact['name'].upper().replace('-', '_') + '_PATH'
        place = '/'.join(part for part in (artifact.get('folder'), artifact['name']) if part)
        found.append('%s="{out}/%s{library}"' % (macro, place))
    return found


def part_table(config, part):
    parts = config.get('parts', {})
    for name in [part] + parts.get(part, {}).get('uses', []):
        if name not in parts:
            die('no part %s; the parts: %s' % (name, ' '.join(parts)))
    table = known(parts[part], 'part', '[parts.%s]' % part)
    missing = [key for key in ('name', 'folder', 'uses', 'third_party') if key not in table]
    if missing:
        die('[parts.%s] states no %s' % (part, missing[0]))
    return table


def check_parts(config):
    parts = config.get('parts', {})
    for part in parts:
        part_table(config, part)
    tables = [(artifact['name'], artifact) for artifact in artifacts(config)]
    tables += [('[compose.%s]' % name, table) for name, table in config.get('compose', {}).items()
               if isinstance(table, dict)]
    for name, table in tables:
        if parts and 'part' not in table:
            die('%s states no part, and the project has parts' % name)
        if 'part' in table and table['part'] not in parts:
            die('%s states the part %s, and [parts] does not have it' % (name, table['part']))


def needed(config, parts):
    found, waiting = set(), list(parts)
    while waiting:
        part = waiting.pop()
        if part not in found:
            found.add(part)
            waiting += part_table(config, part)['uses']
    return found


def parts_config(config, parts):
    return dict(config, module={}, modules=[],
                artifact=[dict(artifact,
                               variants=[]) for artifact in artifacts(config) if artifact.get('part') in parts],
                compose={name: table for name, table in config.get('compose', {}).items()
                         if isinstance(table, dict) and table.get('part') in parts})


def viewed(config, part):
    table = part_table(config, part)
    return dict(parts_config(config, {part}), project={'name': table['name']}, package=table.get('package', {}),
                third_party=table['third_party'], readme='docs/usage/%s.md' % table['folder'])


def views(config, parts):
    return [viewed(config, part) for part in parts or config.get('parts', {})] or [config]


def sanitizer(config, home, target):
    if home != SANITIZED or target != SANITIZED:
        die('--sanitize builds for %s on a machine of %s only' % (SANITIZED, SANITIZED))
    folder = fetch.llvm_found(config['llvm']) or die('LLVM %s is not fetched: run fetch --llvm'
                                                     % config['llvm']['version'])
    return folder + '/clang'


def sanitized(argv, values):
    if not values.get('clang') or len(argv) < 2 or argv[0] != values['zig'] or argv[1] not in ('cc', 'c++'):
        return argv
    kept, skip = [values['clang'] + ('++' if argv[1] == 'c++' else '')], False
    for word in argv[2:]:
        if skip:
            skip = False
        elif word == '-target':
            skip = True
        elif not word.startswith('-mcpu=') and word not in UNSANITIZED:
            kept.append(word)
    return kept + SANITIZERS


def caches_of(config, given=None):
    return {name: os.path.abspath(path) for name, path in caches(HERE, config['build']['cache'],
                                                                      given).items()}


def prepared(args, here=False):
    config = config_of(args.root, getattr(args, 'toolchain', False))
    home = this_target(config['targets'])
    target = args.target or home or die('no target runs on %s %s: name one' % (platform.system(), platform.machine()))
    if target not in config['targets']:
        die('no target %s; the targets: %s' % (target, ' '.join(config['targets'])))
    if here and target != home:
        die('%s does not run here: build it, and test it where it runs' % target)
    given = local(HERE)
    os.environ.update(caches_of(config, given))
    if given:
        cache_made(given)
    zig = fetch.zig_found(config['zig']) or die('zig %s is not fetched: run fetch' % config['zig']['version'])
    values = variables(config, args, target, zig)
    if getattr(args, 'sanitize', False):
        values['clang'] = sanitizer(config, home, target)
    check_parts(config)
    values['paths'] = path_defines(config)
    return (parts_config(config, needed(config, args.part)) if args.part else config), values


def ready(args, here=False):
    config, values = prepared(args, here)
    fetch.sources(config, values, False)
    tools(config, values)
    dependencies.take(config, values)
    return config, values


def made(config, values, tree=None, tests=True):
    chosen = [artifact for artifact in artifacts(config) if tests or not artifact.get('test')]
    clashed(config, values, chosen)
    done = graphed(config, values, chosen, tree)
    packaged(config, values, [path for artifact, (_, paths) in zip(chosen, done) if not artifact.get('test')
                              for path in paths])
    return done
