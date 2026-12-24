# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import json
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests

MASK = (1 << 64) - 1
ZIG = 'Z:/zig/zig'
FREE = 6 << 30


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def module(name, path, text):
    made = types.ModuleType(name)
    made.__file__ = str(path)
    exec(compile(text, str(path), 'exec'), made.__dict__)
    return made


def loaded(tools, cut):
    texts = {name: (tools / (name + '.py')).read_text(encoding='utf-8') for name in ('shared', 'build')}
    found = True
    if cut:
        tool, old, new = cut
        found = texts[tool].count(old) == 1
        texts[tool] = texts[tool].replace(old, new)
    for name in ('shared', 'dependencies', 'fetch'):
        __import__(name)
    old_shared = sys.modules['shared']
    shared = module('shared', tools / 'shared.py', texts['shared'])
    sys.modules['shared'] = shared
    try:
        build = module('build', tools / 'build.py', texts['build'])
    finally:
        sys.modules['shared'] = old_shared
    shared.REAL = {'macos_sdk': shared.macos_sdk, 'free_memory': shared.free_memory, 'local': shared.local}
    shared.macos_sdk = lambda: (None, 'this host is not a Mac')
    shared.local = lambda root=None: None
    shared.free_memory = lambda: FREE
    return shared, build, found


def stopped(call, *args):
    out, old = io.StringIO(), sys.argv
    sys.argv = ['build.py'] + list(sys.argv[1:])
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            value = call(*args)
        digests.gave((value, out.getvalue()))
        return None, value, out.getvalue()
    except SystemExit as stop:
        digests.gave((str(stop.code), out.getvalue()))
        return str(stop.code), None, out.getvalue()
    except Exception as error:
        return 'a stop by %s: %s' % (type(error).__name__, error), None, out.getvalue()
    finally:
        sys.argv = old


class Zig:
    def __init__(self, real):
        self.real, self.calls = real, []

    def run(self, argv, root, env=None):
        graph = None
        if len(argv) > 1 and argv[1] == 'build':
            prefix = Path(argv[argv.index('--prefix') + 1])
            graph = json.loads(Path(argv[-1].split('=', 1)[1]).read_text(encoding='utf-8'))
            for step in graph['steps']:
                if 'install' in step:
                    place = prefix / step['install']
                    place.parent.mkdir(parents=True, exist_ok=True)
                    place.write_bytes(made_bytes(step['install']))
        self.calls.append((list(argv), env, graph))


def made_bytes(install):
    return ('made %s\n' % install.removeprefix('stage/')).encode('utf-8')


def ran_main(build, argv):
    old = sys.argv
    sys.argv = ['build.py'] + argv
    try:
        return stopped(build.main)
    finally:
        sys.argv = old


def report(rule, seeds, faults, forced, reach, kinds, count, given=()):
    lines = [digests.line_of(given)] if given else []
    for seed in seeds:
        lines += ['seed %d: %s: %s' % (seed, rule, fault) for fault in faults.get(seed, [])]
    lines += ['the forced inputs of %s: %s' % (rule, fault) for fault in forced]
    lines += ['the reach of %s: %d' % (kind, reach.get(kind, 0)) for kind in kinds]
    failed = len({line.split(': ', 1)[0] for line in forced})
    lines.append('the forced inputs of %s: %d, %d fail' % (rule, count, failed))
    lines.append('%s: %d seeds, %d fail' % (rule, len(seeds), sum(1 for seed in seeds if faults.get(seed))))
    return [line.encode('ascii', 'backslashreplace').decode() for line in lines]


def early(rule, mode, forced, kinds, count):
    return report(rule, [], {}, forced, {}, kinds, count) if mode != 'kept' and forced else None


def forced_lines(every, forced):
    lines, places = [], {}
    for kind, place in sorted(forced.items()):
        places.setdefault(place, []).append(kind)
    for (name, seed), kinds in places.items():
        found, got = tried(every[name], drawn(seed), 'f%d_%s' % (seed, name))
        found += ['it gives %s, not %s' % (sorted(got), kind) for kind in kinds if kind not in got]
        lines += ['seed %d of %s: %s' % (seed, name, fault) for fault in found]
    return lines


def tried(case, draw, name):
    try:
        return case(draw, name)
    except Exception as error:
        return ['%s: a stop by %s: %s' % (name, type(error).__name__, error)], set()
