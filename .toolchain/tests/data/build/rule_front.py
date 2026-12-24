# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ast
import copy
import graphlib
import hashlib
import json
import os
import pathlib
import pickle
import re
import stat
import sys
import tomllib
import types
import zipfile
from pathlib import Path

import rule_base
from rule_base import FREE, ZIG, Zig, drawn, pick, report, stopped

import digests

PARSED = {}
ORDER = ('x86_64-windows-gnu', 'x86_64-linux-gnu', 'aarch64-macos', 'aarch64-linux-gnu', 'aarch64-windows-gnu')
FIXTURE = {'src/a.c': 'int a;\n', 'src/b.c': 'int b = W;\n', 'data/a.c': 'int c;\n', 'src/shadow.h': '\n',
           'inc/inc.h': '\n', 'data/one.txt': 'one\n', 'data/gen.txt': 'gen\n', 'data/outside.c': 'int outside;\n',
           'kept/include/kept.h': 'int kept;\n', 'kept/include/sub/deep.h': 'int deep;\n',
           'LICENSES/AGPL-3.0-only.txt': 'licence\n', 'third_party/sample/license': 'sample\n',
           'docs/usage/a.md': '# A\n', 'docs/usage/b.md': '# B\n', 'readme.md': '# P\n', 'proof.c': 'int main;\n'}
EACH = ['{zig}', 'cc', '{flags}', '{defines}', '{inputs}', '{include}', '{source}', '-MF', '{deps}', '-o', '{object}']
KINDS_OF = {'cc': {'output': '{name}{exe}', 'each': {'run': EACH},
                   'steps': [{'run': ['{zig}', 'ld', '{inputs}', '{flags}', '{objects}', '{link}', '-o', '{output}']}],
                   'unlinked': [{'run': ['{zig}', 'ld', '{objects}']}]},
            'hid': {'output': '{name}{exe}', 'each': {'run': EACH},
                    'steps': [{'run': ['{zig}', 'ld', '{flags}', '{objects}', '{link}', '-o', '{output}']}]}}
FORCED_FLAGS = (['-include', 'gen.h'], ['-includegen.h'], ['-imacros', 'gen.h'], ['-imacrosgen.h'],
                ['--include=gen.h'], ['--imacros=gen.h'], ['--include', 'gen.h'], ['--imacros', 'gen.h'])
PLAIN_FLAGS = (['-O1'], ['-DX=1'], ['--include-directory=inc'], ['--include-with-prefix=inc'], ['-Iinc'])
PARTS = {'a': {'name': 'Alpha', 'folder': 'a', 'uses': [], 'third_party': ['sample']},
         'b': {'name': 'Beta', 'folder': 'b', 'uses': ['a'], 'third_party': []}}
PACKAGE = {'proof': 'proof.c', 'include': ['{root}/kept/include'], 'link': ['{root}/data/outside.c']}


def toolchain_of(root):
    if root not in PARSED:
        PARSED[root] = pickle.dumps(tomllib.loads((root / '.toolchain' / 'toolchain.toml').read_text(encoding='utf-8')))
    return pickle.loads(PARSED[root])


def artifact_of(draw, number, before, with_parts, targets, tests):
    kind = pick(draw, ['file', 'cc', 'cc'])
    one = {'name': ('f%d.txt' if kind == 'file' else 'c%d') % number, 'kind': kind}
    one.update({'folder': 'sub'} if next(draw) % 3 == 0 else {})
    one.update({'part': pick(draw, ['a', 'b'])} if with_parts else {})
    one.update({'test': True} if number and next(draw) % 3 == 0 else {})
    if kind == 'file':
        one['sources'] = pick(draw, [['data/one.txt'], ['{out}/pre.txt']])
        return one
    one['sources'] = pick(draw, [['src/a.c'], ['src/*.c', 'data/a.c'], ['src/b.c', 'src/a.c'], ['{out}/pre.c']])
    one['flags'] = [flag for flags in PLAIN_FLAGS if next(draw) % 4 == 0 for flag in flags]
    one.update({'target': pick(draw, targets[1:])} if len(targets) > 1 and next(draw) % 3 == 0 else {})
    one.update({'include': ['inc']} if next(draw) % 2 else {})
    one.update({'defines': ['W={word}']} if next(draw) % 3 == 0 else {})
    beside = next(draw) % 4
    one.update({'beside': ['{root}/data/one.txt']} if beside == 0 else {'unstamped': True} if beside == 1 else {})
    linked = [other for other in before if other.get('part') == one.get('part') and not other.get('test')]
    if linked and next(draw) % 2:
        other = pick(draw, linked)
        one['link'] = ['{out}/' + '/'.join(filter(None, (other.get('folder'), output_name(other, targets[0]))))]
    elif next(draw) % 3 == 0:
        one['link'] = ['{out}/missing.bin'] if tests and next(draw) % 2 else ['{root}/data/one.txt']
    if any(other['name'] == 'gen.h' for other in before) and next(draw) % 2:
        one['inputs'] = ['{out}/m/gen.h']
        forced = next(draw) % 3 == 0
        one['flags'] += pick(draw, FORCED_FLAGS) if forced else []
        one.update({'sources': ['{out}/m/pre.c']} if next(draw) % 2 == 0 else {})
        hidden = not forced and next(draw) % 2
        one.update({'kind': 'hid'} if hidden and not one.get('link', ['x'])[0].endswith('missing.bin') else {})
        plain = one['kind'] == 'hid' and '--include-directory=inc' not in one['flags'] and next(draw) % 2
        one['flags'] += ['--include-directory=inc'] if plain else []
    return one


