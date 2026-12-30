# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_uses asks the compiler of C#, since a name there does not tell its file.

unknown  The compiler stops at a name that nothing has.
"""
from building.build_setup import ready
from building.csharp.compile_groups import read_csharp


def file_uses(args, paths, known):
    found = {path: [] for path in paths}
    for answer in read_csharp(*ready(args)) if paths else []:
        for use in answer['uses']:
            if use['other'] in known and use['path'] in found:
                found[use['path']].append((use['other'],))
    return found


def unknown(args, paths):
    return []
