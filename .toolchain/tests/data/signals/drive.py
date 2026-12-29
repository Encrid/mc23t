# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import toolset

signals = toolset.Tools(Path(__file__).resolve().parents[4]).view('signals')

path = Path(__file__).resolve().parent / sys.argv[1]
for case in tomllib.loads(path.read_text(encoding='utf-8'))['case']:
    signals.allowed(case, path.name)
    print('allowed: %s' % case['name'])
