# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""speaker is the program of a drawn case. Each argument is 1 act, and the rule
knows what the act writes. With "rows", each line of the input is a list of acts
for 1 row.

say=<text>      Writes a line.
read            Reads a line, and writes it.
show=<file>     Writes the text of a file, or that there is none.
hear=<text>     Writes the text, waits for an interrupt, and writes that it came.
make=<file>=<text>
                Writes a file.
during=<place>  Works until go.txt is beside the place, and then a little more.
                It leaves the times of its start and its end in the place.
own=<file>      Makes the file, and stops if it is there. Then it waits a short
                time for a second program that wants it too.
seeds=<file>    Writes a digest for each seed of the file.
beside=<place>  Waits a short time for a second program that works in the
                place at the same time. So a fault that lets 2 run needs no luck.
end=<status>    Ends with this status. An act after it never runs.
crash           Ends as a program with a wrong pointer does.
"""
import hashlib
import os
import signal
import sys
import time
from pathlib import Path

PATIENCE = 10
LONGEST, WORK, SECOND = 50, 0.3, 3
SPLIT = ' | '


def said(text):
    print(text, flush=True)


def heard(text):
    came = []
    signal.signal(signal.SIGINT, lambda *_: came.append(1))
    said(text)
    end = time.monotonic() + PATIENCE
    while not came and time.monotonic() < end:
        time.sleep(0.01)
    said('heard %d' % len(came))


def during(place):
    start, name = time.time(), '%d_%d' % (os.getpid(), time.time_ns())
    Path(place, name + '.start').touch()
    while not Path(place).with_name('go.txt').is_file() and time.time() < start + LONGEST:
        time.sleep(0.02)
    time.sleep(WORK)
    Path(place, name + '.end').write_text('%f %f' % (start, time.time()), encoding='utf-8')
    said('done')


def beside(place):
    start, mine = time.time(), Path(place, '%d_%d.start' % (os.getpid(), time.time_ns()))
    mine.touch()
    while time.time() < start + SECOND and len(list(Path(place).glob('*.start'))) < 2 + len(
            list(Path(place).glob('*.end'))):
        time.sleep(0.02)
    time.sleep(WORK)
    mine.with_suffix('.end').write_text('%f %f' % (start, time.time()), encoding='utf-8')
    said('done')


def owned(name):
    mine, met = Path(name), Path(name + '.met')
    try:
        os.close(os.open(mine, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        met.touch()
        return said('taken')
    end = time.time() + SECOND
    while time.time() < end and not met.is_file():
        time.sleep(0.02)
    mine.unlink()
    said('done')


def digests(name):
    given = Path(name).read_text(encoding='utf-8').split()
    said('inputs: ' + ' '.join(hashlib.sha256(seed.encode()).hexdigest()[:16] for seed in given))


def acted(act):
    word, _, rest = act.partition('=')
    if word == 'say':
        said(rest)
    elif word == 'read':
        said('read ' + sys.stdin.readline().rstrip('\n'))
    elif word == 'show':
        said('shown ' + Path(rest).read_text(encoding='utf-8') if Path(rest).is_file() else 'no file')
    elif word == 'hear':
        heard(rest)
    elif word == 'make':
        name, _, text = rest.partition('=')
        Path(name).write_text(text, encoding='utf-8')
    elif word == 'during':
        during(rest)
    elif word == 'beside':
        beside(rest)
    elif word == 'own':
        owned(rest)
    elif word == 'seeds':
        digests(rest)
    elif word == 'end':
        os._exit(int(rest))
    elif word == 'crash':
        os.abort()


def main():
    if sys.argv[1] != 'rows':
        for act in sys.argv[1:]:
            acted(act)
        return
    for number, line in enumerate(sys.stdin, 1):
        said('row %d:' % number)
        for act in line.strip().split(SPLIT):
            acted(act)
        said('row %d done' % number)
    os._exit(int(sys.argv[2]))


if __name__ == '__main__':
    main()
