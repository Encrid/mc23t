# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import shutil
import sys
import time

log, word, seconds = sys.argv[1], sys.argv[2], float(sys.argv[3])
start = time.time()
with open(log, 'a', encoding='utf-8') as out:
    out.write('start %s\n' % word)
time.sleep(seconds)
with open(log, 'a', encoding='utf-8') as out:
    out.write('end %s\n' % word)
with open('%s.%s' % (log, word), 'w', encoding='utf-8') as times:
    times.write('%f\n%f\n' % (start, time.time()))
if len(sys.argv) >= 6:
    shutil.copyfile(sys.argv[4], sys.argv[5])