def output_name(one, target):
    exe = '.exe' if 'windows' in one.get('target', target) else ''
    return one['name'] + (exe if one['kind'] in ('cc', 'hid') else '')


def project_of(draw, tests=False):
    target = pick(draw, ['x86_64-linux-gnu', 'x86_64-windows-gnu', 'aarch64-windows-gnu', 'aarch64-macos'])
    targets = [target] + ([pick(draw, [name for name in ORDER if name != target])] if next(draw) % 2 else [])
    with_parts = next(draw) % 3 == 0
    config = {'project': {'name': 'p', 'targets': targets}, 'variables': {'word': 'one'}, 'kinds': KINDS_OF,
              'build': {'staged': next(draw) % 2 == 0, 'job_memory': 1 << 30}, 'tools': {'py': '{python}'},
              'artifact': []}
    if next(draw) % 2:
        config['artifact'].append(dict({'name': 'gen.h', 'kind': 'file', 'folder': 'm', 'sources': ['data/gen.txt']},
                                       **({'part': 'a'} if with_parts else {})))
    for number in range(1 + next(draw) % 3):
        config['artifact'].append(artifact_of(draw, number, config['artifact'], with_parts, targets, tests))
    if with_parts:
        config['parts'] = copy.deepcopy(PARTS)
        config['parts']['b']['package'] = dict(PACKAGE)
        config['compose'] = {'h': {'part': 'a', 'from': 'kept', 'headers': ['include/**/*.h'],
                                   'into': pick(draw, ['', 'inc2'])}}
    else:
        config.update(package=dict(PACKAGE), third_party=pick(draw, [['sample'], []]), readme='readme.md',
                      compose={'h': {'from': 'kept', 'headers': ['include/**/*.h'], 'into': pick(draw, ['', 'inc2'])}})
    same = next(draw) if with_parts else 1
    if with_parts and same % 4 < 2:
        config['artifact'] += [{'name': 'same.txt', 'kind': 'file', 'part': part, 'sources': ['data/one.txt']}
                               for part in ('a', 'b')]
        config['artifact'][-1].update({'folder': 'sub/..'} if config['build']['staged'] else {})
    args = ['--target', target]
    args += ['--part', pick(draw, ['a', 'b'])] if with_parts and next(draw) % 2 else []
    args += ['--pack'] if next(draw) % 2 else []
    return config, args


def ranked_model(config, parts):
    uses = {part: table.get('uses', []) for part, table in config.get('parts', {}).items()}
    rank = {part: number for number, part in enumerate(graphlib.TopologicalSorter(uses).static_order())}
    keep = set()
    for part in parts:
        keep |= {part} | set(uses[part]) | {more for used in uses[part] for more in uses[used]}
    rows = [one for one in config['artifact'] if not parts or one.get('part') in keep]
    return sorted(rows, key=lambda one: rank.get(one.get('part'), 0))


def sources_model(one, root, out):
    found = []
    for pattern in one['sources']:
        if pattern.startswith('{out}/'):
            found.append((out / pattern[6:]).as_posix())
        else:
            found += sorted(path.relative_to(root).as_posix() for path in root.glob(pattern) if path.is_file())
    return list(dict.fromkeys(found))


def where(one, out, target):
    exe = '.exe' if 'windows' in one.get('target', target) else ''
    return out / one.get('folder', '') / (one['name'] + (exe if one['kind'] in ('cc', 'hid') else ''))


def text(value, prefix=''):
    return {'kind': 'text', 'prefix': prefix, 'value': value}


def kinded(kind, value, prefix=''):
    return {'kind': kind, 'prefix': prefix, 'value': str(value)}


def compiled(one, index, sources, makers_in, root):
    steps = []
    inputs = [kinded('folder', maker, flag) for maker in makers_in for flag in ('-I', '--embed-dir=')]
    defines = ['-D' + item.replace('{word}', 'one') for item in one.get('defines', [])]
    names = [Path(source).name for source in sources]
    for number, source in enumerate(sources):
        name = names[number] if names.count(names[number]) == 1 else '%d_%s' % (number, names[number])
        body = (root / source).read_text(encoding='utf-8') if (root / source).is_file() and not makers_in else None
        kept = [item for item in defines if body is None or re.search(r'\b%s\b' % item[2:].split('=')[0], body)]
        args = [text('cc')] + [text(flag) for flag in one.get('flags', [])] + [text(item) for item in kept]
        args += inputs + [text('-I' + folder) for folder in one.get('include', [])] + [kinded('file', source)]
        args += [text('-MF'), kinded('deps', name + '.d'), text('-o'), kinded('output', name + '.o')]
        steps.append({'name': 'c%d_%d' % (index, number), 'program': ZIG, 'cwd': root.as_posix(), 'args': args})
    return steps


