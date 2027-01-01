# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""own_code gives the mark of the code of the tools. A kept answer has this mark
in its key, so a change of the code that made it makes the answer old.

LAYERS     The folders of the code, from the lowest one, as in the setting
           [check] layers of the tools. A file can import only from its own
           folder and from those below it. checks and setup are not here: they
           keep no answer, and no folder with a kept answer uses them.
code_mark  The sha256 of all files that the code of 1 folder can use. A list of
           files that a person writes would miss one of them. The settings of
           all projects are part of it, since most of this code reads them.
"""
import functools
import hashlib

from core.folders import DEFAULTS, SOURCE

LAYERS = 'core', 'syntax', 'fetching', 'building', 'instrumenting', 'testing'


@functools.cache
def code_mark(layer):
    whole = hashlib.sha256(DEFAULTS.read_bytes())
    for name in LAYERS[:LAYERS.index(layer) + 1]:
        for path in sorted((SOURCE / name).rglob('*.py'), key=lambda path: path.as_posix()):
            whole.update(b'\0%s\0' % path.relative_to(SOURCE).as_posix().encode() + path.read_bytes())
    return whole.hexdigest()
