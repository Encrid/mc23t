# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""code_in_trees checks that the syntax trees show all the code of C and C++,
and that each header compiles alone.

The other checks on trees say only how many files they do not read. This one
names each file: those for another target, those with only directives, and the
code that nothing reads, which is a fault. It also names each branch of #if
that another target takes, and each one that no target takes.

dead_in     First this target, then each other language that includes the
            headers, then each other target. A command for the other target
            proves the branch, as a tree proves a header. A file that no tree
            shows has its own fault, but not a header that only a different
            language reads.
"""
from building.build_setup import ready
from building.c.code_trees import code_of, other_targets
from building.c.taken_branches import branch_said
from building.header_readers import lines_of_others
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, none_of, taken
from core.languages import HEADERS
from core.report import report

READS = ((CODE,), ('c', 'cxx'))


def dead_in(args, code):
    others, branches = [], code.branches
    for path in branches.left.keys() - code.seen - code.shared - set(code.directives):
        del branches.left[path]
    config = next(iter(code.targets.values())).config
    for path, lines in lines_of_others(args, config, list(branches.left)).items():
        branches.took(path, lines)
    for here in code.targets.values():
        for name, there, _ in other_targets(args, here) if branches.left else ():
            before = [one for found in branches.left.values() for one in found]
            if there and branches.left:
                compiles, _ = there.code([path for path in taken(args.root, *READS) if path.endswith(HEADERS)],
                                         code.reached)
                branches.take_away(there, compiles + there.tests(compiles))
            left = {id(one) for found in branches.left.values() for one in found}
            others += [branch_said(one, 'is for %s, and the run for that target reads it' % name)
                       for one in before if id(one) not in left]
    return others, [branch_said(one, 'is taken by no command of any target', 'X2 ')
                    for path in sorted(branches.left) for one in branches.left[path]]


def main():
    args = arguments(*OF_BUILD)
    if not taken(args.root, *READS):
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    code = code_of(args, config, values, 'dropped')
    code.others_told()
    others, dead = dead_in(args, code)
    for line in code.others + others + ['%s: it has only directives' % path for path in code.directives]:
        print(line)
    return report(code.faults + dead, len(code.seen))
