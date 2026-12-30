# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""posix opens the driver of the tests. windows.py has the same function.

open_library  The driver looks for its libraries beside itself, and it reads
              the options from the environment of the process.
"""
import ctypes


def open_library(path, options):
    return ctypes.CDLL(path)
