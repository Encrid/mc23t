# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import functools
import io
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard
import toolset

MASK = (1 << 64) - 1
CUTS = {'no-from': ('names + [node.module for node in taken] + [', 'names + ['),
        'no-depth': ('        waiting += [', '        waiting += [] if len(found) > 1 else ['),
        'no-packed': ("+ [\n        '%s.%s' %", "+ [] and [\n        '%s.%s' %"),
        'no-dotted': ("base.joinpath(*parts[:-1], parts[-1] + '.py')", "base / (parts[-1] + '.py')"),
        'no-package': ('range(1, len(parts) + 1)', 'range(0)'),
        'no-base': ('Path(base or Path(start).parent)', 'Path(start).parent'),
        'top-only': ('node in ast.walk(tree)', 'node in tree.body'),
        'text-tool': ("args = [arg('file', tool)", "args = [arg('text', tool)"),
        'no-inputs': ("args += [arg('input', module) for module in own_modules() if module != tool]", "args += []"),
        'no-scripts': ('    named = named_files(kind.get(key, []), mine, root, out, given)', '    named = []'),
        'with-out': ('            if not path.is_relative_to(out):', '            if True:'),
        'no-script-imports': ('named += [module for path in named', 'named += [] and [module for path in named'),
        'steps-only': ("    key = 'unlinked' if missing else 'steps'", "    key = 'steps'"),
        'no-cwd': ("folder, values = root / expand(step.get('cwd', ''), mine), ", 'folder, values = root, '),
        'no-flat': ('            out += filled_items(values[whole.group(1)], values)', '            out += []'),
        'no-unset': ('if value is None or m.group(1) in seen', 'if m.group(1) in seen'),
        'no-recurse': ('        if not all(filled(str(one)', '        if False and all(filled(str(one)'),
        'no-seen': (' or m.group(1) in seen or', ' or'),
        'walk-out': ('\n              if not Path(module).is_relative_to(out)]', ']'),
        'given-unwalked': ('                found.append(near)\n                continue', '                continue'),
        'text-read': ('ast.parse(path.read_bytes())', "ast.parse(path.read_text(encoding='utf-8'))"),
        'program-first': ("filled_items(step['run'][1:], values)", "filled_items(step['run'], values)[1:]"),
        'program-dropped': ("filled_items(step['run'][:1], values)[1:] + ", '')}
STDLIB = ('os', 'sys', 'json', 'pathlib')
MODULES = ('depth', 'from', 'nested', 'bom', 'packed', 'dotted', 'package', 'base')
KINDS = MODULES + ('tools', 'scripts', 'out', 'script-imports', 'unlinked', 'cwd', 'lists',
         'unset', 'inner', 'cycle', 'sourced', 'out-imports', 'program', 'listed')
PICKS, ROUNDS = 11, 6
# The form of an import that Python does by itself: a package on the way to a module.
PACKAGE = 10


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def import_line(form, name):
    # The 3 ways to import, each at the top or in a function.
    package, _, last = name.rpartition('.')
    line = ['from %s import x' % name, 'import %s' % name, 'from %s import %s' % (package or name, last)][form % 3]
    return 'def f_%s():\n    %s' % (name.replace('.', '_'), line) if form > 2 else line


def reached_by(edges, start, follow):
    reached, waiting = set(), list(start)
    while waiting:
        name = waiting.pop()
        if name not in reached:
            reached.add(name)
            waiting += sorted(other for other, form in edges[name].items() if follow(name, form))
    return reached


def marked(name):
    return name[-1].isdigit() and int(name[-1]) % 2 == 1


def placed(draw, name):
    return pick(draw, ('', '', 'p0.', 'p0.p1.', 'p2.')) + name


def pick(draw, items):
    return items[next(draw) % len(items)]


def packages(names):
    # The file of each package that is in the way of a name.
    return {'.'.join(name.split('.')[:count] + ['__init__']) for name in names for count in range(1, name.count('.') + 1)}


