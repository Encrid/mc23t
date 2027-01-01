# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""memory lets a job wait until the machine has memory for it.

A compiler that gets no memory ends with an error that looks like a fault of
the code.

floor_of  The bytes that must stay free, 2 GiB by default. 0: no wait.
Room      The first job always starts, so a small machine goes on too.
"""
import threading

from core.folders import WAIT
from core.machine import SYSTEM
from core.report import die


def floor_of(config):
    floor = config['test'].get('memory_floor', 2 << 30)
    if not (isinstance(floor, int) and not isinstance(floor, bool) and floor >= 0):
        die('[test] memory_floor is a count of bytes, 0 or more')
    return floor


class Room:
    def __init__(self, floor):
        self.floor, self.busy, self.gate = floor, 0, threading.Condition()

    def is_free(self):
        return not (self.floor and self.busy and (SYSTEM.free_memory() or self.floor) < self.floor)

    def __enter__(self):
        with self.gate:
            while not self.gate.wait_for(self.is_free, WAIT):
                pass
            self.busy += 1

    def __exit__(self, *_):
        with self.gate:
            self.busy -= 1
            self.gate.notify_all()
