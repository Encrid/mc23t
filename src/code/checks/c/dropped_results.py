# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""dropped_results checks that the code uses each result of a call, in C and in
C++: src/guidelines/code.md, The results.

The compiler accepts a cast to void, and a function of others that stands
alone. So this check reads the syntax trees.
"""
from pathlib import Path

from building.build_setup import ready
from building.c.code_trees import code_of
from checks.c.call_graph import line_of
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, none_of, taken
from core.report import report

READS = ((CODE,), ('c', 'cxx'))


def main():
    args = arguments(*OF_BUILD)
    paths = taken(args.root, *READS)
    if not paths:
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root, texts = Path(values['root']), {}
    code = code_of(args, config, values, 'dropped')
    found = {(path, line_of(root, path, at, texts), what) for trees in code.found.values() for faults in trees
             for path, at, what in faults if path in paths}
    return report(['%s:%d: F7 %s' % fault for fault in sorted(found)] + code.said(), len(code.seen))
