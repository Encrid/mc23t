# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""compile_shader runs slangc and gives zig the names of the files that it read.
A step of the build runs it.

    compile_shader [--counted <file>] <slangc> <arguments> -o <object>
        -depfile <file>

slangc writes a `\\` before the `:` and before each `\\` of a path of Windows.
zig finds no such file, so this writes each name again, between quotes.

WORD         A name in the file of slangc. The first of a line is the output.
VALIDATES    slangc would check a counted shader before its labels are right.
             shader_output gives the finished code to the same validator.
named_again  A compile that read no file is a fault, since no change of a file
             would then run it again.
main         The file of --counted has the flags of the counters. It is empty
             in a copy of the sources that counts no branch.
"""
import re
import subprocess
import sys
from pathlib import Path

from building.slang.shader_counters import END, counted_code
from core.own_writes import cleared, data_written, text_written

WORD = re.compile(r'(?:\\.|\$\$|[^\s\\])+')
ESCAPED = re.compile(r'\\(.)|\$(\$)')
VALIDATES = '-validate-with-downstream-compiler'


def named_again(text, more):
    words = [word for line in text.splitlines() for word in WORD.findall(line)[1:]]
    names = [ESCAPED.sub(r'\1\2', word).replace('\\', '/') for word in words]
    if not names:
        sys.exit('compile_shader.py: slangc names no file that it read')
    return 'shader: %s\n' % ' '.join('"%s"' % name for name in dict.fromkeys(names + more))


def main():
    command, counted, flags = sys.argv[1:], [], []
    if command[0] == '--counted':
        counted, command = command[1:2], command[2:]
        flags = Path(counted[0]).read_text(encoding='utf-8').split()
    if flags:
        command = [word for word in command if word != VALIDATES] + flags
    status = subprocess.run(command).returncode
    if status:
        sys.exit(status)
    deps, output = (Path(command[command.index(flag) + 1]) for flag in ('-depfile', '-o'))
    if flags:
        manifest = Path(str(output) + END)
        data_written(output, counted_code(output.read_bytes(), manifest.read_text(encoding='utf-8')))
        cleared(manifest)
    text_written(deps, named_again(deps.read_text(encoding='utf-8'), counted), '\n')


if __name__ == '__main__':
    main()
