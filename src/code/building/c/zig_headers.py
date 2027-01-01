# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""zig_headers gives another clang the headers of the system that zig brings, so
it needs none of the machine.

system_of  Asks zig for its own command, so each #if of a target is read with
           the headers of that target. The headers of the compiler of zig do
           not fit another clang.
"""
import re
import subprocess
import tempfile
from pathlib import Path

from core.own_writes import text_written
from core.report import die


def system_of(zig, driver, triple):
    with tempfile.TemporaryDirectory() as folder:
        empty = Path(folder) / ('empty.cpp' if driver == 'c++' else 'empty.c')
        text_written(empty, '')
        asked = [zig, driver, '-target', triple, '-###', '-c', str(empty), '-o', str(empty.with_suffix('.o'))]
        said = subprocess.run(asked, capture_output=True, encoding='utf-8', errors='replace')
    line = next((one for one in said.stderr.splitlines() if '"-cc1"' in one), None) or \
        die('zig %s gives no command for %s:\n%s' % (driver, triple, said.stderr))
    words = [word.replace('\\\\', '\\') for word in re.findall(r'"((?:[^"\\]|\\.)*)"', line)]
    found = []
    for word, nxt in zip(words, words[1:]):
        if word == '-isystem' and not Path(nxt).as_posix().endswith('/lib/include'):
            found += ['-isystem', Path(nxt).resolve().as_posix()]
        elif word == '-D':
            found += ['-D' + nxt]
    return ['--target=' + words[words.index('-triple') + 1], '-nostdlibinc', *found]