def runtime_of(toolchain, target, here):
    row = toolchain['targets'][target]
    return [item.replace('{toolchain}', (here / '.toolchain').as_posix()) for item in row['runtime'] + row['guard']]


def graph_model(config, rows, root, out, target, here, toolchain):
    places = [where(one, out, target).resolve() for one in rows]
    makers = {place: 'a%d' % index for index, place in enumerate(places)}
    steps, outputs = [], []
    for index, one in enumerate(rows):
        sources = sources_model(one, root, out)
        exe = '.exe' if 'windows' in one.get('target', target) else ''
        links = [Path(item.replace('{out}', out.as_posix()).replace('{root}', root.as_posix()).replace(
            '{exe}', exe)).resolve() for item in one.get('link', [])]
        missing = [link for link in links if link not in makers and not link.is_file()]
        makers_in = [makers[Path(item.replace('{out}', out.as_posix())).resolve()] for item in one.get('inputs', [])]
        more = compiled(one, index, sources, makers_in, root) if one['kind'] != 'file' else []
        spec = (out / 'obj' / places[index].relative_to(out.resolve())).as_posix() + '.json'
        args = [kinded('file', BUILD_PY), text('--one'), kinded('file', Path(spec).resolve().as_posix())]
        args += [kinded('input', module) for module in MODULES]
        args += [kinded('made', step['name']) for step in more]
        args += [] if missing else [kinded('made', makers[link]) if link in makers else kinded('file', link.as_posix())
                                    for link in links]
        args += [kinded('folder', maker) for maker in makers_in]
        args += [kinded('input', (root / source).as_posix()) for source in sources]
        runtime = runtime_of(toolchain, one.get('target', target), here)
        args += [kinded('input', Path(item).as_posix()) for item in runtime]
        args += [text('unlinked' if missing else 'steps'), kinded('output', places[index].name)]
        step = {'name': 'a%d' % index, 'program': Path(sys.executable).as_posix(), 'cwd': root.as_posix(), 'args': args}
        if not missing:
            place = places[index].relative_to(out.resolve()).as_posix()
            step['install'] = 'stage/' + place if config['build'].get('staged') else place
            outputs.append((places[index], one))
        steps += more + [step]
    return steps, outputs


BUILD_PY = ''
LAST = {'places': 0}
MODULES = []


