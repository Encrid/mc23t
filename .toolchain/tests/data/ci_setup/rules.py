# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import functools
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
POOL = ('alpha', 'beta', 'gamma', 'delta', 'echo')
CPUS = {'linux': ('x86_64', 'aarch64'), 'darwin': ('arm64',), 'windows': ('AMD64', 'ARM64')}
WORDS = ('zulu', 'alfa', 'mike', 'kilo', 'tango', 'bravo')
CUTS = {'no-sort': ('ci_setup.py', 'named = sorted(value for', 'named = list(value for'),
        'no-update': ('ci_setup.py', "return ['sudo apt-get update', ", 'return ['),
        'no-empty': ('ci_setup.py', 'if not named:', 'if False:'),
        'no-shared': ('ci_setup.py', 'if folder not in seen:', 'if True:'),
        'no-strip': ('ci_setup.py', "parts = ['--strip-components=%d' % depths[0]] if members and depths[0] else []",
                     'parts = []'),
        'no-whole': ('ci_setup.py', 'if members and depths[0] else []', 'if members else []'),
        'plain-windows': ('ci_setup.py', "if system == 'windows':\n        return ['/c/",
                          "if False:\n        return ['/c/"),
        'windows-everywhere': ('ci_setup.py', "if system == 'windows':\n        return ['/c/",
                               "if True:\n        return ['/c/"),
        'first-cpu': ('ci_setup.py', "table.get('values', {}).get(cpu, {})",
                      "table.get('values', {}).get(next(iter(table.get('values', {})), cpu), {})"),
        'commands-first': ('ci_setup.py', "return lines + [expand(command, values) for command in "
                           "table.get('commands', [])]", "return [expand(command, values) for command in "
                           "table.get('commands', [])] + lines"),
        'sorted-needs': ('ci_setup.py', 'for name in needs:\n        lines +=',
                         'for name in sorted(needs):\n        lines +='),
        'no-loose': ('ci_setup.py', 'if loose:', 'if False:'),
        'no-declared': ('ci_setup.py', 'if need not in declared:', 'if False:'),
        'no-depths': ('ci_setup.py', 'if len(depths) > 1:', 'if False:'),
        'no-machine': ('ci_setup.py', "or die('no machine runs the target %s' % target)", "or ['Linux', 'x86_64']"),
        'no-key': ('ci_setup.py', 'if key not in archive:', 'if False:'),
        'no-identifier': ('ci_setup.py', 'if not folder.isidentifier():', 'if False:'),
        'no-placeholder': ('shared.py', "die('no variable {%s} for %s' % (m.group(1), text))", "return ''")}
REFUSALS = ('undeclared', 'loose', 'depths', 'machine', 'key', 'identifier', 'placeholder')


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def archive(draw, name, number):
    url = 'https://example.test/%s%d%s.%s' % (name, number, pick(draw, ('-{part}', '')), pick(draw, ('7z', 'tgz')))
    made = {'url': url, 'sha256': pick(draw, ('{digest}', 'ab%d' % number))}
    if next(draw) % 2:
        made['file'] = '%s%d%s.bin' % (name, number, pick(draw, ('-{part}', '')))
    if next(draw) % 2:
        made['into'] = pick(draw, (name, name + '_x'))
    depth, count = next(draw) % 3, next(draw) % 3
    folders = ['d%d' % index for index in range(depth)]
    if count:
        made['members'] = ['/'.join(folders + ['m%d%s.dll' % (index, pick(draw, ('{part}', '')))])
                           for index in range(count)]
    return made


def table(draw, name, system):
    made = {}
    if system in ('linux', 'darwin') and next(draw) % 3:
        key = 'packages' if system == 'linux' else 'brews'
        names = sorted(sorted({pick(draw, WORDS) for _ in range(1 + next(draw) % 3)}), key=lambda _: next(draw))
        made[key] = [word + ('=%d.%d-1' % (next(draw) % 9, next(draw) % 9) if system == 'linux' else '')
                     for word in names]
    made['values'] = {cpu: {'part': '%s%d' % (cpu.lower(), next(draw) % 99), 'digest': 'f%d' % (next(draw) % 999)}
                      for cpu in CPUS[system]}
    made['archive'] = [archive(draw, name, number) for number in range(next(draw) % 3)]
    made['commands'] = ['echo "%s {part} %d" >> "$GITHUB_PATH"' % (name, number) for number in range(next(draw) % 3)]
    return made


def project(draw, targets):
    names = [name for name in POOL if next(draw) % 2] or [pick(draw, POOL)]
    declared = {name: {system: table(draw, name, system) for system in CPUS if next(draw) % 3} for name in names}
    needs = sorted([name for name in names if next(draw) % 3], key=lambda _: next(draw))
    return declared, needs, pick(draw, sorted(targets))


def filled(text, values):
    for key, value in values.items():
        text = text.replace('{%s}' % key, value)
    return text


