# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""guard lets a rule program change only the folder of its case and its stores.

A fault can give a remove of a tool a wrong path. So the system must refuse it,
and not the text that the fault changes. Each program that the rule starts has
the same guard.

guarded   Call it 1 time, before the first fault. A program whose guard does not
          hold ends with 2, since 1 would say that it noticed a fault.
lowered   Windows: the program takes the low integrity level. Windows then
          refuses each change of a file that has no low label. The folder of a
          case keeps its label after the run. So a fault can still change the
          folder of another case or a store, and nothing else.
limited   Linux: the program starts again in bwrap, where all else can only be
          read. There is no network but 127.0.0.1. /tmp is an empty folder in
          memory, since .NET writes its locks there and takes no other place.
INSIDE    The option -X of a program that is in bwrap now. The proof does not
          trust it.
safe      Refuses a folder that holds this program, a repository and a disk.
low       The owner of a folder does not always have the right to change its label,
          so the owner takes that right first. The files in the folder take both
          changes from it. The option /T of icacls must not be here: it goes
          through a link, and gives the label to the files outside.
linked    2 copies of a rule can make the same link at the same time. So each
          one makes a link with a name of its own, and the first one gives it
          the name. No copy sees a link that is not whole. A link to another
          folder than today goes away first, since that folder can be gone. So does
          a link that the store must lack, from a run of older rules.
second_names
          A right belongs to the file and not to its name. So a hard link in the
          folder would open the file of another folder. A file whose names are
          all in the folder is safe.
no_network
          A rule needs nothing of the network, since fetch --toolchain gets its
          tools. Windows has no box that stops a request, so each program gets a
          proxy. A request ends the rule with 2 and with the address. An address
          with the end .invalid never exists, so a rule can ask for it. Windows
          cannot stop a program that does not read the names of the proxy. Each
          such request is red on Linux, where the box stops all of them.
FOLDERS   Where programs write for the user. A machine can lack these names, and
          a rule would then hold only there. So each one is a folder that the
          guard refuses. gh finds no login there.
EMPTY     With these names a request is one of the person, and no rule makes it.
given_down
          The names that the tools set for the program of a case. This rule is
          such a program, so its own run gives them to it. A tool that forgets
          one would then find it here, and no rule could see that. Each name that
          the tools hand to a program of a case begins with OURS, or stands in 1
          of these 3 places: environment, SYMBOLIZER and OPTIONS. PLACES stay,
          since the rule removes its own projects with the tools. Each command
          of a rule gets its own values of both.
refused   A guard that does not hold leaves no file, and gives False.
memory    A program can also take all memory. memory_limit ends the rule then.
tempdir   The tools set the 3 names again when they load, so tempfile gets the
          folder itself.
