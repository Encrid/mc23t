# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import guard

CUTS = {'refused': ('build.ready(args, not args.built)', 'build.ready(args, True)'),
        'no-trees': ('build.made(needed_only(config, values, uses) if uses else config, values, rewrite.tree(values, run))',
                     '[(\'failed\', [Path(\'failed\')])]'),
        'trees-refused': ("build.ready(args, not getattr(args, 'built', False))", 'build.ready(args, True)')}
WRITES = {'fail': 'failed', 'branches': 'probed', 'leaks': 'counted'}


def stood_in(space, name, told):
    def write(_, values, *more):
        told.append('the tree %s of %s' % (name, values['target']))
        return [], []
    setattr(space[name], WRITES[name], write)


def cut_run(tools, mode, argv):
    path = tools / 'test.py'
    text = path.read_text(encoding='utf-8')
    if mode in CUTS:
        old, new = CUTS[mode]
        if text.count(old) != 1:
            print('the cut %s finds no text of test.py to change' % mode)
        text = text.replace(old, new)
    sys.path.insert(0, str(tools))
    sys.argv = [str(path)] + argv
    space, told = {'__name__': 'test', '__file__': str(path)}, []
    exec(compile(text, str(path), 'exec'), space)
    for name in WRITES:
        stood_in(space, name, told)

    def made(_, values, tree=None, tests=True):
        told.append('the build of %s%s' % ('the tree of ' if tree else '', values['target']))
        return [('failed', [Path('failed')])]
    space['build'].made = made
    space['rewrite'].settled = lambda values, run: None
    space['rewrite'].tree = lambda values, run: run
    space['main']()
    print(', '.join(told))


def main():
    if sys.argv[1] == 'run':
        return cut_run(Path(sys.argv[2]), sys.argv[3], sys.argv[4:])
    guard.guarded(sys.argv[3])
    root, project, out, picked = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), sys.argv[4:]
    tools = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(tools))
    import shared
    targets = shared.config_of(Path(project))['targets']
    home = shared.this_target(targets)
    for number, line in enumerate(sys.stdin, 1):
        mode, answers = line.strip(), set()
        ran = {target: subprocess.Popen([sys.executable, __file__, 'run', str(tools), mode, '--root', project, '--out',
                                         str(out / mode / target), '--target', target, '--build', '--branches',
                                         '--leaks'] + picked, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True) for target in sorted(set(targets) - {home})}
        for target, done in ran.items():
            lines = [one for one in done.communicate()[0].splitlines() if one.strip()]
            answers.add(('ended with %d: %s' % (done.returncode, ' / '.join(lines[-2:]))).replace(target, '<target>'))
        print('row %d:' % number)
        print('\n'.join(sorted(answers)))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    main()
