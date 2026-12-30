# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""files gives the files of a project, as git sees them.

ours        The files that git tracks or does not ignore. Without git, it walks
            the folders. The tests, and what [check] ignore names, are left
            out, so no check reads them.
own_places  Stops if a pattern names no file of the tools. Else a check whose
            files moved would read nothing and pass.
of_unreal   The folders of Unreal, by the file that Unreal itself needs there.
            Unreal gives the names and the C++ below it, so the rules of our
            names and of C do not read them.
document    The page of a public header. Any other source file has a header.
"""
import hashlib
import os
import re
import subprocess
from pathlib import Path

from core.folders import HERE
from core.git import repository
from core.report import die
from core.settings import LOCAL, config_of

LICENSE = 'license'
IGNORED = {}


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


def of_unreal(paths):
    return tuple(path.rpartition('/')[0] + '/' for path in paths if path.endswith(('.uplugin', '.uproject')))


def document(path):
    return 'docs/%s.md' % path.partition('/')[2] if re.fullmatch(r'include/.+\.(?:h|hpp)', path) else None


def ours(root, left_out=('tests/',)):
    if repository(root):
        found = subprocess.run(['git', 'ls-files', '-z', '-co', '--exclude-standard'], cwd=root, capture_output=True,
                               encoding='utf-8').stdout.split('\0')
    else:
        found = []
        for folder, subfolders, names in os.walk(root):
            subfolders[:] = [name for name in subfolders
                             if name != '__pycache__' and not (name == 'build' and Path(folder) == root)]
            found += [(Path(folder) / name).relative_to(root).as_posix() for name in names
                      if not name.endswith(LOCAL)]
    skipped = tuple(left_out) + ignored(root)
    return [path for path in found if path and not path.startswith(skipped) and (root / path).is_file()]


def ignored(root):
    if root not in IGNORED:
        folders = config_of(root).get('check', {}).get('ignore', [])
        IGNORED[root] = tuple(folder.rstrip('/') + '/' for folder in folders)
    return IGNORED[root]
