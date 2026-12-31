# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""front_commands gives the command of clang behind each command of zig.

zig cc starts a second program, and then moves an output that a syntax tree
does not have. So half of the time of a small tree goes there, and its status
says nothing. The command of clang itself has neither fault.

ASKS          A command that also links makes zig build the C library of the
              target first. Its lines come from other threads, so they can cut
              the line of clang into 2 parts. So the question asks only for the
              object, and the words of clang stay the same.
SHOWN         The words of a command, as clang writes them with -###.
shown_words   The last command of clang in such a text, or None.
shape_of      The flags with no name of a source or of an output.
Fronts        Sources whose flags do not differ share 1 question. The answer
              names the source in 2 places, and each other word stays.
launched      Windows starts no command of 32,768 characters, so the words of a
              long one go into a file.
Names         clang writes the name of each file that it read into 1 more file,
              also those in a precompiled header.
"""
import contextlib
import dataclasses
import hashlib
import os
import re
import subprocess
import tempfile
import threading
from pathlib import Path

from core.own_writes import cleared, text_written
from core.report import die
from core.tool_commands import compiler_env

FRONT = '-cc1'
ASKS = '-###', '-c'
OWN = hashlib.sha256(Path(__file__).read_bytes()).digest()
SHOWN = re.compile(r'"((?:\\.|[^"\\])*)"')
MOST = 30000
WORDS = re.compile(r'(?:\\[ #]|\$\$|[^\s\\]|\\(?!\r?\n))+')
SHIFTED = re.compile(r'\\([ #])|\$(\$)')


def shown_words(said):
    rows = [[re.sub(r'\\(.)', r'\1', word) for word in SHOWN.findall(line)] for line in said.splitlines()
            if '"%s"' % FRONT in line]
    return rows[-1] if rows else None


def shape_of(command):
    at = command.index('-o')
    return *command[:at], *command[at + 2:-1], Path(command[-1]).suffix


class Fronts:
    def __init__(self, root, width):
        self.root, self.width, self.known, self.gate = root, width, {}, threading.Lock()

    def asked(self, command):
        said = subprocess.run([*command[:2], *ASKS, *command[2:]], cwd=self.root, stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, env=compiler_env()).stderr.decode('utf-8', 'replace')
        words = shown_words(said)
        if words is None or words[-1] != command[-1]:
            die('zig gives no command of clang for %s:\n%s' % (command[-1], said[-2000:]))
        return [command[0], 'clang', *words[1:]]

    def of(self, command):
        if FRONT in command:
            return command
        shape = shape_of(command)
        with self.gate:
            words = self.known[shape] = self.known.get(shape) or self.asked(command)
        at = words.index('-main-file-name') + 1
        return [*words[:at], Path(command[-1]).name, *words[at + 1:-1], command[-1]]


@contextlib.contextmanager
def launched(command, folder):
    if FRONT not in command or len(' '.join(command)) < MOST:
        yield command
        return
    at = command.index(FRONT) + 1
    handle, path = tempfile.mkstemp('.words', dir=folder)
    os.close(handle)
    try:
        text_written(path, '\n'.join('"%s"' % re.sub(r'([\\"])', r'\\\1', one) for one in command[at:]))
        yield [*command[:at], '@' + Path(path).as_posix()]
    finally:
        cleared(path)


@dataclasses.dataclass
class Names:
    path: Path

    def told_in(self, command):
        at = command.index(FRONT) + 1
        return [*command[:at], '-dependency-file', self.path.as_posix(), '-MT', 'x', '-sys-header-deps', *command[at:]]

    def names_read(self):
        if not self.path.is_file():
            return []
        text = self.path.read_text(encoding='utf-8', errors='surrogateescape').partition(':')[2]
        cleared(self.path)
        return sorted({SHIFTED.sub(r'\1\2', one).replace('\\', '/') for one in WORDS.findall(text)})
