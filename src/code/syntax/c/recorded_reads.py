# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""recorded_reads gives the key of a syntax tree whose command comes from a
build of others. It also compiles 1 time the headers that such a build forces
into each source.

A build of others can read thousands of headers, and can choose a header with
a macro. No scan of the text follows that. So the compiler itself writes which
files it read, and the record stays on the disk.

FRONT         The start of each such command: clang with no driver.
Reads         files and digest of 1 command. If a file of the record changed,
              the compiler writes a new record. It does not see a new file in
              an earlier folder with the name of a file that it read.
reads_key     The command, and all that it reads. A file of the project that
              git does not hold counts apart, since no rule reads it.
precompiled   The name of the file is its key: the flags, and each header that
              it holds. So a run never takes an old one. A header of ours stays
              out of it, because a tree does not show what it holds. A new one
              removes the old one with the same flags. It also holds the
              templates that its headers use, else each tree makes them again.
"""
import contextlib
import hashlib
import json
import re
import subprocess
from pathlib import Path

from core import locks
from core.tool_commands import compiler_env
from syntax.c import syntax_tree
from syntax.c.syntax_tree import UNSCANNED, read_tree, stored_at

FRONT = ('clang', '-cc1')
OWN = hashlib.sha256(Path(__file__).read_bytes() + syntax_tree.OWN).hexdigest()
WORDS = re.compile(r'(?:\\[ #]|\$\$|[^\s\\]|\\(?!\r?\n))+')
SHIFTED = re.compile(r'\\([ #])|\$(\$)')


class Reads:
    def __init__(self, zig, folder):
        self.zig, self.folder, self.memo = zig, folder, {}

    def digest(self, files):
        whole = hashlib.sha256()
        for path in files:
            if path not in self.memo:
                self.memo[path] = hashlib.sha256(Path(path).read_bytes()).digest()
            whole.update(path.encode() + b'\0' + self.memo[path])
        return whole.hexdigest()

    def run(self, words, out):
        rows = out.with_suffix('.words')
        rows.parent.mkdir(parents=True, exist_ok=True)
        rows.write_text('\n'.join('"%s"' % re.sub(r'([\\"])', r'\\\1', word) for word in words), encoding='utf-8')
        done = subprocess.run([self.zig, *FRONT, '@' + rows.as_posix()], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, env=compiler_env())
        rows.unlink()
        said = done.stderr.decode('utf-8', 'replace')
        return next((line for line in said.splitlines() if ' error: ' in line), None) \
            or (said.strip() or 'clang ended with %d' % done.returncode if done.returncode else None)

    def of(self, words):
        name = hashlib.sha256('\0'.join([OWN, *words]).encode()).hexdigest()
        path = self.folder / 'reads' / (name + '.json')
        with contextlib.suppress(OSError):
            stored = read_tree(path, name)
            if stored and self.digest(stored['files']) == stored['digest']:
                return stored, None
        with locks.uses_locked(['reads.' + name[:2]], 'the files that a compile reads', self.folder / 'locks'):
            names = path.with_suffix('.names')
            why = self.run(['-Eonly', '-dependency-file', names.as_posix(), '-MT', 'x', '-sys-header-deps',
                            *words], path)
            if why:
                return None, why
            text = names.read_text(encoding='utf-8', errors='surrogateescape').partition(':')[2]
            names.unlink()
        files = sorted({SHIFTED.sub(r'\1\2', one).replace('\\', '/') for one in WORDS.findall(text)})
        stored = {'files': files, 'digest': self.digest(files)}
        stored_at(path, stored)
        return stored, None


def reads_key(reads, command, unowned):
    at = command.index('-o')
    words = command[command.index('-cc1') + 1:at] + command[at + 2:]
    stored, _ = reads.of([word for word in words if not word.startswith(('-ast-dump', '-fdump', '-fsyntax'))])
    if stored is None:
        return UNSCANNED + hashlib.sha256('\0'.join(words).encode()).hexdigest()
    apart = [path for path in stored['files'] if unowned(path)]
    return hashlib.sha256(json.dumps([OWN, words, stored['digest'], apart]).encode()).hexdigest()


def forced_file(reads, name, forced):
    path = reads.folder / 'forced' / (name + '.h')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join('#include "%s"\n' % one for one in forced), encoding='utf-8', newline='\n')
    return path


def precompiled(reads, flags, language, forced, is_ours):
    for count in range(len(forced), 0, -1):
        name = hashlib.sha256('\0'.join([OWN, language, *flags, *forced[:count]]).encode()).hexdigest()[:16]
        header = forced_file(reads, name, forced[:count])
        words = [*flags, '-x', language + '-header', header.as_posix()]
        stored, why = reads.of(words)
        if why:
            return None, forced, why
        if any(is_ours(path) for path in stored['files']):
            continue
        path = header.with_name('%s.%s.pch' % (name, stored['digest'][:16]))
        with locks.uses_locked(['forced.' + name[:2]], 'the headers that a build forces', reads.folder / 'locks'):
            part = path.with_suffix('.part')
            why = None if path.is_file() else reads.run(
                ['-emit-pch', '-fpch-instantiate-templates', '-fno-pch-timestamp', '-o', part.as_posix(), *words], path)
            if why:
                return None, forced, why
            if not path.is_file():
                part.replace(path)
            for old in path.parent.glob(name + '.*.pch'):
                with contextlib.suppress(OSError):
                    if old != path:
                        old.unlink()
        return path, forced[count:], None
    return None, forced, None
