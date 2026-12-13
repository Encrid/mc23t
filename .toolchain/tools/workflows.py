# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re

from shared import arguments, config_of, ours, report

WORKFLOW = re.compile(r'\.github/workflows/[^/]+\.yml')
TARGET = re.compile(r'^\s*- target: (\S+)\s*$', re.M)
TOOLCHAIN = '.github/workflows/toolchain.yml'


def faults(root, paths, targets, every):
    found = []
    for path in paths:
        named = TARGET.findall((root / path).read_text(encoding='utf-8'))
        mine, whose = (every, 'toolchain') if path == TOOLCHAIN else (targets, 'project')
        if named:
            found += ['%s: the matrix does not build %s' % (path, target) for target in sorted(mine)
                      if target not in named]
            found += ['%s: %s is not a target of the %s' % (path, name, whose) for name in named if name not in mine]
    return found


def main():
    root = arguments().root
    paths = sorted(path for path in ours(root) if WORKFLOW.fullmatch(path))
    report(faults(root, paths, set(config_of(root)['targets']), set(config_of(root, True)['targets'])), len(paths),
           'workflows')


if __name__ == '__main__':
    main()
