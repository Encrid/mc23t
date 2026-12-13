# Copyright (C) 2026 Enkrid
#
# Under the GNU Affero General Public License, version 3 only: see license.
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import fetch
import shared

case, stamp = Path(sys.argv[2]).resolve(), sys.argv[3]
zig = shared.config(shared.HERE)['zig']
if stamp != 'pinned':
    zig = dict(zig, folder=(case / 'zig').as_posix())
    (case / 'zig' / 'bin').mkdir(parents=True)
    (case / 'zig' / 'bin' / 'zig.exe').write_bytes(b'')
    (case / 'zig' / 'bin' / 'zig').write_bytes(b'')
    if stamp == 'other':
        (case / 'zig' / 'fetched.txt').write_text('0' * 64, encoding='utf-8')
print('found' if fetch.zig_found(zig) else 'not found')