def tool_modules(build_py):
    here, found, waiting = Path(build_py).parent, set(), [Path(build_py).stem]
    while waiting:
        name = waiting.pop()
        path = here / (name + '.py')
        if name in found or not path.is_file():
            continue
        found.add(name)
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            waiting += [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
            waiting += [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
    return sorted((here / (name + '.py')).as_posix() for name in found - {Path(build_py).stem})


def config_stub(shared, config, toolchain_bytes):
    def config_of(root, every=False):
        whole, whence = {}, {}
        shared.merged(whole, pickle.loads(toolchain_bytes), 'toolchain.toml', whence)
        shared.merged(whole, copy.deepcopy(config), 'project.toml', whence)
        if not every:
            whole['targets'] = shared.targets_of(whole)
        return whole
    return config_of


def ran(shared, build, config, args, entry, root, out):
    shared.config_of = config_stub(shared, config, PARSED[HERE[0]])
    zig, modes, real = Zig(build.run), [], pathlib.Path.chmod
    build.run = zig.run
    build.fetch = types.SimpleNamespace(zig_found=lambda found: None if NO_ZIG[0] else ZIG,
                                        sources=sys.modules['fetch'].sources, llvm_found=lambda found: None)
    argv = ['--root', root.as_posix(), '--out', out.as_posix()] + args

    def chmod(path, mode, **more):
        modes.append((Path(path).as_posix(), mode))
        return real(path, mode, **more)
    pathlib.Path.chmod = chmod
    try:
        if entry == 'main':
            stop, _, said = rule_base.ran_main(build, argv)
        else:
            old, sys.argv = sys.argv, ['build.py'] + argv
            try:
                stop, _, said = stopped(lambda: build.build(shared.arguments('--leave', pack='--pack', join='--join'),
                                                            tests=True))
            finally:
                sys.argv = old
    finally:
        pathlib.Path.chmod = real
    return stop, said, zig.calls, modes


HERE = [None]
NO_ZIG = [False]


def sub_of(args):
    target = args[args.index('--target') + 1] if '--target' in args else None
    return target, target + ('-debug' if '--debug' in args else '')


def zig_model(out, here, jobs):
    return [ZIG, 'build', '-j%d' % jobs, '--build-file', (here / '.toolchain' / 'graph.zig').as_posix(), '--prefix',
            out.as_posix(), '-Dgraph=' + (out / 'obj' / 'graph.json').as_posix()]


def package_model(config, outputs, out, target):
    lines = ['package %s' % config['project']['name'], 'target %s' % target]
    paths = {}
    for place, one in outputs:
        if not one.get('test'):
            named = where(one, out, target)
            paths.setdefault(named.relative_to(out).as_posix(), place)
            for _ in one.get('beside', []):
                paths.setdefault((named.parent / 'one.txt').relative_to(out).as_posix(), place.parent / 'one.txt')
    for rel, path in paths.items():
        install = path.relative_to(out.resolve()).as_posix()
        data = rule_base.made_bytes(install) if path.name != 'one.txt' else FIXTURE['data/one.txt'].encode('utf-8')
        lines.append('%s  %s' % (hashlib.sha256(data).hexdigest(), rel))
    return '\n'.join(lines) + '\n'


def views_model(config, args, rows):
    parts = [args[args.index('--part') + 1]] if '--part' in args else list(config.get('parts', {}))
    if not config.get('parts'):
        return [('p', rows, list(config['compose'].values()), config['third_party'], 'readme.md', config['package'])]
    found = []
    for part in parts:
        table = config['parts'][part]
        found.append((table['name'], [one for one in rows if one.get('part') == part],
                      [one for one in config['compose'].values() if one.get('part') == part], table['third_party'],
                      'docs/usage/%s.md' % table['folder'], table.get('package', {})))
    return found


def kit_model(view, root, out, target, leave):
    _, rows, tables, third, readme, _ = view
    kit = {}
    for one in rows:
        if not one.get('test'):
            kit[where(one, out, target).name] = where(one, out, target)
            kit.update({'one.txt': root / 'data' / 'one.txt'} if one.get('beside') else {})
    for table in tables:
        for name in ('include/kept.h', 'include/sub/deep.h'):
            kit[(Path(table['into']) / name).as_posix()] = root / 'kept' / name
    kit['LICENSES/AGPL-3.0-only.txt'] = root / 'LICENSES/AGPL-3.0-only.txt'
    kit.update({'third_party/%s/license' % name: root / 'third_party' / name / 'license' for name in third})
    kit.update({'readme.md': root / readme} if (root / readme).is_file() else {})
    kit.pop(leave, None)
    return kit


def proof_model(view, kit, root, build, out):
    clean = out / 'proof'
    includes = [(clean / 'include').as_posix()]
    includes += sorted({(clean / name).parent.as_posix() for name in kit if name.startswith('include/sub/')})
    includes += [item.replace('{root}', root.as_posix()) for item in view[5]['include']]
    links = [Path(item.replace('{root}', root.as_posix())).resolve().as_posix() for item in view[5]['link']]
    return ['-I' + item for item in includes], links


def proof_got(graph):
    texts = [arg['value'] for step in graph['steps'] if step['name'].startswith('c') for arg in step['args']
             if arg['kind'] == 'text' and arg['value'].startswith('-I')]
    step = next(step for step in graph['steps'] if step['name'] == 'a0')
    return texts, [arg['value'] for arg in step['args'] if arg['kind'] == 'file' and arg['value'] != BUILD_PY
                   and not arg['value'].endswith('.json')]


def views_faults(config, args, rows, root, folder, said, calls, modes):
    target, sub = sub_of(args)
    out, dist, faults = folder / sub / 'scratch', folder / sub, []
    leave = args[args.index('--leave') + 1] if '--leave' in args else None
    proofs = [call[2] for call in calls if call[2] is not None and Path(call[0][6]) == out / 'proof' / 'host']
    for view in views_model(config, args, rows):
        kit = kit_model(view, root, out, target, leave)
        for name, source in kit.items():
            mode = stat.S_IMODE(source.stat().st_mode) | stat.S_IWUSR
            got = [one for path, one in modes if path == (dist / name).as_posix()]
            faults += [] if got and got[-1] == mode else ['%s gets the modes %s, not %o' % (name, got, mode)]
        packed = folder / ('%s-%s.zip' % (view[0], target))
        if '--pack' not in args or not packed.is_file():
            faults += ['%s is not there' % packed.name] if '--pack' in args else []
            continue
        with zipfile.ZipFile(packed) as packing:
            names = packing.namelist()
            bits = {info.filename: info.external_attr >> 16 for info in packing.infolist()}
        faults += [] if names == list(kit) else ['the zip of %s holds %s, not %s' % (view[0], names, list(kit))]
        faults += ['%s has the mode %o in the zip' % (name, bit) for name, bit in bits.items()
                   if name in kit and bit != os.stat(dist / name).st_mode & 0xFFFF]
        if view[5].get('proof'):
            want, got = proof_model(view, kit, root, folder, out), proofs.pop(0) if proofs else None
            faults += [] if got and proof_got(got) == want else ['the proof of %s gives %s, not %s' % (
                view[0], got and proof_got(got), want)]
            ran_here = target == sys.modules['shared'].this_target(toolchain_of(HERE[0])['targets'])
            line = 'package proof: %s %s' % (view[0], 'ran' if ran_here else 'built')
            faults += [] if line in said.splitlines() else ['no line %s' % line]
    return faults


def built_faults(shared, build, config, args, entry, root, folder):
    target, sub = sub_of(args)
    out = folder / sub / 'scratch'
    stop, said, calls, modes = ran(shared, build, config, args, entry, root, folder)
    if stop:
        return ['%s %r stops: %s' % (entry, args, stop)]
    rows = ranked_model(config, [args[args.index('--part') + 1]] if '--part' in args else [])
    rows = rows if entry == 'tests' else [one for one in rows if not one.get('test')]
    steps, outputs = graph_model(config, rows, root, out, target, HERE[0], toolchain_of(HERE[0]))
    each, most = config['build']['job_memory'], toolchain_of(HERE[0])['variables']['jobs']
    jobs = max(1, min(most, os.cpu_count() or 1, FREE // each))
    mains = [call for call in calls if call[2] is not None and Path(call[0][6]) == out]
    want = [zig_model(out, HERE[0], jobs)] if steps else []
    got = [call[0] for call in mains]
    faults = [] if got == want else ['zig runs %s, not %s' % (got, want)]
    got = mains[0][2]['steps'] if mains else []
    faults += [] if got == steps else ['the graph is %s, not %s' % (json.dumps(got), json.dumps(steps))]
    package = (out / 'package.txt').read_text(encoding='utf-8') if (out / 'package.txt').is_file() else None
    want = package_model(config, outputs, out, target)
    faults += [] if package == want else ['package.txt is %r, not %r' % (package, want)]
    places = len(dict.fromkeys(place for place, _ in outputs))
    LAST['places'] = places
    moved = bool(config['build'].get('staged')) and places > 1
    faults += [] if moved == ('build.py: moved %d files into place, ' % places in said) else [
        'the moves of %d outputs give %r' % (places, said)]
    faults += spec_faults(rows, outputs, out, target, entry)
    if entry == 'main':
        faults += views_faults(config, args, rows, root, folder, said, calls, modes)
    return ['%s %r: %s' % (entry, args, fault) for fault in faults]


def spec_faults(rows, outputs, out, target, entry):
    faults = []
    for one in rows:
        spec = Path((out / 'obj' / where(one, out, target).resolve().relative_to(out.resolve())).as_posix() + '.json')
        held = json.loads(spec.read_text(encoding='utf-8')) if spec.is_file() else {}
        want = {'kind_name': one['kind'], 'unstamped': one.get('unstamped', False), 'unset': UNSET,
                'inputs': len(one.get('inputs', []))}
        got = {key: held.get(key) for key in want}
        faults += [] if got == want else ['the spec of %s holds %s, not %s' % (one['name'], got, want)]
    return faults


UNSET = {'macos_sdk': '{macos_sdk} needs a macOS host with xcrun: this host is not a Mac'}


def fixture(work):
    root = work / 'root'
    for name, body in FIXTURE.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(body.encode('utf-8'))
    return root.resolve()


def setup(work):
    global BUILD_PY
    if ROOT[0] is not None:
        return ROOT[0]
    HERE[0] = Path(sys.argv[1]).resolve()
    BUILD_PY = (HERE[0] / '.toolchain' / 'tools' / 'build.py').resolve().as_posix()
    MODULES[:] = tool_modules(BUILD_PY)
    toolchain_of(HERE[0])
    ROOT[0] = fixture(work)
    return ROOT[0]


FAULTS = ('target', 'nozig', 'builtin', 'set', 'jobs', 'memory', 'tool', 'part-key', 'part-extra', 'part-uses',
          'part-arg', 'no-part', 'bad-part', 'compose-part', 'cycle', 'tag-project', 'sources', 'link', 'reads',
          'shadow', 'twice', 'twice-case', 'forced', 'forced-joined', 'forced-long', 'forced-kind', 'clash',
          'clash-test', 'leave', 'license', 'jobs-zero')
STAGE = {'sources': 'plan', 'link': 'plan', 'reads': 'plan', 'shadow': 'plan', 'twice': 'plan', 'twice-case': 'plan',
         'forced': 'plan', 'forced-joined': 'plan', 'forced-long': 'plan', 'forced-kind': 'plan',
         'leave': 'compose', 'license': 'compose'}


def parted(config, args):
    if 'parts' not in config:
        config['parts'] = copy.deepcopy(PARTS)
        for one in config['artifact']:
            one['part'] = 'a'
        config['compose'] = {'h': dict(config['compose']['h'], part='a')}
        for key in ('package', 'third_party', 'readme'):
            config.pop(key)
    while '--part' in args:
        del args[args.index('--part'):args.index('--part') + 2]


def reader(config):
    one = next(row for row in config['artifact'] if row['name'] != 'gen.h' and not row.get('test'))
    one.update(kind='cc', sources=['src/a.c'], flags=['-O1'], name='r0')
    one.pop('link', None)
    one.pop('target', None)
    return one


def made_header(config, folder, name, part):
    if any(one['name'] == name and one.get('folder') == folder for one in config['artifact']):
        return
    config['artifact'].insert(0, dict({'name': name, 'kind': 'file', 'folder': folder, 'sources': ['data/gen.txt']},
                                      **({'part': part} if part else {})))


def mutated(draw, fault, config, args, out):
    if fault in ('part-key', 'part-extra', 'part-uses', 'part-arg', 'no-part', 'compose-part', 'cycle', 'tag-project',
                 'clash-test'):
        parted(config, args)
    simple = {'target': lambda: args.__setitem__(1, 'nowhere'), 'nozig': lambda: NO_ZIG.__setitem__(0, True),
              'set': lambda: args.extend(['--set', 'nowhere=1']),
              'tag-project': lambda: args.extend(['--tag', 'v0.1.0']),
              'memory': lambda: config['build'].update(job_memory=0),
              'tool': lambda: config['tools'].update(py='nowhere-tool'),
              'part-extra': lambda: config['parts']['a'].update(use=[]),
              'part-uses': lambda: config['parts']['a'].update(uses=['nowhere']),
              'part-arg': lambda: args.extend(['--part', 'nowhere']),
              'cycle': lambda: config['parts']['a'].update(uses=['b']),
              'leave': lambda: args.extend(['--leave', 'none.txt'])}
    targets = ' '.join(name for name in ORDER if name in config['project']['targets'])
    first = next(row for row in config['artifact'] if not row.get('test'))
    if fault in simple:
        simple[fault]()
        cycle = None
        if fault == 'cycle':
            try:
                graphlib.TopologicalSorter({part: table['uses'] for part, table in config['parts'].items()}).prepare()
            except graphlib.CycleError as error:
                cycle = ' '.join(error.args[1])
        version = toolchain_of(HERE[0])['zig']['version']
        return {'target': 'no target nowhere; the targets: ' + targets,
                'nozig': 'zig %s is not fetched: run fetch' % version,
                'set': '--set nowhere=1: [variables] has no nowhere',
                'memory': '[build] job_memory is a count of bytes above 0',
                'tag-project': 'the project has parts, so the tag v0.1.0 must name a part: '
                               '<part>-v<major>.<minor>.<patch>',
                'tool': 'the tool py is not at nowhere-tool', 'part-extra': '[parts.a]: a part has no key use',
                'part-uses': 'no part nowhere; the parts: a b', 'part-arg': 'no part nowhere; the parts: a b',
                'cycle': 'the uses of the parts make a cycle: %s' % cycle,
                'leave': '--leave none.txt: the deliverable holds no none.txt'}[fault]
    return more_mutated(draw, fault, config, args, out, first)


def more_mutated(draw, fault, config, args, out, first):
    if fault == 'builtin':
        name = pick(draw, ['root', 'macos_sdk', 'triple', 'zig'])
        config['variables'][name] = 'x'
        return '[variables] names a built-in variable or a key of a target: ' + name
    if fault in ('jobs', 'jobs-zero'):
        value = '0' if fault == 'jobs-zero' else pick(draw, ['x', '-2', '1.5'])
        args += ['--set', 'jobs=' + value]
        return '[variables] jobs is %s, and it must be a whole number above 0' % value
    if fault == 'part-key':
        key = pick(draw, ['name', 'folder', 'uses', 'third_party'])
        del config['parts']['a'][key]
        return '[parts.a] states no ' + key
    if fault == 'no-part':
        first.pop('part')
        return '%s states no part, and the project has parts' % first['name']
    if fault == 'compose-part':
        config['compose']['h'].pop('part')
        return '[compose.h] states no part, and the project has parts'
    if fault == 'bad-part':
        first['part'] = 'nowhere' if 'parts' in config else 'a'
        return '%s states the part %s, and [parts] does not have it' % (first['name'], first['part'])
    if fault == 'clash':
        config['artifact'].append(copy.deepcopy(first))
        owner = first.get('part') or 'the project'
        return 'the artifacts %s of %s, %s of %s make the same file %s' % (
            first['name'], owner, first['name'], owner, where(first, Path('.'), args[1]).as_posix())
    if fault == 'clash-test':
        config['artifact'] += [{'name': 'probe.txt', 'kind': 'file', 'part': part, 'test': True,
                                'sources': ['data/one.txt']} for part in ('a', 'b')]
        return 'the artifacts probe.txt of a, probe.txt of b make the same file probe.txt'
    if fault == 'license':
        if 'parts' in config:
            config['parts']['a']['third_party'] = ['missing']
            parted(config, args)
        else:
            config['third_party'] = ['missing']
        return 'third_party/missing/license is not there, and the deliverable needs it'
    return input_mutated(draw, fault, config, out, first)


def input_mutated(draw, fault, config, out, first):
    if fault == 'sources':
        first['sources'] = ['none/*.c']
        return 'no file matches the sources of %s' % first['name']
    one = reader(config)
    part = one.get('part')
    if fault == 'link':
        one.update(kind='hid', link=['{out}/missing.bin'])
        return '%s/missing.bin is not there, and r0 is linked with it' % out.as_posix()
    if fault == 'reads':
        one['inputs'] = ['{out}/late.h']
        config['artifact'].append(dict({'name': 'late.h', 'kind': 'file', 'sources': ['data/gen.txt']},
                                       **({'part': 'b'} if part else {})) if next(draw) % 2 else {'name': 'x.txt',
                                       'kind': 'file', 'sources': ['data/one.txt'], **({'part': part} if part else {})})
        return '%s/late.h is not there, and r0 reads it' % out.as_posix()
    if fault == 'shadow':
        made_header(config, 'm', 'shadow.h', part)
        one['inputs'] = ['{out}/m/shadow.h']
        return 'r0: the input %s/m/shadow.h has the name of %s/src/shadow.h, which the compile finds first' % (
            out.as_posix(), ROOT[0].as_posix())
    if fault in ('twice', 'twice-case'):
        made_header(config, 'm', 'gen.h', part)
        made_header(config, 'n', 'gen.h' if fault == 'twice' else 'Gen.h', part)
        one['inputs'] = ['{out}/m/gen.h', '{out}/n/' + ('gen.h' if fault == 'twice' else 'Gen.h')]
        return 'r0: 2 inputs have the name gen.h, and the compile finds only the first'
    made_header(config, 'm', 'gen.h', part)
    flags = pick(draw, {'forced': FORCED_FLAGS[0::2][:2], 'forced-joined': FORCED_FLAGS[1:4:2],
                        'forced-long': FORCED_FLAGS[4:], 'forced-kind': FORCED_FLAGS[0::2][:2]}[fault])
    if fault == 'forced-kind':
        config['kinds'] = copy.deepcopy(config['kinds'])
        config['kinds']['hid']['flags'] = flags
    one.update(kind='hid', inputs=['{out}/m/gen.h'],
               flags=pick(draw, [[], ['-O1']]) + ([] if fault == 'forced-kind' else flags))
    return 'r0: the flag %s can name a made input, and a step of the kind hid has {flags} with no {inputs}' % flags[0]


ROOT = [None]


def refusal_case(shared, build, draw, root, folder, fault):
    entry = 'tests' if fault == 'clash-test' else 'main'
    config, args = project_of(draw, entry == 'tests')
    while '--part' in args:
        del args[args.index('--part'):args.index('--part') + 2]
    target, sub = sub_of(args)
    out = folder / sub / 'scratch'
    want = mutated(draw, fault, config, args, out)
    digests.seen(fault, config, args)
    try:
        stop, said, calls, _ = ran(shared, build, config, args, entry, root, folder)
    finally:
        NO_ZIG[0] = False
    stage = STAGE.get(fault, 'config')
    zig = [call for call in calls if call[2] is not None]
    state = {'config': not (out / 'obj').exists() and not zig, 'plan': not (out / 'obj' / 'graph.json').exists()
             and not zig, 'compose': bool(zig) and not any(path.is_file() for path in (folder / sub).iterdir())}
    want = 'build.py: ' + want
    faults = [] if stop == want else ['%s %r gives %r, not %r' % (fault, args, stop, want)]
    faults += [] if state[stage] else ['%s %r leaves a changed state at the stage %s' % (fault, args, stage)]
    return faults, {fault}


def graph_kinds(config, args, entry):
    rows = config['artifact']
    names = [one['name'] for one in rows]
    kinds = {'built-' + entry}
    kinds |= {'staged-move'} if config['build']['staged'] and LAST['places'] > 1 else set()
    kinds |= {'made-source'} if any(one['sources'][0].startswith('{out}/') for one in rows) else set()
    kinds |= {'link-made'} if any(item.startswith('{out}/') and 'missing' not in item for one in rows
                                  for item in one.get('link', [])) else set()
    kinds |= {'link-file'} if any(item.startswith('{root}') for one in rows for item in one.get('link', [])) else set()
    kinds |= {'unlinked'} if any('missing.bin' in item for one in rows for item in one.get('link', [])) else set()
    kinds |= {'input-folder'} if any(one.get('inputs') for one in rows) else set()
    kinds |= {'self-input'} if any(one['sources'] == ['{out}/m/pre.c'] for one in rows) else set()
    kinds |= {'hid-plain'} if any(one['kind'] == 'hid' and '--include-directory=inc' in one['flags'] for one in rows) \
        else set()
    forced = {flag for flags in FORCED_FLAGS for flag in flags if flag != 'gen.h'}
    kinds |= {'forced-made'} if any(one['kind'] == 'cc' and forced & set(one['flags']) for one in rows) else set()
    kinds |= {'test-skipped'} if entry == 'main' and any(one.get('test') for one in rows) else set()
    order = [one['name'] for one in ranked_model(config, [])]
    kinds |= {'parts-order'} if 'parts' in config and order != names else set()
    part = args[args.index('--part') + 1] if '--part' in args else None
    kinds |= {'part-filter'} if part == 'a' and any(one.get('part') == 'b' for one in rows) else set()
    kinds |= {'part-needed'} if part == 'b' and any(one.get('part') == 'a' for one in rows) else set()
    kinds |= {'target-other'} if any(one.get('target') for one in rows) else set()
    kinds |= {'shipped-same'} if 'same.txt' in names else set()
    kinds |= {'spec-unstamped'} if any(one.get('unstamped') and not one.get('test') for one in rows) else set()
    kinds |= {'staged-same'} if 'same.txt' in names and config['build']['staged'] else set()
    kinds |= {'staged-dotted'} if config['build']['staged'] and any(one.get('folder') == 'sub/..' for one in rows) \
        else set()
    kinds |= {'runtime'} if args[1] == 'x86_64-windows-gnu' else set()
    built = ranked_model(config, [part] if part else [])
    built = built if entry == 'tests' else [one for one in built if not one.get('test')]
    kinds |= {'same-name'} if any('data/a.c' in one['sources'] for one in built) else set()
    plain = [set(one['sources']) for one in built
             if one['kind'] != 'file' and one.get('defines') and not one.get('inputs')]
    kinds |= {'define-used'} if any(sources & {'src/*.c', 'src/b.c'} for sources in plain) else set()
    kinds |= {'define-unused'} if any(sources & {'src/*.c', 'src/a.c'} for sources in plain) else set()
    return kinds


def again_faults(shared, build, config, args, root, folder):
    target, sub = sub_of(args)
    obj, old = folder / sub / 'scratch' / 'obj', 10 ** 18
    first = built_faults(shared, build, config, args, 'main', root, folder)
    specs = sorted(obj.rglob('*.json'))
    texts = {path: path.read_bytes() for path in specs}
    for path in specs:
        os.utime(path, ns=(old, old))
    shared.free_memory = lambda: 1 << 30
    try:
        stop, _, _, _ = ran(shared, build, config, args, 'main', root, folder)
    finally:
        shared.free_memory = lambda: FREE
    faults = first + ([] if stop is None else ['the second run stops: %s' % stop])
    faults += ['%s changes in a run with fewer jobs' % path.name for path in specs
               if path.stat().st_mtime_ns != old or path.read_bytes() != texts[path]]
    stop, _, _, _ = ran(shared, build, config, args + ['--set', 'word=two'], 'main', root, folder)
    faults += [] if stop is None else ['the third run stops: %s' % stop]
    faults += ['the spec %s keeps its text when word changes' % path.name for path in specs
               if path.name != 'graph.json' and path.read_bytes() == texts[path]]
    return ['again %r: %s' % (args, fault) for fault in faults]


def join_case(shared, build, draw, root, folder):
    targets = [name for name in ORDER if next(draw) % 3] or ['x86_64-linux-gnu']
    config = {'project': {'name': 'p', 'targets': targets}, 'parts': copy.deepcopy(PARTS), 'artifact': []}
    kind = pick(draw, ['join-all', 'join-all', 'join-missing', 'join-none'])
    lost = pick(draw, targets) if kind == 'join-missing' else None
    members = [('alpha.txt', 0o644), ('bin/run', 0o755)][:1 + next(draw) % 2]
    digests.seen(targets, kind, lost, members)
    folder.mkdir(parents=True, exist_ok=True)
    for target in targets:
        if target != lost:
            with zipfile.ZipFile(folder / ('Alpha-%s.zip' % target), 'w') as packing:
                for name, mode in members:
                    info = zipfile.ZipInfo(name)
                    info.external_attr = mode << 16
                    packing.writestr(info, '%s %s' % (target, name))
    args = ['--target', targets[0], '--join'] + ([] if kind == 'join-none' else ['--part', 'a'])
    stop, _, _, _ = ran(shared, build, config, args, 'main', root, folder)
    joined = folder / 'Alpha.zip'
    if kind == 'join-missing':
        want = 'build.py: %s is not there: pack a for %s first' % ((folder / ('Alpha-%s.zip' % lost)).as_posix(), lost)
        return ([] if stop == want and not joined.exists() else ['%s gives %r, not %r' % (kind, stop, want)]), {kind}
    if kind == 'join-none':
        return ([] if stop is None and not joined.exists() else ['%s gives %r' % (kind, stop)]), {kind}
    want = [('%s/%s' % (target, name), mode) for target in targets for name, mode in members]
    got = [(info.filename, info.external_attr >> 16) for info in zipfile.ZipFile(joined).infolist()] if \
        joined.is_file() else stop
    return ([] if got == want else ['%s of %s gives %r, not %r' % (kind, targets, got, want)]), {kind}


def leak_case(build, draw, folder):
    root, made = folder / 'root', folder / 'made'
    values = {'root': root.as_posix(), 'build': made.as_posix(), 'dist': (folder / 'dist').as_posix()}
    forms = {'leak-root': [root.as_posix(), str(root)], 'leak-build': [made.as_posix(), str(made)], 'leak-clean': ['']}
    kit, kinds = [], set()
    (folder / 'dist').mkdir(parents=True, exist_ok=True)
    for number in range(1 + next(draw) % 3):
        kind = pick(draw, sorted(forms))
        kit.append('f%d.bin' % number)
        (folder / 'dist' / kit[-1]).write_bytes(b'head ' + pick(draw, forms[kind]).encode('utf-8') + b' tail')
        kinds.add(kind)
    digests.seen([(name, (folder / 'dist' / name).read_bytes().replace(str(folder).encode(), b'')
           .replace(folder.as_posix().encode(), b'')) for name in kit])
    stop, _, _ = stopped(build.leaked, values, kit)
    every = sorted({form for kind in ('leak-root', 'leak-build') for form in forms[kind]})
    want = next(('build.py: %s holds %s, a path of the machine that built it' % (name, form) for name in kit
                 for form in every if form.encode('utf-8') in (folder / 'dist' / name).read_bytes()), None)
    return ([] if stop == want else ['leaked of %s gives %r, not %r' % (kit, stop, want)]), kinds


def deliver_kinds(config, args):
    rows = [one for one in ranked_model(config, [args[args.index('--part') + 1]] if '--part' in args else [])
            if not one.get('test')]
    views = views_model(config, args, rows)
    kinds = {'views'} | ({'pack'} if '--pack' in args else set())
    kinds |= {'proof'} if '--pack' in args and any(view[5] for view in views) else set()
    kinds |= {'leave'} if '--leave' in args else set()
    kinds |= {'compose-into'} if any(table.get('into') for view in views for table in view[2]) else set()
    kinds |= {'third-party'} if any(view[3] for view in views) else set()
    kinds |= {'part-views'} if 'parts' in config else set()
    kinds |= {'beside'} if any(one.get('beside') for view in views for one in view[1]) else set()
    return kinds
