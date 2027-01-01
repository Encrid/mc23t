# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tool_values gives a build the places of slangc and of its validator.

VALIDATOR    The archive has no program for the check of SPIR-V. It has the
             library that slangc itself calls for it: 1 file, with a name for
             each system. An archive with no such file stops the build.
"""
from pathlib import Path

from core.report import die
from fetching.pins import pinned

VALIDATOR = ('bin/slang-glslang*.dll', 'lib/libslang-glslang*.so')


def tool_values(config, values):
    program = pinned(config, 'slangc')
    found = [path for pattern in VALIDATOR for path in sorted(program.parent.parent.glob(pattern), key=Path.as_posix)]
    if len(found) != 1:
        die('%s %s has %d files of the validator, and it must have 1: %s'
            % (config['pins']['slangc']['title'], config['pins']['slangc']['version'], len(found),
               ' or '.join(VALIDATOR)))
    return {'slangc': program.as_posix(), 'slang_validator': found[0].as_posix()}
