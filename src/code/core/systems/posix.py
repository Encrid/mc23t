# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""posix calls the system of Linux for the tools. windows.py has the same
functions.

temp_folder   TMPDIR of a run is a different folder.
take_lock     False: another run holds the lock. Each other error stops the
              run. The end of the file gives the lock back.
free_memory   None: the system does not tell.
start_options The program starts a session of its own, and its group is that
              session. So no group must be made, joined or closed.
plain_archive No target of Linux has an archive in zstd.
hold_children A signal that ends the tool also ends what it started. Linux
              cannot do this for SIGKILL.
"""
import contextlib
import errno
import fcntl
import os
import signal
import sys

from core.report import die

BUSY = (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK)


def folds_case():
    return False


def temp_folder():
    return '/tmp'


def take_lock(handle):
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        if error.errno in BUSY:
            return False
        raise
    return True


def give_lock(handle):
    pass


def free_memory():
    try:
        with open('/proc/meminfo', encoding='ascii') as info:
            return next(int(line.split()[1]) * 1024 for line in info if line.startswith('MemAvailable:'))
    except (OSError, StopIteration, ValueError):
        return None


def compiler_path(path):
    return path


def start_options():
    return {'start_new_session': True}


def new_group():
    return None


def join_group(group, handle):
    pass


def resume(handle):
    pass


def end_group(group, pid):
    if pid:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(pid, signal.SIGKILL)


def close_group(group):
    pass


def hold_children():
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda number, _: sys.exit(128 + number))


def link_folder(source, place):
    os.symlink(source, place, target_is_directory=True)


def unlink_folder(place):
    os.unlink(place)


def plain_archive(archive, plain):
    die('%s is in zstd, and only a target of Windows has such an archive' % archive.name)


def let_delete(path):
    pass


def rename_file(source, target):
    os.replace(source, target)
