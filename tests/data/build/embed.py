# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys

at = sys.argv.index('--')
rest = sys.argv[at + 1:]
then = rest.index('++') if '++' in rest else len(rest)
build, show = rest[:then], rest[then + 1:]
if subprocess.run(build).returncode:
    sys.exit(1)
if show:
    sys.exit(subprocess.run(show).returncode)
sys.exit(0)
