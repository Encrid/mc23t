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
import stat
import sys
import time
import zipfile
from pathlib import Path

from building import dependencies, fetch
from core import shared
from core.shared import die, expand, expanded, files, known, located, run, sha256
from syntax.c import scan

MARKS = {'source': '\x01source\x01', 'object': '\x01object\x01', 'deps': '\x01deps\x01'}
INPUT = '\x01input\x01'
STAGE = 'stage'
SANITIZED = 'x86_64-linux-gnu'
SANITIZERS = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
UNSANITIZED = ('-fno-sanitize=undefined', '-fsanitize=undefined')


def tools(config, values):
    for name, path in config.get('tools', {}).items():
        found = shutil.which(located(path, values)) or die('the tool %s is not at %s' % (name, expand(path, values)))
        values[name] = Path(found).as_posix()


def leb(n):
    return bytes((n >> shift & 0x7f) | (0x80 if n >> shift + 7 else 0) for shift in range(0, max(n.bit_length(), 1), 7))


def rooted(values):
    root = Path(values['root'])
    return dict(values, sources=[(root / path).as_posix() for path in values['sources']],
                include=['-I' + (root / path[2:]).as_posix() for path in values['include']],
                output=(root / values['output']).as_posix(),
                objects=[(root / path).as_posix() for path in values['objects']],
                link=[(root / path).as_posix() for path in values['link']],
                archives=[(root / path).as_posix() for path in values['archives']])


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
        os.replace(*[root / path for path in expanded(step['rename'], values)])


def copy_file(path, source):
    data = source.read_bytes()
    if not path.is_file() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    path.chmod(stat.S_IMODE(source.stat().st_mode) | stat.S_IWUSR)


def moved(path, tree):
    if tree and (path.split('/', 1)[0] in ('src', 'include') or (Path(tree) / path).exists()):
        return (Path(tree) / path).as_posix()
    return path


def output_of(config, values, artifact):
    mine = dict(values)
    if 'target' in artifact:
        mine.update(config['targets'][artifact['target']], target=artifact['target'])
    mine['name'] = expand(artifact['name'], mine)
    return mine, Path(values['out']) / artifact.get('folder', '') / expand(config['kinds'][artifact['kind']]['output'],
                                                                           mine)


def made_source(values, pattern):
    root, path = Path(values['root']).resolve(), Path(values['root'], pattern).resolve()
    if not path.is_relative_to(Path(values['out']).resolve()):
        return None
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix()


def planned(config, values, artifact, tree=None):
    kind = config['kinds'][artifact['kind']]
    mine, output = output_of(config, values, artifact)
    name = mine['name']
    patterns = expanded(artifact['sources'], mine)
    built = {pattern: made_source(values, pattern) for pattern in patterns}
    sources = (files(Path(values['root']), [item for item in patterns if not built[item]])
               + [built[item] for item in patterns if built[item]])
    if not sources:
        die('no file matches the sources of %s' % name)
    work = Path(values['out']) / 'obj' / output.relative_to(values['out'])
    included = expanded(artifact.get('include', []), mine)
    mine.update(sources=[moved(source, tree) for source in sources], output=output.as_posix(), work=work.as_posix(),
                plain=sources, plain_include=['-I' + folder for folder in included],
                defines=['-D' + define for define in expanded(artifact.get('defines', []), mine)],
                include=['-I' + moved(folder, tree) for folder in included],
                link=expanded(artifact.get('link', []), mine), archives=expanded(artifact.get('archives', []), mine),
                manifest=expanded(artifact.get('manifest', []), mine),
                objects=[])
    looked = [Path(values['root'], folder) for folder in expanded(artifact.get('include', []), mine)]
    if '{inputs}' in json.dumps(kind):
        shadowed(name, read(artifact, mine), looked + [Path(values['root'], source).parent for source in sources])
    folders = dict.fromkeys(Path(file).parent.as_posix() for file in read(artifact, mine))
    mine['inputs'] = searched(folders)
    if tree:
        mine['tree'] = Path(tree).as_posix()
    mine['probed'] = expanded(kind.get('probed', []), mine) if tree else []
    mine['flags'] = expanded(kind.get('flags', []) + artifact.get('flags', []), mine)
    flag = next((flag for flag in mine['flags'] if forced(flag)), None)
    if read(artifact, mine) and flag:
        headers_reached(name, artifact['kind'], kind, flag)
    return kind, mine


