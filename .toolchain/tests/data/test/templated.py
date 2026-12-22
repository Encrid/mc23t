# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys
from pathlib import Path


def main():
    root, case = Path(sys.argv[1]), Path(sys.argv[2])
    text = (root / '.toolchain' / 'project.toml').read_text(encoding='utf-8')
    (case / '.toolchain').mkdir(parents=True, exist_ok=True)
    (case / '.toolchain' / 'project.toml').write_text(text.replace('name = ""', 'name = "templated"', 1),
                                                      encoding='utf-8', newline='\n')
    tool = root / '.toolchain' / 'tools' / 'test.py'
    sys.exit(subprocess.run([sys.executable, str(tool), '--root', str(case), '--out', str(case / 'out')]).returncode)


if __name__ == '__main__':
    main()
