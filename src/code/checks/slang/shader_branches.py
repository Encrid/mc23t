# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shader_branches finds the code of Slang that no command of the build compiles:
a file, or a branch of #if. It also checks that each header that a shader
includes compiles alone in Slang.

slang_style reads the text of each branch, but only slangc finds a wrong type.
The rule is the one of code_in_trees for C: see the section on the branches of
a build in src/guidelines/code.md.

main  A command for another target or with --debug proves a branch, since that
      build compiles it. A file with no reader is 1 fault, and not 1 for each
      of its branches. code_in_trees tells the branches of a header, since
      other languages can take them too.
"""
from building.c.taken_branches import branch_said
from building.slang.taken_branches import shader_reads
from building.slang.taken_headers import not_alone
from core.arguments import arguments
from core.file_classes import CODE, TEST, none_of, taken
from core.report import report
from core.settings import config_of
from syntax.slang.text_rules import END

LANGUAGE = ('slang',)


def main():
    args = arguments('--out', '--set')
    paths = taken(args.root, (CODE, TEST), LANGUAGE)
    if not paths:
        return report([], 0, absent=none_of(LANGUAGE))
    reads = shader_reads(args, config_of(args.root))
    faults = ['%s:1: X2 no command of any target compiles this file' % path
              for path in paths if path not in reads.files]
    faults += [branch_said(one, 'is taken by no command of any target', 'X2 ')
               for number, one in enumerate(reads.branches)
               if number not in reads.taken and one.path in reads.files and one.path.endswith(END)]
    return report(faults + not_alone(args.root, reads), len(paths))
