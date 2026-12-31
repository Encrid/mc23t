# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tree_rules checks the rules of C and C++ that the text alone does not show.

The facts name the rule: a static variable of a function that can change.
"""
from checks.c.signed_bits import reported


def main():
    return reported('rules', '%s:%d: %s')
