# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys
from pathlib import Path

VALUE = ('/*\n** SPDX-FileCopyrightText: 2026 Enkrid\n**\n** SPDX-License-Identifier: AGPL-3.0-only\n*/\n'
         '#define VALUE 2\n')


def main():
    mode, project, kept = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    at, then = sys.argv.index('--'), sys.argv.index('++')
    build, show = sys.argv[at + 1:then], sys.argv[then + 1:]
    if subprocess.run(build).returncode:
        sys.exit(1)
    before = kept.stat().st_mtime_ns, kept.read_bytes()
    if mode == 'changed':
        (project / 'src' / 'value.h').write_text(VALUE, encoding='utf-8', newline='\n')
        (project / 'data' / 'word.txt').write_text('two\n', encoding='utf-8', newline='\n')
    if subprocess.run(build).returncode:
        sys.exit(1)
    print('kept is %s' % ('kept' if (kept.stat().st_mtime_ns, kept.read_bytes()) == before else 'built again'))
    sys.exit(subprocess.run(show).returncode)


if __name__ == '__main__':
    main()
