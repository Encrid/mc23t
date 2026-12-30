# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""speaker is the program of a drawn case. Each argument is 1 act, and the rule
knows what the act writes. With "rows", each line of the input is a list of acts
for 1 row.

say=<text>      Writes a line.
read            Reads a line, and writes it.
show=<file>     Writes the text of a file, or that there is none.
hear=<text>     Writes the text, waits for a signal, and writes its name. A
                hang-up ends the program.
quiet=<text>    Does the same, but waits only 1 second.
cut=<text>      Writes the text, and then more until the output is closed. Then
                it ends with 3.
timed=<text>    Writes the text, reads a line, and tells if that took 1 second.
raw=<bytes>     Writes these bytes. They stand as hexadecimal numbers.
mute=<text>     Writes a line, and does not flush it.
long=<count>    Writes so many lines of 1000 letters.
first=<file>    Makes the file, and tells if it was there.
nap=<seconds>   Waits.
turn            Writes how many times the process did this act.
make=<file>=<text>
                Writes a file.
add=<file>      Writes more text at the end of a file.
meet=<file>     Waits until the file is there.
there=<files>   Writes how many of these files are there. A | divides them.
hold=<file>     Keeps the file open until the program ends.
bind=<port>     Takes the port until the program ends.
during=<place>  Works until go.txt is beside the place, and then a little more.
                It leaves the times of its start and its end in the place.
own=<file>      Makes the file, and stops if it is there. Then it waits a short
                time for a second program that wants it too.
seeds=<file>    Writes a digest for each seed of the file.
beside=<count> <seconds> <place>
                Waits until so many programs worked in the place at the same time.
                So a fault that lets them run together needs no luck.
end=<status>    Ends with this status. An act after it never runs.
crash           Ends as a program with a wrong pointer does.
"""
import hashlib
import os
import signal
import socket
import sys
import time
from pathlib import Path

PATIENCE = 10
LONGEST, WORK, SECOND = 50, 0.3, 3
SPLIT, HELD, TURNS, SIGNALS = ' | ', [], [], ('interrupt', 'termination', 'hang-up')


def said(text):
    print(text, flush=True)


def listening(came):
    def got(name):
        came.append(name)
        if name == 'hang-up':
            os.write(1, b'heard hang-up\n')
            os._exit(0)
    if os.name != 'nt':
        for number, name in zip((signal.SIGINT, signal.SIGTERM, signal.SIGHUP), SIGNALS):
            if signal.getsignal(number) != signal.SIG_IGN:
                signal.signal(number, lambda *_, name=name: got(name))
        return
    import ctypes
    HELD.append(ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)(
        lambda event: event < len(SIGNALS) and (got(SIGNALS[event]) or 1)))
    ctypes.WinDLL('kernel32').SetConsoleCtrlHandler(HELD[-1], True)


def heard(text, seconds=PATIENCE):
    came = []
    listening(came)
    said(text)
    end = time.monotonic() + seconds
    while not came and time.monotonic() < end:
        time.sleep(0.01)
    said('heard ' + ' '.join(came or ['nothing']))


def cut(text):
    said(text)
    end = time.monotonic() + PATIENCE
    try:
        while time.monotonic() < end:
            os.write(1, b'more\n')
            time.sleep(0.01)
    except OSError:
        os._exit(3)


def timed(text):
    said(text)
    start = time.monotonic()
    sys.stdin.readline()
    said('late' if time.monotonic() - start > 1 else 'soon')


def during(place):
    start, name = time.time(), os.urandom(8).hex()
    Path(place, name + '.start').touch()
    while not Path(place).with_name('go.txt').is_file() and time.time() < start + LONGEST:
        time.sleep(0.02)
    time.sleep(WORK)
    Path(place, name + '.end').write_text('%f %f' % (start, time.time()), encoding='utf-8')
    said('done')


def beside(given):
    count, seconds, place = given.split(' ', 2)
    start, folder, met = time.time(), Path(place), Path(place, 'met.txt')
    mine = folder / (os.urandom(8).hex() + '.start')
    mine.touch()
    while time.time() < start + int(seconds) and not met.is_file():
        if len(list(folder.glob('*.start'))) >= int(count) + len(list(folder.glob('*.end'))):
            met.touch()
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


def first(name):
    try:
        os.close(os.open(name, os.O_CREAT | os.O_EXCL))
        said('first')
    except FileExistsError:
        said('later')


def met(name):
    end = time.monotonic() + PATIENCE
    while time.monotonic() < end and not Path(name).is_file():
        time.sleep(0.01)
    said('met')


def bound(port):
    HELD.append(socket.socket())
    try:
        HELD[-1].bind(('127.0.0.1', int(port)))
        said('bound')
    except OSError:
        said('taken')


WAITS = {'hear': heard, 'quiet': lambda text: heard(text, 1), 'cut': cut, 'timed': timed, 'mute': print, 'first': first,
         'long': lambda text: said('\n'.join(['x' * 1000] * int(text))),
         'nap': lambda text: time.sleep(int(text)), 'raw': lambda text: os.write(1, bytes.fromhex(text) + b'\n')}


def acted(act):
    word, _, rest = act.partition('=')
    if word == 'say':
        said(rest)
    elif word in WAITS:
        WAITS[word](rest)
    elif word == 'turn':
        TURNS.append(1)
        said('turn %d' % len(TURNS))
    elif word == 'read':
        said('read ' + sys.stdin.readline().rstrip('\n'))
    elif word == 'show':
        said('shown ' + Path(rest).read_text(encoding='utf-8') if Path(rest).is_file() else 'no file')
    elif word == 'make':
        name, _, text = rest.partition('=')
        Path(name).write_text(text, encoding='utf-8')
    elif word == 'add':
        with open(rest, 'a', encoding='utf-8') as file:
            file.write('more')
    elif word == 'meet':
        met(rest)
    elif word == 'there':
        said('there %d' % sum(Path(name).is_file() for name in rest.split('|')))
    elif word == 'hold':
        HELD.append(open(rest, encoding='utf-8'))
    elif word == 'bind':
        bound(rest)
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
