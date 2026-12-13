# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import fetch
import shared

case, stamp = Path(sys.argv[2]).resolve(), sys.argv[3]
zig = shared.config_of(shared.HERE)['zig']
if stamp != 'pinned':
    zig = dict(zig, folder=(case / 'zig').as_posix())
    (case / 'zig' / 'bin').mkdir(parents=True)
    (case / 'zig' / 'bin' / 'zig.exe').write_bytes(b'')
    (case / 'zig' / 'bin' / 'zig').write_bytes(b'')
    if stamp == 'other':
        (case / 'zig' / 'fetched.txt').write_text('0' * 64, encoding='utf-8')
print('found' if fetch.zig_found(zig) else 'not found')