def tools(draw, where):
    names = [placed(draw, 'build')] + [placed(draw, 'm%d' % index) for index in range(1, 3 + next(draw) % 5)]
    inits = sorted(one for one in packages(names) if next(draw) % 2)
    edges = {name: {} for name in names + inits}
    shutil.rmtree(where, ignore_errors=True)
    for name in edges:
        lines = []
        for other in names[1:]:
            if other != name and next(draw) % 3 == 0:
                edges[name][other] = next(draw) % 6
                lines.append(import_line(edges[name][other], other))
                edges[name].update(dict.fromkeys(packages([other]) & set(inits), PACKAGE))
        lines += ['import %s' % STDLIB[next(draw) % len(STDLIB)], 'from missing_%s import y' % name.replace('.', '_')]
        path = where / (name.replace('.', '/') + '.py')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8-sig' if marked(name) else 'utf-8')
    start = names[0]
    reached = reached_by(edges, [start], lambda name, form: True)
    kept = {'from': lambda name, form: form % 3, 'nested': lambda name, form: form < 3 or form == PACKAGE,
            'depth': lambda name, form: name == start, 'bom': lambda name, form: not marked(name)}
    lost = {kind: len(reached - reached_by(edges, [start], follow)) for kind, follow in kept.items()}
    lost['packed'] = sum(form % 3 == 2 and '.' in name for one in reached for name, form in edges[one].items()
                         if form != PACKAGE)
    lost.update(dotted=sum('.' in one for one in reached - {start}), package=len(reached & set(inits)),
                base=int('.' in start and len(reached) > 1))
    base = where.resolve()
    return {(base / (name.replace('.', '/') + '.py')).as_posix() for name in reached}, edges, lost, start


