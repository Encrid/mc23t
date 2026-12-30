# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_uses asks the compiler of C#, since a name there does not tell its file.

unknown       The compiler stops at a name that nothing has.
library_uses  The files that use a library, also with a value whose type they
              do not write. A value of numbers is free: D19.
"""
from pathlib import Path

from building.build_setup import ready
from building.csharp.compile_groups import csharp_groups_of, read_csharp


def file_uses(args, paths, known):
    found = {path: [] for path in paths}
    for answer in read_csharp(*ready(args)) if paths else []:
        for use in answer['uses']:
            if use['other'] in known and use['path'] in found:
                found[use['path']].append((use['other'],))
    return found


def unknown(args, paths):
    return []


def library_uses(args, paths):
    config, values = ready(args)
    files = {Path(path).stem: path for group in csharp_groups_of(config, values) for path in group['references']}
    found = {path: set() for path in paths}
    for use in (use for answer in (read_csharp(config, values) if paths else []) for use in answer['outside']):
        found.get(use['path'], set()).add(files[use['other']])
    return found
