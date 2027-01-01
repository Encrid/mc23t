# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""counting_code tells which files are the counting code of the tools.

test --branches and test --leaks add this code to a copy, and nothing can hand
an object to it. So its counts are static. Only the rule about static state
asks for it, and all other rules read these files as before.

added_names  The kinds of toolchain.toml name the files that a copy gets. The
             other files of the runtime are in the program of a test, where
             objects are possible. A wasm module of a copy gets the first of
             [counting_code] files, and it has the second, which tells who
             writes there. A project names the kind of its modules, so
             toolchain.toml has none.
is_counting  The place and the kinds decide, and nothing in the file. A file of
             a project is never one, also with the same name and the same path,
             since it stands in another folder. So this is true only for a file
             of the tools. The tools can have a different version than the ones
             that run. They are in the folder of the project then, and their
             own toolchain.toml names their files. No other word is read there,
             since a different version can have words that nothing here knows.
"""
import functools
import tomllib
from pathlib import Path

from core.folders import DEFAULTS, HERE, SOURCE, holds_tools

RUNTIME, COPY = SOURCE / 'instrumenting' / 'runtime', '{tree}/'


@functools.cache
def added_names(home):
    table = tomllib.loads((home / DEFAULTS.relative_to(HERE)).read_text(encoding='utf-8'))
    forms = [form for kind in table['kinds'].values() for form in ([kind] if 'output' in kind else kind.values())]
    return {*table['counting_code']['files']} | {
        word.removeprefix(COPY) for form in forms for word in form.get('probed', []) if word.startswith(COPY)}


def is_counting(root, path):
    whole, home = (Path(root) / path).resolve(), Path(root).resolve() if holds_tools(root) else HERE
    return whole.parent.parent == home / RUNTIME.relative_to(HERE) and whole.name in added_names(home)