def shadowed(name, inputs, folders):
    names = [Path(file).name.casefold() for file in inputs]
    for file, leaf in zip(inputs, names):
        if names.count(leaf) > 1:
            die('%s: 2 inputs have the name %s, and the compile finds only the first' % (name, Path(file).name))
        found = [entry for folder in dict.fromkeys(folders) for entry in named_in(folder, leaf)
                 if entry.resolve() != Path(file).resolve()]
        if found:
            die('%s: the input %s has the name of %s, which the compile finds first'
                % (name, file, found[0].as_posix()))


def forced(flag):
    return (flag.startswith(scan.FORCED) and not flag.startswith(scan.PRECOMPILED) or flag in scan.FORCED_LONG
            or flag.startswith(tuple(long + '=' for long in scan.FORCED_LONG)))


def headers_reached(name, kind_name, kind, flag):
    commands = [kind['each']['run']] if 'each' in kind else []
    commands += [step['run'] for key in ('steps', 'unlinked') for step in kind.get(key, []) if 'run' in step]
    commands += [kind['dump']] if 'dump' in kind else []
    if any('{flags}' in command and '{inputs}' not in command for command in commands):
        die('%s: the flag %s can name a made input, and a step of the kind %s has {flags} '
            'with no {inputs}' % (name, flag, kind_name))


def named_in(folder, leaf):
    if not folder.is_dir():
        return []
    return [entry for entry in folder.iterdir() if entry.name.casefold() == leaf and entry.is_file()]


def searched(folders):
    return [flag + folder for folder in folders for flag in ('-I', '--embed-dir=')]


def read(artifact, mine):
    return expanded(artifact.get('inputs', []), mine)


def wrote(name, output):
    if not Path(output).is_file():
        die('the steps of %s wrote no %s' % (name, Path(output).name))


def specified(config, values, artifact, tree=None):
    kind, mine = planned(config, values, artifact, tree)
    spec = Path(mine['work'] + '.json')
    spec.parent.mkdir(parents=True, exist_ok=True)
    Path(mine['output']).parent.mkdir(parents=True, exist_ok=True)
    stated = {name: value for name, value in mine.items() if name != 'jobs'}
    text = json.dumps({'kind': kind, 'kind_name': artifact['kind'], 'values': stated, 'unset': shared.UNSET,
                       'unstamped': artifact.get('unstamped', False), 'inputs': len(read(artifact, mine))},
                      sort_keys=True)
    if not spec.is_file() or spec.read_text(encoding='utf-8') != text:
        spec.write_text(text, encoding='utf-8')
    Path(mine['work'] + '.said').unlink(missing_ok=True)
    return kind, mine, spec


def arg(kind, value, prefix=''):
    return {'kind': kind, 'prefix': prefix, 'value': str(value)}


def changed_in(root, tree, memo):
    key = ('changed', tree)
    if key not in memo:
        memo[key] = {path for path in tree.rglob('*') if path.is_file()
                       and not ((root / path.relative_to(tree)).is_file()
                                and (root / path.relative_to(tree)).read_bytes() == path.read_bytes())}
    return memo[key]


def reach(root, source, flags, memo):
    dirs, kept, headers, embeds = scan.split(root, flags)
    if not (root / source).is_file() or not all(path.is_file() for path in headers):
        return None
    starts = [scan.full(root / source)] + headers
    sets = [scan.reached(one, dirs, memo, embeds) for one in starts]
    if None in sets or scan.unscannable(starts, dirs, kept, memo, embeds):
        return None
    return tuple(sorted({path for one in sets for path in one}))


def shaped(mine, number, memo):
    root, source, plain = scan.full(mine['root']), mine['sources'][number], mine['plain'][number]
    include = mine['include']
    reached = None if mine['inputs'] else reach(root, source, include + mine['flags'] + mine['defines'], memo)
    if (source, include) != (plain, mine['plain_include']) and reached is not None:
        changed = changed_in(root, scan.full(root / mine['tree']), memo)
        if not changed.intersection(reached):
            source, include = plain, mine['plain_include']
            reached = reach(root, source, include + mine['flags'] + mine['defines'], memo)
    defines = [one for one in mine['defines']
               if reached is None or scan.system_read(one, mine.get('zig')) or scan.macro_used(one, reached, memo)]
    return source, include, defines


