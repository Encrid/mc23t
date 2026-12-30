# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""code_in_trees checks that the syntax trees show all the code of C and C++,
and that each header compiles alone.

The other checks on trees say only how many files they do not read. This one
names each file: those for another target, those with only directives, and the
code that nothing reads, which is a fault. It also names each branch of #if
that another target takes, and each one that no target takes.
"""
from building.build_setup import ready
from building.c.code_trees import code_of
from building.c.dead_branches import dead_in
from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.report import report

READS = ((CODE,), ('c', 'cxx'))


def main():
    args = arguments()
    if not taken(args.root, *READS):
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    code = code_of(args, config, values, {language: lambda *_: None for language in READS[1]}, 'shown')
    code.said()
    others, dead = dead_in(args, code)
    for line in code.others + others + ['%s: it has only directives' % path for path in code.directives]:
        print(line)
    return report(code.faults + dead, len(code.seen))
