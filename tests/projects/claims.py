# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""claims is how a rule says that it does not hold.

Broken  What the tools did, in 1 line first. The rest is their output.
"""


class Broken(Exception):
    pass


def claim(holds, text):
    if not holds:
        raise Broken(text)
