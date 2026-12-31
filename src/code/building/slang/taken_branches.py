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
Part         What slangc reads for 1 file that it gets.
likely       The files that the text of the sources can reach, also through an
             import in a dead branch. 1 process reads them all, since its start
             takes most of the time. Only what an import truly reaches counts.
             If slangc cannot read them, only the reached files are read.
batch_read   slangc keeps no macro from 1 file to the next.
answer       The form of a Part that is kept. A number of a branch depends on
             all files of the project, so the line of the branch stands there.
shader_reads  All headers of the project stand in the copy, since a shader can
             include each of them.
"""
import dataclasses
import re
import subprocess
import tempfile
from pathlib import Path

from building.compile_commands import SOURCE_MARK, builds_of, commands_run
from building.slang.file_uses import file_in
from building.slang.kept_answers import Kept
from core.file_classes import CODE, TEST, taken
from core.languages import HEADERS
from core.own_writes import text_written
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


@dataclasses.dataclass
class Part:
    branches: set
    files: set
    imports: set


def folders_in(words):
    return [Path(word[2:]) for word in words if word.startswith('-I')]


class Reads:
    def __init__(self, root, copy, paths):
        self.root, self.copy, self.paths = root, copy, sorted(paths)
        self.branches, self.files, self.taken, self.headers = [], set(), set(), {}
        self.copied, self.kept = '-I' + copy.as_posix(), Kept(root)
        for number, path in enumerate(self.paths):
            text = (root / path).read_text(encoding='utf-8')
            (copy / path).parent.mkdir(parents=True, exist_ok=True)
            text_written(copy / path, self.marked(number, path, text), '\n')
        self.numbers = {(one.path, one.lines[0]): number for number, one in enumerate(self.branches)}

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

    def likely(self, words, sources):
        folders, found, waiting = folders_in(words), set(), set(sources)
        while waiting:
            path = waiting.pop()
            found.add(path)
            text = (self.root / path).read_text(encoding='utf-8')
            waiting |= self.copied_files([(self.copy / path).parent, *folders], names_in(text)) - found
        return found

    def copied_files(self, folders, names):
        found = {file_in(folders, files_of(name)) for name in names} - {None}
        return {path.relative_to(self.copy).as_posix() for path in found if path.is_relative_to(self.copy)}

    def batch_read(self, words, batch):
        done = subprocess.run([words[0], '-E', *words[1:], *((self.copy / path).as_posix() for path in batch)],
                              cwd=self.root, capture_output=True)
        if done.returncode:
            said = done.stderr.decode('utf-8', 'replace').replace(self.copy.as_posix() + '/', '')
            return 'slangc cannot read %s with the commands of the build:\n%s' % (' '.join(batch), said), {}
        folders, within, parts = folders_in(words), [], {}
        for spot in SPOT.finditer(done.stdout.decode('utf-8', 'replace')):
            kind, number = spot.group(1), int(spot.group(2) or 0)
            if kind == 'taken':
                part.branches.add(number)
            elif kind == 'begin':
                part = part if within else parts.setdefault(self.paths[number], Part(set(), set(), set()))
                within.append(self.copy / self.paths[number])
                part.files.add(self.paths[number])
            elif kind == 'end':
                del within[-1]
            else:
                part.imports.update(self.copied_files([within[-1].parent, *folders], names_in(spot.group())[:1]))
        return None, parts

    def own_words(self, words):
        return [word for word in words if not word.startswith(self.copied)]

    def answer(self, part):
        taken_ones = [self.branches[number] for number in part.branches]
        return [sorted([one.path, one.lines[0]] for one in taken_ones), sorted(part.files), sorted(part.imports)]

    def parts_of(self, words, paths, sure):
        def ask(left):
            return {path: self.answer(part) for path, part in self.parts_now(words, left, sure).items()}
        found = self.kept.answers('reads', self.own_words(words), paths, ask)
        return {path: Part({self.numbers[path, line] for path, line in lines}, {*files}, {*imports})
                for path, (lines, files, imports) in found.items()}

    def parts_now(self, words, paths, sure):
        found, batch, size = {}, [], 0
        for path in [*sorted(paths), None]:
            size += len(path or '') + len(self.copy.as_posix()) + 2
            if batch and (path is None or size >= ROOM):
                why, parts = self.batch_read(words, batch)
                if why:
                    return die(why) if sure else {}
                found.update(parts)
                batch, size = [], 0
            batch.append(path)
        return found

    def read(self, words, sources):
        known, waiting, seen = self.parts_of(words, self.likely(words, sources), False), set(sources), set()
        while waiting:
            if waiting - {*known}:
                known.update(self.parts_of(words, waiting - {*known}, True))
            seen |= waiting
            parts = [known[path] for path in waiting]
            for part in parts:
                self.taken |= part.branches
                self.files |= part.files
                headers = {path for path in part.files if path.endswith(HEADERS)}
                if headers:
                    self.headers.setdefault(words, set()).update(headers)
            waiting = {path for part in parts for path in part.imports} - seen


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
    found.kept.count_told()
    return found
