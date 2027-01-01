# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""windows starts a program that a case controls in a console of Windows.
posix.py has the same functions.

Console  Windows sends such an event only to a console, so the program gets one
         that nobody sees. Its input and its output stay pipes. It has each
         name that test_process and case_runs ask of a Program: stdin, stdout,
         group, ended, poll, wait and kill.
TRIES    Counts the tries and not the time, since a busy machine can need
         seconds for 1 try.
"""
import ctypes
import msvcrt
import os
import subprocess
import sys
import threading
from ctypes import wintypes as w

from core import time_limits
from core.process_groups import Group, Program
from core.report import die
from core.systems.windows import SUSPENDED, TOO_SMALL

EVENTS, TRIES, REFUSED = {'interrupt': 0, 'termination': 1}, 40, 0xFFFFFFFF
RUNS, NO_LIMIT, NOT_THERE = 0x102, 0xFFFFFFFF, (2, 3)
EVENT = ("import ctypes, sys; k = ctypes.WinDLL('kernel32', use_last_error=True); pid, event = map(int, sys.argv[1:]); "
         "sys.exit(0 if k.AttachConsole(pid) and k.SetConsoleCtrlHandler(None, True) "
         "and k.GenerateConsoleCtrlEvent(event, pid * event) else ctypes.get_last_error() or 1)")


def start_program(argv, names, ignored, given):
    if names or ignored:
        return Console(argv, given, ignored or 'termination' in names)
    return Program(argv, **given)


def send_signal(program, name):
    program.sent(name)


def _drained(screen):
    while screen.read(1 << 16):
        pass


def _console_types():
    class Coord(ctypes.Structure):
        _fields_ = [('X', w.SHORT), ('Y', w.SHORT)]

    class Start(ctypes.Structure):
        _fields_ = [('cb', w.DWORD), ('reserved', w.LPWSTR), ('desktop', w.LPWSTR), ('title', w.LPWSTR)]
        _fields_ += [(name, w.DWORD) for name in ('x', 'y', 'width', 'height', 'columns', 'rows', 'fill', 'flags')]
        _fields_ += [('show', w.WORD), ('reserved2', w.WORD), ('reserved3', ctypes.c_void_p),
                     ('input', w.HANDLE), ('output', w.HANDLE), ('errors', w.HANDLE), ('attributes', ctypes.c_void_p)]

    class Process(ctypes.Structure):
        _fields_ = [('process', w.HANDLE), ('thread', w.HANDLE), ('pid', w.DWORD), ('tid', w.DWORD)]

    return Coord, Start, Process


def _kernel(coord):
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreatePipe.argtypes = [ctypes.POINTER(w.HANDLE), ctypes.POINTER(w.HANDLE), ctypes.c_void_p, w.DWORD]
    k.CreatePseudoConsole.argtypes = [coord, w.HANDLE, w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
    k.ClosePseudoConsole.argtypes = [w.HANDLE]
    k.ClosePseudoConsole.restype = None
    k.SetHandleInformation.argtypes = [w.HANDLE, w.DWORD, w.DWORD]
    k.InitializeProcThreadAttributeList.argtypes = [ctypes.c_void_p, w.DWORD, w.DWORD,
                                                    ctypes.POINTER(ctypes.c_size_t)]
    k.UpdateProcThreadAttribute.argtypes = [ctypes.c_void_p, w.DWORD, ctypes.c_size_t, ctypes.c_void_p,
                                            ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p]
    k.CreateProcessW.argtypes = [w.LPCWSTR, w.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, w.BOOL, w.DWORD,
                                 ctypes.c_void_p, w.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p]
    k.CloseHandle.argtypes = [w.HANDLE]
    k.ResumeThread.argtypes, k.ResumeThread.restype = [w.HANDLE], w.DWORD
    k.TerminateProcess.argtypes = [w.HANDLE, w.UINT]
    k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    k.WaitForSingleObject.restype = w.DWORD
    k.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    k.SetConsoleCtrlHandler.argtypes = [ctypes.c_void_p, w.BOOL]
    return k


def _environment_block(env):
    text = None if env is None else ''.join('%s=%s\0' % pair for pair in sorted(env.items(),
                                            key=lambda pair: pair[0].upper())) + '\0'
    return None if text is None else (ctypes.c_wchar * len(text))(*text)


class Console:
    def __init__(self, argv, given, grouped):
        coord, start_type, process_type = _console_types()
        self.k = k = _kernel(coord)
        self.check(k.SetConsoleCtrlHandler(None, False), 'SetConsoleCtrlHandler')
        self.closing, self.ended = None, False
        tty_read, tty_write = self.pipe()
        screen_read, screen_write = self.pipe()
        self.console = w.HANDLE()
        self.check(k.CreatePseudoConsole(coord(80, 25), tty_read, screen_write, 0, ctypes.byref(self.console)) == 0,
                   'CreatePseudoConsole')
        with time_limits.starting('the screen of a console'):
            threading.Thread(target=_drained, args=(self.opened(screen_read, 'rb'),), daemon=True).start()
        in_read, in_write = self.pipe()
        out_read, out_write = self.pipe()
        for handle in (in_read, out_write):
            self.check(k.SetHandleInformation(handle, 1, 1), 'SetHandleInformation')
        attributes = self.attributes_of(in_read, out_write)
        start = start_type(cb=ctypes.sizeof(start_type), flags=0x100, input=in_read, output=out_write,
                           errors=out_write, attributes=ctypes.cast(attributes, ctypes.c_void_p))
        info, flags = process_type(), 0x80000 | 0x400 | SUSPENDED | (0x200 if grouped else 0)
        line = ctypes.create_unicode_buffer(subprocess.list2cmdline(argv))
        made = k.CreateProcessW(None, line, None, None, True, flags, _environment_block(given['env']),
                                str(given['cwd']), ctypes.byref(start), ctypes.byref(info))
        if not made and ctypes.get_last_error() in NOT_THERE:
            raise FileNotFoundError(argv[0])
        self.check(made, 'CreateProcessW')
        self.group = Group(given['processor'])
        try:
            self.group.take(info.pid, info.process)
            self.check(k.ResumeThread(info.thread) != REFUSED, 'ResumeThread')
        except BaseException:
            self.check(k.TerminateProcess(info.process, 1), 'TerminateProcess')
            self.group.close()
            raise
        for handle in (tty_read, screen_write, in_read, out_write, info.thread):
            self.check(k.CloseHandle(handle), 'CloseHandle')
        self.pid, self.process = info.pid, info.process
        self.tty = self.opened(tty_write, 'wb', 0)
        self.stdin = self.opened(in_write, 'wb')
        self.stdout = self.opened(out_read, 'rb')

    def attributes_of(self, in_read, out_write):
        k, size = self.k, ctypes.c_size_t()
        self.check(not k.InitializeProcThreadAttributeList(None, 2, 0, ctypes.byref(size))
                   and ctypes.get_last_error() == TOO_SMALL, 'the size of InitializeProcThreadAttributeList')
        attributes = ctypes.create_string_buffer(size.value)
        self.check(k.InitializeProcThreadAttributeList(attributes, 2, 0, ctypes.byref(size)),
                   'InitializeProcThreadAttributeList')
        self.check(k.UpdateProcThreadAttribute(attributes, 0, 0x00020016, self.console, ctypes.sizeof(w.HANDLE),
                                               None, None), 'UpdateProcThreadAttribute')
        self.inherited = (w.HANDLE * 2)(in_read, out_write)
        self.check(k.UpdateProcThreadAttribute(attributes, 0, 0x00020002, ctypes.cast(self.inherited, ctypes.c_void_p),
                                               ctypes.sizeof(self.inherited), None, None), 'UpdateProcThreadAttribute')
        self.attributes = attributes
        return attributes

    def pipe(self):
        read, write = w.HANDLE(), w.HANDLE()
        self.check(self.k.CreatePipe(ctypes.byref(read), ctypes.byref(write), None, 0), 'CreatePipe')
        return read, write

    @staticmethod
    def opened(handle, mode, buffering=-1):
        return os.fdopen(msvcrt.open_osfhandle(handle.value, 0), mode, buffering)

    @staticmethod
    def check(done, call):
        if not done:
            die('%s failed: error %d' % (call, ctypes.get_last_error()))

    def sent(self, name):
        if name not in EVENTS:
            return self.close()
        for _ in range(TRIES):
            error = self.event(name)
            if not error:
                return None
            if not self.k.WaitForSingleObject(self.process, 50):
                return print('the command ended before its %s: error %d' % (name, error), flush=True)
        self.kill()
        die('GenerateConsoleCtrlEvent failed: error %d' % error)

    def event(self, name):
        return subprocess.run([sys.executable, '-c', EVENT, str(self.pid), str(EVENTS[name])], creationflags=0x8,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode

    def close(self):
        if not self.closing:
            ender = self.closing = threading.Thread(target=self.k.ClosePseudoConsole, args=(self.console,), daemon=True)
            with time_limits.starting('the end of a console'):
                ender.start()

    def kill(self):
        self.group.kill()

    def code_after(self, most):
        code, state = ctypes.c_ulong(), self.k.WaitForSingleObject(self.process, most)
        self.check(state in (0, RUNS), 'WaitForSingleObject')
        self.check(self.k.GetExitCodeProcess(self.process, ctypes.byref(code)), 'GetExitCodeProcess')
        return None if state else code.value

    def poll(self):
        return self.code_after(0)

    def wait(self):
        code = self.code_after(NO_LIMIT)
        self.ended = True
        self.group.close()
        self.close()
        return code
