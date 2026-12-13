# Copyright (C) 2026 Enkrid
#
# Under the GNU Affero General Public License, version 3 only: see license.
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import layout

root, kind, more = Path(sys.argv[2]), sys.argv[3], sys.argv[4:]
paths = set(layout.NEEDED) - (set(layout.SWITCHED['cla']) if kind in ('without', 'none') else set())
paths |= {'.toolchain/tools/check.py'} | set(more)
check = {'files': 'files = ["plugin.json"]', 'folders': 'folders = ["content"]', 'without': 'without = ["cla"]'}
(root / '.toolchain').mkdir(parents=True)
(root / '.toolchain' / 'project.toml').write_text(
    '[project]\ntargets = ["x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-macos", "x86_64-macos", '
    '"x86_64-windows-gnu", "aarch64-windows-gnu"]\n\n[check]\n%s\n' % check.get(kind, ''), encoding='utf-8')
found = sorted(layout.faults(root, paths))
print('\n'.join(found) or 'no fault')
sys.exit(1 if found else 0)
