# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

import rule_base


def answer(family, tools, seeds, work, mode):
    cut = family.CUTS.get(mode)
    if mode != 'kept' and cut is None:
        return ['the mode %s names no cut of %s' % (mode, family.RULE)]
    lines = []
    try:
        shared, build, found = rule_base.loaded(tools, cut)
        lines = [] if found else ['the cut %s finds no text of %s.py to change' % (mode, cut[0])]
        return lines + family.checked(shared, build, seeds, work, mode)
    except Exception as error:
        return lines + ['%s: a stop by %s: %s' % (family.RULE, type(error).__name__, error)]


def main():
    root, rule, work = Path(sys.argv[1]), sys.argv[3], Path(sys.argv[4])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    tools = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(tools))
    __import__('shared')
    family = __import__('rule_' + rule)
    kept, runs = None, 0
    for number, line in enumerate(sys.stdin, 1):
        mode = line.strip()
        print('row %d:' % number)
        if mode != 'kept' or kept is None:
            runs += 1
            lines = answer(family, tools, seeds, work / str(runs), mode)
            kept = lines if mode == 'kept' else kept
        print('\n'.join(kept if mode == 'kept' else lines))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    main()
