# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""posix starts a program that a case controls with the signals of Linux.
windows.py has the same functions.

IGNORED  The shell turns the interrupt off, and the program inherits that.
"""
import signal

from core.process_groups import Program

SIGNALS = {'interrupt': 'SIGINT', 'termination': 'SIGTERM', 'hang-up': 'SIGHUP'}
IGNORED = 'trap "" INT; exec "$0" "$@"'


def start_program(argv, names, ignored, given):
    return Program(['sh', '-c', IGNORED] + list(argv) if ignored else argv, **given)


def send_signal(program, name):
    program.send_signal(getattr(signal, SIGNALS[name]))
