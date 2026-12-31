# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""processors gives a program 1 processor, and not one that others use.

free_processor  2 processors can share 1 core, and then each program on it is
                slower. So a core that nobody uses comes first. The lock of a
                processor tells the other runs of the machine that it has a
                program.
one_processor   With more programs than processors, each run spreads its own.
"""
import collections
import contextlib
import os
import threading

from core.folders import machine_folder
from core.locks import file_locked, gave, opened
from core.machine import SYSTEM

GIVEN, TAKING = collections.Counter(), threading.Lock()


def locked_ones(numbers):
    held = {}
    for number in numbers:
        handle = opened('processor.%d' % number, machine_folder())
        if SYSTEM.take_lock(handle):
            held[number] = handle
        else:
            os.close(handle)
    return held


def free_processor():
    numbers = SYSTEM.processors()
    core_of = {number: at for at, core in enumerate(SYSTEM.cores()) for number in core}
    with file_locked('processors', machine_folder()):
        held = locked_ones(numbers)
        busy = collections.Counter(core_of[number] for number in numbers if number not in held)
        best = min(held or numbers, key=lambda one: (busy[core_of[one]], GIVEN[one], one))
        for number, handle in held.items():
            if number != best:
                gave(handle)
    return best, held.get(best)


@contextlib.contextmanager
def one_processor():
    with TAKING:
        number, handle = free_processor()
        GIVEN[number] += 1
    try:
        yield number
    finally:
        with TAKING:
            GIVEN[number] -= 1
            if handle is not None:
                gave(handle)
