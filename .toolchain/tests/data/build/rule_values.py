# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import argparse
import os
import re
import sys
import types
from pathlib import Path

from rule_base import FREE, ZIG, drawn, early, forced_lines, pick, report, stopped, tried
from rule_front import toolchain_of

import digests

RULE = 'the values'
S = 'shared'
B = 'build'
CUTS = {'no-debug-folder': (S, "('-debug' if args.debug else '')", "''"),
        'no-toolchain': (S, "'toolchain': (HERE / '.toolchain').as_posix()",
                            "'toolchain': (args.root / '.toolchain').as_posix()"),
        'no-sanitize-folder': (S, "('-sanitize' if getattr(args, 'sanitize', False) else '')", "''"),
        'no-debug-values': (S, "        values.update(config.get('debug', {}))", '        pass'),
        'no-set': (S, '        values[name] = value', '        pass'),
        'jobs-floor': (S, 'return max(1, min(most, os.cpu_count() or 1, most if free is None else free // each))',
                       'return min(most, os.cpu_count() or 1, most if free is None else free // each)'),
        'jobs-free': (S, 'most if free is None else free // each', 'most'),
        'jobs-memory': (S, 'isinstance(each, int) and not isinstance(each, bool) and each > 0', 'True'),
        'cache-whole': (B, 'os.path.abspath(path)', 'str(path)'),
        'cache-disk': (B, 'os.path.abspath(path)', 'str(path.resolve())'),
        'sdk-host': (S, "if platform.system() != 'Darwin':", 'if False:'),
        'sdk-start': (S, "    except OSError:\n        return None, 'xcrun did not start'",
                      "    except ValueError:\n        return None, 'xcrun did not start'"),
        'sdk-path': (S, 'if done.returncode == 0 and path else', 'if path else'),
        'no-variable-check': (S, "        if m.group(1) not in values:\n            die('no variable",
                              "        if False:\n            die('no variable"),
        'no-config': (S, '    for name, path in matched:', '    for name, path in matched[:2]:'),
        'no-unset': (S, '            die(UNSET[m.group(1)])', "            return ''"),
        'no-splice': (S, 'if whole and whole.group(2) is None and isinstance(', 'if False and isinstance('),
        'no-list-check': (S, '        if m.group(2) is None:', '        if False:'),
        'no-recurse': (S, 'return expand(str(value), values)', 'return str(value)'),
        'no-subfolders': (S, "sorted(where.rglob('*.toml'))", "sorted(where.glob('*.toml'))"),
        'no-list-join': (S, 'and all(isinstance(item, dict) for item in into[key] + value):', 'and False:'),
        'no-clash': (S, '        elif key in into:', '        elif False:'),
        'no-local': (S, '        if path != where / LOCAL:\n            die(', '        if False:\n            die('),
        'no-targets': (S, '    if names is None:', '    if False:'),
        'no-unknown-target': (S, "        if name not in whole['targets']:", '        if False:'),
        'no-twice-target': (S, '        if names.count(name) > 1:', '        if False:'),
        'tag-form': (S, 'TAG.fullmatch(args.tag)', 'TAG.match(args.tag)'),
        'tag-part': (S, '        args.part = (args.part or []) + [tag.group(1)]', '        pass'),
        'no-defaults': (B, '[dict(defaults, **module) for module in', '[dict(module) for module in'),
        'no-variants': (B, "found += [row] + [dict(row, **variant) for variant in row.get('variants', [])]",
                        'found += [row]'),
        'path-folder': (B, "(artifact.get('folder'), artifact['name'])", "(artifact['name'],)"),
        'path-name': (B, ".upper().replace('-', '_')", '.upper()')}
