# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""signed_bits checks the numbers at each bit operator of C and C++, for the rule
V6 of src/guidelines/coding_style_c.md.

The type of a number is not in the text of its use. So this check reads the
syntax trees.
"""
from pathlib import Path

from building.build_setup import ready
from building.c.code_trees import code_of
from checks.c.call_graph import line_of
from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.report import report

READS = ((CODE,), ('c', 'cxx'))


def main():
    args = arguments()
    paths = taken(args.root, *READS)
    if not paths:
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root, texts = Path(values['root']), {}
    code = code_of(args, config, values, 'bits')
    found = {(path, line_of(root, path, at, texts), what) for trees in code.found.values() for faults in trees
             for path, at, what in faults if path in paths}
    return report(['%s:%d: V6 %s' % fault for fault in sorted(found)] + code.said(), len(code.seen))
