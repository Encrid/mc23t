# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shader_output checks the SPIR-V of a shader and writes it to its place. A step
of the build runs it.

    shader_output <validator> <output> <object>

slangc checks its code before the optimizer runs, and never after it. So this
gives the final code to the same validator, which reads it for Vulkan 1.4.

validator_in  The function has no header in the archive. A library with no such
              function stops the build.
need_started  No case can run an entry of another stage, and a package ships no
              shader without a run. So the person learns it here.
main          A shader of 2 sources would be 2 files of SPIR-V.
"""
import ctypes
import os
import sys
from pathlib import Path

from building.slang.shader_interface import STARTS, entries_in
from core.arguments import read_options
from core.own_writes import data_written

NAME = 'glslang_validateSPIRV'
WORD = 4


def validator_in(path):
    try:
        found = getattr(ctypes.CDLL(os.path.abspath(path)), NAME)
    except (OSError, AttributeError) as error:
        sys.exit('shader_output.py: no validator of SPIR-V in %s: %s' % (path, error))
    found.restype, found.argtypes = ctypes.c_bool, [ctypes.c_char_p, ctypes.c_int]
    return found


def need_started(name, code):
    for _, entry, stage in entries_in(code):
        if stage not in STARTS:
            sys.exit('shader_output.py: the entry %s of %s is for the stage %s, and the tools can start only %s' % (
                entry, name, stage, ', '.join(STARTS)))


def main():
    given = read_options([('validator', {}), ('output', {}), ('objects', {'nargs': '*'})])
    validator, output, objects = given.validator, given.output, given.objects
    if len(objects) != 1:
        sys.exit('shader_output.py: %s has %d sources, and a program of Slang has 1. The other files are modules: '
                 'import them' % (Path(output).name, len(objects)))
    code = Path(objects[0]).read_bytes()
    if not code or len(code) % WORD or not validator_in(validator)(code, len(code) // WORD):
        sys.exit('shader_output.py: the SPIR-V of %s is not valid for Vulkan 1.4' % Path(output).name)
    need_started(Path(output).name, code)
    data_written(output, code)

