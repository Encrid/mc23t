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

START = 60
AGAIN = 'again'


class Limit:
    def __init__(self, seconds, stop):
        self.seconds, self.end, self.stop = seconds, time.monotonic() + seconds, stop

    def again(self):
        with WATCH.gate:
            self.end = time.monotonic() + self.seconds
            WATCH.gate.notify()

    def cancel(self):
        with WATCH.gate:
            WATCH.limits = [one for one in WATCH.limits if one is not self]


def said_at_once(text):
    left = text.encode('ascii', 'replace')
    while left:
        left = left[os.write(2, left):]


class Watcher:
    def __init__(self):
        self.gate, self.limits, self.live = threading.Condition(), [], False

    def add(self, limit):
        with self.gate:
            self.limits.append(limit)
            if not self.live:
                begun = threading.Event()
                _thread.start_new_thread(self.run, (begun,))
                self.live = begun.wait(START) or self.over(
                    'the thread of the time limits did not start in %g seconds' % START)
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
                    limit.cancel()
        except BaseException as error:
            self.over('the thread of the time limits stopped: %s: %s' % (type(error).__name__, error))

    def late(self):
        with self.gate:
            now = time.monotonic()
            first = min(self.limits, key=lambda one: one.end, default=None)
            if first and first.end <= now:
                return first
            self.gate.wait(first.end - now if first else None)
            return None

    def over(self, why):
        try:
            said_at_once('%s: %s\n' % (os.path.basename(sys.argv[0]), why))
            for text in end_all():
                said_at_once(text + '\n')
        finally:
            os._exit(1)


WATCH = Watcher()


def limited(seconds, stop):
    return WATCH.add(Limit(seconds, stop))


@contextlib.contextmanager
def starting(what):
    limit = WATCH.add(Limit(START, lambda: WATCH.over('the thread of %s did not start in %g seconds' % (what, START))))
    try:
        yield
    finally:
        limit.cancel()
