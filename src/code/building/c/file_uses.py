# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_uses reads the includes of C.

included_by  A header is looked for beside the file first. If it can be 1 of
             several files, the use names all of them.
"""
import re
from pathlib import Path

INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*"([^"\n]+)"', re.M)


def included_by(root, path, known):
    found, folder = [], path.rpartition('/')[0]
    for name in INCLUDE.findall((root / path).read_text(encoding='utf-8')):
        beside = '/'.join(filter(None, (folder, name)))
        mine = (beside,) if beside in known else tuple(sorted(one for one in known if one.endswith('/' + name)))
        found += [mine] if mine else []
    return found


def file_uses(args, paths, known):
    return {path: included_by(Path(args.root), path, known) for path in paths}
