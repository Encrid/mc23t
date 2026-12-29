# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""case_seeds gives the seeds to a rule case, and keeps the seeds that failed.

seeds_added  Adds random seeds to the fixed ones, so each run looks at inputs
             that no run had before.
RUN          2 runs at the same time must not write 1 file of seeds.
swept        Removes the seeds of a run only if all its cases passed.
"""
import os
import random
import shutil
import time
from pathlib import Path

from core.report import die
from testing.cases import SEED, TOP

RUN = time.strftime('%Y%m%d-%H%M%S') + '-%d-%s' % (os.getpid(), os.urandom(4).hex())


def seeds_added(groups, count):
    if not count:
        return groups
    if not any('seeds' in case for _, cases in groups for case in cases):
        die('--seeds adds seeds to the rule cases, and no case of the run states seeds')
    more = random.SystemRandom()
    return [(group, [dict(case, seeds=case['seeds'] + [more.randrange(TOP) for _ in range(count)])
                     if 'seeds' in case else case for case in cases]) for group, cases in groups]


def swept(values, wrong):
    if not wrong:
        shutil.rmtree(Path(values['build']) / 'tmp' / 'seeds' / RUN, ignore_errors=True)


def seeds_file(values, group, index, case):
    if 'seeds' not in case:
        return values, None
    path = Path(values['build']) / 'tmp' / 'seeds' / RUN / group / ('%d.txt' % index)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join('%d\n' % seed for seed in case['seeds']), encoding='utf-8', newline='\n')
    return dict(values, seeds=path.as_posix()), path


def seeded(path, named, ends, broken):
    if path is None or all(ok for _, ok, _ in named):
        return named
    failed = list(dict.fromkeys(SEED.findall('\n'.join(said for _, said in ends))))
    tail = '' if broken else ': the seeds that fail are %s: write them in the seeds of the case' % ', '.join(
        failed) if failed else ', and no line seed <n>: names the seed of the fault'
    tail += '; the seeds of the run are in %s' % path.as_posix()
    return [(name, ok, how if ok else how + tail) for name, ok, how in named]
