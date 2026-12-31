# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""recorded_reads gives the key of a syntax tree whose command comes from a
build of others. It also compiles 1 time the headers that such a build forces
into each source.

A build of others can read thousands of headers, and can choose a header with
a macro. No scan of the text follows that. So the compiler itself writes which
files it read, and the record stays on the disk.

FRONTS        The start of each such command: clang with no driver.
Reads         files and digest of 1 command. If a file of the record changed,
              the compiler writes a new record. It does not see a new file in
              an earlier folder with the name of a file that it read. Each
              later command with these words tells its files too, and then the
              record must have them.
reads_key     The command, and all that it reads, with the states of its files.
              A file of the project that git does not hold counts apart, since
              no rule reads it.
precompiled   The name of the file is its key: the flags, and each header that
              it holds. So a run never takes an old one. A header of ours stays
              out of it, because a tree does not show what it holds. A new one
              removes the old one with the same flags. It also holds the
              templates that its headers use, else each tree makes them again.
"""
import contextlib
import hashlib
import json
import subprocess
from pathlib import Path

from core import locks
from core.file_states import Held, held_now, look_at
from core.files import write_whole
from core.own_writes import cleared, put_whole
from core.tool_commands import compiler_env
from syntax.c import syntax_tree
from syntax.c.front_commands import FRONT, Names, launched
from syntax.c.syntax_tree import UNSCANNED, files_forced, read_tree, stored_at

FRONTS = ('clang', FRONT)
OWN = hashlib.sha256(Path(__file__).read_bytes() + syntax_tree.OWN).hexdigest()


class Reads:
    def __init__(self, zig, folder):
        self.zig, self.folder, self.memo, self.states = zig, folder, {}, {}

    def digest_of(self, files):
        whole = hashlib.sha256()
        for path in files:
            if path not in self.memo:
                look_at(path, self.states)
                self.memo[path] = hashlib.sha256(Path(path).read_bytes()).digest()
            whole.update(path.encode() + b'\0' + self.memo[path])
        return whole.hexdigest()

    def run(self, words, out, names):
        out.parent.mkdir(parents=True, exist_ok=True)
        with launched(names.told_in([self.zig, *FRONTS, *words]), out.parent) as command:
            done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=compiler_env())
        said = done.stderr.decode('utf-8', 'replace')
        return next((line for line in said.splitlines() if ' error: ' in line), None) \
            or (said.strip() or 'clang ended with %d' % done.returncode if done.returncode else None)

    def record_of(self, words):
        name = hashlib.sha256('\0'.join([OWN, *words]).encode()).hexdigest()
        return name, self.folder / 'reads' / (name + '.json')

    def states_held(self, stored, words):
        return Held(tuple(stored['files']), self.states, self.record_of(words)[1])

    def of(self, words):
        name, path = self.record_of(words)
        with contextlib.suppress(OSError):
            stored = read_tree(path, name)
            if stored and self.digest_of(stored['files']) == stored['digest']:
                return stored, None
        with locks.uses_locked(['reads.' + name[:2]], 'the files that a compile reads', self.folder / 'locks'):
            names = Names(path.with_suffix('.names'))
            why = self.run(['-Eonly', *words], path, names)
            if why:
                return None, why
            files = names.names_read()
        stored = {'files': files, 'digest': self.digest_of(files)}
        self.states_held(stored, words).sure()
        stored_at(path, stored)
        return stored, None


def reads_key(reads, command, unowned):
    at = command.index('-o')
    words = command[command.index(FRONT) + 1:at] + command[at + 2:]
    asked = [word for word in words if not word.startswith(('-ast-dump', '-fdump', '-fsyntax'))]
    stored, _ = reads.of(asked)
    if stored is None:
        return UNSCANNED + hashlib.sha256('\0'.join(words).encode()).hexdigest(), held_now([command[-1]])
    held = reads.states_held(stored, asked)
    if '-include-pch' in command:
        forced = files_forced(Path(command[command.index('-include-pch') + 1]))
        held = Held((*held.files, *forced.files), {**forced.states, **held.states}, held.record)
    apart = [path for path in stored['files'] if unowned(path)]
    return hashlib.sha256(json.dumps([OWN, words, stored['digest'], apart]).encode()).hexdigest(), held


def forced_file(reads, name, forced):
    path = reads.folder / 'forced' / (name + '.h')
    write_whole(path, ''.join('#include "%s"\n' % one for one in forced))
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
        path, held = header.with_name('%s.%s.pch' % (name, stored['digest'][:16])), reads.states_held(stored, words)
        write_whole(path.with_suffix('.files'), json.dumps([[one, held.states[one]] for one in held.files]))
        with locks.uses_locked(['forced.' + name[:2]], 'the headers that a build forces', reads.folder / 'locks'):
            part, names = path.with_suffix('.part'), Names(path.with_suffix('.names'))
            made = ['-emit-pch', '-fpch-instantiate-templates', '-fno-pch-timestamp', '-o', part.as_posix(), *words]
            why = None if path.is_file() else reads.run(made, path, names)
            if why:
                return None, forced, why
            held.need_named(names.names_read())
            held.sure()
            if not path.is_file():
                put_whole(part, path)
            for old in path.parent.glob(name + '.*.*'):
                with contextlib.suppress(OSError):
                    if not old.name.startswith(path.stem):
                        cleared(old)
        return path, forced[count:], None
    return None, forced, None
