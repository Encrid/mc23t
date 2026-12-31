# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""stuck_programs tells what a command waits for, before a rule stops it.

SHOWS        Text for the start of a copy of the tools. Each Python of the tools
             then writes the stacks of its threads when it gets the signal. It
             has a file of its own, since its output can be the full pipe that
             it waits for.
state_of     1 program: its command and its row of the kernel. For each thread,
             what the kernel waits for. For each open file, its number and its
             name. 2 programs that hold 1 pipe show the same name.
takes_signal The signal ends a program that does not take it.
stuck        All programs below 1 command. Only Linux tells this.
"""
import contextlib
import os
import signal
import time
from pathlib import Path

from projects.put_files import put_text

SHOWS = '''import faulthandler as shown
import os as shown_os
import signal as shown_signal
if hasattr(shown, 'register'):
    shown.register(shown_signal.SIGUSR1, open('%s/stack_%%d.txt' %% shown_os.getpid(), 'w', encoding='utf-8'))
'''
WRITES, PARENT = 1, 1


def with_stacks(tools, folder):
    path = tools.home / 'src' / 'code' / 'commands.py'
    text = path.read_text(encoding='utf-8')
    put_text(path, text.replace('"""\nimport', '"""\n%simport' % (SHOWS % folder.as_posix()), 1))
    return tools


def words_of(path):
    try:
        return path.read_bytes().replace(b'\0', b' ').decode('utf-8', 'replace').strip()
    except OSError as error:
        return 'not told: %s' % error


def parts_of(pid):
    return words_of(Path('/proc/%d/stat' % pid)).rpartition(')')[2].split()


def programs_below(pid):
    parents, found = {}, [pid]
    for one in Path('/proc').glob('[0-9]*'):
        said = parts_of(int(one.name))
        parents[int(one.name)] = int(said[PARENT]) if said else 0
    for one in found:
        found += sorted(child for child, parent in parents.items() if parent == one)
    return found


def files_of(pid):
    with contextlib.suppress(OSError):
        for one in sorted(Path('/proc/%d/fd' % pid).iterdir(), key=lambda path: int(path.name)):
            with contextlib.suppress(OSError):
                yield '%s=%s' % (one.name, os.readlink(one))


def state_of(pid):
    place = Path('/proc/%d' % pid)
    lines = ['program %d: %s' % (pid, words_of(place / 'cmdline')[:300]), '  row: %s' % ' '.join(parts_of(pid)[:20])]
    lines += ['  thread %s waits in %s, call %s' % (one.name, words_of(one / 'wchan'), words_of(one / 'syscall')[:40])
              for one in sorted(place.glob('task/*'), key=Path.as_posix)]
    return [*lines, '  files: %s' % ' '.join(files_of(pid))]


def takes_signal(pid):
    rows = [line.split()[1] for line in words_of(Path('/proc/%d/status' % pid)).splitlines()
            if line.startswith('SigCgt:')]
    return any(int(row, 16) >> (signal.SIGUSR1 - 1) & 1 for row in rows)


def stuck(pid, folder):
    if not Path('/proc/self/stat').is_file():
        return 'this system does not tell what a program waits for'
    found = programs_below(pid)
    lines = ['the load: %s' % words_of(Path('/proc/loadavg')), *(line for one in found for line in state_of(one))]
    for one in found:
        with contextlib.suppress(OSError):
            if takes_signal(one):
                os.kill(one, signal.SIGUSR1)
    time.sleep(WRITES)
    places = [(one, folder / ('stack_%d.txt' % one)) for one in found]
    return '\n'.join([*lines, *('the stacks of %d:\n%s' % (one, words_of(path)) for one, path in places
                                if path.is_file())])
