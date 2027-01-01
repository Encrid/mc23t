# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""posix calls the system of Linux for the tools. windows.py has the same
functions.

temp_folder   TMPDIR of a run is a different folder.
take_lock     False: another run holds the lock. Each other error stops the
              run. The end of the file gives the lock back.
free_memory   None: the system does not tell.
memory_environment
              glibc fills each new block, also in the children of the program.
              Its cache of small blocks gives an old one back as it is, so
              that cache is off.
prove_memory  A Linux with another library takes no notice of the variable.
              It looks at new blocks, and at blocks that were free before.
start_options The program starts a session of its own.
new_group     The name of a variable that only the programs of the group have.
              So a child that starts a session of its own is found too.
end_group     A program can start another one before it ends, so this looks
              again until none is left. It gives the names of those that are
              left at its end, and the error if Linux refuses. It ends the
              whole group of each one that it finds, so none can start another
              one in that moment.
              A program with no environment can be one that starts, so a second
              look must find it so too.
end_lone      The commands of the programs that did not end by themselves
              soon, so that it ended them. Then the names of those that are
              left, and the error. No group can start a program between the
              list of the groups and the end of this look. Else a program that
              starts would be one with no group. A program with no environment
              needs a second look here too.
_ask_status   An orphan stays as an ended program until this tool asks for its
              status. Python asks for the status of a program that a group
              has, so nobody else can. It gives the programs that Linux does
              not count as ended yet.
cores         The processors of each core. Each processor names the ones that
              share its core.
path_letters  A path with other letters is another path.
let_delete    Linux lists and empties no folder without its rights.
plain_archive No target of Linux has an archive in zstd.
hold_children A signal that ends the tool first ends what it started. The tool
              then ends at once. An exception would wait for its threads, and
              each of them could start 1 more program. Linux cannot do this
              for SIGKILL. A signal that was ignored at the start of the tool
              stays ignored, as `nohup` wants it for SIGHUP.
_wake         Python calls such a function only in the main thread, between 2
              steps. But Linux can give the signal to another thread, or just
              before the main thread waits. That wait would then never end. So
              each signal also writes into a pipe. A thread reads it and sends
              SIGURG to the main thread, which only ends a wait. SIGURG writes
              into the pipe too, so this goes on until the tool ends.
