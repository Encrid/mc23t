# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""counting_code tells which files are the counting code of the tools.

test --branches and test --leaks add this code to a copy, and nothing can hand
an object to it. So its counts are static. Only the rule about static state
asks for it, and all other rules read these files as before.

AREA         A wasm module of a copy gets the first of these files, and it has
             the second: area.h tells who writes there. A project names the
             kind of its modules, so toolchain.toml has none.
added_names  The kinds of toolchain.toml name the files that a copy gets. The
             other files of the runtime are in the program of a test, where
             objects are possible.
is_counting  The place and the kinds decide, and nothing in the file. A file of
             a project is never one, also with the same name and the same path,
             since it stands in another folder. So this is true only when the
             tools check themselves.
"""
from pathlib import Path

from core.folders import SOURCE
from core.settings import kinds_of, tools_table

RUNTIME, COPY = SOURCE / 'instrumenting' / 'runtime', '{tree}/'
AREA = 'area.c', 'area.h'


def added_names():
    return {*AREA} | {word.removeprefix(COPY) for form in kinds_of(tools_table()['kinds']).values()
                      for word in form.get('probed', []) if word.startswith(COPY)}


def is_counting(root, path):
    whole = (Path(root) / path).resolve()
    return whole.parent.parent == RUNTIME and whole.name in added_names()
