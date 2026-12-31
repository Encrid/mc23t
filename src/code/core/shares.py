# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shares divides a list, so that several runs do it together. Each thing is in
exactly 1 of them.

share_of  `1/4` is the first share of 4: each fourth thing from the first one.
          The order of the list decides, so each run needs the same list. A
          word that is no share gives nothing, and also a share past the last.
"""
import re

SHARE = re.compile('([1-9][0-9]*)/([1-9][0-9]*)')


def share_of(things, share):
    stated = SHARE.fullmatch(share)
    at, count = map(int, stated.groups()) if stated else (1, 0)
    return list(things)[at - 1::count] if at <= count else []