PARTS = {'no-variable-check': 'expand', 'no-config': 'config', 'no-debug-folder': 'values', 'no-toolchain': 'values',
         'no-debug-values': 'values', 'no-sanitize-folder': 'values', 'no-set': 'values',
         'jobs-floor': 'jobs', 'jobs-free': 'jobs', 'jobs-memory': 'jobs', 'cache-whole': 'cache',
         'cache-disk': 'cache',
         'sdk-host': 'sdk', 'sdk-start': 'sdk', 'sdk-path': 'sdk', 'no-unset': 'expand', 'no-splice': 'expand',
         'no-list-check': 'expand', 'no-recurse': 'expand', 'no-subfolders': 'config', 'no-list-join': 'config',
         'no-clash': 'config', 'no-local': 'config', 'no-targets': 'config', 'no-unknown-target': 'config',
         'no-twice-target': 'config', 'tag-form': 'tag', 'tag-part': 'tag', 'no-defaults': 'path',
         'no-variants': 'path', 'path-folder': 'path', 'path-name': 'path'}
FORCED = {'debug': ('values', 3), 'sanitize': ('values', 4), 'out-given': ('values', 1), 'out-default': ('values', 2),
          'set': ('values', 1), 'jobs-1': ('jobs', 11), 'jobs-free': ('jobs', 19), 'jobs-most': ('jobs', 1),
          'memory-bad': ('jobs', 2), 'cache-home': ('cache', 1),
          'cache-given': ('cache', 2), 'cache-dots': ('cache', 3), 'sdk-linux': ('sdk', 1), 'sdk-path': ('sdk', 23),
          'sdk-empty': ('sdk', 17),
          'sdk-failed': ('sdk', 19), 'sdk-gone': ('sdk', 21), 'splice': ('expand', 9), 'joined': ('expand', 4),
          'list-in-text': ('expand', 25), 'no-variable': ('expand', 1), 'unset': ('expand', 2),
          'nested': ('expand', 6), 'config-sub': ('config', 2), 'config-list': ('config', 2),
          'config-clash': ('config', 1), 'toolchain-clash': ('config', 6), 'local': ('config', 3),
          'no-targets': ('config', 70), 'unknown-target': ('config', 5), 'twice-target': ('config', 38),
          'config-valid': ('config', 2), 'tag-project': ('tag', 8), 'tag-part': ('tag', 1), 'tag-bad': ('tag', 1000),
          'module-default': ('path', 1), 'variant': ('path', 2), 'path-folder': ('path', 3), 'path-dash': ('path', 3)}
KINDS = ('debug', 'sanitize', 'out-given', 'out-default', 'set', 'jobs-1', 'jobs-free', 'jobs-most',
         'memory-bad', 'cache-home', 'cache-given', 'cache-dots', 'sdk-linux', 'sdk-path', 'sdk-empty',
         'sdk-failed', 'sdk-gone', 'splice', 'joined', 'list-in-text', 'no-variable', 'unset', 'nested',
         'config-sub', 'config-list', 'config-clash', 'toolchain-clash', 'local', 'no-targets', 'unknown-target',
         'twice-target', 'config-valid', 'tag-project', 'tag-part', 'tag-bad', 'module-default', 'variant',
         'path-folder', 'path-dash')


def fail(kinds, got, want, what):
    return ([] if got == want else ['%s gives %r, not %r' % (what, got, want)]), kinds


