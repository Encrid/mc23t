# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""process_groups starts a program so that its end also ends each program that it
started.

Else a program of a case that hangs can leave a second one, which holds the
output open. The run then waits for it with no end.

Group     The end of the first program ends the rest of the group too. `left`
          names what still ran then. A group that a tool ended has none.
SOON      The seconds that the rest has to end by itself, since a child can end
          after its parent on a full machine. A kill ends the wait too, and
          `left` then has the names of the last look. No look comes after the
          kill, since it finds nothing and those names would be lost.
LAST      The seconds that Windows or Linux has to end the programs after a
          kill. After that, or if the system refuses, the run stops. Else a
          program could hold a file or a processor of the next case.

groups_now
          The numbers of the groups that run, for a look at the programs of 1
          of them. There is no answer while a program starts. No other one
          starts as long as somebody holds the answer.
ended     The first program has ended, and a look has the names of the rest. A
          limit asks for it. Before that look, the limit would end the rest
          with no name, so the program is late.
lone_ended
          Ends each program that a group started and that no group has now.
          It gives the commands, since nothing tells the case at fault.

need_running
          After the end of the run, no program starts and no case counts. A
          program that ended with the run says nothing about its case.
Mark      A signal can come while its own thread sets the mark. An Event of
          threading takes a lock for that. The signal then waits for its own
          thread, and the run never ends. Nobody waits for this mark, so it
          has no lock.
begin     The mark comes before the look, and a signal sets the end before it
          looks for marks. So 1 of the 2 sees the other.
is_starting
          Not for this thread: a signal stops it, so it starts nothing more.

own_group Puts the tool itself into a group, so its end ends what it started. A
          command can start another command. The group of the outer one then
          holds the inner one, and all that the inner one starts.
end_all   Ends each group that runs, and each later one at its start. It ends
          all of them, and then gives the text of each that stays, and the
          commands of the programs with no group.
"""
import contextlib
import subprocess
import threading
import time

from core.machine import SYSTEM
from core.report import die

SOON = 10
LAST = 30


class Mark:
    def __init__(self):
        self.stands = False

    def set(self):
        self.stands = True

    def is_set(self):
        return self.stands


RUNNING, STARTING, GUARD, OVER, OWN = {}, set(), threading.Lock(), Mark(), []


@contextlib.contextmanager
def groups_now():
    with GUARD:
        yield None if STARTING else {group.pid for group in RUNNING}


class Group:
    def __init__(self, processor=None):
        self.system, self.pid, self.guard = SYSTEM.new_group(processor), 0, threading.Lock()
        self.left, self.stopped, self.looked, self.thread = [], False, False, threading.get_ident()

    def begin(self):
        with GUARD:
            STARTING.add(self)
        need_running()

    def take(self, pid, handle=None):
        self.pid = pid
        SYSTEM.join_group(self.system, handle)
        SYSTEM.fill_memory(handle)
        with GUARD:
            RUNNING[self] = self.pid
            STARTING.discard(self)
        self.stopped = OVER.is_set()
        need_running()

    def kill(self):
        with self.guard:
            self.stopped = True
            names, error = SYSTEM.end_group(self.system, self.pid, LAST, groups_now)
        checked_end(names, error)

    def rest(self):
        end, names = time.monotonic() + SOON, []
        while self.pid:
            with self.guard:
                if self.stopped:
                    break
                names, self.looked = SYSTEM.group_programs(self.system, self.pid, groups_now), True
            if not names or time.monotonic() > end:
                break
            time.sleep(0.02)
        return names

    def close(self):
        try:
            self.left += self.rest()
            self.kill()
        finally:
            with self.guard:
                SYSTEM.close_group(self.system)
                self.system, self.pid = None, 0
            with GUARD:
                if self in RUNNING:
                    del RUNNING[self]
                STARTING.discard(self)


class Program(subprocess.Popen):
    def __init__(self, argv, processor=None, **given):
        self.group = Group(processor)
        given['env'] = SYSTEM.group_environment(self.group.system, given.get('env'))
        try:
            self.group.begin()
            with SYSTEM.starting_on(processor):
                super().__init__(argv, **SYSTEM.start_options(), **given)
            handle = int(getattr(self, '_handle', 0))
            self.group.take(self.pid, handle)
            SYSTEM.resume(handle)
        except BaseException:
            if getattr(self, 'pid', None):
                super().kill()
            self.group.close()
            raise

    @property
    def ended(self):
        return self.group.looked

    def kill(self):
        self.group.kill()

    def wait(self, timeout=None):
        code = super().wait(timeout)
        self.group.close()
        return code


def need_running():
    if OVER.is_set():
        die('the run ends, so no program starts and no case counts')


def is_starting():
    return any(one.thread != threading.get_ident() for one in list(STARTING))


def checked_end(names, error):
    if names or error:
        die('programs that must end still run: %s: %s' % (
            ', '.join(names) or 'the system does not say which', error or '%d seconds were not enough' % LAST))


def lone_ended(soon=SOON):
    commands, names, error = SYSTEM.end_lone(soon, LAST, groups_now)
    checked_end(names, error)
    return commands


def end_all():
    OVER.set()
    with GUARD:
        groups, stayed = list(RUNNING), []
    for group in groups:
        try:
            group.kill()
        except SystemExit as error:
            stayed.append(str(error))
    try:
        return stayed + ['this program was in no group, so its case is not known: %s' % one for one in lone_ended(0)]
    except SystemExit as error:
        return [*stayed, str(error)]


def own_group():
    if not OWN:
        OWN.append(SYSTEM.hold_children(LAST, OVER.set, is_starting))