"""
import collections
import contextlib
import ctypes
import errno
import os
import platform
import re
import shutil
import sys
import tempfile
import unittest.mock
from pathlib import Path

from building.sanitizers import SYMBOLIZER
from core.files import own_name
from core.machine import SYSTEM
from core.own_writes import is_link
from projects.memory_limit import memory_held
from projects.proxy import Proxy
from projects.put_files import put_text
from projects.tools import SHARED, need_program
from testing.slang.vulkan_driver import OPTIONS
from testing.test_process import environment

LOW, LEVEL, INTEGRITY, ADJUST = 'S-1-16-4096', 25, 0x20, 0x88
REFUSALS = errno.EACCES, errno.EPERM, errno.EROFS
INSIDE = 'in_bwrap'
FOLDERS = ('XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_RUNTIME_DIR', 'XDG_STATE_HOME', 'GH_CONFIG_DIR')
EMPTY = 'GH_TOKEN', 'GITHUB_TOKEN', 'GH_ENTERPRISE_TOKEN', 'GITHUB_ENTERPRISE_TOKEN'
OURS, PLACES = 'MTC_', ('MTC_ROOT', 'MTC_STORE')
NEAR, NOWHERE = '127.0.0.1,localhost', re.compile(r'\.invalid(?::\d+)?(?:/|$)')


def ended(why):
    print('guard.py: ' + why, flush=True)
    sys.exit(2)


class Label(ctypes.Structure):
    _fields_ = [('sid', ctypes.c_void_p), ('attributes', ctypes.c_uint32)]


def lowered():
    kernel, rights = ctypes.WinDLL('kernel32', use_last_error=True), ctypes.WinDLL('advapi32', use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    rights.OpenProcessToken.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    rights.ConvertStringSidToSidW.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p)]
    rights.GetLengthSid.argtypes = [ctypes.c_void_p]
    rights.SetTokenInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    token, sid = ctypes.c_void_p(), ctypes.c_void_p()
    if not (rights.OpenProcessToken(kernel.GetCurrentProcess(), ADJUST, ctypes.byref(token))
            and rights.ConvertStringSidToSidW(LOW, ctypes.byref(sid))):
        raise ctypes.WinError(ctypes.get_last_error())
    label = Label(sid, INTEGRITY)
    size = ctypes.sizeof(label) + rights.GetLengthSid(sid)
    done = rights.SetTokenInformation(token, LEVEL, ctypes.byref(label), size)
    error = ctypes.get_last_error()
    if not done:
        raise ctypes.WinError(error)
    if not kernel.CloseHandle(token):
        raise ctypes.WinError(ctypes.get_last_error())


def refused(path):
    try:
        with open(path, 'x', encoding='utf-8'):
            pass
    except OSError as error:
        if error.errno not in REFUSALS:
            raise
        return True
    os.unlink(path)
    return False


def second_names(folder):
    found = collections.defaultdict(list)
    for at, _, names in os.walk(folder):
        for path in (os.path.join(at, name) for name in names):
            try:
                state = os.lstat(path)
            except FileNotFoundError:
                continue
            if state.st_nlink > 1:
                found[state.st_dev, state.st_ino, state.st_nlink].append(path)
    joined = [paths[0] for (_, _, count), paths in found.items() if len(paths) < count]
    if joined:
        ended('%s is also the file of another folder, so no fault runs' % joined[0])


def safe(folder):
    path = Path(folder).resolve()
    if Path(__file__).resolve().is_relative_to(path):
        ended('%s holds the program itself, so no fault runs' % folder)
    if path == Path(path.anchor) or (path / '.git').exists():
        ended('%s is a disk or a repository, so no fault runs' % folder)
    second_names(folder)


def low(folder):
    for change in (['/grant', '*S-1-3-4:(OI)(CI)F'], ['/setintegritylevel', '(OI)(CI)L']):
        need_program('icacls', folder, *change, '/Q')


def linked(store, links):
    for name in {*SHARED} - {*links}:
        if is_link(store / name):
            with contextlib.suppress(FileNotFoundError):
                os.unlink(store / name)
    for name, folder in links.items():
        if not Path(folder).is_dir():
            continue
        if is_link(store / name) and os.path.realpath(store / name) != os.path.realpath(folder):
            with contextlib.suppress(FileNotFoundError):
                os.unlink(store / name)
        if os.path.lexists(store / name):
            continue
        own = own_name(store / name)
        SYSTEM.link_folder(folder, own)
        try:
            os.rename(own, store / name)
        except OSError:
            os.unlink(own)
            if not os.path.lexists(store / name):
                raise


def limited(folders):
    bwrap = shutil.which('bwrap')
    if not bwrap:
        ended('the tests of the tools need bwrap (bubblewrap), so no fault runs')
    here = os.getcwd()
    words = [bwrap, '--ro-bind', '/', '/', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp', '--ro-bind', here,
             here, '--unshare-all', '--die-with-parent', '--chdir', here]
    for folder in folders:
        words += ['--bind', str(folder), str(folder)]
    sys.stdout.flush()
    os.execv(bwrap, [*words, sys.executable, '-X', INSIDE, *sys.orig_argv[1:]])


def temporary(case):
    kept = case / 'tmp'
    kept.mkdir(parents=True, exist_ok=True)
    os.environ.update(TMP=str(kept), TEMP=str(kept), TMPDIR=str(kept))
    tempfile.tempdir = str(kept)


def on_linux(case, stores):
    for folder in (case, *stores):
        folder.mkdir(parents=True, exist_ok=True)
    if INSIDE not in sys._xoptions:
        for folder in (case, *stores):
            safe(folder)
        limited([case, *stores])
    for store, links in stores.items():
        linked(store, links)


def on_windows(case, stores):
    for store, links in stores.items():
        store.mkdir(parents=True, exist_ok=True)
        safe(store)
        if not (store / 'guard.txt').is_file():
            low(store)
            put_text(store / 'guard.txt', 'A rule program with a guard can write into this folder.\n')
        linked(store, links)
    case.mkdir(parents=True, exist_ok=True)
    safe(case)
    low(case)
    lowered()


def no_network(address):
    if not NOWHERE.search(address):
        print('guard.py: a rule asks the network for %s, and fetch --toolchain did not get it' % address, flush=True)
        os._exit(2)


def given_down():
    with unittest.mock.patch.dict(os.environ, clear=True):
        return {*environment({}, {}), SYMBOLIZER, *OPTIONS}


def own_names():
    names = given_down() - {*PLACES}
    kept = {name: value for name, value in {**os.environ}.items()
            if name in PLACES or name not in names and not name.startswith(OURS)}
    os.environ.clear()
    os.environ.update(kept)


def guarded(case, stores):
    if platform.system() == 'Windows':
        on_windows(Path(case).resolve(), stores)
    else:
        on_linux(Path(case).resolve(), stores)
    memory_held()
    own_names()
    temporary(Path(case).resolve())
    here = Path(__file__).resolve().parent
    if not refused(own_name(here / 'guard.txt')):
        ended('%s does not refuse a write into %s, so no fault runs' % (platform.system(), here))
    os.environ.update(Proxy(no_network, NEAR).names, **dict.fromkeys(FOLDERS, str(here)), **dict.fromkeys(EMPTY, ''))
    print('the guard: %s refuses each write outside of the folders of the cases and the stores' % platform.system())