def values_case(shared, draw, here):
    config = toolchain_of(here)
    config['variables']['word'] = 'one'
    config['debug']['word'] = 'debugged'
    target = pick(draw, sorted(config['targets']))
    debug, sanitize = next(draw) % 2 == 0, next(draw) % 4 == 0
    out = pick(draw, [None, here / 'build' / 'elsewhere'])
    sets = pick(draw, [[], ['word=set']])
    digests.seen(target, debug, sanitize, str(out), sets)
    args = argparse.Namespace(root=here / 'p', out=out, debug=debug, sanitize=sanitize, set=sets)
    stop, got, _ = stopped(shared.variables, config, args, target, ZIG)
    folder = (out or here / 'p' / 'build').resolve()
    sub = target + ('-debug' if debug else '') + ('-sanitize' if sanitize else '')
    word = 'set' if sets else ('debugged' if debug else 'one')
    want = (None, folder.as_posix(), (folder / sub).as_posix(), (folder / sub / 'scratch').as_posix(),
            (here / '.toolchain').as_posix(), word, config['targets'][target]['triple'],
            config['debug']['optimize'] if debug else config['variables']['optimize'])
    keys = ('build', 'dist', 'out', 'toolchain', 'word', 'triple', 'optimize')
    have = (stop,) + tuple((got or {}).get(key) for key in keys)
    kinds = {'debug' if debug else 'out-default' if out is None else 'out-given'}
    kinds |= {'sanitize'} if sanitize else set()
    return fail(kinds | ({'set'} if sets else set()), have, want, 'variables of %s %r' % (target, vars(args)))


JOB_MEMORY = [0]


def job_memory_of(here):
    text = (here / '.toolchain' / 'docs' / 'toolchain.toml.md').read_text(encoding='utf-8')
    return int(re.search(r'\| `job_memory` \|[^|]*The default is ([0-9]+)', text).group(1))


def jobs_case(shared, draw):
    most, free = 1 + next(draw) % 16, pick(draw, [None, 0, 1 << 30, 3 << 30, 3 << 30, 64 << 30])
    memory = pick(draw, [None, None, 1 << 30, 0, -1, 'x', True])
    digests.seen(most, free, memory)
    config = {'build': {} if memory is None else {'job_memory': memory}}
    shared.free_memory = lambda: free
    stop, got, _ = stopped(shared.jobs_of, config, most)
    shared.free_memory = lambda: FREE
    each, cpu = JOB_MEMORY[0] if memory is None else memory, os.cpu_count() or 1
    if not (isinstance(each, int) and not isinstance(each, bool) and each > 0):
        return fail({'memory-bad'}, stop, 'build.py: [build] job_memory is a count of bytes above 0', 'jobs_of')
    share = most if free is None else free // each
    want = max(1, min(most, cpu, share))
    kind = 'jobs-1' if share < 1 else ('jobs-free' if share < most else 'jobs-most')
    return fail({kind}, (stop, got), (None, want), 'jobs_of(%d) with %r free and %r each' % (most, free, memory))


def cache_case(build, draw, here):
    cache = pick(draw, ['build/zig-cache', 'build/c%d' % (next(draw) % 9), 'build/x/../c%d' % (next(draw) % 9)])
    given = pick(draw, [None, None, here / 'g', here / 'g' / '..' / 'h'])
    digests.seen(cache, str(given))
    real, asked = os.path.realpath, []

    def realpath(path, **more):
        asked.append(str(path))
        return real(path, **more)
    os.path.realpath = realpath
    try:
        stop, got, _ = stopped(build.caches_of, {'build': {'cache': cache}}, given)
    finally:
        os.path.realpath = real
    places = {'ZIG_GLOBAL_CACHE_DIR': given or here / cache / 'global', 'ZIG_LOCAL_CACHE_DIR': here / cache / 'local'}
    kinds = {'cache-given' if given else 'cache-home'}
    kinds |= {'cache-dots'} if any('..' in Path(place).parts for place in places.values()) else set()
    if stop is not None or not isinstance(got, dict) or set(got) != set(places):
        return ['caches_of %r %s gives %r and %r' % (cache, given, stop, got)], kinds
    disk = ['caches_of %r %s reads the disk for %s' % (cache, given, path) for path in asked]
    return disk + ['caches_of %r %s gives %s for %s, not the whole path %s' % (cache, given, got[name], name, whole)
                   for name, whole in ((name, os.path.abspath(place)) for name, place in places.items())
                   if got[name] != whole], kinds


