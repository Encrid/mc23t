# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

MASK = (1 << 64) - 1


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def made(seed):
    draw = drawn(seed)
    return [next(draw) % 100 for _ in range(next(draw) % 12)]


def turned(items, mode):
    once = items[::-1]
    if mode in ('broken', 'silent') and len(items) > 5:
        once = once[1:]
    return once[::-1]


def main():
    mode, seeds = sys.argv[1], [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    failed = 0
    for seed in seeds:
        items = made(seed)
        if turned(items, mode) != items:
            failed += 1
            print('the rule fails' if mode == 'silent' else
                  'seed %d: the list %s, turned 2 times, is not the same list' % (seed, items))
    print('%d seeds, %d fail' % (len(seeds), failed))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
