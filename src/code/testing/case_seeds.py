# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""case_seeds gives the seeds to a rule case, and keeps the seeds that failed.

RUN          2 runs at the same time must not write 1 file of seeds.
shares_of    The seeds of a case are its runs at the same time: each copy takes
             a share of them. With fewer seeds than copies, a seed runs in 2
             copies.
swept        Removes the seeds of a run only if all its cases passed.
failed_file  The seeds that failed. Each later run takes them first, until the
             whole case passes. clean keeps them. A seed can fail only for 1
             target, with --debug or with --sanitize. So each of these has a
             folder of its own, and a run removes only what it ran.
seeds_told   The lines for the case files, at the end of the run. No run writes
             into a file of the project.
"""
import random
import re
import time
from pathlib import Path

from core.files import read_whole, sha256, write_whole
from core.own_writes import cleared, own_word, text_written
from core.report import die
from testing.case_files import TOP

SEED = re.compile(r'^seed (\d+): ', re.M)
NARROWED, STATED = 'some rows of a table', 'the seeds of the case file'
SHARES = 'the digests of each copy'
NOTES = []
RUN = time.strftime('%Y%m%d-%H%M%S') + '-' + own_word()


def failed_file(values, group, case):
    folder = Path(values['build']) / 'tmp' / 'seeds' / 'failed' / Path(values['dist']).name / group
    return folder / (sha256(case['name'].encode())[:16] + '.txt')


def failed_before(values, group, case):
    path = failed_file(values, group, case)
    return [int(line) for line in read_whole(path).split()] if path.is_file() else []


def seeds_added(values, groups, count):
    if count and not any('seeds' in case for _, cases in groups for case in cases):
        die('--seeds adds seeds to the rule cases, and no case of the run states seeds')
    more = random.SystemRandom()
    return [(group, [dict(case, seeds=list(dict.fromkeys(
        failed_before(values, group, case) + case['seeds'] + [more.randrange(TOP) for _ in range(count or 0)])),
        **{STATED: case['seeds']}) if 'seeds' in case else case for case in cases]) for group, cases in groups]


def swept(values, wrong):
    if not wrong:
        cleared(Path(values['build']) / 'tmp' / 'seeds' / RUN, sure=False)


def seeds_file(values, group, index, case):
    if 'seeds' not in case:
        return values
    path = Path(values['build']) / 'tmp' / 'seeds' / RUN / group / ('%d.txt' % index)
    path.parent.mkdir(parents=True, exist_ok=True)
    text_written(path, ''.join('%d\n' % seed for seed in case['seeds']), '\n')
    return dict(values, seeds=path.as_posix())


def shares_of(values, count):
    if count < 2 or not values.get('seeds'):
        return [values] * count
    whole, given = Path(values['seeds']), []
    every, common = whole.read_text(encoding='utf-8').split(), {}
    for at in range(count):
        share = whole.with_suffix('.%d.txt' % at)
        write_whole(share, ''.join(seed + '\n' for seed in every[at::count] or [every[at % len(every)]]))
        given.append(dict(values, seeds=share.as_posix(), **{SHARES: common}))
    return given


def noted(file, case, failed):
    stated = case.get(STATED, case['seeds'])
    more = [seed for seed in failed if seed not in stated]
    line = '%s: the case %s: seeds = %s' % (file, case['name'], list(stated) + more)
    return line if more else None


def seeds_failed(values, group, file, case, ends):
    named = [int(seed) for seed in SEED.findall('\n'.join(said for _, said in ends))]
    path, places = failed_file(values, group, case), {seed: at for at, seed in enumerate(case['seeds'])}
    failed = sorted(set(named), key=lambda seed: (places.get(seed, len(places)), seed)) or case['seeds']
    kept = dict.fromkeys(failed_before(values, group, case) + failed)
    write_whole(path, ''.join('%d\n' % seed for seed in kept))
    line = noted(file, case, failed)
    NOTES.extend(['a seed failed. Write this line into the case file: ' + line] if line and named else [])
    return ': the seeds that fail are %s' % ', '.join(map(str, failed)) if named \
        else ', and no line seed <n>: names the seed of the fault'


def seeds_passed(values, group, file, case):
    failed = failed_before(values, group, case)
    if not failed or STATED not in case or NARROWED in case:
        return
    line = noted(file, case, failed)
    NOTES.extend(['a seed that failed before passes now. Add it, then it stays: ' + line] if line else [])
    cleared(failed_file(values, group, case))


def seeds_told():
    for line in NOTES:
        print(line)


def seeded(values, group, file, case, named, ends, broken):
    if 'seeds' not in case:
        return named
    if all(ok for _, ok, _ in named):
        if not broken:
            seeds_passed(values, group, file, case)
        return named
    tail = '' if broken else seeds_failed(values, group, file, case, ends)
    tail += '; the seeds of the run are in %s' % values['seeds']
    return [(name, ok, how if ok else how + tail) for name, ok, how in named]
