# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
import os
import subprocess
import sys
from pathlib import Path


def stamps(out, times):
    return {path.as_posix(): ((path.stat().st_mtime_ns,) if times else ()) + (
        path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest()[:12])
            for path in (out / 'fail').glob('**/failed*')
            if path.is_file() and path.suffix in ('', '.exe') and 'tree' not in path.parts}


def moved(out):
    for path in stamps(out, False):
        done = Path(path).stat()
        os.utime(path, ns=(done.st_atime_ns, done.st_mtime_ns + 2 * 10 ** 9))


def told(before, after, lines):
    for path in sorted(set(before) | set(after)):
        if before.get(path) != after.get(path):
            print('changed: %s: %s, then %s' % (path, before.get(path), after.get(path)))
    if before != after:
        for line in lines:
            print('the run said: %s' % line)


def main():
    root, project, out, picked = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), sys.argv[4:]

    def ran(*more):
        done = subprocess.run([sys.executable, str(root / '.toolchain' / 'tools' / 'test.py'), '--root', project,
                               '--out', str(out)] + list(more), capture_output=True, text=True)
        return done.returncode, [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]

    print(ran('--build', *picked)[1][-1])
    before = {False: stamps(out, False)}
    print('the fail tree after --build: %s' % ('there' if before[False] else 'missing'))
    moved(out)
    before[True] = stamps(out, True)
    status, lines = ran(*picked)
    print('the run ended with %d: %s' % (status, lines[-1] if lines else 'no line'))
    for number, line in enumerate(sys.stdin, 1):
        times = line.strip() == 'times'
        after = stamps(out, times)
        print('row %d:' % number)
        told(before[times], after, lines)
        print('the run %s the fail tree' % ('kept' if before[times] and after == before[times] else 'built' if after
                                            else 'has no'))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    main()
