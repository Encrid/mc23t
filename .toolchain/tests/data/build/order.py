# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys

log, first, second = sys.argv[1], sys.argv[2], sys.argv[3]
spans = []
for word in (first, second):
    with open('%s.%s' % (log, word), encoding='utf-8') as times:
        spans.append([float(line) for line in times.read().split()])
print('together' if spans[0][0] < spans[1][1] and spans[1][0] < spans[0][1] else 'apart')
