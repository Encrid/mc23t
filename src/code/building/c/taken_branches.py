# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""taken_branches finds which command takes each branch of #if in C and C++.

A tree shows only the branches that its command takes. So code in another one
is read by nobody, although its file is read.

Compile       1 command that gives a tree. files are our files that it starts
              from. every tells that another build system compiles it.
question      The same command, but it writes the lines that it takes.
kept_lines    They stay beside the tree, with the same key.
Branches      left has the branches that no command took until now.
take_away     Asks more and more commands at a time, and only for a file with
              a branch that is still open. Most files need 1 command. It gives
              the commands that took one.
fixed         The macros of the flags, and those of the compilers of all
              targets. No file of the project changes them. A branch that
              asks only them needs 1 command for each set of flags.
branch_said   The words of a fault, or of a line for a person.
"""
import collections
import concurrent.futures
import dataclasses
import hashlib
import itertools
import json
import re
import subprocess
from pathlib import Path

from building.c.given_commands import tracked_files
from core.own_writes import text_written
from core.tool_commands import compiler_env
from syntax.c import branches
from syntax.c.front_commands import FRONT, launched, shape_of
from syntax.c.syntax_tree import TREE, UNSCANNED, read_tree, stored_at

ASKED = ['-E', '-fdirectives-only', '-dI']
CHANGED = re.compile(r'^[ \t]*#[ \t]*(?:define|undef)[ \t]+(\w+)', re.M)
FLAG = re.compile(r'-[DU](.*)')
OWN = hashlib.sha256(Path(__file__).read_bytes() + branches.OWN).hexdigest()[:16]


@dataclasses.dataclass(eq=False)
class Compile:
    source: str
    command: list
    key: str
    files: set
    every: frozenset = None


def question(command):
    at = command.index(FRONT) + 1
    words = [word for word in command[at:] if word not in TREE]
    if '-o' in words:
        del words[words.index('-o'):words.index('-o') + 2]
    return [*command[:at], *ASKED, *words]


def kept_lines(target, one, wanted):
    folder = Path(target.values['build']) / 'trees'
    path = folder / ('%s.%s.json' % (one.key, OWN))
    stored = read_tree(path, one.key)
    if stored is not None:
        return stored
    folder.mkdir(parents=True, exist_ok=True)
    with launched(question(target.front.of(one.command)), folder) as words, subprocess.Popen(
            words, cwd=target.root, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=compiler_env()) as ran:
        found = branches.taken_lines(target.root, ran.stdout, wanted)
    stored = {path: sorted(lines) for path, lines in found.items()}
    if not one.key.startswith(UNSCANNED) and not ran.returncode:
        stored_at(path, stored)
    return stored


def predefined(target):
    folder, asked = Path(target.values['build']) / 'trees', []
    rows = [target.values['zig'], [(one['triple'], one['cpu']) for one in target.config['targets'].values()], OWN]
    name = hashlib.sha256(json.dumps(rows).encode()).hexdigest()
    stored = read_tree(folder / (name + '.json'), name)
    if stored:
        return set(stored)
    folder.mkdir(parents=True, exist_ok=True)
    for word, end in (('cc', '.c'), ('c++', '.cpp')):
        empty = folder / ('empty' + end)
        text_written(empty, '')
        asked += [[target.values['zig'], word, '-target', triple, '-mcpu=' + cpu, '-E', '-dM', empty.as_posix()]
                  for triple, cpu in rows[1]]
    with concurrent.futures.ThreadPoolExecutor(target.values['jobs']) as pool:
        texts = pool.map(lambda words: subprocess.run(words, cwd=target.root, stdout=subprocess.PIPE, check=True,
                                                      env=compiler_env()).stdout.decode(), asked)
        found = {macro for text in texts for macro in CHANGED.findall(text)}
    stored_at(folder / (name + '.json'), sorted(found))
    return found


class Branches:
    def __init__(self, root, paths, every, reached):
        self.reached, self.wanted = reached, tracked_files(root, paths)
        texts = {path: (root / path).read_text(encoding='utf-8') for path in every}
        self.left = {path: found for path in paths for found in [branches.branches_in(path, texts[path])] if found}
        self.ran, self.shown = set(), collections.defaultdict(set)
        self.changed = {name for text in texts.values() for name in CHANGED.findall(text)}

    def fixed(self, target, compiles):
        words = {pair for one in {shape_of(one.command): one for one in compiles}.values()
                 for pair in itertools.pairwise(one.command)}
        given = {(FLAG.fullmatch(first).group(1) or second).partition('=')[0]
                 for first, second in words if FLAG.fullmatch(first)}
        return (given | predefined(target)) - self.changed

    def picked(self, path, users, known, count):
        whole = {name for one in self.left[path] for name in one.names} - known
        return [one for one in users[path] if one not in self.ran
                and (whole or shape_of(one.command) not in self.shown[path])][:count]

    def take_away(self, target, compiles):
        users = {path: [one for one in compiles if one.files & {path, *self.reached.get(path, ())}]
                 for path in self.left}
        known, takers, count = self.fixed(target, compiles) if self.left else (), [], 1
        while True:
            batch = {}
            for path in self.left:
                batch.update(dict.fromkeys(self.picked(path, users, known, count)))
            if not batch:
                return takers
            self.ran.update(batch)
            with concurrent.futures.ThreadPoolExecutor(target.values['jobs']) as pool:
                for one, found in zip(batch, pool.map(lambda one: kept_lines(target, one, self.wanted), batch)):
                    takers += [one] * any([self.took(path, set(lines), shape_of(one.command))
                                           for path, lines in found.items()])
            count *= 4

    def took(self, path, lines, shape=None):
        self.shown[path].add(shape)
        before = self.left.pop(path, [])
        after = [one for one in before if not set(one.lines) & lines]
        self.left.update({path: after} if after else {})
        return len(after) < len(before)


def branch_said(one, what, rule=''):
    return '%s:%d: %sthe code in the lines %d to %d %s: %s' % (
        one.path, one.at, rule, one.lines[0], one.lines[-1], what, one.condition)
