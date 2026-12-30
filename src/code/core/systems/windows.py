# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""windows calls the system of Windows for the tools. posix.py has the same
functions.

temp_folder   TEMP of the user in the registry, or of the system. TMP of a run
              is a different folder.
take_lock     False: another run holds the lock. Each other error stops the
              run.
free_memory   The smaller one of the free memory and the free commit.

compiler_path Each start of clang looks for gcc in each folder of PATH. With 27
              folders, that is half of its time.
start_options The program waits until it is in its group, which is a job. Else
              it could start another one before that.
hold_children Puts the tool itself into a job. If a person kills the tool,
              Windows ends all that it started.

link_folder   A junction, since a link needs a right that a user can lack.
let_delete    Windows deletes no file that is read only.
plain_archive The tar of Windows 11 reads zstd. It writes the same files into a
              tar with no compression, since no Python before 3.14 can read it.
rename_file   Changes a file in 1 step, also while a program holds it open.
"""
import _winapi
import contextlib
import ctypes
import errno
import msvcrt
import os
import stat
import subprocess
import winreg
from ctypes import wintypes

from core.report import die

KILL_ON_CLOSE, EXTENDED_LIMITS, SUSPENDED = 0x2000, 9, 0x4
BUSY = (errno.EACCES, errno.EDEADLOCK)
MACHINE = r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'
DELETE, SHARED, EXISTING, REPLACES, RENAMES = 0x10000, 7, 3, 3, 22


class Limits(ctypes.Structure):
    _fields_ = [('user_time', ctypes.c_int64), ('job_time', ctypes.c_int64), ('flags', ctypes.c_uint32),
                ('least_set', ctypes.c_size_t), ('most_set', ctypes.c_size_t), ('active', ctypes.c_uint32),
                ('affinity', ctypes.c_size_t), ('priority', ctypes.c_uint32), ('scheduling', ctypes.c_uint32),
                ('io', ctypes.c_uint64 * 6), ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                ('peak_process', ctypes.c_size_t), ('peak_job', ctypes.c_size_t)]


class Status(ctypes.Structure):
    _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
        (name, ctypes.c_ulonglong) for name in ('phys', 'free_phys', 'commit', 'free_commit', 'virtual',
                                                'free_virtual', 'free_extended')]


def folds_case():
    return True


def temp_folder():
    with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as key:
        stated = os.path.expandvars(winreg.QueryValueEx(key, 'TEMP')[0])
        if stated:
            return stated
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, MACHINE) as key:
        return os.path.expandvars(winreg.QueryValueEx(key, 'TEMP')[0])


def take_lock(handle):
    try:
        os.lseek(handle, 0, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
    except OSError as error:
        if error.errno in BUSY:
            return False
        raise
    return True


def give_lock(handle):
    os.lseek(handle, 0, os.SEEK_SET)
    msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)


def free_memory():
    code = Status(length=ctypes.sizeof(Status))
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(code)):
        return None
    return min(code.free_phys, code.free_commit)


def compiler_path(path):
    return os.path.join(os.environ.get('SYSTEMROOT', ''), 'System32')


def _job_calls():
    k, handle = ctypes.WinDLL('kernel32', use_last_error=True), ctypes.c_void_p
    k.CreateJobObjectW.restype = k.GetCurrentProcess.restype = handle
    k.SetInformationJobObject.argtypes = [handle, ctypes.c_int, handle, ctypes.c_uint32]
    k.AssignProcessToJobObject.argtypes = [handle, handle]
    k.TerminateJobObject.argtypes = [handle, ctypes.c_uint]
    k.CloseHandle.argtypes = [handle]
    return k


def start_options():
    return {'creationflags': SUSPENDED}


def new_group():
    k, limits = _job_calls(), Limits(flags=KILL_ON_CLOSE)
    job = k.CreateJobObjectW(None, None)
    if not (job and k.SetInformationJobObject(job, EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits))):
        die('Windows makes no job for a program: error %d' % ctypes.get_last_error())
    return job


def join_group(job, handle):
    if not _job_calls().AssignProcessToJobObject(job, handle):
        die('Windows puts no program into its job: error %d' % ctypes.get_last_error())


def resume(handle):
    ctypes.WinDLL('ntdll').NtResumeProcess(ctypes.c_void_p(handle))


def end_group(job, pid):
    if job:
        _job_calls().TerminateJobObject(job, 1)


def close_group(job):
    if job:
        _job_calls().CloseHandle(job)


def hold_children():
    job = new_group()
    join_group(job, _job_calls().GetCurrentProcess())
    return job


def link_folder(source, place):
    _winapi.CreateJunction(str(source), str(place))


def unlink_folder(place):
    os.rmdir(place)


def plain_archive(archive, plain):
    tar = os.path.join(os.environ.get('SYSTEMROOT', ''), 'System32', 'tar.exe')
    done = subprocess.run([tar, '-cf', str(plain), '@' + str(archive)], capture_output=True, text=True)
    if done.returncode:
        die('%s does not read %s: %s' % (tar, archive.name, done.stderr.strip()))


def let_delete(path):
    if path.is_file() and not os.access(path, os.W_OK):
        os.chmod(path, stat.S_IWRITE)


def _rename_calls():
    k, w = ctypes.WinDLL('kernel32', use_last_error=True), wintypes
    k.CreateFileW.restype = w.HANDLE
    k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
    k.SetFileInformationByHandle.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.CloseHandle.argtypes = [w.HANDLE]
    return k


def rename_file(source, target):
    name = os.path.abspath(target)

    class Rename(ctypes.Structure):
        _fields_ = [('flags', wintypes.DWORD), ('root', wintypes.HANDLE), ('length', wintypes.DWORD),
                    ('name', wintypes.WCHAR * (len(name) + 1))]
    k, info = _rename_calls(), Rename(REPLACES, None, 2 * len(name), name)
    handle = k.CreateFileW(os.path.abspath(source), DELETE, SHARED, None, EXISTING, 0, None)
    opened = handle not in (None, wintypes.HANDLE(-1).value)
    done = opened and k.SetFileInformationByHandle(handle, RENAMES, ctypes.byref(info), ctypes.sizeof(info))
    if opened:
        k.CloseHandle(handle)
    if not done:
        os.replace(source, target)
