# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import toolset

test = toolset.Tools(sys.argv[1]).view('test')

RUNS = []


def raced(config, values, outputs, group, where, case, broken, count, counted, failing, order):
    RUNS.append(sorted(broken))
    mutes = sys.argv[2] == 'all' and 0 in broken
    alone = sys.argv[2] == 'alone'
    return [(True, 'fails, as it must') if at in broken else (False, 'differs') if mutes and at > 0 or alone and at == 1
            else (True, 'as written') for at in order], [(0, where)], []


def main():
    test.raced = raced
    rows = [{'name': 'row %d' % at} for at in range(4)]
    found, _ = test.masked({'test': {'masks': 1}}, {}, {}, 'group', 'group/0', {'rows': rows}, 1, False, None)
    print('runs: %d' % len(RUNS))
    for row, (ok, how) in zip(rows, found):
        print('%s: %s' % (row['name'], how))


if __name__ == '__main__':
    main()
