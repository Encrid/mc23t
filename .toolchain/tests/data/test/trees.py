# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys
from pathlib import Path


def stamps(out):
    return {path.as_posix(): path.stat().st_mtime_ns for path in (out / 'fail').glob('**/failed*')
            if path.is_file() and path.suffix in ('', '.exe') and 'tree' not in path.parts}


def main():
    root, project, out, first, picked = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), sys.argv[4], sys.argv[5:]

    def ran(tool, *more):
        done = subprocess.run([sys.executable, str(root / '.toolchain' / 'tools' / tool), '--root', project, '--out',
                               str(out)] + list(more), capture_output=True, text=True)
        return done.returncode, [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]

    print((ran('test.py', '--build', *picked) if first == 'test' else ran('build.py'))[1][-1])
    before = stamps(out)
    print('the fail tree after --build: %s' % ('there' if before else 'missing'))
    status, lines = ran('test.py', *picked)
    print('the run ended with %d: %s' % (status, lines[-1] if lines else 'no line'))
    after = stamps(out)
    print('the run %s the fail tree' % ('kept' if before and after == before else 'built' if after else 'has no'))


if __name__ == '__main__':
    main()