def sdk_case(shared, draw, here):
    host, how = pick(draw, ['Linux', 'Darwin', 'Darwin']), pick(draw, ['path', 'empty', 'failed', 'gone'])
    digests.seen(host, how)

    def xcrun(argv, **_):
        if how == 'gone':
            raise FileNotFoundError(argv[0])
        return types.SimpleNamespace(returncode=1 if how == 'failed' else 0,
                                     stdout='' if how == 'empty' else '/fake/MacOSX.sdk\n')
    old = shared.platform, shared.subprocess
    shared.platform = types.SimpleNamespace(system=lambda: host, machine=old[0].machine)
    shared.subprocess = types.SimpleNamespace(run=xcrun)
    shared.macos_sdk = shared.REAL['macos_sdk']
    try:
        config = toolchain_of(here)
        args = argparse.Namespace(root=here, out=here / 'build', debug=False, sanitize=False, set=[])
        stop, got, _ = stopped(lambda: shared.expand('{macos_sdk}', shared.variables(config, args, 'x86_64-linux-gnu',
                                                                                     ZIG)))
    finally:
        shared.platform, shared.subprocess = old
        shared.macos_sdk = lambda: (None, 'this host is not a Mac')
    why = {'empty': 'xcrun gave no path', 'failed': 'xcrun gave no path', 'gone': 'xcrun did not start'}.get(how)
    why = 'this host is not a Mac' if host == 'Linux' else why
    refused = ('build.py: {macos_sdk} needs a macOS host with xcrun: %s' % why, None)
    want = (None, '/fake/MacOSX.sdk') if why is None else refused
    kind = 'sdk-linux' if host == 'Linux' else 'sdk-' + how
    return fail({kind}, (stop, got), want, 'the SDK on %s, %s' % (host, how))


VALUES = {'a': 'x', 'b': '{a}y', 'l': ['p', '{a}'], 'n': None}


def model_expand(text):
    out, at = '', 0
    while '{' in text[at:]:
        start = text.index('{', at)
        end = text.index('}', start)
        name, _, sep = text[start + 1:end].partition(':')
        out += text[at:start]
        if name not in VALUES:
            raise LookupError('no variable {%s} for %s' % (name, text))
        value = VALUES[name]
        if value is None:
            raise LookupError('the unset n')
        if isinstance(value, list) and ':' not in text[start + 1:end]:
            raise LookupError('{%s} is a list inside a text: write {%s:<separator>}' % (name, name))
        out += sep.join(model_expand(item) for item in value) if isinstance(value, list) else model_expand(value)
        at = end + 1
    return out + text[at:]


def expand_case(shared, draw):
    items = [pick(draw, ['{a}', 'pre{b}', '{l}', '{l:,}', 'x{l}', '{zz}', '{n}', 'plain', '{b}{a}'])
             for _ in range(1 + next(draw) % 3)]
    digests.seen(items)
    shared.UNSET['n'] = 'the unset n'
    stop, got, _ = stopped(shared.expanded, items, VALUES)
    want, kinds = [], set()
    try:
        for item in items:
            kinds |= {'splice'} if item == '{l}' else {'joined'} if item == '{l:,}' else set()
            kinds |= {'nested'} if item not in ('{l}', '{l:,}') and 'b' in item else set()
            want += [model_expand(one) for one in VALUES['l']] if item == '{l}' else [model_expand(item)]
        want = (None, want)
    except LookupError as error:
        text = str(error)
        kinds = {'unset'} if text == 'the unset n' else {'no-variable'} if text.startswith('no') else {'list-in-text'}
        want = ('build.py: ' + text, None)
    return fail(kinds, (stop, got), want, 'expanded(%r)' % items)


FILES = ('project.toml', 'config/more/word.toml', 'config/one.toml', 'config/two.toml')


def toml_of(keys, names, targets=None):
    text = '[project]\nname = "p"\n' if targets is not None else ''
    text += 'targets = [%s]\n' % ', '.join('"%s"' % name for name in targets) if targets else ''
    text += '[variables]\n' + ''.join('%s = "%s"\n' % (key, key) for key in keys) if keys else ''
    return text + ''.join('[[artifact]]\nname = "%s"\n' % name for name in names)


