import subprocess
import sys
from pathlib import Path

FAIL_FAST = 0xC0000602


def built(root, out, project, target):
    done = subprocess.run([sys.executable, str(Path(root) / '.toolchain' / 'tools' / 'build.py'), '--root', project,
                           '--out', out, '--target', target], capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(done.stdout + done.stderr)
    return Path(out) / target


def stops(folder, exe, where, len_):
    done = subprocess.run([str(folder / ('smasher' + exe)), where, len_], capture_output=True, text=True)
    if done.returncode == 0 and 'returned' in done.stdout:
        return 'the %s returns' % where
    if exe and done.returncode & 0xFFFFFFFF != FAIL_FAST:
        return 'the %s ends with the status %#x' % (where, done.returncode & 0xFFFFFFFF)
    return 'the %s stops before it returns' % where


def guards(folder, exe, name):
    found = {subprocess.run([str(folder / (name + exe))], capture_output=True, text=True).stdout.strip()
             for _ in range(2)}
    return '2 runs of %s have %d guards' % (name, len(found))


def main():
    mode, root, out, target, project = sys.argv[1:6]
    folder = built(root, out, project, target)
    exe = '.exe' if 'windows' in target else ''
    if mode == 'guard':
        print(guards(folder, exe, sys.argv[6]))
    else:
        print('\n'.join(stops(folder, exe, where, sys.argv[6]) for where in ('program', 'library')))


if __name__ == '__main__':
    main()
