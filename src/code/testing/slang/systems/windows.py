# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""windows opens the driver of the tests. posix.py has the same function.

open_library  The libraries of the driver are beside it, and Windows looks
              there only if it is told. The C library msvcrt can have a copy
              of the environment of its own, so it gets each option too.
"""
import ctypes
import os


def open_library(path, options):
    for name, value in options.items():
        if ctypes.CDLL('msvcrt')._putenv(b'%s=%s' % (name.encode(), value.encode())):
            raise OSError('msvcrt does not take the option %s' % name)
    with os.add_dll_directory(os.path.dirname(path)):
        return ctypes.CDLL(path)
