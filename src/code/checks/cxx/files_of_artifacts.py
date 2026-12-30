# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""files_of_artifacts checks that a tree shows the code of each file of C++. It
also checks that no header gives a C++ library to the rest of the project.

compiled_of     The sources that a compile step reads, and those that a build
                of others compiles, for each target.
unread          The files with code that no tree holds. That is a fault, unless
                a source of another target reaches the file: the check on that
                target reads it. A build of others gives no tree, and the check
                says so. cxx_style reads such a file.
library_headers  A header with a type that the library marks is the exception
                that the guide states.
"""
from pathlib import Path

from building.build_setup import prepared
from building.cxx.library_forms import uses_library
from building.project_parts import artifacts
from building.step_inputs import planned
from checks.cxx.bases_of_others import base_names, stands_at
from checks.cxx.cxx_style import headers_of_c, read_all
from core.c.includes import includers
from core.file_classes import CODE, taken
from core.languages import HEADERS
from core.variables import expanded
from syntax.c.c_source import Source


def compiled_of(args, config):
    read, built = set(), set()
    for args.target in config['targets']:
        chosen, values = prepared(args)
        for artifact in artifacts(chosen):
            kind, mine = planned(chosen, values, artifact)
            (read if 'each' in kind else built).update(mine['sources'])
    return read, built


def unread(args, config, paths, seen):
    root = Path(args.root)
    missing = sorted(path for path in set(paths) - seen
                     if Source(path, (root / path).read_text(encoding='utf-8')).code.strip())
    if not missing:
        return []
    read, built = compiled_of(args, config)
    reached = includers(root, paths, HEADERS)
    alone = [path for path in missing if not read & {path, *reached.get(path, ())}]
    others = [path for path in alone if built & {path, *reached.get(path, ())}]
    if others:
        print('a build of others compiles %d files, so no tree shows them and only cxx_style reads them' % len(others))
    return [(path, 0, 'X2', 'no source of an artifact reads this file, so no tree shows its code')
            for path in alone if path not in others]


def library_marked(root, paths):
    facts, sources = read_all(root, paths, None, headers_of_c(root))
    return {src.path for src in sources for one in src.records
            if base_names(one) and stands_at(src, one.first, one.begun, facts.macros)[0]}


def library_headers(config, values, paths):
    root = Path(values['root'])
    headers = [path for path in taken(root, (CODE,), ('c', 'cxx')) if path.endswith(HEADERS)]
    folders = {tuple(expanded(artifact.get('include', []), planned(config, values, artifact)[1]))
               for artifact in artifacts(config)}
    found = [path for path in headers if any(uses_library(values, [path], one) for one in folders)]
    held = library_marked(root, paths) if found else ()
    return [(path, 0, 'H1', 'this header includes C++ of others: only a header of C gives functions to the project')
            for path in found if path not in held]
