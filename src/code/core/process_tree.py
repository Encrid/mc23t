# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""process_tree finds the programs of a group on Linux, among all programs that
this tool started. It never looks at a different program, so none can hold up
the end of a group.

adopt_orphans  If a program ends before its child, the child comes to this
               tool. So each one stays below the tool, also with a session of
               its own and an empty environment. TOOL marks what this tool
               starts itself, and no group holds that.
children_of    The kernel lists the children of each thread. If a thread ends
               at that moment, there is no whole list. The look is then not
               whole, and `unsure` has the program of the thread.
row_of         A program whose first thread has ended still runs.
Programs       `found` has the programs of the group. `act` gets each one at
               once, since it can be gone at the end of the look. It gives a
               text for each one that Linux refuses. `ended` has the children
               of the tool that have ended and wait for the question for their
               status. `unsure` has those that ended before their row was read,
               or that end now and still hold their files. `blank` has those
               with no environment: Linux takes it away for a moment at each
               start.
owner_of       A child of the tool. The children of a program of the group are
               of the group too.
LONE           A program with no mark of a group, since its parent gave it a
               clean environment. A group of this tool started it, but nothing
               tells which one. So `lone` has it, and `found` has not.
command_of     Linux takes the words of a program away when it ends.
walked         The newest child is first: if a program starts a copy of itself
               and ends, only the last copy still runs. At its end, the tool
               must still have the same children. Else a program can have
               started another one and then ended, and no list has the new one.
"""
import ctypes
import os
import typing
from pathlib import Path

from core.report import die

ADOPT, PREFIX, TOOL, EVERY = 36, 'MTC_GROUP_', 'MTC_GROUP_tool', -1
STATE, LEADER, FLAGS, THREADS, ENDING = 0, 2, 6, 17, 4
OURS, OTHERS, LONE = 'ours', 'others', 'lone'
LOST = FileNotFoundError, ProcessLookupError


class Row(typing.NamedTuple):
    name: str
    leader: int
    ended: bool
    ending: bool


def adopt_orphans():
    if ctypes.CDLL(None, use_errno=True).prctl(ADOPT, 1, 0, 0, 0):
        die('Linux does not give the orphans of a program to this tool: %s' % os.strerror(ctypes.get_errno()))
    if not Path('/proc/thread-self/children').is_file():
        die('this Linux does not list the children of a program: its kernel has no CONFIG_PROC_CHILDREN')
    os.environ[TOOL] = '1'


def children_of(pid):
    threads = Path('/proc/%d/task' % pid)
    return {int(one) for thread in os.listdir(threads)
            for one in (threads / thread / 'children').read_text(encoding='ascii').split()}


def row_of(pid):
    text = Path('/proc/%d/stat' % pid).read_text(encoding='utf-8', errors='replace')
    name, _, rest = text.partition('(')[2].rpartition(')')
    said = rest.split()
    ended = said[STATE] in 'ZX' and int(said[THREADS]) < 2
    return Row(name, int(said[LEADER]), ended, said[STATE] != 'Z' and bool(int(said[FLAGS]) & ENDING))


def environment_of(pid):
    try:
        return list(filter(None, Path('/proc/%d/environ' % pid).read_bytes().split(b'\0')))
    except PermissionError:
        return []


def command_of(pid, row):
    try:
        words = Path('/proc/%d/cmdline' % pid).read_bytes().decode('utf-8', 'replace').split('\0')
    except OSError:
        words = []
    return ' '.join(words).strip() or row.name


class Programs:
    def __init__(self, mark, pid, groups, act):
        self.mark, self.pid, self.groups, self.act = (mark + '=1').encode(), pid, groups or (), act
        self.refused = []
        self.found, self.lone, self.ended, self.unsure, self.blank = {}, {}, set(), set(), set()
        self.walked()

    def own_children(self):
        try:
            return children_of(os.getpid())
        except LOST:
            self.unsure.add(os.getpid())
            return set()

    def walked(self):
        first = self.own_children()
        left = [(one, True) for one in sorted(first) if one == self.pid or one not in self.groups]
        while left:
            one, direct = left.pop()
            try:
                if self.judged(one, row_of(one), direct):
                    left += [(child, False) for child in children_of(one)]
            except LOST:
                self.unsure.add(one)
        if self.own_children() != first:
            self.unsure.add(os.getpid())

    def judged(self, one, row, direct):
        owner = self.owner_of(one, row) if direct else OURS
        if owner == OTHERS:
            return False
        if row.ended:
            self.ended.update([one] if direct and one != self.pid else [])
            return False
        if owner == OURS:
            self.found[one] = row
            self.refused += self.act(one, row.leader)
        elif row.ending:
            self.unsure.add(one)
        else:
            self.lone[one] = row
            self.blank.update([] if environment_of(one) else [one])
        return one in self.found

    def owner_of(self, one, row):
        if self.pid == EVERY or self.pid in (one, row.leader):
            return OURS
        if row.leader in self.groups or row.leader == os.getpgrp():
            return OTHERS
        given = environment_of(one)
        if self.mark in given:
            return OURS
        return OTHERS if any(text.startswith(PREFIX.encode()) for text in given) else LONE
