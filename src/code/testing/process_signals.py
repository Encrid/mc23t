# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""process_signals starts the program of a case, and sends it an interrupt, a
termination or a hang-up.

CALLS    The file of this system: a console of Windows, or signals of Linux.
allowed  Refuses on each system what 1 system cannot do. So a case that is good
         here is good there too.
"""
import subprocess

from core.machine import machine_file
from core.report import die, known

CALLS, NAMES = machine_file('testing'), ('interrupt', 'termination', 'hang-up')


def allowed(use, path):
    name, signals_sent, closed, hung = use.get('name'), set(), False, False
    if use.get('ignore', []) not in ([], ['interrupt']):
        die('%s: the case %s ignores %s, and only interrupt can be ignored' % (path, name, use['ignore']))
    for step in use.get('script', []):
        known(step, 'script', path)
        if 'wait' in step and closed:
            die('%s: the case %s waits for a line after it closes the output' % (path, name))
        if step.get('close', 'output') != 'output':
            die('%s: the case %s closes %s, and only the output can close' % (path, name, step['close']))
        if 'signal' in step and step['signal'] not in NAMES:
            die('%s: the case %s sends %s, and the signals are interrupt, termination and hang-up'
                % (path, name, step['signal']))
        if 'signal' in step and hung:
            die('%s: the case %s sends a signal after a hang-up, and on Windows a hang-up ends the console'
                % (path, name))
        pause = step.get('pause', 1)
        if isinstance(pause, bool) or not isinstance(pause, (int, float)) or pause <= 0:
            die('%s: the case %s pauses %s, and a pause is a number of seconds above 0' % (path, name, pause))
        closed = closed or 'close' in step
        hung = hung or step.get('signal') == 'hang-up'
        signals_sent.add(step.get('signal'))
    if {'interrupt', 'termination'} <= signals_sent:
        die('%s: the case %s sends an interrupt and a termination, and on Windows a termination turns off '
            'the interrupt' % (path, name))


def started(argv, root, env, use):
    names = {step['signal'] for step in use.get('script', []) if 'signal' in step}
    given = {'cwd': root, 'env': env, 'stdin': subprocess.PIPE, 'stdout': subprocess.PIPE, 'stderr': subprocess.STDOUT}
    try:
        return CALLS.start_program(argv, names, bool(use.get('ignore')), given)
    except FileNotFoundError:
        die('a case runs %s, and that program is not there' % argv[0])
