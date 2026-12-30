# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""processors gives a program 1 processor, and not always the same one.

one_processor  The processor with the fewest programs. All of them on the first
               one would only wait for each other.
"""
import collections
import contextlib
import threading

from core.machine import SYSTEM

GIVEN, TAKING = collections.Counter(), threading.Lock()


@contextlib.contextmanager
def one_processor():
    with TAKING:
        number = min(SYSTEM.processors(), key=lambda one: (GIVEN[one], one))
        GIVEN[number] += 1
    try:
        yield number
    finally:
        with TAKING:
            GIVEN[number] -= 1
