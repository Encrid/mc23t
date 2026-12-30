# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""process_groups starts a program so that its end also ends each program that it
started.

Else a program of a case that hangs can leave a second one, which holds the
output open. The run then waits for it with no end.

Group     The end of the first program ends the rest of the group too.
own_group Puts the tool itself into a group, so its end ends what it started.
end_all   Ends each group that runs, and each later one at its start.
"""
import subprocess
import threading

from core.machine import SYSTEM

RUNNING, GUARD, OVER, OWN = set(), threading.Lock(), threading.Event(), []


class Group:
    def __init__(self):
        self.system, self.pid, self.guard = SYSTEM.new_group(), 0, threading.Lock()

    def take(self, pid, handle=None):
        self.pid = pid
        SYSTEM.join_group(self.system, handle)
        with GUARD:
            RUNNING.add(self)

    def kill(self):
        with self.guard:
            SYSTEM.end_group(self.system, self.pid)

    def close(self):
        self.kill()
        with self.guard:
            SYSTEM.close_group(self.system)
            self.system, self.pid = None, 0
        with GUARD:
            RUNNING.discard(self)


class Program(subprocess.Popen):
    def __init__(self, argv, **given):
        self.group = Group()
        try:
            super().__init__(argv, **SYSTEM.start_options(), **given)
            handle = int(getattr(self, '_handle', 0))
            self.group.take(self.pid, handle)
            SYSTEM.resume(handle)
        except BaseException:
            if getattr(self, 'pid', None):
                super().kill()
            self.group.close()
            raise
        if OVER.is_set():
            self.kill()

    def kill(self):
        self.group.kill()

    def wait(self, timeout=None):
        code = super().wait(timeout)
        self.group.close()
        return code


def end_all():
    OVER.set()
    with GUARD:
        groups = list(RUNNING)
    for group in groups:
        group.kill()


def own_group():
    if not OWN:
        OWN.append(SYSTEM.hold_children())
