# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""taken_branches asks slangc which files and which branches of #if the commands
of the build take, on each target, with and without --debug.

slangc writes the text after its preprocessor with no place in it. So it reads
a copy of the sources. There, a word stands at the start and at the end of each
file, and at the start of each branch. The words that come out tell what was
read.

Reads        What all commands take together. An import counts only if it came
             through the preprocessor, so one in a dead branch reaches nothing.
             headers has those that each command reads.
before       A directive needs a line of its own. Each other line keeps its
             number, so slangc names the right one in a fault.
marked       A comment can go over several lines, so it leaves the copy first.
words_of     Only the code depends on the flags of the optimizer, so they go.
             Most commands are then equal, and ask slangc 1 time. A folder of
             the project comes 2 times: in the copy, and as it is, for the
             files of others. No header holds the entry point of a command.
batch_read   1 process reads all files of a round, since its start takes most
             of the time. slangc keeps no macro from 1 file to the next.
shader_reads  All headers of the project stand in the copy, since a shader can
             include each of them.
"""
import re
import subprocess
import tempfile
from pathlib import Path

from building.compile_commands import SOURCE_MARK, builds_of, commands_run
from building.slang.file_uses import file_in
from core.file_classes import CODE, TEST, taken
from core.languages import HEADERS
from core.report import die
from core.settings import tools_table
from syntax.c.branches import branches_in
from syntax.slang.slang_source import SlangSource
from syntax.slang.text_rules import NAMED, files_of, names_in

WORDS = {'begin': 'c23_begin_%d_', 'end': 'c23_end_%d_', 'taken': 'c23_taken_%d_'}
SPOT = re.compile(r'\bc23_(begin|end|taken)_(\d+)_|' + NAMED.pattern, re.S)
OPTIMIZES = re.compile(r'-[Og]\d')
LEFT_OUT, ROOM = ('-o', '-depfile', '-entry', '-stage'), 20000


def before(word, line):
    return word + ('\n' if line.lstrip().startswith('#') else ' ') + line


class Reads:
    def __init__(self, root, copy, paths):
        self.root, self.copy, self.paths = root, copy, sorted(paths)
        self.branches, self.files, self.taken, self.headers = [], set(), set(), {}
        self.copied = '-I' + copy.as_posix()
        for number, path in enumerate(self.paths):
            text = (root / path).read_text(encoding='utf-8')
            (copy / path).parent.mkdir(parents=True, exist_ok=True)
            (copy / path).write_text(self.marked(number, path, text), encoding='utf-8', newline='\n')

    def marked(self, number, path, text):
        plain = SlangSource(path, text).plain
        lines = ''.join(' ' if one == ' ' else mine for one, mine in zip(plain, text, strict=True)).split('\n')
        for one in branches_in(path, text):
            lines[one.lines[0] - 1] = before(WORDS['taken'] % len(self.branches), lines[one.lines[0] - 1])
            self.branches.append(one)
        lines[0] = before(WORDS['begin'] % number, lines[0])
        return '\n'.join([*lines, WORDS['end'] % number, ''])

    def words_of(self, values, command):
        words, found = [word for word in command[command.index(values['slangc']):] if word != SOURCE_MARK], []
        for last, word in zip(['', *words], words):
            if last in LEFT_OUT or word in LEFT_OUT or OPTIMIZES.fullmatch(word):
                continue
            folder = self.root / word[2:] if word.startswith('-I') else None
            if folder and folder.is_relative_to(self.root):
                found.append('-I' + (self.copy / folder.relative_to(self.root)).as_posix())
            found.append('-I' + folder.as_posix() if folder else word)
        return tuple(found)

    def batch_read(self, words, batch):
        done = subprocess.run([words[0], '-E', *words[1:], *((self.copy / path).as_posix() for path in batch)],
                              cwd=self.root, capture_output=True)
        if done.returncode:
            said = done.stderr.decode('utf-8', 'replace').replace(self.copy.as_posix() + '/', '')
            die('slangc cannot read %s with the commands of the build:\n%s' % (' '.join(batch), said))
        folders, within, found = [Path(word[2:]) for word in words if word.startswith('-I')], [], set()
        for spot in SPOT.finditer(done.stdout.decode('utf-8', 'replace')):
            kind, number = spot.group(1), int(spot.group(2) or 0)
            if kind == 'taken':
                self.taken.add(number)
            elif kind == 'begin':
                within.append(self.copy / self.paths[number])
                self.files.add(self.paths[number])
                if self.paths[number].endswith(HEADERS):
                    self.headers.setdefault(words, set()).add(self.paths[number])
            elif kind == 'end':
                within.pop()
            elif names_in(spot.group()):
                found.add(file_in([within[-1].parent, *folders], files_of(names_in(spot.group())[0])))
        return {path.relative_to(self.copy).as_posix() for path in found - {None} if path.is_relative_to(self.copy)}

    def read(self, words, sources):
        seen, waiting = set(), set(sources)
        while waiting:
            batch, size = [], 0
            for path in sorted(waiting):
                size += len(path) + len(self.copy.as_posix()) + 2
                batch += [path] if not batch or size < ROOM else []
            seen.update(batch)
            waiting = (waiting | self.batch_read(words, batch)) - seen


def shader_reads(args, config):
    root, asked, memo = args.root, {}, {}
    build = root / tools_table()['build']['folder']
    build.mkdir(exist_ok=True)
    paths = taken(root, (CODE, TEST), ('slang',)) + [
        path for path in taken(root, (CODE, TEST)) if path.endswith(HEADERS)]
    with tempfile.TemporaryDirectory(dir=build) as name:
        found = Reads(root, Path(name).resolve(), paths)
        for _, values in builds_of(args, config):
            for _, sources, command, compiles in commands_run(config, values, memo):
                if compiles and values['slangc'] in command:
                    asked.setdefault(found.words_of(values, command), set()).update(sources)
        for words, sources in asked.items():
            found.read(words, sources)
    return found
