# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""claims is how a rule says that it does not hold.

Broken  Each text starts with the name of its claim, up to the first ": ". Then
        comes what the tools did, and their output.
"""


class Broken(Exception):
    pass


def claim(holds, *texts):
    if not holds:
        raise Broken(*texts)
