# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""included_headers checks H1: which headers the C++ code includes.

The page has the list of the allowed ones. All other headers belong to the
project, or to a library that an artifact names.

ALLOWED       The headers of the library of C, and <new>. cxx_style tells which
              source can include that.
SYSTEM        A folder with 1 of these files has the headers of the system or
              of the library of C++. A build of others can name such a folder.
folders_named The folders of all artifacts. For a build of others, its commands
              have them.
"""
import re
from pathlib import Path

from building.build_setup import ready
from building.c.given_trees import INCLUDED, Given
from building.project_parts import artifacts
from building.step_inputs import planned
from core.arguments import arguments
from core.file_classes import CODE, TEST, none_of, taken
from core.report import report
from core.variables import expanded
from syntax.cxx.cxx_source import CxxSource

READS = ((CODE,), ('cxx',))
ALLOWED = {'new'} | {name + '.h' for name in '''assert ctype errno fenv float inttypes limits locale math signal stdarg
stdatomic stddef stdint stdio stdlib string time wchar wctype'''.split()}
INTRINSICS = re.compile(r'(?:[a-z]*mmintrin|x86intrin|arm_\w+|wasm_simd128)\.h')
SYSTEM = ('cstddef', 'stddef.h', 'stdio.h', 'windows.h', 'unistd.h')
INCLUDE = re.compile(r'\s*#\s*(?:include|import)\b\s*(?:([<"])([^>"]+)[>"])?')
UNLISTED = '%s:%d: H1 the header <%s> is not in the list of the guide, and no artifact names a folder that has it'
UNNAMED = '%s:%d: H1 an #include that names no file: write its name'


def folders_named(config, values):
    root, found = Path(values['root']), [(one, *planned(config, values, one)) for one in artifacts(config)]
    given = Given(values, [(one, mine) for one, kind, mine in found if 'each' not in kind],
                  taken(root, (CODE, TEST), ('c', 'cxx')))
    named = [folder for one, _, mine in found for folder in expanded(one.get('include', []), mine)]
    named += [folder for *_, command in given.rows for word, folder in zip(command.flags, command.flags[1:])
              if word in INCLUDED]
    folders = [root / folder for folder in dict.fromkeys(named)]
    return [folder for folder in folders if not any((folder / name).is_file() for name in SYSTEM)], given.faults


def refused_headers(root, path, folders):
    src = CxxSource(path, (root / path).read_text(encoding='utf-8'))
    for line, text in src.directives.items():
        match = INCLUDE.match(text)
        name = match and match.group(2)
        if match and not name:
            yield UNNAMED % (path, line)
        elif match and name not in ALLOWED and not INTRINSICS.fullmatch(name) and not any(
                (folder / name).is_file() for folder in [(root / path).parent, *folders]):
            yield UNLISTED % (path, line, name)


def main():
    args = arguments()
    paths = taken(args.root, *READS)
    if not paths:
        return report([], 0, absent=none_of(READS[1]))
    folders, faults = folders_named(*ready(args))
    return report(faults + [fault for path in paths for fault in refused_headers(args.root, path, folders)], len(paths))
