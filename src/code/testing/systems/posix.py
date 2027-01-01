# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""posix starts a program that a case controls with the signals of Linux.
windows.py has the same functions.

IGNORED  The shell turns the interrupt off, and the program inherits that.
HEARS    A program also inherits each signal that this tool ignores, as below
         `nohup`. But a case is the same everywhere. So its program starts with
         the action of the system for each signal that a script can send. No
         shell can do that. Python ignores 2 more signals in its own process,
         and this gives them back too.
start_program
         The shell and the small Python above say in words of their own that a
         program is not there. So this looks before they start.
"""
import os
import shutil
import signal
import sys
from pathlib import Path

from core.process_groups import Program

SIGNALS = {'interrupt': 'SIGINT', 'termination': 'SIGTERM', 'hang-up': 'SIGHUP'}
IGNORED = 'trap "" INT; exec "$0" "$@"'
HEARS = ('import os, signal as s, sys; '
         '[s.signal(one, s.SIG_DFL) for one in (s.SIGPIPE, s.SIGXFSZ, *map(int, sys.argv[1].split()))]; '
         'os.execvp(sys.argv[2], sys.argv[2:])')


def start_program(argv, names, ignored, given):
    place = Path(given['cwd'], argv[0]).as_posix() if '/' in argv[0] else argv[0]
    if not shutil.which(place, os.F_OK, (given['env'] or {}).get('PATH')):
        raise FileNotFoundError(argv[0])
    argv = ['sh', '-c', IGNORED, *argv] if ignored else argv
    lost = [one for one in (getattr(signal, name) for name in SIGNALS.values())
            if signal.getsignal(one) == signal.SIG_IGN]
    if lost:
        argv = [sys.executable, '-I', '-c', HEARS, ' '.join('%d' % one for one in lost), *argv]
    return Program(argv, **given)


def send_signal(program, name):
    program.send_signal(getattr(signal, SIGNALS[name]))