def object_names(sources):
    names = [Path(source).name for source in sources]
    return [name if names.count(name) == 1 else '%d_%s' % (number, name) for number, name in enumerate(names)]


def marked(item, source, name):
    for mark, kind, value in (('source', 'file', source), ('object', 'output', name + '.o'), ('deps', 'deps',
                                                                                              name + '.d')):
        if item.endswith(MARKS[mark]):
            return arg(kind, value, item[:-len(MARKS[mark])])
    if INPUT in item:
        return arg('folder', item.split(INPUT)[1], item.split(INPUT)[0])
    return arg('text', item)


def makers_of(artifact, mine, makers, index):
    found = []
    for file in read(artifact, mine):
        maker = makers.get(Path(file).resolve())
        if maker is None or int(maker[1:]) >= index:
            die('%s is not there, and %s reads it' % (file, mine['name']))
        found.append(maker)
    return list(dict.fromkeys(found))


def missing_of(kind, mine, makers):
    links = [Path(file).resolve() for file in mine['link'] + mine['archives']]
    missing = [file for file, path in zip(mine['link'] + mine['archives'], links)
               if path not in makers and not path.is_file()]
    if missing and 'unlinked' not in kind:
        die('%s is not there, and %s is linked with it' % (missing[0], mine['name']))
    if missing:
        print('compiled, not linked: %s: %s is not there' % (mine['name'], missing[0]))
    return links, missing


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
    return reached_modules((shared.HERE / 'building' / 'build.py').as_posix(), shared.HERE)


