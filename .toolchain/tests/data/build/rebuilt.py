# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import subprocess
import sys
from pathlib import Path

at = sys.argv.index('--')
then = sys.argv.index('++') if '++' in sys.argv else len(sys.argv)
changed, text = sys.argv[1], sys.argv[2]
build, show = sys.argv[at + 1:then], sys.argv[then + 1:]
if subprocess.run(build).returncode:
    sys.exit(1)
if changed.startswith('$'):
    os.environ[changed[1:]] = text
elif changed != '-':
    Path(changed).write_text(text.replace('\\n', '\n'), encoding='utf-8')
if subprocess.run(build).returncode:
    sys.exit(1)
if show:
    sys.exit(subprocess.run(show).returncode)
