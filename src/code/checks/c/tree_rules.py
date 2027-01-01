# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tree_rules checks the rules of C and C++ that the text alone does not show.

The facts name the rule: a static variable of a function that can change.

counts_static  G4 leaves out the counting code of the tools, and no other file.
"""
from checks.c.signed_bits import reported
from instrumenting.counting_code import is_counting


def counts_static(root, path, what):
    return what.startswith('G4 ') and is_counting(root, path)


def main():
    return reported('rules', '%s:%d: %s', counts_static)
