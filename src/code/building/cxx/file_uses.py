# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_uses gives the includes of C++. Their lines have the form of C.
"""
from building.c import file_uses as includes


def file_uses(args, paths, known):
    return includes.file_uses(args, paths, known)


def unknown(args, paths):
    return includes.unknown(args, paths)


def library_uses(args, paths):
    return includes.library_uses(args, paths)
