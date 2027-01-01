# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""posix names the libraries that the system does not have. windows.py has the
same function.

libraries_missing  A tool that lacks one ends with a text of its own, which
                   does not name each of them.
"""
import ctypes


def libraries_missing(names):
    missing = []
    for name in names:
        try:
            missing += [] if ctypes.CDLL(name)._handle else [name]
        except OSError:
            missing.append(name)
    return missing
