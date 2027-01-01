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
new_group     The job of a program can hold it and its children on 1 processor.
              No child can leave it.
cores         The processors of each core. A row of another kind tells about a
              cache or a package.
end_group     Windows ends the programs of a job after its answer, and the job
              does not name them any more. So this holds each one before, and
              waits for its end. Before that, the job gets a limit of 0
              programs, and Windows refuses each new one. Else one that starts
              after the look has nobody who waits for it. Windows can refuse,
              so the answer has the names that stay, and the error.
end_lone      No program leaves its job, so each one has a group.
resume        A program that does not start would wait for its time limit.
hold_children Puts the tool itself into a job. If a person kills the tool,
              Windows ends all that it started.

fill_memory   The heap of Windows fills each new block, if the flag of the
              process says so. The program has not started, so it reads the
              flag later. A value that nobody here set belongs to a person,
              and stays.
prove_memory  No document of Windows gives the place of the flag. So each run
              changes it in its own process first, and asks Windows.

link_folder   A junction, since a link needs a right that a user can lack.
path_letters  A path means the same with capital and with small letters.
real_path     Python asks Windows more than 1 time. If the folder comes or goes
              between 2 questions, the answer has a prefix, or names the place
              of deleted files.
let_delete    Windows deletes no file that is read only.
long_paths    Windows has a setting for them, and it is off at first. Without
              it, each path of 260 letters or more counts as not there.
plain_archive The tar of Windows 11 reads zstd since October 2023. It writes
              the same files into a tar with no compression, since no Python
              before 3.14 can read it.
