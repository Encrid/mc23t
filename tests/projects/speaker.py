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
own=<file>|<seconds>|<place>
                Makes the file, and tells if it was there. It keeps the file
                until 2 programs of the place did so, or until the seconds are
                over. So a slow start of the second one changes nothing.
seeds=<file>    Writes a digest for each seed of the file.
beside=<count> <seconds> <place>
                Waits until so many programs worked in the place at the same time.
                So a fault that lets them run together needs no luck.
end=<status>    Ends with this status. An act after it never runs.
crash           Ends as a program with a wrong pointer does.
"""
import ctypes
import hashlib
import os
import signal
import socket
import sys
import time
from pathlib import Path

PATIENCE = 10
LONGEST, WORK = 50, 0.3
SPLIT, HELD, TURNS, SIGNALS = ' | ', [], [], ('interrupt', 'termination', 'hang-up')


def said(text):
    print(text, flush=True)


def sent(data):
    if os.write(1, data) != len(data):
        os._exit(4)


def put(name, text, way='w'):
    with open(name, way, encoding='utf-8') as file:
        print(text, end='', file=file)


def listening(came):
    def got(name):
        came.append(name)
        if name == 'hang-up':
            sent(b'heard hang-up\n')
            os._exit(0)
        return True
    if os.name != 'nt':
        for number, name in zip((signal.SIGINT, signal.SIGTERM, signal.SIGHUP), SIGNALS):
            if signal.getsignal(number) != signal.SIG_IGN and signal.signal(
                    number, lambda *_, name=name: got(name)) is None:
                raise OSError('another library handles the signal %d' % number)
        return
    HELD.append(ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)(
        lambda event: event < len(SIGNALS) and got(SIGNALS[event])))
    if not ctypes.WinDLL('kernel32').SetConsoleCtrlHandler(HELD[-1], True):
        raise ctypes.WinError()


def heard(text, seconds=PATIENCE):
    came = []
    listening(came)
    said(text)
    end = time.monotonic() + seconds
    while not came and time.monotonic() < end:
        time.sleep(0.01)
    return 'heard ' + ' '.join(came or ['nothing'])


def cut(text):
    said(text)
    end = time.monotonic() + PATIENCE
    try:
        while time.monotonic() < end:
            sent(b'more\n')
            time.sleep(0.01)
    except OSError:
        os._exit(3)
    return 'nobody closed the output'


def timed(text):
    said(text)
    start, line = time.monotonic(), sys.stdin.readline()
    return 'no line' if not line else 'late' if time.monotonic() - start > 1 else 'soon'


def during(place):
    start, name = time.time(), os.urandom(8).hex()
    Path(place, name + '.start').touch()
    while not Path(place).with_name('go.txt').is_file() and time.time() < start + LONGEST:
        time.sleep(0.02)
    time.sleep(WORK)
    put(Path(place, name + '.end'), '%f %f' % (start, time.time()))
    return 'done'


def beside(given):
    count, seconds, place = given.split(' ', 2)
    start, folder, both = time.time(), Path(place), Path(place, 'met.txt')
    mine = folder / (os.urandom(8).hex() + '.start')
    mine.touch()
    while time.time() < start + int(seconds) and not both.is_file():
        if len(list(folder.glob('*.start'))) >= int(count) + len(list(folder.glob('*.end'))):
            both.touch()
        time.sleep(0.02)
    time.sleep(WORK)
    put(mine.with_suffix('.end'), '%f %f' % (start, time.time()))
    return 'done'


def made(name):
    try:
        os.close(os.open(name, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        return False
    return True


def owned(given):
    name, seconds, place = given.split('|')
    mine, end = made(name), time.monotonic() + int(seconds)
    Path(place, os.urandom(8).hex()).touch()
    while time.monotonic() < end and len(list(Path(place).iterdir())) < 2:
        time.sleep(0.02)
    if mine:
        Path(name).unlink()
    return 'done' if mine else 'taken'


def digests(name):
    given = Path(name).read_text(encoding='utf-8').split()
    return 'inputs: ' + ' '.join(hashlib.sha256(seed.encode()).hexdigest()[:16] for seed in given)


def met(name):
    end = time.monotonic() + PATIENCE
    while time.monotonic() < end and not Path(name).is_file():
        time.sleep(0.01)
    return 'met'


def bound(port):
    HELD.append(socket.socket())
    try:
        HELD[-1].bind(('127.0.0.1', int(port)))
    except OSError:
        return 'taken'
    return 'bound'


ANSWERS = {
    'say': str, 'read': lambda _: 'read ' + sys.stdin.readline().rstrip('\n'), 'hear': heard,
    'quiet': lambda text: heard(text, 1), 'cut': cut, 'timed': timed,
    'show': lambda name: 'shown ' + Path(name).read_text(encoding='utf-8') if Path(name).is_file() else 'no file',
    'first': lambda name: 'first' if made(name) else 'later', 'long': lambda text: '\n'.join(['x' * 1000] * int(text)),
    'there': lambda names: 'there %d' % sum(Path(name).is_file() for name in names.split('|')),
    'meet': met, 'bind': bound, 'during': during, 'beside': beside, 'own': owned, 'seeds': digests}


def acted(act):
    word, _, rest = act.partition('=')
    if word in ANSWERS:
        said(ANSWERS[word](rest))
    elif word == 'mute':
        print(rest)
    elif word == 'nap':
        time.sleep(int(rest))
    elif word == 'raw':
        sent(bytes.fromhex(rest) + b'\n')
    elif word == 'turn':
        TURNS.append(1)
        said('turn %d' % len(TURNS))
    elif word == 'make':
        name, _, text = rest.partition('=')
        put(name, text)
    elif word == 'add':
        put(rest, 'more', 'a')
    elif word == 'hold':
        HELD.append(open(rest, encoding='utf-8'))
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
