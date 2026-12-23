# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import functools
import io
import shutil
import sys
from pathlib import Path

MASK = (1 << 64) - 1
CUTS = {'no-from': ('if isinstance(node, ast.ImportFrom) and node.module]', 'if False]'),
        'no-depth': ("        waiting += [alias.name for node",
                     "        waiting += [] if found - {'build'} else [alias.name for node"),
        'text-tool': ("args = [arg('file', tool)", "args = [arg('text', tool)"),
        'no-inputs': ("args += [arg('input', module) for module in own_modules() if module != tool]", "args += []")}
STDLIB = ('os', 'sys', 'json', 'pathlib')


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def tools(draw, where):
    count = 3 + next(draw) % 5
    names = ['build'] + ['m%d' % index for index in range(1, count)]
    edges, kinds, froms = {name: set() for name in names}, set(), set()
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir(parents=True)
    for name in names:
        lines = []
        for other in names[1:]:
            if other != name and next(draw) % 3 == 0:
                form = next(draw) % 2
                lines.append('import %s' % other if form else 'from %s import x' % other)
                froms |= set() if form else {name}
                edges[name].add(other)
        lines += ['import %s' % STDLIB[next(draw) % len(STDLIB)], 'from missing_%s import y' % name]
        (where / (name + '.py')).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    reached, waiting = set(), ['build']
    while waiting:
        name = waiting.pop()
        if name not in reached:
            reached.add(name)
            waiting += sorted(edges[name])
    kinds |= {'from'} if froms & reached else set()
    kinds |= {'depth'} if any(edges[name] for name in reached - {'build'}) else set()
    base = where.resolve()
    return {(base / (name + '.py')).as_posix() for name in reached}, edges, kinds


@functools.cache
def compiled(text):
    head = text[:text.index('def ')]
    start = text.index('@functools.cache\ndef own_modules():')
    end = text.index('\ndef ', start + 30)
    return compile(head + text[start:end], 'build.py', 'exec')


def modules_of(text, where):
    space = {'__file__': str(where / 'build.py'), '__name__': 'built'}
    exec(compiled(text), space)
    return set(space['own_modules']())


def steps_of(build, folder):
    folder.mkdir(parents=True, exist_ok=True)
    spec = folder / 'a.json'
    spec.write_text('{}', encoding='utf-8')
    mine = {'name': 'a', 'sources': [], 'link': [], 'archives': [], 'output': str(folder / 'out' / 'a'),
            'work': str(folder / 'a')}
    values = {'root': str(folder), 'out': str(folder / 'out')}
    with contextlib.redirect_stdout(io.StringIO()):
        steps, _ = build.artifact_step(({}, {}, mine, spec), 0, {}, values, False)
    return steps[-1]['args']


def folders(seeds, work):
    made = {}
    for seed in seeds:
        draw = drawn(seed)
        for round_ in range(2):
            where = work / ('seed%d' % seed) / str(round_)
            made[seed, round_] = (where,) + tools(draw, where)
    return made


def checked(text, tools_folder, made, seeds):
    reach, failed, lines = {}, 0, []
    for seed in seeds:
        found = []
        for round_ in range(2):
            where, wanted, edges, kinds = made[seed, round_]
            for kind in kinds:
                reach[kind] = reach.get(kind, 0) + 1
            try:
                got = modules_of(text, where)
            except Exception as error:
                got = {'a stop by %s' % type(error).__name__}
            if got != wanted:
                found.append('the modules of %s: %s, not %s' % (dict((k, sorted(v)) for k, v in edges.items()),
                                                               sorted(got), sorted(wanted)))
        failed += 1 if found else 0
        for line in found:
            print('seed %d: the modules: %s' % (seed, line))
    space = {'__name__': 'build', '__file__': str(tools_folder / 'build.py')}
    try:
        exec(compile(text, str(tools_folder / 'build.py'), 'exec'), space)
        build = type(sys)('build')
        build.__dict__.update(space)
        args = steps_of(build, made['step'])
        own = set(space['own_modules']())
        tool = (tools_folder / 'build.py').resolve().as_posix()
        kinds = {item['value']: item['kind'] for item in args}
        if kinds.get(tool) != 'file':
            lines.append('build.py is an argument of the kind %s, not file' % kinds.get(tool))
        lines += ['%s is no input of the step' % Path(module).name for module in sorted(own - {tool})
                  if kinds.get(module) != 'input']
        reach['tools'] = len(own)
    except Exception as error:
        lines.append('the step stops: %s: %s' % (type(error).__name__, error))
    for line in lines:
        print('the step of an artifact: %s' % line)
    for kind in ('depth', 'from', 'tools'):
        print('the reach of %s: %d' % (kind, reach.get(kind, 0)))
    print('the step of an artifact: %d faults' % len(lines))
    print('the modules: %d seeds, %d fail' % (len(seeds), failed))


def main():
    root, seeds_file, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    seeds = [int(one) for one in seeds_file.read_text(encoding='utf-8').split()]
    tools_folder = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools_folder))
    __import__('shared')
    source = (tools_folder / 'build.py').read_text(encoding='utf-8')
    made = folders(seeds, work / 'tools')
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        if mode in CUTS:
            old, new = CUTS[mode]
            if old not in text:
                print('the cut %s finds no text of build.py to change' % mode)
            text = text.replace(old, new)
        made['step'] = work / ('row%d' % number)
        checked(text, tools_folder, made, seeds)
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    main()