def touched(path, text='x\n'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return path.resolve().as_posix()


def helpers(draw, folder):
    edges = {}
    for name in ('h0', 'h1', 'h2', 'h3'):
        edges[name] = {other: next(draw) % 6 for other in ('h0', 'h1', 'h2', 'h3')
                       if other != name and next(draw) % 3 == 0}
        lines = [import_line(form, other) for other, form in sorted(edges[name].items())]
        touched(folder / (name + '.py'), '\n'.join(lines + ['import json', 'from missing import y']) + '\n')
    return edges


def script(draw, path, edges):
    imports = [name for name in sorted(edges) if next(draw) % 2] or ['h0']
    touched(path, '\n'.join([import_line(next(draw) % 6, name) for name in imports] + ['import os']) + '\n')
    reached = reached_by(dict(edges, **{path.stem: {}}), imports, lambda name, form: True)
    return {(path.parent / (name + '.py')).resolve().as_posix() for name in reached}


def drawn_arg(draw, where, number, cwd, wanted, counts, forced=None):
    pick = next(draw) % PICKS if forced is None else forced
    count = {1: 'cwd', 2: 'out', 3: 'unset', 6: 'lists', 8: 'inner', 10: 'cycle'}.get(pick)
    if count and (pick != 1 or cwd):
        counts[count] = counts.get(count, 0) + 1
    if pick == 0:
        wanted.add(touched(where / 'tools' / ('s%d.py' % number)))
        wanted.update(script(draw, where / 'tools' / ('s%d.py' % number), counts['edges']))
        return ['{here}/s%d.py' % number]
    if pick == 1 and cwd:
        wanted.add(touched(where / 'sub' / ('s%d.txt' % number)))
        return ['s%d.txt' % number]
    if pick == 1:
        wanted.add(touched(where / 'tools' / ('r%d.py' % number)))
        return ['tools/r%d.py' % number]
    if pick == 2:
        touched(where / 'out' / ('made%d.bin' % number))
        return ['{out_dir}/made%d.bin' % number]
    if pick == 3:
        touched(where / 'tools' / ('u%d.py' % number))
        return ['{gone}/../tools/u%d.py' % number]
    if pick == 4:
        return ['{here}/missing%d.py' % number]
    if pick == 5:
        return ['-O3', '-o', '{output}']
    if pick == 6:
        wanted.add(touched(where / 'tools' / ('l%d.py' % number)))
        return ['{many}']
    if pick == 7:
        wanted.add(touched(where / 'tools' / 'alias.py'))
        return ['{alias}']
    if pick == 8:
        return ['{bad}']
    if pick == 9:
        return ['{many:,}']
    return ['{loop}']


def scripts(draw, where):
    shutil.rmtree(where, ignore_errors=True)
    wanted, counts, steps = set(), {}, []
    touched(where / 'tools' / 'prog.py')
    counts['edges'] = helpers(draw, where / 'tools')
    numbers = iter(range(1000))
    for cwd in (False, True):
        run = ['{here}/prog.py']
        for pick in range(PICKS):
            run += drawn_arg(draw, where, next(numbers), cwd, wanted, counts, pick)
        steps.append(dict({'run': run}, **({'cwd': 'sub'} if cwd else {})))
    for _ in range(1 + next(draw) % 3):
        cwd = next(draw) % 3 == 0
        run = ['{here}/prog.py']
        for _ in range(2 + next(draw) % 5):
            run += drawn_arg(draw, where, next(numbers), cwd, wanted, counts)
        steps.append(dict({'run': run}, **({'cwd': 'sub'} if cwd else {})))
    wanted.add(touched(where / 'tools' / 'first.py'))
    steps.append({'run': ['{gone}/prog.py', '{here}/first.py']})
    counts['program'] = 1
    # A list variable as the program: the items after its first one are arguments, so second.py is an input.
    wanted.add(touched(where / 'tools' / 'second.py'))
    steps.append({'run': ['{tool}']})
    counts['listed'] = 1
    many = ['{here}/%s' % Path(path).name for path in sorted(wanted) if Path(path).name.startswith('l')]

    mine = {'name': 'a', 'root': where.as_posix(), 'sources': [], 'plain': [], 'include': [], 'objects': [], 'link': [],
            'archives': [], 'output': str(where / 'out' / 'a'), 'work': str(where / 'out' / 'a'),
            'here': (where / 'tools').as_posix(), 'gone': None, 'out_dir': (where / 'out').as_posix(), 'many': many,
            'alias': '{here}/alias.py', 'bad': '{gone}/../tools/alias.py', 'loop': '{loop}',
            'tool': ['{here}/prog.py', '{here}/second.py']}
    unlinked = touched(where / 'tools' / 'unlinked.py', 'import h0\n')
    kind = {'steps': steps, 'unlinked': [{'run': ['{here}/prog.py', '{here}/unlinked.py']}]}
    helper = {name for name in counts['edges']}
    counts['scripts'] = len({one for one in wanted if Path(one).stem not in helper})
    counts['script-imports'] = len({one for one in wanted if Path(one).stem in helper})
    alone = dict(mine, link=[(where / 'out' / 'nolib.a').as_posix()])
    source = touched(where / 'tools' / 'source.py', 'import h1\n')
    sourced = script_reach(counts['edges'], source, 'h1')
    counts['sourced'] = len(sourced)
    made = touched(where / 'out' / 'gen.py', 'import outmod\n')
    touched(where / 'out' / 'outmod.py')
    counts['out-imports'] = 1
    given = ({'steps': [{'run': ['{here}/prog.py', '{sources}']}]},
             dict(mine, sources=['tools/source.py', 'out/gen.py']), sourced | {source, made})
    return {'steps': (kind, mine, wanted), 'unlinked': (kind, alone, script_reach(counts['edges'], unlinked, 'h0') |
                                                         {unlinked}), 'sourced': given}, counts


def script_reach(edges, path, start):
    reached = reached_by(edges, [start], lambda name, form: True)
    return {(Path(path).parent / (name + '.py')).as_posix() for name in reached}


@functools.cache
def compiled(text):
    head = text[:text.index('def ')]
    start, end = text.index('def imported_names(path):'), text.index('def own_modules():')
    return compile(head + text[start:end], 'build.py', 'exec')


def modules_of(text, where, start):
    space = {'__name__': 'built'}
    exec(compiled(text), space)
    base = where.resolve()
    path = base / (start.replace('.', '/') + '.py')
    return digests.gave(set(space['reached_modules'](path.as_posix(), base.as_posix())))


def steps_of(build, folder, kind, mine):
    spec = folder / 'a.json'
    if not spec.is_file():
        spec.write_text('{}', encoding='utf-8')
    values = {'root': str(folder), 'out': str(folder / 'out')}
    with contextlib.redirect_stdout(io.StringIO()):
        steps, _ = build.artifact_step(({}, kind, mine, spec), 0, {}, values, False, {})
    return digests.gave(steps[-1]['args'], folder=folder)


def folders(seeds, work):
    made = {'inputs': [], 'work': work}
    for seed in seeds:
        draw = drawn(seed)
        for round_ in range(ROUNDS):
            where = work / ('seed%d' % seed) / str(round_)
            made[seed, round_] = (where,) + tools(draw, where)
        made[seed] = (work / ('seed%d' % seed) / 'step',) + scripts(draw, work / ('seed%d' % seed) / 'step')
        home = work / ('seed%d' % seed)
        made['inputs'].append((seed, digests.bare(digests.plain([digests.files_of(home), made[seed][1]]), home)))
    return made


def stopped(error):
    return {'a stop by %s' % type(error).__name__}


def modules_faults(text, made, seed, reach):
    found = []
    for round_ in range(ROUNDS):
        where, wanted, edges, lost, start = made[seed, round_]
        for kind, count in lost.items():
            reach[kind] = reach.get(kind, 0) + count
        try:
            got = modules_of(text, where, start)
        except (Exception, SystemExit) as error:
            got = stopped(error)
        if got != wanted:
            found.append('the modules of %s: %s, not %s' % (edges, sorted(got), sorted(wanted)))
    return found


def step_faults(build, tool, own, made, seed, reach):
    folder, variants, counts = made[seed]
    for kind in KINDS[len(MODULES) + 1:]:
        reach[kind] = reach.get(kind, 0) + (1 if kind == 'unlinked' else counts.get(kind, 0))
    lines = []
    for name, (kind, mine, wanted) in variants.items():
        try:
            args = steps_of(build, folder, kind, mine)
        except (Exception, SystemExit) as error:
            lines.append('%s: the step stops: %s' % (name, sorted(stopped(error))[0]))
            continue
        kinds = {item['value']: item['kind'] for item in args}
        if kinds.get(tool) != 'file':
            lines.append('%s: build.py is an argument of the kind %s, not file' % (name, kinds.get(tool)))
        lines += ['%s: %s is no input of the step' % (name, Path(module).name) for module in sorted(own - {tool})
                  if kinds.get(module) != 'input']
        got = {value for value, one in kinds.items() if one == 'input'} - own
        if got != wanted:
            lines.append('%s: the inputs lack %s and add %s' % (name, sorted(Path(one).name for one in wanted - got),
                                                                 sorted(Path(one).name for one in got - wanted)))
    return lines


def checked(text, finder, made, seeds):
    reach, failed, faults = {}, 0, 0
    for seed in seeds:
        digests.at(seed)
        found = modules_faults(text, made, seed, reach)
        failed += 1 if found else 0
        for line in found:
            print('seed %d: the modules: %s' % (seed, line))
    try:
        build = finder.loaded('build', text)
        own, tool = set(build.own_modules()), finder.path('build').as_posix()
        reach['tools'] = len(own - {tool})
        for seed in seeds:
            digests.at(seed)
            lines = step_faults(build, tool, own, made, seed, reach)
            faults += len(lines)
            for line in lines:
                print('seed %d: the step of an artifact: %s' % (seed, line))
    except (Exception, SystemExit) as error:
        faults += 1
        print('the step of an artifact: the step stops: %s: %s' % (type(error).__name__, error))
    for kind in KINDS:
        print('the reach of %s: %d' % (kind, reach.get(kind, 0)))
    print(digests.by_seed(seeds, made['inputs'], made['work']))
    print('the step of an artifact: %d faults' % faults)
    print('the modules: %d seeds, %d fail' % (len(seeds), failed))


def main():
    root, seeds_file, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    seeds = [int(one) for one in seeds_file.read_text(encoding='utf-8').split()]
    finder = toolset.Tools(root)
    finder.view('shared').UNSET['gone'] = '{gone} is unset'
    source = finder.text('build')
    made, said = folders(seeds, work / 'tools'), {}
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        for cut in CUTS if mode == 'kept' else [mode] if mode in CUTS else []:
            if source.count(CUTS[cut][0]) != (2 if cut == 'top-only' else 1):
                print('the cut %s finds no text of build.py to change' % cut)
        if mode in CUTS:
            text = text.replace(*CUTS[mode])
        if text not in said:
            with contextlib.redirect_stdout(io.StringIO()) as kept:
                checked(text, finder, made, seeds)
            said[text] = kept.getvalue()
        print(said[text], end='')
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