def unpacked(folder, file, members, system):
    depth = members[0].count('/') if members else 0
    tail = ''.join(' ' + part for part in (['--strip-components=%d' % depth] if depth else []) + members)
    if system == 'windows':
        return ['/c/Windows/System32/tar.exe -xf "$(cygpath -w "$%s/%s")" -C "$(cygpath -w "$%s")"%s'
                % (folder, file, folder, tail)]
    return ['tar -xf "$%s/%s" -C "$%s"%s' % (folder, file, folder, tail)]


def need_wanted(name, held, system, cpu, kinds):
    values, lines, seen = held.get('values', {}).get(cpu, {}), [], []
    for one in held.get('archive', []):
        folder = one.get('into', name)
        kinds.add('shared' if folder in seen else 'windows' if system == 'windows' else 'plain')
        if folder not in seen:
            seen.append(folder)
            lines += (['%s="$(cygpath -u "$RUNNER_TEMP")/%s"' % (folder, folder)] if system == 'windows'
                      else ['%s="$RUNNER_TEMP/%s"' % (folder, folder)]) + ['mkdir -p "$%s"' % folder]
        url = filled(one['url'], values)
        file = filled(one.get('file', url.rsplit('/', 1)[-1]), values)
        members = [filled(member, values) for member in one.get('members', [])]
        kinds |= {'strip'} if members and members[0].count('/') else {'whole'} if members else set()
        lines += ['curl -fsSL -o "$%s/%s" %s' % (folder, file, url),
                  'echo "%s  $%s/%s" | sha256sum -c' % (filled(one['sha256'], values), folder, file)]
        lines += unpacked(folder, file, members, system)
    commands = [filled(command, values) for command in held.get('commands', [])]
    kinds |= {'mixed'} if lines and commands else set()
    kinds |= {'cpu-row'} if (lines or commands) and cpu != CPUS[system][0] else set()
    return lines + commands


def wanted(declared, needs, runs_on, kinds):
    system, cpu = runs_on[0].lower(), runs_on[1]
    lines, key = [], {'linux': 'packages', 'darwin': 'brews'}.get(system)
    named = sorted(value for name in needs for value in declared[name].get(system, {}).get(key, []))
    if named:
        kinds.add('apt' if system == 'linux' else 'brew')
        lines += (['sudo apt-get update', 'sudo apt-get install -y ' + ' '.join(named)] if system == 'linux'
                  else ['brew install ' + ' '.join(named)])
    elif key and needs:
        kinds.add('no-packages')
    giving = []
    for name in needs:
        more = need_wanted(name, declared[name].get(system, {}), system, cpu, kinds)
        giving += [name] if more else []
        lines += more
    kinds |= {'order'} if giving != sorted(giving) else set()
    kinds |= {'empty'} if not lines else set()
    return lines


def ran(space, call, settings, target):
    out = io.TextIOWrapper(io.BytesIO(), encoding='utf-8') if call == 'main' else io.StringIO()
    err, old = io.StringIO(), (sys.argv, sys.stdout, sys.stderr)
    space['config_of'] = lambda root, every=False: settings
    sys.argv = ['ci_setup.py', '--target', target]
    sys.stdout, sys.stderr, status, lines = out, err, 0, []
    try:
        lines = space['main']() if call == 'main' else space['commands'](
            settings['ci']['needs'], settings['targets'][target]['runs_on'], settings)
    except SystemExit as stop:
        status = stop.code if isinstance(stop.code, int) else 1
        err.write('' if isinstance(stop.code, int) or stop.code is None else str(stop.code))
    except Exception as error:
        status = 'a stop by %s: %s' % (type(error).__name__, error)
    finally:
        sys.argv, sys.stdout, sys.stderr = old
    said = out.getvalue() if call != 'main' else out.flush() or out.buffer.getvalue().decode('utf-8')
    if not isinstance(status, str):
        digests.gave((status, lines or said, err.getvalue()))
    return status, lines or said, err.getvalue()


def settings_of(declared, needs, rows, listed):
    return {'targets': {name: rows[name] for name in listed}, 'ci': {'needs': needs}, 'need': declared}


def commands_input(draw, rows, targets):
    declared, needs, target = project(draw, targets)
    kinds = set()
    want = wanted(declared, needs, targets[target], kinds)
    return 'the commands', kinds, ('commands', settings_of(declared, needs, rows, sorted(targets)), target), want


def commands_fault(got, want, status, err, settings, target):
    got = got if isinstance(got, list) else []
    if status == 0 and got == want:
        return None
    at = next(index for index, pair in enumerate(zip(got + [None], want + [None])) if pair[0] != pair[1])
    return '%s needs %s: status %s%s, line %d is %r, not %r' % (
        target, settings['ci']['needs'], status, ' ' + err if err else '', at + 1, (got + [None])[at],
        (want + [None])[at])


