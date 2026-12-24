# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
import os
import sys
from pathlib import Path

import rule_base

import guard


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


def remembered(path, make):
    try:
        return path.read_text(encoding='utf-8').split('\n')
    except OSError:
        lines = make()
    part = path.with_name('%s.%d.part' % (path.name, os.getpid()))
    part.write_text('\n'.join(lines), encoding='utf-8')
    try:
        os.replace(part, path)
    except OSError:
        part.unlink()
    return lines


def key_of(tools, seeds, rule):
    files = sorted(tools.glob('*.py')) + sorted(Path(__file__).parent.glob('*.py'))
    return hashlib.sha256(b''.join(path.read_bytes() for path in files) + repr((seeds, rule)).encode()).hexdigest()[:16]


def main():
    root, rule, work = Path(sys.argv[1]), sys.argv[3], Path(sys.argv[4])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    world = any(part.startswith('world_') for part in work.resolve().parts[-2:])
    tools = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(tools))
    __import__('shared')
    family = __import__('rule_' + {'again': 'graph'}.get(rule, rule))
    family.TABLE = rule
    found = {}
    for number, line in enumerate(sys.stdin, 1):
        mode = line.strip()
        print('row %d:' % number)
        if mode not in found:
            place = work / str(len(found) + 1)
            found[mode] = remembered(Path(sys.argv[2]).parent / 'store' / ('kept_%s_%s.txt' % (rule, key_of(tools, seeds, rule))),
                                     lambda: answer(family, tools, seeds, place, mode)) \
                if mode == 'kept' and world and not found else answer(family, tools, seeds, place, mode)
        print('\n'.join(found[mode]))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    # The worlds of 1 case share a result in the folder of the seeds.
    guard.guarded(sys.argv[4], Path(sys.argv[2]).parent / 'store')
    main()
