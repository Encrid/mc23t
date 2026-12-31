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
              So a child that starts a session of its own is found too. A
              child with an empty environment and its own session is not.
group_programs
              A program that ended counts no more, also if nobody asked for
              its status.
end_group     A program can start another one before it ends, so this looks
              again.
cores         The processors of each core. Each processor names the ones that
              share its core.
path_letters  A path with other letters is another path.
let_delete    Linux lists and empties no folder without its rights.
plain_archive No target of Linux has an archive in zstd.
hold_children A signal that ends the tool also ends what it started. Linux
              cannot do this for SIGKILL.
"""
import contextlib
import errno
import fcntl
import os
import secrets
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

from core.report import die

PATTERN, FILL, TRIES = 'glibc.malloc.perturb=165:glibc.malloc.tcache_count=0', '5a' * 40, 100
FIRST = ('import ctypes as c; u = c.CDLL(None); u.malloc.restype = c.c_void_p; '
         'blocks = lambda: [u.malloc(c.c_size_t(40)) for _ in range(5)]; old = blocks(); '
         'said = {c.string_at(one, 40).hex() for one in old}; '
         '[(c.memset(one, 1, 40), u.free(c.c_void_p(one))) for one in old]; '
         'print(*sorted(said | {c.string_at(one, 40).hex() for one in blocks()}))')
BUSY = (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK)


def folds_case():
    return False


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
    return 'C23_GROUP_' + secrets.token_hex(8)


def group_environment(group, environment):
    return {**(os.environ if environment is None else environment), group: '1'}


def _members(group, pid):
    for place in Path('/proc').glob('[0-9]*'):
        try:
            said = (place / 'stat').read_text(encoding='utf-8', errors='replace')
            state, _, leader = said.rpartition(')')[2].split()[:3]
            if state not in 'ZX' and (int(leader) == pid or (group + '=1').encode() in (
                    place / 'environ').read_bytes().split(b'\0')):
                yield int(place.name), (place / 'comm').read_text(encoding='utf-8', errors='replace').strip()
        except OSError:
            continue


def group_programs(group, pid):
    return sorted(name for _, name in _members(group, pid))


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
                          capture_output=True, text=True).stdout.strip()
    if said != FILL:
        die('this Linux does not fill new memory with a pattern: a new block holds %s' % (said or 'nothing'))


def resume(handle):
    pass


def end_group(group, pid):
    for _ in range(TRIES if pid else 0):
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(pid, signal.SIGKILL)
        found = list(_members(group, pid))
        for one, _ in found:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.kill(one, signal.SIGKILL)
        if not found:
            return
        time.sleep(0.01)


def close_group(group):
    pass


def hold_children():
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda number, _: sys.exit(128 + number))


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


def rename_file(source, target):
    os.replace(source, target)
