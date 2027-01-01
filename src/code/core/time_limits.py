# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""time_limits ends a command, or the run, when it takes too long.

1 thread holds all limits. A thread for each command failed on a machine with
no free memory. A new thread can end before it tells that it runs, and Python
then waits for it with no end. Thus the start of each thread has a limit too.

START       Seconds. [test] thread_start replaces it.
limited     The limit of a command. Its stop ends the command, or it gives
            AGAIN, and the whole time begins again.
starting    The limit of the start of a thread. After it, the run ends.
over        Ends each program of a case, then the process, without the
            end of Python: the thread that hangs cannot end. The system frees
            the locks.
"""
import _thread
import contextlib
import os
import sys
import threading
import time

from core.process_groups import end_all
from core.report import said_at_once

START = 60
AGAIN = 'again'


class Limit:
    def __init__(self, seconds, stop):
        self.seconds, self.end, self.stop = seconds, time.monotonic() + seconds, stop

    def again(self):
        with WATCH.gate:
            self.end = time.monotonic() + self.seconds
            WATCH.gate.notify()

    def forget(self):
        with WATCH.gate:
            WATCH.limits = [one for one in WATCH.limits if one is not self]


class Watcher:
    def __init__(self):
        self.gate, self.limits, self.live = threading.Condition(), [], False

    def watch(self, limit):
        with self.gate:
            self.limits.append(limit)
            if not self.live:
                begun = threading.Event()
                number = _thread.start_new_thread(self.run, (begun,))
                self.live = begun.wait(START) or self.over(
                    'the thread %d of the time limits did not start in %g seconds' % (number, START))
            self.gate.notify()
        return limit

    def run(self, begun):
        begun.set()
        try:
            while True:
                limit = self.late()
                if limit and limit.stop() is AGAIN:
                    limit.again()
                elif limit:
                    limit.forget()
        except BaseException as error:
            self.over('the thread of the time limits stopped: %s: %s' % (type(error).__name__, error))

    def first_end(self):
        return min((one.end for one in self.limits), default=None)

    def late(self):
        with self.gate:
            end = self.first_end()
            left = None if end is None else max(0, end - time.monotonic())
            if self.gate.wait_for(lambda: self.first_end() != end, left):
                return None
            return next((one for one in self.limits if one.end <= time.monotonic()), None)

    def over(self, why):
        try:
            said_at_once('%s: %s\n' % (os.path.basename(sys.argv[0]), why))
            for text in end_all():
                said_at_once(text + '\n')
        finally:
            os._exit(1)


WATCH = Watcher()


def limited(seconds, stop):
    return WATCH.watch(Limit(seconds, stop))


@contextlib.contextmanager
def starting(what):
    late = 'the thread of %s did not start in %g seconds' % (what, START)
    limit = WATCH.watch(Limit(START, lambda: WATCH.over(late)))
    try:
        yield
    finally:
        limit.forget()
