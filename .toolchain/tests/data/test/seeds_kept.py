# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    root, case, first = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    data, tool = root / '.toolchain' / 'tests' / 'data' / 'test', root / '.toolchain' / 'tools' / 'test.py'
    (case / 'tests' / 'cases').mkdir(parents=True, exist_ok=True)
    kept = []
    for name in (first, 'rule.toml'):
        shutil.copyfile(data / name, case / 'tests' / 'cases' / 'rule.toml')
        done = subprocess.run([sys.executable, str(tool), '--root', str(case), '--out', str(case / 'out'), '--seeds',
                               '2'], capture_output=True, text=True)
        kept += re.findall(r'the seeds of the run are in (\S+)', done.stdout + done.stderr)
    counts = [str(len(Path(path).read_text(encoding='utf-8').split())) for path in dict.fromkeys(kept)
              if Path(path).is_file()]
    print('kept: %s' % (' '.join(counts) or 'none'))


if __name__ == '__main__':
    main()
