# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""test_files puts the files of a case into its folder.

failure_kept
            Moves the folder of a case whose last run failed, before the case
            runs again. So the logs of a rare failure stay until the next one.
place_file  Links a file of the build. A copied program costs a scan of the
            antivirus at its start.
renamed     Changes a file in 1 step, also while a program holds it open. So a
            program sees the old file or the new one, and never a part.
stamp       Tells if a case wrote into a file that it only got as a link.
"""
import contextlib
import ctypes
import os
import shutil
import stat
from pathlib import Path

from core.report import die
from core.variables import expand, located

if os.name == 'nt':
    from ctypes import wintypes as w


FAILED = '.failed'


def source_of(item, outputs, values):
    name = expand(item, values)
    return outputs[name] if name in outputs else Path(values['root']) / name


def cleared(folder):
    if not folder.exists():
        return
    for path in folder.rglob('*'):
        if os.name == 'nt' and path.is_file() and not os.access(path, os.W_OK):
            os.chmod(path, stat.S_IWRITE)
    shutil.rmtree(folder)


def failure_kept(out, where):
    folder, kept = Path(out) / 'cases' / where, Path(out) / 'failed' / where
    mark = Path(str(folder) + FAILED)
    if not mark.is_file() or not folder.is_dir():
        return
    cleared(kept)
    kept.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(PermissionError):
        os.replace(folder, kept)
    mark.unlink()


def failure_marked(out, where):
    mark = Path(out) / 'cases' / (where + FAILED)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.touch()


def place_file(source, target, values):
    target.unlink(missing_ok=True)
    if Path(source).resolve().is_relative_to(Path(values['build'])):
        try:
            os.link(source, target)
            return True
        except OSError:
            pass
    shutil.copy(source, target)
    return False


def stamp(path):
    try:
        found = os.stat(path)
    except OSError:
        return None
    return found.st_size, found.st_mtime_ns


def sources_of(item, outputs, values):
    name = expand(item, values)
    if '*' not in name:
        return [source_of(item, outputs, values)]
    found = sorted(path for path in Path(values['root']).glob(name) if path.is_file())
    return found or die('%s: no file matches the pattern' % name)


def place_files(use, outputs, values):
    linked = {}
    for folder, held in use.get('folders', {}).items():
        located(folder, values).mkdir(parents=True, exist_ok=True)
        for item in held:
            for source in sources_of(item, outputs, values):
                if place_file(source, located(folder, values) / source.name, values):
                    linked[Path(source)] = stamp(source)
    for path, text in use.get('files', {}).items():
        located(path, values).parent.mkdir(parents=True, exist_ok=True)
        located(path, values).unlink(missing_ok=True)
        located(path, values).write_text(expand(text, values), encoding='utf-8', newline='\n')
    return linked


def renamed(source, target):
    if os.name == 'nt':
        name = os.path.abspath(target)

        class Rename(ctypes.Structure):
            _fields_ = [('flags', w.DWORD), ('root', w.HANDLE), ('length', w.DWORD), ('name',
                                                                                      w.WCHAR * (len(name) + 1))]
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        k.CreateFileW.restype = w.HANDLE
        k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
        k.SetFileInformationByHandle.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
        k.CloseHandle.argtypes = [w.HANDLE]
        info = Rename(3, None, 2 * len(name), name)
        handle = k.CreateFileW(os.path.abspath(source), 0x10000, 7, None, 3, 0, None)
        done = handle not in (None, w.HANDLE(-1).value) and k.SetFileInformationByHandle(
            handle, 22, ctypes.byref(info), ctypes.sizeof(info))
        if handle not in (None, w.HANDLE(-1).value):
            k.CloseHandle(handle)
        if done:
            return
    os.replace(source, target)