rename_file   Changes a file in 1 step, also while a program holds it open.
"""
import _winapi
import contextlib
import ctypes
import errno
import itertools
import msvcrt
import os
import stat
import subprocess
import time
import winreg
from ctypes import wintypes

from core.report import die

KILL_ON_CLOSE, ONE_SET, AT_MOST, EXTENDED_LIMITS, SUSPENDED = 0x2000, 0x10, 0x8, 9, 0x4
PROGRAMS, MOST, ASKS, LONGEST = 3, 1024, 0x1000, 32768
WAITS, ENDED, NOBODY, TOO_SMALL = 0x100000, 0, 87, 122
FLAGS_AT, FILLED, A_CORE = 0xBC, 0x20, 0
BUSY = (errno.EACCES, errno.EDEADLOCK)
CONTROL = r'SYSTEM\CurrentControlSet\Control'
MACHINE, FILES = CONTROL + r'\Session Manager\Environment', CONTROL + r'\FileSystem'
GONE, WHOLE = '\\$Extend\\$Deleted\\', '\\\\?\\'
DELETE, SHARED, EXISTING, REPLACES, RENAMES = 0x10000, 7, 3, 3, 22


class Limits(ctypes.Structure):
    _fields_ = [('user_time', ctypes.c_int64), ('job_time', ctypes.c_int64), ('flags', ctypes.c_uint32),
                ('least_set', ctypes.c_size_t), ('most_set', ctypes.c_size_t), ('active', ctypes.c_uint32),
                ('affinity', ctypes.c_size_t), ('priority', ctypes.c_uint32), ('scheduling', ctypes.c_uint32),
                ('io', ctypes.c_uint64 * 6), ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                ('peak_process', ctypes.c_size_t), ('peak_job', ctypes.c_size_t)]


class Members(ctypes.Structure):
    _fields_ = [('all', ctypes.c_uint32), ('given', ctypes.c_uint32), ('pids', ctypes.c_size_t * MOST)]


class Shared(ctypes.Structure):
    _fields_ = [('processors', ctypes.c_size_t), ('kind', ctypes.c_int), ('more', ctypes.c_uint64 * 2)]


class Basic(ctypes.Structure):
    _fields_ = [(name, ctypes.c_void_p) for name in ('end', 'block', 'affinity', 'priority', 'pid', 'parent')]


class Status(ctypes.Structure):
    _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
        (name, ctypes.c_ulonglong) for name in ('phys', 'free_phys', 'commit', 'free_commit', 'virtual',
                                                'free_virtual', 'free_extended')]


def temp_folder():
    with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as key:
        stated = os.path.expandvars(winreg.QueryValueEx(key, 'TEMP')[0])
        if stated:
            return stated
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, MACHINE) as key:
        return os.path.expandvars(winreg.QueryValueEx(key, 'TEMP')[0])


def _need_start(handle):
    if os.lseek(handle, 0, os.SEEK_SET):
        die('Windows does not go to the start of the file of a lock')


def take_lock(handle):
    try:
        _need_start(handle)
        msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
    except OSError as error:
        if error.errno in BUSY:
            return False
        raise
    return True


def give_lock(handle):
    _need_start(handle)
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
    k.QueryInformationJobObject.argtypes = [handle, ctypes.c_int, handle, ctypes.c_uint32, handle]
    k.OpenProcess.argtypes, k.OpenProcess.restype = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32], handle
    k.QueryFullProcessImageNameW.argtypes = [handle, ctypes.c_uint32, ctypes.c_wchar_p, handle]
    k.TerminateJobObject.argtypes = [handle, ctypes.c_uint]
    k.WaitForSingleObject.argtypes, k.WaitForSingleObject.restype = [handle, ctypes.c_uint32], ctypes.c_uint32
    k.CloseHandle.argtypes = [handle]
    k.GetProcessAffinityMask.argtypes = [handle, handle, handle]
    k.GetLogicalProcessorInformation.argtypes = [handle, handle]
    return k


def start_options():
    return {'creationflags': SUSPENDED}


def _limit_job(k, job, limits):
    return k.SetInformationJobObject(job, EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits))


def new_group(processor=None):
    k, limits = _job_calls(), Limits(flags=KILL_ON_CLOSE)
    if processor is not None:
        limits.flags, limits.affinity = KILL_ON_CLOSE | ONE_SET, 1 << processor
    job = k.CreateJobObjectW(None, None)
    if not (job and _limit_job(k, job, limits)):
        die('Windows makes no job for a program: error %d' % ctypes.get_last_error())
    return job


def group_environment(job, environment):
    return environment


def _need_closed(k, handle):
    if not k.CloseHandle(handle):
        die('Windows does not close a handle: error %d' % ctypes.get_last_error())


def _program_name(k, pid):
    program, name, size = k.OpenProcess(ASKS, 0, pid), ctypes.create_unicode_buffer(LONGEST), ctypes.c_uint32(LONGEST)
    if not program:
        return None
    known = k.QueryFullProcessImageNameW(program, 0, name, ctypes.byref(size))
    _need_closed(k, program)
    return os.path.basename(name.value) if known else None


def group_programs(job, pid, known):
    k, found = _job_calls(), Members()
    if not k.QueryInformationJobObject(job, PROGRAMS, ctypes.byref(found), ctypes.sizeof(found), None):
        die('Windows does not tell the programs of a job: error %d' % ctypes.get_last_error())
    return sorted(filter(None, (_program_name(k, one) for one in found.pids[:found.given] if one != pid)))


def processors():
    mine, all_of_them = ctypes.c_size_t(), ctypes.c_size_t()
    k = _job_calls()
    if not k.GetProcessAffinityMask(k.GetCurrentProcess(), ctypes.byref(mine), ctypes.byref(all_of_them)):
        die('Windows does not tell the processors of this program: error %d' % ctypes.get_last_error())
    return _numbers_of(mine.value)


def _numbers_of(mask):
    return [number for number in range(mask.bit_length()) if mask >> number & 1]


def cores():
    k, size = _job_calls(), ctypes.c_uint32()
    if k.GetLogicalProcessorInformation(None, ctypes.byref(size)) or ctypes.get_last_error() != TOO_SMALL:
        die('Windows does not tell how many rows the cores have: error %d' % ctypes.get_last_error())
    rows = (Shared * (size.value // ctypes.sizeof(Shared)))()
    if not k.GetLogicalProcessorInformation(rows, ctypes.byref(size)):
        die('Windows does not tell the cores of the machine: error %d' % ctypes.get_last_error())
    return [_numbers_of(row.processors) for row in rows if row.kind == A_CORE]


def starting_on(processor):
    return contextlib.nullcontext()


def join_group(job, handle):
    if not _job_calls().AssignProcessToJobObject(job, handle):
        die('Windows puts no program into its job: error %d' % ctypes.get_last_error())


def _flag_calls():
    n = ctypes.WinDLL('ntdll')
    n.NtResumeProcess.argtypes, n.NtResumeProcess.restype = [ctypes.c_void_p], ctypes.c_uint32
    n.RtlGetNtGlobalFlags.restype, n.RtlGetCurrentPeb.restype = ctypes.c_uint32, ctypes.c_void_p
    return n


def prove_memory():
    n = _flag_calls()
    flags = ctypes.c_uint32.from_address(n.RtlGetCurrentPeb() + FLAGS_AT)
    before = flags.value
    flags.value = before ^ FILLED
    changed = n.RtlGetNtGlobalFlags()
    flags.value = before
    if changed != before ^ FILLED or n.RtlGetNtGlobalFlags() != before:
        die('this Windows has the flags of a process at another place, so no run can fill new memory with a pattern')


def fill_memory(handle):
    k, n, basic, flags = ctypes.WinDLL('kernel32', use_last_error=True), _flag_calls(), Basic(), ctypes.c_uint32()
    process, size, none = ctypes.c_void_p(handle), ctypes.c_size_t(4), ctypes.c_size_t()
    known = not n.NtQueryInformationProcess(process, 0, ctypes.byref(basic), ctypes.sizeof(basic), None)
    place = ctypes.c_void_p((basic.block or 0) + FLAGS_AT)
    known = known and k.ReadProcessMemory(process, place, ctypes.byref(flags), size, ctypes.byref(none))
    if not known or flags.value not in (0, n.RtlGetNtGlobalFlags()):
        die('a program starts with the flags 0x%x, which are not those of this system: look at them with gflags'
            % flags.value)
    flags.value |= FILLED
    if not k.WriteProcessMemory(process, place, ctypes.byref(flags), size, ctypes.byref(none)):
        die('Windows does not let a run fill new memory: error %d' % ctypes.get_last_error())


def memory_environment(environment):
    return {}


def resume(handle):
    status = _flag_calls().NtResumeProcess(handle)
    if status:
        die('Windows does not start a program: NtResumeProcess gives 0x%08x' % status)


def _held_programs(k, job):
    found, held, error = Members(), {}, ''
    if not _limit_job(k, job, Limits(flags=KILL_ON_CLOSE | AT_MOST, active=0)):
        error = 'SetInformationJobObject: error %d' % ctypes.get_last_error()
    if not k.QueryInformationJobObject(job, PROGRAMS, ctypes.byref(found), ctypes.sizeof(found), None):
        error = 'QueryInformationJobObject: error %d' % ctypes.get_last_error()
    for pid in itertools.islice(found.pids, found.given):
        name, handle = _program_name(k, pid), k.OpenProcess(WAITS, 0, pid)
        if handle:
            held[handle] = name or 'the program %d' % pid
        elif ctypes.get_last_error() != NOBODY:
            error = 'OpenProcess: error %d' % ctypes.get_last_error()
    return held, error


def end_group(job, pid, seconds, known):
    if not job:
        return [], ''
    k, end = _job_calls(), time.monotonic() + seconds
    held, error = _held_programs(k, job)
    if not k.TerminateJobObject(job, 1):
        error = 'TerminateJobObject: error %d' % ctypes.get_last_error()
    left = []
    for handle, name in held.items():
        most = 0 if error else max(0, int(1000 * (end - time.monotonic())))
        left += [name] if k.WaitForSingleObject(handle, most) != ENDED else []
        _need_closed(k, handle)
    return sorted(left), error


def end_lone(soon, seconds, known):
    return [], [], ''


def close_group(job):
    if job:
        _need_closed(_job_calls(), job)


def hold_children(seconds, over, starts):
    job = new_group()
    join_group(job, _job_calls().GetCurrentProcess())
    return job


def link_folder(source, place):
    _winapi.CreateJunction(str(source), str(place))


def path_letters(data):
    return data.lower()


def real_path(path):
    found = os.path.realpath(path)
    while GONE in found:
        found = os.path.realpath(path)
    return found.replace(WHOLE + 'UNC', '\\', 1).removeprefix(WHOLE)


def plain_archive(archive, plain):
    tar = os.path.join(os.environ.get('SYSTEMROOT', ''), 'System32', 'tar.exe')
    done = subprocess.run([tar, '-cf', str(plain), '@' + str(archive)], capture_output=True, encoding='utf-8',
                          errors='replace')
    if done.returncode:
        die('%s does not read %s. Its archive is in zstd, and the tar of Windows 11 reads that since the update of '
            'October 2023: %s' % (tar, archive.name, done.stderr.strip()))


def let_delete(path):
    os.chmod(path, stat.S_IWRITE)


def long_paths():
    with contextlib.suppress(FileNotFoundError), winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, FILES) as key:
        return winreg.QueryValueEx(key, 'LongPathsEnabled')[0] == 1
    return False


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
        _need_closed(k, handle)
    if not done:
        os.replace(source, target)
