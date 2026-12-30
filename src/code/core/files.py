# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""files finds files by a pattern. file_classes tells which files a project has.

own_places  Stops if a pattern names no file of the tools. Else a tool whose
            files moved would read nothing and pass.
document    The page of a public header. Any other source file has a header.
"""
import hashlib
import re
from pathlib import Path

from core.folders import HERE
from core.report import die

LICENSE = 'license'


def files(root, patterns):
    found = [p.relative_to(root).as_posix() for pattern in patterns
             for p in sorted(root.glob(pattern)) if p.is_file()]
    return list(dict.fromkeys(found))


def own_places(root, patterns):
    for pattern in patterns if HERE == Path(root).resolve() else []:
        if not any('__pycache__' not in path.split('/') for path in files(root, [pattern])):
            die('%s names no file of the toolchain, so nothing checks it' % pattern)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def document(path):
    return 'docs/%s.md' % path.partition('/')[2] if re.fullmatch(r'include/.+\.(?:h|hpp)', path) else None
