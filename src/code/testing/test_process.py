# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""test_process runs the program of a case, types its input and does the steps of
its script.

environment  What the tools tell a program, for example the name of a case. No
             name in it is a variable: only what a case states has these.
free_port    Asks the system for a port that nobody uses.
timed_start  The time of a table starts again at each answer, so it is the time
             of 1 row. A case whose own run waits for a lock gets its
             time again. After the end of the program, the limit only
             ends the wait for the programs that it left.
fed          Waits for the end of the program too. The end of its group
             follows, so a second program that holds the output does not keep
             the run. An error of the input ends the program first, since the
             run reads the output to its end. If that fails, the run still gets
             the error.
scripted     Copies all files of a step first, and then renames them. So a
             program sees them change close together. It gives the text that
             the program never wrote, since no later step ran then.
script_stop  A wrong script is a fault of the table, so the whole run ends.
MARK         The first line of the answer of a row.
"""
import collections
import concurrent.futures
import contextlib
import os
import re
import socket
import threading
import time
from pathlib import Path

from core import time_limits
from core.machine import SYSTEM
from core.own_writes import cleared, copied_file, put_data, swapped
from core.report import die
from core.tool_commands import status
from core.variables import expand, located
from testing import process_signals
from testing.test_files import source_of

MARK = re.compile(rb'row \d+:')
WAITING = 2


def environment(changes, values):
    env = dict(os.environ, PYTHONUNBUFFERED='1', MTC_TEST='1',
               **values.get('program_environment', {}))
    for name, value in changes.items():
        if value is not False:
            env[name] = str(value)
        elif name in env:
            del env[name]
    return {**env, **SYSTEM.memory_environment(env)}


def bound(kind, port):
    with socket.socket(socket.AF_INET, kind) as free:
        try:
            free.bind(('127.0.0.1', port))
        except OSError:
            return 0
        return free.getsockname()[1]


def free_port():
    port = 0
    while port == 0:
        port = bound(socket.SOCK_STREAM, bound(socket.SOCK_DGRAM, 0))
        with PORTED:
            port = 0 if port in PORTS else port
            PORTS.extend([port] if port else [])
    return port


def timed_start(argv, root, timeout, env=None, use=None, processor=None):
    proc = process_signals.started(argv, root, env, use or {}, processor)
    running = {'proc': proc, 'late': threading.Event(), 'said': [], 'name': (use or {}).get('name')}
    waits = Path((env or {}).get('MTC_WAITS', ''))

    def stop():
        with contextlib.suppress(OSError):
            if waits.is_file() and time.time() - waits.stat().st_mtime < WAITING:
                return time_limits.AGAIN
        if not proc.ended:
            running['late'].set()
        proc.kill()
        return None
    running['watch'] = time_limits.limited(timeout, stop)
    return running


def waited(running, text):
    for line in iter(running['proc'].stdout.readline, b''):
        running['said'].append(line)
        if text.encode('utf-8') in line:
            return True
    return False


def type_text(running, text):
    try:
        put_data(running['proc'].stdin, text.encode('utf-8'))
        running['proc'].stdin.flush()
    except OSError:
        pass


def fed(running, text, ending):
    try:
        type_text(running, text)
        with contextlib.suppress(OSError):
            running['proc'].stdin.close()
        ending.set_result(running['proc'].wait())
    except BaseException as error:
        try:
            running['proc'].kill()
        finally:
            ending.set_exception(error)


def paced(running):
    for line in iter(running['proc'].stdout.readline, b''):
        running['said'].append(line)
        if MARK.fullmatch(line.strip()):
            running['watch'].again()


def ended(running, text, rows=False):
    ending = concurrent.futures.Future()
    feed = threading.Thread(target=fed, args=(running, text, ending))
    with time_limits.starting('the input of a command'):
        feed.start()
    if rows:
        paced(running)
    if not running['proc'].stdout.closed:
        running['said'].append(running['proc'].stdout.read())
    code = ending.result()
    running['watch'].forget()
    said = b''.join(running['said']).decode('utf-8', 'replace').replace('\r', '')
    return None if running['late'].is_set() else code, said


def script_stop(running, text):
    running['watch'].forget()
    over = running['proc'].poll() is not None
    running['proc'].kill()
    code = running['proc'].wait()
    die('the case %s: %s%s' % (running['name'], text, ', and its program had ended with %s' % status(code) if over
                               else ''))


def removals_of(running, step, values):
    landing = {located(path, values).resolve() for path in step.get('put', {})}
    gone = {}
    for path in step.get('remove', []):
        whole = located(path, values).resolve()
        if whole not in gone:
            gone[whole] = located(path, values)
    for whole, path in gone.items():
        if whole not in landing and not path.exists():
            script_stop(running, 'the script removes %s, and it does not exist' % path.as_posix())
        if whole not in landing and not path.is_file():
            script_stop(running, 'the script removes %s, and it is not a file' % path.as_posix())
    return list(gone.values())


def scripted(running, script, outputs, values):
    for step in script:
        if 'wait' in step and not waited(running, expand(step['wait'], values)):
            return expand(step['wait'], values)
        spares = [(Path('%s.put%d' % (values['case'], number)), path, source_of(item, outputs, values))
                  for number, (path, item) in enumerate(step.get('put', {}).items())]
        for _, _, source in spares:
            if not source.exists():
                script_stop(running, 'the script puts %s, and it does not exist' % source.as_posix())
            if not source.is_file():
                script_stop(running, 'the script puts %s, and it is not a file' % source.as_posix())
        gone = removals_of(running, step, values)
        for spare, _, source in spares:
            copied_file(source, spare, 'rights')
        for spare, path, _ in reversed(spares):
            try:
                swapped(spare, located(path, values), values['case'])
            except PermissionError:
                script_stop(running, 'the script puts %s, and a program holds that file' % expand(path, values))
        for path in gone:
            cleared(path, inside=values['case'])
        if 'type' in step:
            type_text(running, expand(step['type'], values) + '\n')
        if 'close' in step:
            running['proc'].stdout.close()
        if 'signal' in step:
            process_signals.CALLS.send_signal(running['proc'], step['signal'])
        if 'pause' in step:
            time.sleep(step['pause'])
    return None


PORTS, PORTED = collections.deque(maxlen=256), threading.Lock()