def config_files(draw):
    targets = pick(draw, [['x86_64-linux-gnu'], ['x86_64-linux-gnu', 'aarch64-macos'], None, ['nowhere'],
                          ['aarch64-macos', 'aarch64-macos'], ['x86_64-linux-gnu']])
    files = {}
    for name in FILES:
        if name == 'project.toml' or next(draw) % 2:
            keys = [key for key in ('w1', 'w2', 'w3', 'language') if next(draw) % 5 == 0]
            names = ['%s_%d' % (Path(name).stem, n) for n in range(next(draw) % 3)]
            files[name] = (keys, names)
    local = next(draw) % 8 == 0
    return targets, files, local


def config_model(targets, files, local, toolchain):
    if local:
        return 'build.py: .toolchain/config/x.local.toml: only .toolchain/config/toolchain.local.toml holds the ' \
               'settings of one machine', {'local'}
    first, names = {key: 'toolchain.toml' for key in toolchain['variables']}, []
    for name in FILES:
        keys, more = files.get(name, ([], []))
        for key in keys:
            if key in first:
                return 'build.py: %s states variables.%s, and %s states it too' % (name, key, first[key]), {
                    'toolchain-clash' if first[key] == 'toolchain.toml' else 'config-clash'}
            first[key] = name
        names += more
    if targets is None:
        said = 'build.py: .toolchain/project.toml: write the targets of the project in [project] targets'
        return said, {'no-targets'}
    for name in targets:
        if name not in toolchain['targets']:
            return 'build.py: [project] targets: %s is not a target of the toolchain' % name, {'unknown-target'}
        if targets.count(name) > 1:
            return 'build.py: [project] targets: %s comes 2 times' % name, {'twice-target'}
    kinds = {'config-valid'} | ({'config-sub'} if 'config/more/word.toml' in files else set())
    kinds |= {'config-list'} if sum(1 for _, more in files.values() if more) > 1 else set()
    return ({key: key for key in first if first[key] != 'toolchain.toml'}, names, sorted(set(targets))), kinds


def config_case(shared, draw, here, folder, toolchain):
    targets, files, local = config_files(draw)
    digests.seen(targets, files, local)
    for name, (keys, names) in files.items():
        path = folder / '.toolchain' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(toml_of(keys, names, targets if name == 'project.toml' else None), encoding='utf-8')
    if local:
        (folder / '.toolchain' / 'config').mkdir(parents=True, exist_ok=True)
        (folder / '.toolchain' / 'config' / 'x.local.toml').write_text('', encoding='utf-8')
    want, kinds = config_model(targets, files, local, toolchain)
    stop, got, _ = stopped(shared.config_of, folder)
    if stop or isinstance(want, str):
        return fail(kinds, stop, want, 'config_of %r' % files)
    own = {key: value for key, value in got['variables'].items() if key not in toolchain['variables']}
    have = (own, [row['name'] for row in got.get('artifact', [])], sorted(got['targets']))
    return fail(kinds, have, want, 'config_of %r' % files)


def tag_case(shared, draw):
    tag = pick(draw, ['v1.2.3', 'alpha-v0.1.0', 'a_b-v10.0.7', 'alpha-0.1.0', 'v1.2', 'Alpha-v1.0.0', 'v1.2.3x',
                      'x-v1.2.3.4'])
    parts = pick(draw, [[], ['beta']])
    digests.seen(tag, parts)
    head, _, tail = tag.rpartition('-')
    numbers = tail[1:].split('.')
    good = tail.startswith('v') and len(numbers) == 3 and all(n.isascii() and n.isdigit() for n in numbers) and all(
        char in 'abcdefghijklmnopqrstuvwxyz0123456789_' for char in head)
    old = sys.argv
    sys.argv = ['build.py', '--tag', tag] + [word for part in parts for word in ('--part', part)]
    try:
        stop, got, _ = stopped(shared.arguments)
    finally:
        sys.argv = old
    if not good:
        want = 'build.py: the tag %s is not v<major>.<minor>.<patch> or <part>-v<major>.<minor>.<patch>' % tag
        return fail({'tag-bad'}, stop, want, 'the tag %s' % tag)
    want = (parts + [head]) if head else (parts or None)
    return fail({'tag-part' if head else 'tag-project'}, (stop, got and got.part), (None, want), 'the tag %s' % tag)


