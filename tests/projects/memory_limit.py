# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""memory_limit ends a rule whose programs take too much memory together.

A planted fault can make a loop that takes memory with no end. That stopped a
whole PC 1 time, with all that the person had open.

MOST         The limit for each system. A person can have other programs open, so
             half of a large machine is too much for a rule. It is a fixed number,
             since free memory would let another program decide the result. The
             highest peak of a good rule was 5.8 GB on Windows and 0.9 GB on Linux,
             also with its faults. So the limit is at least 1.3 times that. Measure
             it again after a new zig or a new WIDTH or MOST of rule.py, and if a
             rule ends with this fault and no program of it loops.
PART         On a small machine, the limit is this part of the memory.
memory_held  Call it 1 time, in the guard. All that the rule starts later counts.
             At the limit the rule says so and ends with 2, since a rule that
             gets no memory proves nothing. No program of it stays.
on_windows   1 job has the rule and all its programs, and Windows counts what they
             ask for. It tells the job as soon as they have more than the limit.
             MORE is the part above the limit where Windows refuses each new
             request, until the thread has ended all of them. The job does not
             end the programs at the good end of a rule, since the case must
             find what a rule leaves.
on_linux     This program becomes the parent of the rule, and looks at all below
             it. A program that loses its parent comes to this one, so it still
             counts. Linux has no such count for a user without rights.
PAUSE        The seconds between 2 looks. In a test, 8 programs together took 3 GB in
             a second. So a look sees them at most about 0.3 GB too late, and the
             other half of the memory has room for that.
taken        What a program has for itself in memory and in the swap. Pages that
             2 programs share count 2 times, so the sum is never too small. The
             folder /tmp of the box does not count. Linux keeps it below half of
             the memory.
"""
import contextlib
import ctypes
import os
import platform
import signal
import sys
import threading
import time

from core.process_tree import adopt_orphans

PART, MORE, PAUSE, LAST = 2, 4, 0.1, 30
MOST = {'Windows': 8 << 30, 'Linux': 2 << 30}
SAYS = 'memory_limit.py: the programs of this rule take more than %d MB together, so it ends and proves nothing\n'
JOB_MEMORY, EXTENDED, PORT, NOTIFIED, TOLD, FOREVER = 0x200, 9, 7, 12, (10, 11), 0xFFFFFFFF
KINDS = 'RssAnon:', 'RssShmem:', 'VmSwap:'


class Limits(ctypes.Structure):
    _fields_ = [('times', ctypes.c_int64 * 2), ('flags', ctypes.c_uint32), ('sets', ctypes.c_size_t * 2),
                ('active', ctypes.c_uint32), ('affinity', ctypes.c_size_t), ('classes', ctypes.c_uint32 * 2),
                ('io', ctypes.c_uint64 * 6), ('one', ctypes.c_size_t), ('whole', ctypes.c_size_t),
                ('peaks', ctypes.c_size_t * 2)]


class Notice(ctypes.Structure):
    _fields_ = [('io', ctypes.c_uint64 * 2), ('time', ctypes.c_int64), ('memory', ctypes.c_uint64),
                ('rates', ctypes.c_uint32 * 2), ('flags', ctypes.c_uint32)]


class Port(ctypes.Structure):
    _fields_ = [('key', ctypes.c_void_p), ('port', ctypes.c_void_p)]


class Memory(ctypes.Structure):
    _fields_ = [('length', ctypes.c_uint32), ('load', ctypes.c_uint32), ('sizes', ctypes.c_uint64 * 7)]


def need(done):
    if not done:
        raise ctypes.WinError(ctypes.get_last_error())
    return done


def windows_calls():
    k, handle = ctypes.WinDLL('kernel32', use_last_error=True), ctypes.c_void_p
    k.CreateJobObjectW.restype = k.GetCurrentProcess.restype = k.CreateIoCompletionPort.restype = handle
    k.CreateIoCompletionPort.argtypes = [handle, handle, handle, ctypes.c_uint32]
    k.SetInformationJobObject.argtypes = [handle, ctypes.c_int, handle, ctypes.c_uint32]
    k.AssignProcessToJobObject.argtypes = [handle, handle]
    k.GetQueuedCompletionStatus.argtypes = [handle, handle, handle, handle, ctypes.c_uint32]
    k.TerminateJobObject.argtypes = [handle, ctypes.c_uint32]
    return k


def memory_of_machine():
    if platform.system() == 'Windows':
        found = Memory(length=ctypes.sizeof(Memory))
        need(windows_calls().GlobalMemoryStatusEx(ctypes.byref(found)))
        return found.sizes[0]
    return os.sysconf('SC_PHYS_PAGES') * os.sysconf('SC_PAGE_SIZE')


def say(most):
    need(os.write(1, (SAYS % (most >> 20)).encode()))


def wait(k, job, port, most):
    message, key, more = ctypes.c_uint32(), ctypes.c_void_p(), ctypes.c_void_p()
    while message.value not in TOLD:
        need(k.GetQueuedCompletionStatus(port, ctypes.byref(message), ctypes.byref(key), ctypes.byref(more), FOREVER))
    try:
        say(most)
    finally:
        need(k.TerminateJobObject(job, 2))


def on_windows(most):
    k = windows_calls()
    job = need(k.CreateJobObjectW(None, None))
    port = need(k.CreateIoCompletionPort(ctypes.c_void_p(-1), None, None, 1))
    for kind, given in ((PORT, Port(None, port)), (NOTIFIED, Notice(memory=most, flags=JOB_MEMORY)),
                        (EXTENDED, Limits(whole=most + most // MORE, flags=JOB_MEMORY))):
        need(k.SetInformationJobObject(job, kind, ctypes.byref(given), ctypes.sizeof(given)))
    need(k.AssignProcessToJobObject(job, k.GetCurrentProcess()))
    threading.Thread(target=wait, args=(k, job, port, most), daemon=True).start()


def rows_of_programs():
    for name in filter(str.isdigit, os.listdir('/proc')):
        try:
            with open('/proc/%s/status' % name, encoding='utf-8', errors='replace') as status:
                rows = dict(line.split(maxsplit=1) for line in status if line.startswith(('PPid:', *KINDS)))
        except (FileNotFoundError, ProcessLookupError):
            continue
        yield int(name), int(rows['PPid:']), sum(int(rows[kind].split()[0]) for kind in KINDS if kind in rows) << 10


def taken():
    rows, found, before = [*rows_of_programs()], {}, None
    while len(found) != before:
        before = len(found)
        found |= {pid: size for pid, parent, size in rows if parent == os.getpid() or parent in found}
    return found


def end_all():
    end = time.monotonic() + LAST
    while (left := taken()) and time.monotonic() < end:
        for pid in left:
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        with contextlib.suppress(ChildProcessError):
            while os.waitpid(-1, os.WNOHANG)[0]:
                pass


def on_linux(most):
    adopt_orphans()
    sys.stdout.flush()
    rule = os.fork()
    if not rule:
        return
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    while True:
        pid, status = os.waitpid(-1, os.WNOHANG)
        if pid == rule:
            code = os.waitstatus_to_exitcode(status)
            os._exit(code if code >= 0 else 128 - code)
        if not pid and sum(taken().values()) > most:
            end_all()
            with contextlib.suppress(OSError):
                say(most)
            os._exit(2)
        if not pid:
            time.sleep(PAUSE)


def memory_held():
    most = min(memory_of_machine() // PART, MOST[platform.system()])
    if platform.system() == 'Windows':
        on_windows(most)
    else:
        on_linux(most)
