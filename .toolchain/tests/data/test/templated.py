# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
import subprocess
import sys
import tomllib
from pathlib import Path


def main():
    root, case = Path(sys.argv[1]), Path(sys.argv[2])
    text = (root / '.toolchain' / 'project.toml').read_text(encoding='utf-8')
    every = tomllib.loads((root / '.toolchain' / 'toolchain.toml').read_text(encoding='utf-8'))['targets']
    text, count = re.subn(r'(?m)^targets = .*$', 'targets = [%s]' % ', '.join('"%s"' % name for name in every), text,
                          count=1)
    if count != 1:
        sys.exit('templated.py: the project.toml of the template has no targets line')
    (case / '.toolchain').mkdir(parents=True, exist_ok=True)
    (case / '.toolchain' / 'project.toml').write_text(text.replace('name = ""', 'name = "templated"', 1),
                                                      encoding='utf-8', newline='\n')
    tool = root / '.toolchain' / 'tools' / 'test.py'
    sys.exit(subprocess.run([sys.executable, str(tool), '--root', str(case), '--out', str(case / 'out')]).returncode)


if __name__ == '__main__':
    main()