def filled(text, values, seen=()):
    for m in shared.NAME.finditer(text):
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
        whole = shared.NAME.fullmatch(item)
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
    args = [arg('file', (shared.HERE / 'project.py').as_posix()), arg('text', 'build'), arg('text', '--one'),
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
         (shared.HERE / 'building' / 'graph.zig').as_posix(), '--prefix', out.as_posix(),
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
    shared.UNSET.update(held['unset'])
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
    lines = ['package %s' % shared.project_name(config), 'target %s' % values['target']]
    lines += ['%s  %s' % (sha256(path.read_bytes()), path.relative_to(out).as_posix()) for path in dict.fromkeys(built)]
    out.mkdir(parents=True, exist_ok=True)
    (out / 'package.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')


def leaked(values, kit):
    folders = {Path(values['root']).resolve(), Path(values['build']).resolve()}
    forms = sorted({form for folder in folders for form in (folder.as_posix(), str(folder))})
    for name in kit:
        data = (Path(values['dist']) / name).read_bytes()
        for form in forms:
            if form.encode('utf-8') in data:
                die('%s holds %s, a path of the machine that built it' % (name, form))


def packed(config, values, kit):
    leaked(values, kit)
    dist = Path(values['dist'])
    zipped = Path(values['build']) / ('%s-%s.zip' % (shared.project_name(config), values['target']))
    with zipfile.ZipFile(zipped, 'w', zipfile.ZIP_DEFLATED) as packing:
        for name in kit:
            packing.write(dist / name, name)
    print(zipped.as_posix())
    print('\n'.join(kit))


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


def shipped_archives(config, values):
    out = Path(values['out'])
    found = []
    for artifact in artifacts(config):
        if not artifact.get('test') and artifact['kind'] == 'archive':
            found.append(Path(planned(config, values, artifact)[1]['output']).relative_to(out))
    return found


def prove(config, values):
    proof = config.get('package', {}).get('proof')
    if not proof:
        return
    clean = Path(values['out']) / 'proof'
    shutil.rmtree(clean, ignore_errors=True)
    zipped = Path(values['build']) / ('%s-%s.zip' % (shared.project_name(config), values['target']))
    with zipfile.ZipFile(zipped) as packing:
        packing.extractall(clean)
    included = clean / 'include'
    includes = [included.as_posix()]
    includes += sorted(sub.as_posix() for sub in included.rglob('*') if sub.is_dir())
    includes += expanded(config['package'].get('include', []), values)
    artifact = {'name': 'proof', 'kind': 'program', 'sources': [proof],
                'include': includes,
                'link': [(clean / name).as_posix() for name in shipped_archives(config, values)]
                + expanded(config['package'].get('link', []), values)}
    [(_, built)] = graphed(config, dict(values, out=(clean / 'host').as_posix()), [artifact])
    if values['target'] == shared.this_target(config['targets']):
        run([built[0].as_posix()], values['root'])
    print('package proof: %s %s' % (shared.project_name(config),
          'ran' if values['target'] == shared.this_target(config['targets']) else 'built'))


def composed(config, values, leave):
    dist, out, root, kit = Path(values['dist']), Path(values['out']), Path(values['root']), {}
    for artifact in artifacts(config):
        if artifact.get('test'):
            continue
        _, mine = planned(config, values, artifact)
        outs = [Path(mine['output'])] + [Path(file) for file in expanded(artifact.get('beside', []), mine)]
        for path in outs:
            kit[path.name] = path
    for table in config.get('compose', {}).values():
        if not isinstance(table, dict):
            continue
        start, into = located(table.get('from', ''), values), expand(table.get('into', ''), values)
        for name in files(start, table.get('headers', [])):
            kit[(Path(into) / name).as_posix()] = start / name
        for asset in table.get('assets', []):
            kit[Path(asset).name] = out / asset
    named = ['third_party/%s/license' % folder for folder in config.get('third_party', ['*'])]
    missing = [name for name in named if '*' not in name and not (root / name).is_file()]
    if missing:
        die('%s is not there, and the deliverable needs it' % missing[0])
    for name in files(root, ['LICENSES/*.txt'] + named):
        kit[name] = root / name
    if config.get('readme') and (root / config['readme']).is_file():
        kit['readme.md'] = root / config['readme']
    if leave is not None:
        if leave not in kit:
            die('--leave %s: the deliverable holds no %s' % (leave, leave))
        del kit[leave]
    for name, source in kit.items():
        copy_file(dist / name, source)
    print('\n'.join(kit))
    return list(kit)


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


def join(args):
    config = shared.config_of(args.root)
    target = args.target or shared.this_target(config['targets']) or die('no target runs here: name one')
    builder = Path(shared.variables(config, args, target, '')['build'])
    for part in args.part or []:
        name = part_table(config, part)['name']
        zips = {each: builder / ('%s-%s.zip' % (name, each)) for each in config['targets']}
        missing = [each for each, zipped in zips.items() if not zipped.is_file()]
        if missing:
            die('%s is not there: pack %s for %s first' % (zips[missing[0]].as_posix(), part, missing[0]))
        archive = builder / (name + '.zip')
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as joining:
            for each, zipped in zips.items():
                with zipfile.ZipFile(zipped) as packing:
                    for member in packing.infolist():
                        copy = zipfile.ZipInfo('%s/%s' % (each, member.filename), member.date_time)
                        copy.external_attr = member.external_attr
                        joining.writestr(copy, packing.read(member), zipfile.ZIP_DEFLATED)
        print(archive.as_posix())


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
    return {name: os.path.abspath(path) for name, path in shared.caches(shared.HERE, config['build']['cache'],
                                                                      given).items()}


def prepared(args, here=False):
    config = shared.config_of(args.root, getattr(args, 'toolchain', False))
    home = shared.this_target(config['targets'])
    target = args.target or home or die('no target runs on %s %s: name one' % (platform.system(), platform.machine()))
    if target not in config['targets']:
        die('no target %s; the targets: %s' % (target, ' '.join(config['targets'])))
    if here and target != home:
        die('%s does not run here: build it, and test it where it runs' % target)
    given = shared.local(shared.HERE)
    os.environ.update(caches_of(config, given))
    if given:
        shared.cache_made(given)
    zig = fetch.zig_found(config['zig']) or die('zig %s is not fetched: run fetch' % config['zig']['version'])
    values = shared.variables(config, args, target, zig)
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


def build(args, here=False, tests=True):
    config, values = ready(args, here)
    return config, values, made(config, values, tests=tests)


def main():
    if sys.argv[1:2] == ['--one']:
        return build_one(sys.argv[2], sys.argv[3:])
    args = shared.arguments('--leave', pack='--pack', join='--join')
    if args.join:
        return join(args)
    if args.tag and not args.part and shared.config_of(args.root).get('parts'):
        die('the project has parts, so the tag %s must name a part: <part>-v<major>.<minor>.<patch>' % args.tag)
    config, values, built = build(args, tests=False)
    print('\n'.join(paths[0].as_posix() for _, paths in built if paths))
    for view in views(config, args.part):
        kit = composed(view, values, args.leave)
        if args.pack:
            packed(view, values, kit)
            prove(view, values)


if __name__ == '__main__':
    main()
