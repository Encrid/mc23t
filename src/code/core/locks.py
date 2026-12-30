# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""locks lets only 1 run of the machine use a thing at a time, also between
worktrees and between projects.

Each lock is a lock of the system on an open file, so a run that crashes gives
it back. Its folder comes from the system and not from TMP, because each
worktree has a TMP of its own. The name of the folder stays: older copies of
the tools look there too.

MC23T_LOCKS     A different folder for the uses. A case of the tools sets it.
MC23T_MACHINE   A different folder for the slots of the machine.
BUSY        Only these errors mean that another run holds the lock. Each other
            error stops the run.
stated_temp TEMP of the user in the registry, or of the system. /tmp on Linux.
opened      On Linux, each user can open the lock. It asks to make the file
            only if it is not there. Linux can refuse that flag in /tmp for a
            file of a different user.
uses_locked Takes the uses in the order of their names, so 2 runs never wait
            for each other. A lock of the system stops no thread of the same
            run, so a thread takes a lock of its own run first.
one_of      Takes 1 of count slots, for example of the compilers that make a
            syntax tree.
some_of     Takes most of the count slots. The gate stops the later runs, so a
            run that needs all of them gets them.
at_gate     Only 1 run at a time waits for a thing, and the others wait at its
            gate. So a run that gives a thing back and takes it again at once
            cannot pass the one that waits.
paused      The wait of a run that a case started does not count for the time
            limit of the case. The file C23_WAITS shows that it waits.
folder_held Only 1 run at a time uses an output folder. A run that a case of
            this run started can use it too: C23_FOLDER names the folder.
WAITED      The seconds that this run waited for other runs.
"""
import contextlib
import errno
import os
import sys
import threading
import time
from pathlib import Path

if os.name == 'nt':
    import msvcrt
    import winreg
else:
    import fcntl

WAIT, SYSTEM = 0.2, r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'
BUSY = (errno.EACCES, errno.EDEADLOCK) if os.name == 'nt' else (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK)


def folder():
    return Path(os.environ.get('MC23T_LOCKS') or machine())


def stated_temp():
    if os.name != 'nt':
        return '/tmp'
    with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as key:
        stated = os.path.expandvars(winreg.QueryValueEx(key, 'TEMP')[0])
        if stated:
            return stated
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SYSTEM) as key:
        return os.path.expandvars(winreg.QueryValueEx(key, 'TEMP')[0])


def machine():
    return Path(os.environ.get('MC23T_MACHINE') or stated_temp()) / 'mc23t-locks'


def took(handle):
    try:
        if os.name == 'nt':
            os.lseek(handle, 0, os.SEEK_SET)
            msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        if error.errno in BUSY:
            return False
        raise
    return True


def gave(handle):
    if os.name == 'nt':
        os.lseek(handle, 0, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)
    os.close(handle)


def opened(name, place=None):
    place = place or folder()
    shared_place = place in (folder(), machine())
    place.mkdir(parents=True, exist_ok=True)
    if shared_place:
        with contextlib.suppress(PermissionError):
            place.chmod(0o1777)
    path = place / (name + '.lock')
    try:
        handle = os.open(path, os.O_RDWR)
    except FileNotFoundError:
        handle = os.open(path, os.O_RDWR | os.O_CREAT, 0o666)
    if shared_place:
        with contextlib.suppress(PermissionError):
            path.chmod(0o666)
    return handle


MINE, GUARD, WAITED, HELD = {}, threading.Lock(), [0.0], []


def run_lock(name):
    with GUARD:
        return MINE.setdefault(name, threading.Lock())


def paused():
    if os.environ.get('C23_WAITS'):
        with contextlib.suppress(OSError):
            Path(os.environ['C23_WAITS']).touch()
    time.sleep(WAIT)


def waited_for(handle):
    start = time.monotonic()
    while not took(handle):
        paused()
    add_wait(time.monotonic() - start)


@contextlib.contextmanager
def at_gate(name, place=None):
    inner = run_lock('gate %s %s' % (name, place))
    with inner:
        handle = opened(name + '.gate', place)
        try:
            if not took(handle):
                waited_for(handle)
        except BaseException:
            os.close(handle)
            raise
        try:
            yield
        finally:
            gave(handle)


def folder_free(place):
    handle = opened('folder', Path(place))
    if os.environ.get('C23_FOLDER') == str(place) or took(handle):
        return handle
    os.close(handle)
    return None


def folder_held(place):
    if os.environ.get('C23_FOLDER') == str(place):
        return
    handle = opened('folder', Path(place))
    if not took(handle):
        print('waits for another run in %s' % place, flush=True)
        waited_for(handle)
    HELD.append(handle)
    os.environ['C23_FOLDER'] = str(place)


@contextlib.contextmanager
def uses_locked(names, group, place=None):
    taken = []
    try:
        for name in sorted(names):
            inner = run_lock(name if place is None else str(Path(place) / name))
            inner.acquire()
            taken.append((inner, None))
            handle = opened(name, place)
            try:
                with at_gate(name, place):
                    if not took(handle):
                        print('%s: waits for the use %s, which another run holds' % (group, name), flush=True)
                        waited_for(handle)
            except BaseException:
                os.close(handle)
                raise
            taken[-1] = (inner, handle)
        yield
    finally:
        for inner, handle in reversed(taken):
            if handle is not None:
                gave(handle)
            inner.release()


def add_wait(seconds):
    with GUARD:
        WAITED[0] += seconds


def free_one(name, count):
    for at in range(count):
        inner = run_lock('%s.%d' % (name, at))
        if not inner.acquire(blocking=False):
            continue
        handle = opened('%s.%d' % (name, at), machine())
        try:
            if took(handle):
                return inner, handle
        except BaseException:
            os.close(handle)
            inner.release()
            raise
        os.close(handle)
        inner.release()
    return None


@contextlib.contextmanager
def some_of(name, count, group, most):
    start, taken = time.monotonic(), []
    try:
        with at_gate(name, machine()):
            while len(taken) < most:
                found = free_one(name, count)
                if found:
                    taken.append(found)
                    continue
                if time.monotonic() - start < WAIT:
                    print('%s: waits for a use %s, which other runs hold' % (group, name), flush=True)
                paused()
        if time.monotonic() - start > WAIT:
            add_wait(time.monotonic() - start)
        yield
    finally:
        for inner, handle in taken:
            gave(handle)
            inner.release()


def one_of(name, count, group):
    return some_of(name, count, group, 1)


@contextlib.contextmanager
def counted_uses(slots, group, whole):
    with contextlib.ExitStack() as held:
        for name, count in sorted(slots.items()):
            held.enter_context(some_of('use.' + name, count, group, count if whole else 1))
        yield


def main():
    if len(sys.argv) < 4:
        sys.exit('usage: python locks.py <folder> <seconds> <use> ...')
    os.environ['MC23T_LOCKS'] = sys.argv[1]
    names = sys.argv[3:]
    with uses_locked(names, 'locks'):
        print('held ' + ' '.join(sorted(names)), flush=True)
        done = threading.Event()
        threading.Thread(target=lambda: (sys.stdin.readline(), done.set()), daemon=True).start()
        done.wait(float(sys.argv[2]))
