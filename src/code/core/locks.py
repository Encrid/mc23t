# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""locks lets only 1 run of the machine use a thing at a time, also between
worktrees and between projects.

Each lock is a lock of the system on an open file, so a run that crashes gives
it back. Its folder comes from the system and not from TMP, because each
worktree has a TMP of its own.

opened      On Linux, each user can open the lock.
uses_locked Takes the uses in the order of their names, so 2 runs never wait
            for each other. A lock of the system stops no thread of the same
            run, so a thread takes a lock of its own run first.
lone_use    A lock for a whole step of a check. A run that asks for a second
            one inside of it stops. Another run could take the 2 in the other
            order, and then each would wait for the other for ever.
one_of      Takes 1 of count slots, for example of the compilers that make a
            syntax tree.
some_of     Takes most of the count slots. The gate stops the later runs, so a
            run that needs all of them gets them.
at_gate     Only 1 run at a time waits for a thing, and the others wait at its
            gate. The first of them holds the turn. So no thread of a run that
            gives a thing back can pass the one that waits.
said_once   A run says 1 time why it waits, at the gate or behind it.
paused      The wait of a run that a case started does not count for the time
            limit of the case. The file MTC_WAITS shows that it waits.
holds_name  distclean removes the file of a lock. A run that waited for it then
            has a lock on a file with no name, and asks again. Each try means
            that a run removed the file just then, so TRIES is far too many. A
            disk that gives a file no fixed number would never end it.
waited_for  Another run holds the lock. It has no limit, since the system gives
            the lock back when that run ends, also after a crash.
lock_removed
            Windows removes no file that a program holds open. So a run that
            waits keeps the file there, and the folder stays for it.
folder_held Only 1 run at a time uses an output folder. A run that a case of
            this run started can use it too: MTC_FOLDER names the folder.
folders_left
            Gives back the folders that this process holds.
WAITED      The seconds that this run waited for other runs.
"""
import contextlib
import functools
import os
import threading
import time
from pathlib import Path

from core.folders import lock_folder, machine_folder
from core.machine import SYSTEM
from core.own_writes import cleared, empty_removed, lock_opened, rights_given
from core.report import die

WAIT, LOCK = 0.2, 'folder.lock'
TRIES, SHORT = 200, 0.01


def gave(handle):
    SYSTEM.give_lock(handle)
    os.close(handle)


def opened(name, place=None):
    place = place or lock_folder()
    shared_place = place in (lock_folder(), machine_folder())
    place.mkdir(parents=True, exist_ok=True)
    if shared_place:
        with contextlib.suppress(PermissionError):
            rights_given(place, 0o1777)
    path = place / (name + '.lock')
    handle = lock_opened(path)
    if shared_place:
        with contextlib.suppress(PermissionError):
            rights_given(path, 0o666)
    return handle


MINE, GUARD, WAITED, HELD, LONE = {}, threading.Lock(), [0.0], [], []


def run_lock(name):
    with GUARD:
        return MINE.setdefault(name, threading.Lock())


def paused():
    if os.environ.get('MTC_WAITS'):
        with contextlib.suppress(OSError):
            Path(os.environ['MTC_WAITS']).touch()
    time.sleep(WAIT)


def said_once(group, what):
    return functools.cache(functools.partial(print, '%s: waits for %s' % (group, what), flush=True))


def waited_for(handle):
    start = time.monotonic()
    while not SYSTEM.take_lock(handle):
        paused()
    add_wait(time.monotonic() - start)


@contextlib.contextmanager
def file_locked(name, place, say=None):
    handle = opened(name, place)
    try:
        if not SYSTEM.take_lock(handle):
            if say:
                say()
            waited_for(handle)
    except BaseException:
        os.close(handle)
        raise
    try:
        yield
    finally:
        gave(handle)


@contextlib.contextmanager
def at_gate(name, place, say):
    with run_lock('gate %s %s' % (name, place)), contextlib.ExitStack() as held:
        with file_locked(name + '.turn', place, say):
            held.enter_context(file_locked(name + '.gate', place, say))
        yield


def holds_name(handle, place):
    try:
        return os.path.samestat(os.fstat(handle), os.stat(Path(place) / LOCK))
    except FileNotFoundError:
        return False


def folder_free(place):
    handle = opened('folder', Path(place))
    if (os.environ.get('MTC_FOLDER') == str(place) or SYSTEM.take_lock(handle)) and holds_name(handle, place):
        return handle
    os.close(handle)
    return None


def lock_removed(handle, place):
    try:
        cleared(place / LOCK)
    except PermissionError:
        os.close(handle)
        cleared(place / LOCK, sure=False)
    else:
        os.close(handle)
    with contextlib.suppress(OSError):
        empty_removed(place)


def named_lock(place):
    for _ in range(TRIES):
        handle = opened('folder', Path(place))
        if not SYSTEM.take_lock(handle):
            print('waits for another run in %s' % place, flush=True)
            waited_for(handle)
        if holds_name(handle, place):
            return handle
        os.close(handle)
        time.sleep(SHORT)
    die('%s: %d times, the file with the lock was not the file with this name: another program replaces it again and '
        'again, or the disk gives a file no fixed number' % ((Path(place) / LOCK).as_posix(), TRIES))


def folder_held(place):
    if os.environ.get('MTC_FOLDER') == str(place):
        return
    handle = named_lock(place)
    (Path(place) / 'tmp').mkdir(exist_ok=True)
    HELD.append(handle)
    os.environ['MTC_FOLDER'] = str(place)


def folders_left():
    while HELD:
        gave(HELD.pop())
        if 'MTC_FOLDER' in os.environ:
            del os.environ['MTC_FOLDER']


@contextlib.contextmanager
def uses_locked(names, group, place=None):
    taken = []
    try:
        for name in sorted(names):
            inner = run_lock(name if place is None else str(Path(place) / name))
            if not inner.acquire():
                die('the lock of this run for %s was not free' % name)
            taken.append((inner, None))
            handle, say = opened(name, place), said_once(group, 'the use %s, which another run holds' % name)
            try:
                with at_gate(name, place, say):
                    if not SYSTEM.take_lock(handle):
                        say()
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


@contextlib.contextmanager
def lone_use(name, group, place):
    with GUARD:
        before = [*LONE]
        LONE.append(name)
    try:
        if before:
            die('this run holds the lock %s and asks for the lock %s: a run that takes them in the other order would '
                'wait for this one, and this one for it' % (before[0], name))
        with uses_locked([name], group, place):
            yield
    finally:
        LONE.remove(name)


def add_wait(seconds):
    with GUARD:
        WAITED[0] += seconds


def free_one(name, count):
    for at in range(count):
        inner = run_lock('%s.%d' % (name, at))
        if not inner.acquire(blocking=False):
            continue
        handle = opened('%s.%d' % (name, at), machine_folder())
        try:
            if SYSTEM.take_lock(handle):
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
    start, taken, say = time.monotonic(), [], said_once(group, 'a use %s, which other runs hold' % name)
    try:
        with at_gate(name, machine_folder(), say):
            while len(taken) < most:
                found = free_one(name, count)
                if found:
                    taken.append(found)
                    continue
                say()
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
def counted_uses(slots, group, taken):
    with contextlib.ExitStack() as held:
        for name, count in sorted(slots.items()):
            held.enter_context(some_of('use.' + name, count, group, taken or count))
        yield
