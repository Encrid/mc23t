# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import io
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import fetch

case, name = Path(sys.argv[2]), sys.argv[3]
archive = case / 'sample.tar.gz'
with tarfile.open(archive, 'w:gz') as packed:
    member = tarfile.TarInfo(name)
    member.size = 1
    packed.addfile(member, io.BytesIO(b'x'))
(case / 'out').mkdir()
fetch.unpacked(archive, case / 'out')
print(sorted(path.name for path in (case / 'out').iterdir()))
