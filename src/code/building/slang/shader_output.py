# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shader_output checks the SPIR-V of a shader and writes it to its place. A step
of the build runs it.

    python shader_output.py <validator> <output> <object>

slangc checks its code before the optimizer runs, and never after it. So this
gives the final code to the same validator, which reads it for Vulkan 1.4.

validator_in  The function has no header in the archive. A library with no such
              function stops the build.
main          A shader of 2 sources would be 2 files of SPIR-V.
"""
import ctypes
import os
import sys
from pathlib import Path

NAME = 'glslang_validateSPIRV'
WORD = 4


def validator_in(path):
    try:
        found = getattr(ctypes.CDLL(os.path.abspath(path)), NAME)
    except (OSError, AttributeError) as error:
        sys.exit('shader_output.py: no validator of SPIR-V in %s: %s' % (path, error))
    found.restype, found.argtypes = ctypes.c_bool, [ctypes.c_char_p, ctypes.c_int]
    return found


def main():
    validator, output, *objects = sys.argv[1:]
    if len(objects) != 1:
        sys.exit('shader_output.py: %s has %d sources, and a program of Slang has 1. The other files are modules: '
                 'import them' % (Path(output).name, len(objects)))
    code = Path(objects[0]).read_bytes()
    if not code or len(code) % WORD or not validator_in(validator)(code, len(code) // WORD):
        sys.exit('shader_output.py: the SPIR-V of %s is not valid for Vulkan 1.4' % Path(output).name)
    Path(output).write_bytes(code)


if __name__ == '__main__':
    main()
