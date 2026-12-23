# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import shutil
import sys
import time
from pathlib import Path

MEET = 20.0

log, word, wait = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
lines = Path('%s.%s.log' % (log, word))
start = time.time()
with open(lines, 'a', encoding='utf-8') as out:
    out.write('start %s\n' % word)
if wait == 'meet':
    mine = log.with_name('%s.%s.start' % (log.name, word))
    mine.touch()
    while time.time() - start < MEET and not [other for other in log.parent.glob(log.name + '.*.start')
                                               if other != mine]:
        time.sleep(0.05)
else:
    time.sleep(float(wait))
with open(lines, 'a', encoding='utf-8') as out:
    out.write('end %s\n' % word)
with open('%s.%s' % (log, word), 'w', encoding='utf-8') as times:
    times.write('%f\n%f\n' % (start, time.time()))
if len(sys.argv) >= 6:
    shutil.copyfile(sys.argv[4], sys.argv[5])
