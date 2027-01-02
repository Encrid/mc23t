# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""signed_bits checks the numbers at each bit operator of C and C++, for the rule
V6 of src/guidelines/coding_style_c.md.

The type of a number is not in the text of its use. So this check reads the
syntax trees.

reported  Each fact of the trees that is a list of faults is told in this way.
          left_out names the faults that the rule itself does not count.
"""
from pathlib import Path

from building.build_setup import ready
from building.c.code_trees import code_of
from checks.c.call_graph import line_of
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, none_of, taken
from core.report import report

READS = ((CODE,), ('c', 'cxx'))


def reported(fact, form, left_out=lambda root, path, what: False):
    args = arguments(*OF_BUILD)
    paths = taken(args.root, *READS)
    if not paths:
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root, texts = Path(values['root']), {}
    code = code_of(args, config, values, fact)
    found = {(path, line_of(root, path, at, texts), what) for trees in code.found.values() for faults in trees
             for path, at, what in faults if path in paths and not left_out(args.root, path, what)}
    return report([form % fault for fault in sorted(found)] + code.said(), len(code.seen))


def main():
    return reported('bits', '%s:%d: V6 %s')
