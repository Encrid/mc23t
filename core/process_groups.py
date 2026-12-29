# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""process_groups starts a program so that its end also ends each program that it
started.

Else a program of a case that hangs can leave a second one, which holds the
output open. The run then waits for it with no end.

Group      A job of Windows, or a session of Linux. The end of the first
           program ends the rest of the group too.
SUSPENDED  On Windows, the program waits until it is in its job. Else it could
           start another one before that.
own_group  Puts the tool itself into a job. If a person kills the tool, Windows
           ends all that it started. Linux cannot do this for SIGKILL.
end_all    Ends each group that runs, and each later one at its start.
"""
import contextlib
import ctypes
import os
import signal
import subprocess
import sys
import threading

from core.report import die

KILL_ON_CLOSE, EXTENDED_LIMITS, SUSPENDED = 0x2000, 9, 0x4
RUNNING, GUARD, OVER, OWN = set(), threading.Lock(), threading.Event(), []


class Limits(ctypes.Structure):
    _fields_ = [('user_time', ctypes.c_int64), ('job_time', ctypes.c_int64), ('flags', ctypes.c_uint32),
                ('least_set', ctypes.c_size_t), ('most_set', ctypes.c_size_t), ('active', ctypes.c_uint32),
                ('affinity', ctypes.c_size_t), ('priority', ctypes.c_uint32), ('scheduling', ctypes.c_uint32),
                ('io', ctypes.c_uint64 * 6), ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                ('peak_process', ctypes.c_size_t), ('peak_job', ctypes.c_size_t)]


def job_calls():
    k, handle = ctypes.WinDLL('kernel32', use_last_error=True), ctypes.c_void_p
    k.CreateJobObjectW.restype = k.GetCurrentProcess.restype = handle
    k.SetInformationJobObject.argtypes = [handle, ctypes.c_int, handle, ctypes.c_uint32]
    k.AssignProcessToJobObject.argtypes = [handle, handle]
    k.TerminateJobObject.argtypes = [handle, ctypes.c_uint]
    k.CloseHandle.argtypes = [handle]
    return k


def new_job():
    k, limits = job_calls(), Limits(flags=KILL_ON_CLOSE)
    job = k.CreateJobObjectW(None, None)
    if not (job and k.SetInformationJobObject(job, EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits))):
        die('Windows makes no job for a program: error %d' % ctypes.get_last_error())
    return job


def into_job(job, handle):
    if not job_calls().AssignProcessToJobObject(job, handle):
        die('Windows puts no program into its job: error %d' % ctypes.get_last_error())


class Group:
    def __init__(self):
        self.job, self.pid, self.guard = new_job() if os.name == 'nt' else None, 0, threading.Lock()

    def take(self, pid, handle=None):
        self.pid = pid
        if self.job:
            into_job(self.job, handle)
        with GUARD:
            RUNNING.add(self)

    def kill(self):
        with self.guard:
            if self.job:
                job_calls().TerminateJobObject(self.job, 1)
            elif self.pid and os.name != 'nt':
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(self.pid, signal.SIGKILL)

    def close(self):
        self.kill()
        with self.guard:
            if self.job:
                job_calls().CloseHandle(self.job)
            self.job, self.pid = None, 0
        with GUARD:
            RUNNING.discard(self)


class Program(subprocess.Popen):
    def __init__(self, argv, **given):
        self.group = Group()
        try:
            if os.name == 'nt':
                super().__init__(argv, creationflags=SUSPENDED, **given)
                self.group.take(self.pid, int(self._handle))
                ctypes.WinDLL('ntdll').NtResumeProcess(ctypes.c_void_p(int(self._handle)))
            else:
                super().__init__(argv, start_new_session=True, **given)
                self.group.take(self.pid)
        except BaseException:
            if getattr(self, '_handle', None):
                super().kill()
            self.group.close()
            raise
        if OVER.is_set():
            self.kill()

    def kill(self):
        self.group.kill()

    def wait(self, timeout=None):
        code = super().wait(timeout)
        self.group.close()
        return code


def end_all():
    OVER.set()
    with GUARD:
        groups = list(RUNNING)
    for group in groups:
        group.kill()


def own_group():
    if OWN:
        return
    OWN.append(new_job() if os.name == 'nt' else None)
    if os.name == 'nt':
        into_job(OWN[0], job_calls().GetCurrentProcess())
        return
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda number, _: sys.exit(128 + number))
