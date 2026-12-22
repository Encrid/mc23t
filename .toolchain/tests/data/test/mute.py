# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys

mode, muted = sys.argv[1], set()
for at, line in enumerate(sys.stdin, 1):
    print('row %d:' % at)
    name = line.strip()
    if name.startswith('mute'):
        print('muting')
        if mode == 'all':
            muted.add('*')
        elif mode == 'named':
            muted.add(name.partition(':')[2])
    else:
        print('muted' if '*' in muted or name in muted else 'got ' + name)
    print('row %d done' % at)
    sys.stdout.flush()
