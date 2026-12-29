# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""text_splitting cuts a text at a character that is in no brackets, such as the
commas between the parameters of a function.
"""


def split_top(text, what):
    parts, depth, last = [], 0, 0
    for i, c in enumerate(text):
        if c in '([{':
            depth += 1
        elif c in ')]}':
            depth -= 1
        elif c == what and not depth:
            parts.append(text[last:i])
            last = i + 1
    return parts + [text[last:]]