def path_case(build, draw):
    rows = []
    for n in range(1 + next(draw) % 4):
        row = {'name': pick(draw, ['lib', 'far-lib', 'a-b-c']) + str(n), 'kind': pick(draw, ['library', 'program']),
               'path': next(draw) % 3 != 0}
        row.update({'folder': pick(draw, ['side', 'a/b'])} if next(draw) % 2 else {})
        rows.append(row)
    variants = [{'name': 'v%d' % n} for n in range(next(draw) % 2)]
    defaults = {'kind': 'library', 'path': True, 'folder': 'mods'}
    config = {'module': defaults, 'modules': [{'name': 'm-one', 'variants': variants}], 'artifact': rows}
    digests.seen(config)
    stop, got, _ = stopped(build.path_defines, config)
    whole = [dict(defaults, name='m-one', variants=variants)] + [dict(defaults, **one) for one in variants] + rows
    want = ['BUILT_DIR="{out}/built"', 'BUILT_SUFFIX="{library}"']
    want += ['%s_PATH="{out}/%s{library}"' % (one['name'].upper().replace('-', '_'),
                                               '/'.join(filter(None, (one.get('folder'), one['name']))))
             for one in whole if one['kind'] == 'library' and one['path']]
    kinds = {'module-default'} | ({'variant'} if variants else set())
    libraries = [one for one in rows if one['kind'] == 'library' and one['path']]
    kinds |= {'path-folder'} if any(one.get('folder') for one in libraries) else set()
    kinds |= {'path-dash'} if any('-' in one['name'] for one in libraries) else set()
    return fail(kinds, (stop, got), (None, want), 'path_defines of %r' % config)


def cases(shared, build, here, work, toolchain):
    return {'values': lambda draw, n: values_case(shared, draw, here), 'jobs': lambda draw, n: jobs_case(shared, draw),
            'cache': lambda draw, n: cache_case(build, draw, here),
            'sdk': lambda draw, n: sdk_case(shared, draw, here), 'expand': lambda draw, n: expand_case(shared, draw),
            'config': lambda draw, n: config_case(shared, draw, here, work / n, toolchain),
            'tag': lambda draw, n: tag_case(shared, draw), 'path': lambda draw, n: path_case(build, draw)}


def checked(shared, build, seeds, work, mode):
    here = Path(sys.argv[1]).resolve()
    JOB_MEMORY[0] = job_memory_of(here)
    every, faults, reach, count = cases(shared, build, here, work, toolchain_of(here)), {}, {}, 0
    every = {name: case for name, case in every.items() if PARTS.get(mode, name) == name}
    forced = {kind: place for kind, place in FORCED.items() if place[0] in every}
    lines, kinds_of = forced_lines(every, forced), [kind for kind in KINDS if kind in forced]
    stop = early(RULE, mode, lines, kinds_of, len(forced))
    if stop:
        return stop
    given = []
    digests.fresh()
    for seed in seeds:
        draw = drawn(seed)
        for _ in range(6):
            count += 1
            for name, case in every.items():
                found, kinds = tried(case, draw, 'c%d' % count)
                faults.setdefault(seed, []).extend(found)
                for kind in kinds:
                    reach[kind] = reach.get(kind, 0) + 1
        given.append(digests.taken(work.resolve()))
    return report(RULE, seeds, faults, lines, reach, kinds_of, len(forced), given)
