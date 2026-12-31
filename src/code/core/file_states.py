# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_states tells if a file changed while a run read it.

A tool keeps an answer under the hash of the files that a compiler reads. The
compiler reads them later than the hash. If a person saves a file between, the
answer of the new text gets the hash of the old text, and stays. So each such
tool looks at the files before the hash, and again before it keeps the answer.

state_of    The time and the size, since a hash misses a file that changes and
            changes back: a git stash does that. A file that is not there has
            a state too, because a new one can hide the one that was read.
look_at     The first look counts, also if 2 threads look at the same time. It
            stands before each read of the text.
Held        The files behind 1 answer. sure stops the run if one of them is
            not the same. The states of all answers of a run stand together.
need_named  A record on the disk can name the files of an answer. It is made
            before the look, and a file with an old time can take the place of
            another one between the 2. So the compiler tells again which files
            it read. If one is not in the record, the record goes away too.
held_now    The same for files that no other answer needs.
Looks       Answers that share a look. A look after the end of the compile is
            what counts, and a later one is as safe. Nearly all answers read
            the same headers of the system, and 1 look for each answer took 7
            percent of the time of a check.
keep_sure   The answer waits in memory. The end of the block looks for all that
            still wait, and an error in the block drops them. The caller has
            the lock of such answers until the block ends, or they have none.
PAUSE       The seconds between 2 looks. A run that somebody stops loses the
            work of this time at most. A compile that takes longer has its own
            look, and then the look is small beside the compile. With 0, each
            answer has its own look.
"""
import dataclasses
import os
import stat
import threading
import time
from pathlib import Path

from core.files import stored_text
from core.own_writes import cleared
from core.report import die

CHANGED = '%s changed while this run read it, so its answer can be wrong: run it again'
PAUSE = 2.0
UNKNOWN = 'the compiler read %s, and the list of the files that it reads did not name it, so a file changed ' \
    'while this run read it: run it again'


def state_of(path):
    try:
        held = os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    return (held.st_mtime_ns, held.st_size) if stat.S_ISREG(held.st_mode) else None


def look_at(path, states):
    if path not in states:
        states[path] = states.setdefault(path, state_of(path))


@dataclasses.dataclass(frozen=True)
class Held:
    files: tuple = ()
    states: dict = dataclasses.field(default_factory=dict)
    record: Path | None = None

    def sure(self, seen=None):
        seen = {} if seen is None else seen
        for path in self.files:
            if path not in seen:
                seen[path] = state_of(path)
            if seen[path] != self.states[path]:
                die(CHANGED % Path(path).as_posix())

    def need_named(self, names):
        others = {*names}.difference(self.files)
        known = {os.path.normcase(os.path.normpath(path)) for path in self.files} if others else ()
        for path in sorted(others):
            if os.path.normcase(os.path.normpath(path)) not in known:
                cleared(self.record)
                die(UNKNOWN % path)


def held_now(paths):
    return Held(tuple(paths), {path: state_of(path) for path in paths})


class Looks:
    def __init__(self):
        self.rows, self.guard, self.last = [], threading.Lock(), time.monotonic()

    def __enter__(self):
        return self

    def __exit__(self, kind, *_):
        if kind is None:
            with self.guard:
                self.look_now()

    def keep_sure(self, held, path, text, waits=True):
        with self.guard:
            self.rows.append((held, path, text))
            if not waits or time.monotonic() - self.last >= PAUSE:
                self.look_now()

    def look_now(self):
        rows, self.rows, seen = self.rows, [], {}
        for held, _, _ in rows:
            held.sure(seen)
        for _, path, text in rows:
            if path:
                stored_text(path, text)
        self.last = time.monotonic()
