# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys
from pathlib import Path


def main():
    root, project, out, more = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), sys.argv[4:]
    done = subprocess.run([sys.executable, str(root / '.toolchain' / 'tools' / 'test.py'), '--root', project, '--out',
                           str(out)] + more, capture_output=True, text=True)
    lines = [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]
    print('the build ended with %d: %s' % (done.returncode, lines[-1] if lines else 'no line'))
    for run in ('fail', 'branches', 'leaks'):
        held = [path for path in (out / run / 'tree').rglob('*') if path.is_file()]
        print('the %s tree: %s' % (run, 'there' if held else 'missing'))
    sys.exit(done.returncode)


if __name__ == '__main__':
    main()
