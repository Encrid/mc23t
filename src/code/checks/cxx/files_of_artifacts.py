# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""files_of_artifacts checks that no header gives a C++ library to the rest of
the project.

marked_types    The headers with a type that the library marks, and the names
                of these types.
library_headers  Such a header is a part of the adapter. Each other one of C++
                would give the library to the rest of the project.
"""
from pathlib import Path

from building.cxx.library_forms import uses_library
from building.project_parts import artifacts
from building.step_inputs import planned
from checks.cxx.adapter_classes import is_marked
from checks.cxx.cxx_style import headers_of_c, read_all
from core.file_classes import CODE, taken
from core.languages import HEADERS
from core.variables import expanded


def marked_types(root, paths):
    facts, sources = read_all(root, paths, None, headers_of_c(root))
    found = [(src.path, one.name) for src in sources for one in src.records if is_marked(src, one, facts)]
    return {path for path, _ in found}, {name for _, name in found}


def library_headers(config, values, paths):
    root = Path(values['root'])
    headers = [path for path in taken(root, (CODE,), ('c', 'cxx')) if path.endswith(HEADERS)]
    folders = {tuple(expanded(artifact.get('include', []), planned(config, values, artifact)[1]))
               for artifact in artifacts(config)}
    found = [path for path in headers if any(uses_library(values, [path], one) for one in folders)]
    held = marked_types(root, paths)[0] if found else ()
    return [(path, 0, 'H1', 'this header includes C++ of others: only a header of C gives functions to the project')
            for path in found if path not in held]
