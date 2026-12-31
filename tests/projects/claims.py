# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""claims is how a rule says that it does not hold.

ENDED   The claim that each rule has for a command that does not end.
Broken  Each text starts with the name of its claim, up to the first ": ". Then
        comes what the tools did, and their output.
need_refusal
        A command that refuses something ends with 1 and says why. The status
        alone proves nothing, since any other fault gives the same one.
"""


ENDED = 'a check ends by itself'


class Broken(Exception):
    pass


def claim(holds, *texts):
    if not holds:
        raise Broken(*texts)


def need_refusal(said, why, *texts):
    claim(said.status == 1 and texts and all(text in said.text for text in texts), '%s: %d, not %s: %s' % (
        why, said.status, ' and '.join(texts), said.text[-2000:]))


def run_part(part, *given):
    left = part(*given)
    claim(left is None, 'a part of the rule gives a value that nothing reads: %s' % left)