def triggered(kind, draw, declared, needs, targets, target):
    held = declared.setdefault('alpha', {})
    needs[:] = [name for name in needs if name != 'alpha'] + ['alpha']
    if kind == 'undeclared':
        needs.append('sound')
        return target, '[ci] needs: sound is not a need: %s' % ' '.join(sorted(declared))
    if kind == 'machine':
        target = pick(draw, ('nowhere', target))
        return target, 'no machine runs the target %s' % target
    if kind == 'loose':
        target = pick(draw, [name for name in sorted(targets) if targets[name][0] == 'Linux'])
        held.setdefault('linux', {}).setdefault('packages', []).append('zz')
        return target, 'the package zz of apt has no version: write zz=<version>'
    system = targets[target][0].lower()
    place = held.setdefault(system, {'values': {cpu: {'part': cpu} for cpu in CPUS[system]}})
    if kind == 'depths':
        place.setdefault('archive', []).append({'url': 'https://example.test/a.7z', 'sha256': 'aa', 'into': 'deep',
                                                'members': ['top.dll', 'd/m.dll']})
        return target, 'the members of the archive into deep drop different counts of folders'
    if kind == 'key':
        gone = pick(draw, ('url', 'sha256'))
        place.setdefault('archive', []).append({key: value for key, value in (
            ('url', 'https://example.test/a.7z'), ('sha256', 'aa'), ('into', 'keyed')) if key != gone})
        return target, 'an archive into keyed has no %s' % gone
    if kind == 'identifier':
        bad = pick(draw, ('a-b', '1x', 'a b'))
        place.setdefault('archive', []).append({'url': 'https://example.test/a.7z', 'sha256': 'aa', 'into': bad})
        return target, 'the archive into %s is not a name of a shell variable' % bad
    place.setdefault('commands', []).append('run {lost}')
    return target, 'no variable {lost} for run {lost}'


def refusals_input(draw, rows, targets, number):
    kind = REFUSALS[number % len(REFUSALS)]
    declared, needs, target = project(draw, targets)
    target, text = triggered(kind, draw, declared, needs, targets, target)
    listed = sorted(targets)
    if kind == 'machine' and target != 'nowhere':
        listed.remove(target)
    call = 'main' if kind in ('undeclared', 'machine') else 'commands'
    return 'the refusals', {kind}, (call, settings_of(declared, needs, rows, listed), target), text


def refusals_fault(out, text, status, err, settings, target):
    if status not in (0, None) and not out and err == 'ci_setup.py: ' + text:
        return None
    return '%s needs %s: status %s, the output %r and the error %r, not %r' % (
        target, settings['ci']['needs'], status, out, err, text)


def inputs(seeds, rows, targets):
    made, reach = [], {}
    for seed in seeds:
        draw = drawn(seed)
        made += [(seed,) + commands_input(draw, rows, targets) for _ in range(16)]
        made += [(seed,) + refusals_input(draw, rows, targets, number) for number in range(len(REFUSALS))]
    for _, _, kinds, _, _ in made:
        for kind in kinds:
            reach[kind] = reach.get(kind, 0) + 1
    return made, reach


@functools.cache
def compiled(tools, mode):
    texts = {name: (tools / name).read_text(encoding='utf-8') for name in ('ci_setup.py', 'shared.py')}
    if mode in CUTS:
        name, old, new = CUTS[mode]
        if old not in texts[name]:
            print('the cut %s finds no text of %s to change' % (mode, name))
        texts[name] = texts[name].replace(old, new)
    shared = type(sys)('shared')
    shared.__file__ = str(tools / 'shared.py')
    exec(compile(texts['shared.py'], shared.__file__, 'exec'), shared.__dict__)
    sys.modules['shared'] = shared
    space = {'__name__': 'ci_setup', 'shared': shared}
    exec(compile(texts['ci_setup.py'], str(tools / 'ci_setup.py'), 'exec'), space)
    return space


def main():
    root, seeds = Path(sys.argv[1]), Path(sys.argv[2])
    seeds = [int(one) for one in seeds.read_text(encoding='utf-8').split()]
    tools = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools))
    kept = __import__('shared')
    rows = kept.config_of(root, True)['targets']
    made, reach = inputs(seeds, rows, {name: row['runs_on'] for name, row in rows.items()})
    answers = {}
    for number, line in enumerate(sys.stdin, 1):
        mode = line.strip()
        if mode not in answers:
            held = io.TextIOWrapper(io.BytesIO(), encoding='utf-8')
            with contextlib.redirect_stdout(held):
                answer(compiled(tools, mode), made, reach, seeds)
            held.flush()
            answers[mode] = held.buffer.getvalue().decode('utf-8')
        print('row %d:' % number)
        sys.stdout.write(answers[mode])
        print('row %d done' % number, flush=True)


def answer(space, made, reach, seeds):
    judges = {'the commands': commands_fault, 'the refusals': refusals_fault}
    kept, sys.modules['shared'] = sys.modules['shared'], space['shared']
    failed = {rule: set() for rule in judges}
    for seed, rule, _, (call, settings, target), want in made:
        digests.at(seed)
        status, out, err = ran(space, call, settings, target)
        fault = judges[rule](out, want, status, err, settings, target)
        if fault:
            failed[rule].add(seed)
            print('seed %d: %s: %s' % (seed, rule, fault))
    sys.modules['shared'] = kept
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))
    print(digests.by_seed(seeds, [(one[0], one[1], one[3]) for one in made]))
    for rule, seeds_failed in failed.items():
        print('%s: %d seeds, %d fail' % (rule, len(seeds), len(seeds_failed)))


if __name__ == '__main__':
    guard.guarded()
    main()
