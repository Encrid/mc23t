# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""taken_branches finds which command takes each branch of #if in C and C++.

A tree shows only the branches that its command takes. So code in another one
is read by nobody, although its file is read.

Compile       1 command that gives a tree. files are our files that it starts
              from. every tells that another build system compiles it.
question      The same command, but it writes the lines that it takes.
kept_lines    They stay beside the tree, with the same key, if no file of held
              changed. The facts of the command come first, and they look if
              the list of these files is whole.
Branches      left has the branches that no command took until now.
take_away     Asks more and more commands at a time, and only for a file with
              a branch that is still open. Most files need 1 command. It gives
              the commands that took one. Checks that run at the same time ask
              the same commands, so the second one waits for the answers.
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
from building.c.predefined_macros import predefined
from core import locks
from core.file_states import Held, Looks
from core.tool_commands import compiler_env
from syntax.c import branches
from syntax.c.front_commands import FRONT, launched, shape_of
from syntax.c.syntax_tree import TREE, UNSCANNED, read_tree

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
    held: Held
    every: frozenset = None


def question(command):
    at = command.index(FRONT) + 1
    words = [word for word in command[at:] if word not in TREE]
    if '-o' in words:
        del words[words.index('-o'):words.index('-o') + 2]
    return [*command[:at], *ASKED, *words]


def kept_lines(target, one, wanted, looks):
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
    whole = not one.key.startswith(UNSCANNED) and not ran.returncode
    looks.keep_sure(one.held, path if whole else None, json.dumps(stored))
    return stored


class Branches:
    def __init__(self, root, paths, every, reached):
        self.reached, self.wanted = reached, tracked_files(root, paths)
        texts = {path: (root / path).read_text(encoding='utf-8') for path in every}
        self.left = {path: found for path in paths for found in [branches.branches_in(path, texts[path])] if found}
        self.ran, self.shown, self.takers = set(), collections.defaultdict(set), []
        self.changed = {name for text in texts.values() for name in CHANGED.findall(text)}

    def fixed(self, target, compiles):
        words = {pair for one in {shape_of(one.command): one for one in compiles}.values()
                 for pair in itertools.pairwise(one.command)}
        given = {(FLAG.fullmatch(first).group(1) or second).partition('=')[0]
                 for first, second in words if FLAG.fullmatch(first)}
        return given.union(*predefined(target.config, target.values).values()) - self.changed

    def picked(self, path, users, known, count):
        whole = {name for one in self.left[path] for name in one.names} - known
        return [one for one in users[path] if one not in self.ran
                and (whole or shape_of(one.command) not in self.shown[path])][:count]

    def takers_of(self, target, compiles):
        self.take_away(target, compiles)
        return self.takers

    def take_away(self, target, compiles):
        users = {path: [one for one in compiles if one.files & {path, *self.reached.get(path, ())}]
                 for path in self.left}
        known, count = self.fixed(target, compiles) if self.left else (), 1
        self.takers = []
        while True:
            batch = {}
            for path in self.left:
                batch.update(dict.fromkeys(self.picked(path, users, known, count)))
            if not batch:
                return
            self.ran.update(batch)
            place = Path(target.values['build']) / 'trees' / 'locks'
            with locks.lone_use('lines', 'the lines that a command takes', place), Looks() as looks, \
                    concurrent.futures.ThreadPoolExecutor(target.values['jobs']) as pool:
                for one, found in zip(batch, pool.map(lambda one: kept_lines(target, one, self.wanted, looks), batch)):
                    self.takers += [one] * any(self.takes(path, set(lines)) for path, lines in found.items())
                    for path, lines in found.items():
                        self.took(path, set(lines), shape_of(one.command))
            count *= 4

    def takes(self, path, lines):
        return any(set(one.lines) & lines for one in self.left.get(path, []))

    def took(self, path, lines, shape=None):
        self.shown[path].add(shape)
        after = [one for one in self.left.get(path, []) if not set(one.lines) & lines]
        others = {one: found for one, found in self.left.items() if one != path}
        self.left = {**others, path: after} if after else others


def branch_said(one, what, rule=''):
    return '%s:%d: %sthe code in the lines %d to %d %s: %s' % (
        one.path, one.at, rule, one.lines[0], one.lines[-1], what, one.condition)