"""
import _thread
import contextlib
import errno
import fcntl
import os
import secrets
import signal
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path

from core.process_tree import EVERY, PREFIX, Programs, adopt_orphans, command_of
from core.report import die, need_nothing, said_at_once

PAUSE, LONG, NOBODY = 0.0002, 0.01, 0
NOT_WHOLE = 'Linux gave no whole list of the programs'
PATTERN, FILL = 'glibc.malloc.perturb=165:glibc.malloc.tcache_count=0', '5a' * 40
FIRST = ('import ctypes as c; u = c.CDLL(None); u.malloc.restype = c.c_void_p; '
         'blocks = lambda: [u.malloc(c.c_size_t(40)) for _ in range(5)]; old = blocks(); '
         'said = {c.string_at(one, 40).hex() for one in old}; '
         '[(c.memset(one, 1, 40), u.free(c.c_void_p(one))) for one in old]; '
         'print(*sorted(said | {c.string_at(one, 40).hex() for one in blocks()}))')
BUSY = (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK)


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


def new_group(processor=None):
    adopt_orphans()
    return PREFIX + secrets.token_hex(8)


def group_environment(group, environment):
    return {**(os.environ if environment is None else environment), group: '1'}


def _look(group, pid, known, act):
    with known() as groups:
        now = groups
    return Programs(group, pid, now, act)


def group_programs(group, pid, known):
    look = _look(group, pid, known, _only_looks)
    return sorted(row.name for row in look.found.values()) or ['a program that Linux does not show'] * bool(look.unsure)


def processors():
    return sorted(os.sched_getaffinity(0))


def cores():
    found = {}
    for path in Path('/sys/devices/system/cpu').glob('cpu[0-9]*/topology/thread_siblings_list'):
        found.setdefault(path.read_text(encoding='ascii'), []).append(int(path.parts[-3][3:]))
    return list(found.values()) or [[number] for number in processors()]


@contextlib.contextmanager
def starting_on(processor):
    before = os.sched_getaffinity(0)
    if processor is not None:
        os.sched_setaffinity(0, {processor})
    try:
        yield
    finally:
        os.sched_setaffinity(0, before)


def join_group(group, handle):
    pass


def fill_memory(handle):
    pass


def memory_environment(environment):
    return {'GLIBC_TUNABLES': ':'.join(filter(None, (environment.get('GLIBC_TUNABLES'), PATTERN)))}


def prove_memory():
    said = subprocess.run([sys.executable, '-c', FIRST], env={**os.environ, **memory_environment(os.environ)},
                          capture_output=True, encoding='utf-8').stdout.strip()
    if said != FILL:
        die('this Linux does not fill new memory with a pattern: a new block holds %s' % (said or 'nothing'))


def resume(handle):
    pass


def _end_program(one, leader):
    try:
        if leader > 1 and leader != os.getpgrp():
            os.killpg(leader, signal.SIGKILL)
        else:
            os.kill(one, signal.SIGKILL)
    except ProcessLookupError:
        return []
    except PermissionError as refused:
        return [str(refused)]
    return []


def _only_looks(one, leader):
    return []


def _has_status(one):
    try:
        return os.waitpid(one, os.WNOHANG)[0] == one
    except ChildProcessError:
        return True


def _ask_status(ended, known):
    with known() as groups:
        return {one for one in (ended.difference(groups) if groups is not None else ()) if not _has_status(one)}


def end_group(group, pid, seconds, known):
    end, before, pause = time.monotonic() + seconds, set(), PAUSE
    while pid:
        look = _look(group, pid, known, _end_program)
        look.unsure.update(_ask_status(look.ended, known))
        if not look.found and not look.unsure and look.blank <= before:
            break
        if look.refused or time.monotonic() > end:
            return sorted(row.name for row in look.found.values()), look.refused[0] if look.refused else (
                '' if look.found else NOT_WHOLE)
        before = look.blank
        time.sleep(pause)
        pause = min(2 * pause, LONG)
    return [], ''


def end_lone(soon, seconds, known):
    patience, end, told, before = time.monotonic() + soon, time.monotonic() + soon + seconds, {}, set()
    while True:
        with known() as groups:
            look, late = Programs('', NOBODY, groups, _only_looks), time.monotonic() > patience
            sure = {one: row for one, row in look.lone.items()
                    if late and groups is not None and (one not in look.blank or one in before)}
            told.update({one: command_of(one, row) for one, row in sure.items()})
            refused = [text for one, row in sure.items() for text in _end_program(one, row.leader)]
        look.unsure.update(_ask_status(look.ended, known))
        whole = groups is not None and not look.unsure
        if whole and not look.lone or refused or time.monotonic() > end:
            return sorted(told.values()), sorted(row.name for row in look.lone.values()), ''.join(refused[:1]) or (
                '' if whole else NOT_WHOLE)
        before = look.blank
        time.sleep(LONG)


def close_group(group):
    pass


def _wake(told, thread):
    while os.read(told, 1):
        need_nothing(signal.pthread_kill(thread, signal.SIGURG), 'the call of the main thread')
        time.sleep(LONG)


def hold_children(seconds, over, starts):
    adopt_orphans()

    def stopped(number, _):
        end, left = time.monotonic() + seconds, True
        try:
            need_nothing(over(), 'the mark for the end of the run')
            while left and time.monotonic() < end:
                left = starts()
                names, error = end_group('', EVERY, seconds, contextlib.nullcontext)
            if names or error:
                said_at_once('programs that must end still run: %s %s\n' % (', '.join(names), error))
        finally:
            os._exit(128 + number)
    ends = [one for one in (signal.SIGTERM, signal.SIGHUP) if signal.getsignal(one) != signal.SIG_IGN]
    for number, run in [(one, stopped) for one in ends] + [(signal.SIGURG, lambda *_: None)]:
        if signal.signal(number, run) not in (signal.SIG_DFL, signal.SIG_IGN):
            die('the signal %d has a function already' % number)
    told, tells = os.pipe()
    need_nothing(os.set_blocking(tells, False), 'the mode of the pipe')
    if signal.set_wakeup_fd(tells, warn_on_full_buffer=False) != -1:
        die('the signals have a pipe already')
    if not _thread.start_new_thread(_wake, (told, threading.get_ident())):
        die('the thread for the signals did not start')


def link_folder(source, place):
    os.symlink(source, place, target_is_directory=True)


def path_letters(data):
    return data


def real_path(path):
    return os.path.realpath(path)


def plain_archive(archive, plain):
    die('%s is in zstd, and only a target of Windows has such an archive' % archive.name)


def let_delete(path):
    rights = os.stat(path).st_mode
    if stat.S_ISDIR(rights):
        os.chmod(path, stat.S_IMODE(rights) | stat.S_IRWXU)


def long_paths():
    return True


def rename_file(source, target):
    os.replace(source, target)
