# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""compile_shader runs slangc and gives zig the names of the files that it read.
A step of the build runs it.

    python compile_shader.py <slangc> <arguments> -depfile <file>

slangc writes a `\\` before the `:` and before each `\\` of a path of Windows.
zig finds no such file, so this writes each name again, between quotes.

WORD         A name in the file of slangc. The first of a line is the output.
named_again  A compile that read no file is a fault, since no change of a file
             would then run it again.
"""
import re
import subprocess
import sys
from pathlib import Path

WORD = re.compile(r'(?:\\.|\$\$|[^\s\\])+')
ESCAPED = re.compile(r'\\(.)|\$(\$)')


def named_again(text):
    words = [word for line in text.splitlines() for word in WORD.findall(line)[1:]]
    names = [ESCAPED.sub(r'\1\2', word).replace('\\', '/') for word in words]
    if not names:
        sys.exit('compile_shader.py: slangc names no file that it read')
    return 'shader: %s\n' % ' '.join('"%s"' % name for name in dict.fromkeys(names))


def main():
    status = subprocess.run(sys.argv[1:]).returncode
    if status:
        sys.exit(status)
    deps = Path(sys.argv[sys.argv.index('-depfile') + 1])
    deps.write_text(named_again(deps.read_text(encoding='utf-8')), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
