# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import digests
import guard
import rules

# A check that takes its files by a pattern must stop when the files of the tools moved away from the pattern.

TESTS, TOOLS = '.toolchain/tests/', '.toolchain/tools/'
CASES, SETTINGS, RUNTIME = TESTS + 'cases/one.toml', TESTS + 'settings.toml', '.toolchain/runtime/one.c'
ALONE = ('project.py', '.toolchain/graph.zig', '.toolchain/project.toml')
FILES = {CASES: '', SETTINGS: '', RUNTIME: '', TOOLS + 'reasons.py': '"""One."""\n', TOOLS + 'one.py': '"""One."""\n',
         'project.py': '', '.toolchain/graph.zig': ''}
REAL = ('.toolchain/project.toml', '.toolchain/toolchain.toml', '.toolchain/header.txt')
# The files that each check cannot do without. The folder of the tools is a pattern, so it is lost with its last file.
NEEDS = {'python_style': (TOOLS,), 'content': (CASES,), 'environment': (RUNTIME, TOOLS, CASES),
         'scope': (RUNTIME, TOOLS, *ALONE), 'reasons': (TOOLS, SETTINGS), 'test': (CASES,)}
PLACES = (CASES, SETTINGS, RUNTIME, TOOLS, *ALONE, TESTS, None)
SAYS = ' names no file of the toolchain, so nothing checks it'
SHARED = TOOLS + 'shared.py'
CUTS = {'no-python-style': (TOOLS + 'python_style.py', '    shared.own_places(root, PLACES[1:])\n', ''),
        'no-content': (TOOLS + 'content.py', "    shared.own_places(root, ['.toolchain/tests/cases/**/*.toml'])\n", ''),
        'no-environment': (TOOLS + 'environment.py', '[*RUNTIME, *TOOLS, OWN_CASES[0], OWN_CASES[2]]', '[]'),
        'no-scope': (TOOLS + 'scope.py', "[*(top + '**/*' for top in BUILT[1:]), *FILES]", '[]'),
        'no-reasons': (TOOLS + 'reasons.py', '    own_places(args.root, [TOOL, OWN])\n', ''),
        'no-test': (TOOLS + 'test.py', "[folder + '/**/*.toml'] * folder", "[] * folder"),
        'each-root': (SHARED, '    if HERE != Path(root).resolve():\n        return\n', ''),
        'each-copy': (SHARED, " and (not pattern.startswith(tests) or held(tests + '**/*')):", ':'),
        'any-file': (SHARED, "any('__pycache__' not in path.split('/') for path in files(root, [pattern]))", 'bool(files(root, [pattern]))')}
rules.CUTS = CUTS


def scene(draw, number):
    # Each seed tries each check with each place.
    return {'check': sorted(NEEDS)[number // len(PLACES)], 'lost': PLACES[number % len(PLACES)], 'own': next(draw) % 4 > 0,
            'left': next(draw) % 2 == 0}


def tools_of(root, finder, mode, here):
    # The tools read HERE when they load, so each folder of the tools has modules of its own. No tree is a repository.
    rules.loaded(root, finder, mode)
    shared = __import__('shared')
    shared.HERE, shared.repository = here, lambda root: False
    return {name: __import__(name) for name in ('shared', *NEEDS)}


def answered(root, tools, base, one):
    here = base if one['own'] else base.parent / 'other'
    rules.written(here, {name: (root / name).read_bytes() for name in REAL if name != one['lost']})
    rules.written(base, {name: (root / name).read_bytes() for name in REAL if name != one['lost']})
    if one['own']:
        (base / TESTS).mkdir(parents=True, exist_ok=True)
    if one['lost'] == TESTS:
        shutil.rmtree(base / TESTS, ignore_errors=True)
    if one['left'] and one['lost'] in (TESTS, TOOLS):
        # Python leaves this folder when the files move away.
        rules.written(base, {one['lost'] + '__pycache__/one.pyc': ''})
    module = tools[one['check']]
    if one['check'] == 'test':
        return module.groups_of(tools['shared'].config_of(base), {'root': str(base)}, TESTS + 'cases')
    changed = base.parent / 'changed.txt'
    changed.write_text('', encoding='utf-8')
    sys.argv = [one['check'] + '.py', '--root', str(base)] + ['--changed', str(changed), '--into', 'dev'] * (one['check'] == 'scope')
    return module.main()


def output():
    # A tool sets the encoding of its output when it loads, and a StringIO cannot do that.
    return io.TextIOWrapper(io.BytesIO(), encoding='utf-8', newline='', write_through=True)


def judged(root, loaded, base, one):
    rules.written(base, {name: text for name, text in FILES.items() if not one['lost'] or not name.startswith(one['lost'])})
    out = output()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        verdict, said = rules.stopped(answered, root, loaded[one['own']], base, one)
    shutil.rmtree(base)
    if verdict == 'crashes':
        return ['%s stops by %s' % (one['check'], said)]
    refuses, must = SAYS in str(said), one['own'] and one['lost'] in NEEDS[one['check']]
    return [] if refuses == must else ['%s %s, and it must %s: %s' % (
        one['check'], 'refuses' if refuses else 'does not refuse', 'refuse' if must else 'not refuse', said)]


def kinds_of(one):
    left = ['a folder with only __pycache__'] * (one['own'] and one['left'] and one['lost'] in (TESTS, TOOLS))
    if one['own'] and one['lost'] in NEEDS[one['check']]:
        return left + ['a lost place of ' + one['check']]
    return left + ['a project with other tools'] * (not one['own']) + ['a copy with no tests'] * (one['own'] and one['lost'] == TESTS)


def run_mode(root, finder, made, work, mode):
    reach, failed, seeds = {}, set(), list(dict.fromkeys(seed for seed, *_ in made))
    loaded = {own: tools_of(root, finder, mode, work / ('one' if own else 'other')) for own in (True, False)}
    for seed, _, one in made:
        digests.at(seed)
        rules.counted(reach, kinds_of(one))
        for fault in judged(root, loaded, work / 'one', one):
            failed.add(seed)
            print('seed %d: %s, in %s' % (seed, fault, one))
        if failed and mode in CUTS:
            break
    print(digests.by_seed(seeds, made, work))
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))
    print('the places: %d seeds, %d fail' % (len(seeds), len(failed)))


def main():
    root, work = Path(sys.argv[1]), Path(sys.argv[3]).resolve()
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, made = rules.Tools(root / '.toolchain' / 'tools'), []
    sys.meta_path.insert(0, finder)
    for seed in seeds:
        draw = rules.drawn(seed)
        made += [(seed, number, scene(draw, number)) for number in range(len(NEEDS) * len(PLACES))]
    told = {}
    for number, line in enumerate(sys.stdin, 1):
        mode, name, out = line.strip(), sys.argv[0], output()
        if mode not in told:
            with contextlib.redirect_stdout(out):
                run_mode(root, finder, made, work, mode)
            told[mode], sys.argv[0] = out.buffer.getvalue().decode(), name
        print('row %d:\n%srow %d done' % (number, told[mode], number), flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
