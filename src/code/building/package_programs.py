# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""package_programs starts the programs of a package. Each one runs in a group,
as the program of a case does. So a limit ends all that it started, and a
program that it leaves behind is a fault.

shipped_programs  Each program of the package, with the name of its file.
runs_alone        Only such a file gets the right to run. A program with
                  `starts` in its kind is a file that another program reads.
is_started        A command starts a file only at a place of {program} in a
                  form of its kind. At any other place the file is an argument,
                  and nobody knows if it ran.
programs_left     Each program of the package has a command in `run`, so 1 good
                  program is no proof for the others.
program_end       The output goes into a file. A program that is left behind
                  can hold a pipe open, and the wait for its end has no limit.
programs_started  A command claims how its program ends, as a case does. Each
                  of PLACES is the folder of the package there, so no file of
                  the project can stand for one that the package lacks.
"""
import subprocess
import threading

from building.project_parts import artifacts, is_kind
from building.step_inputs import output_of
from core.own_writes import opened_own
from core.process_groups import Program, lone_ended
from core.report import die
from core.settings import time_limit
from core.stated_claims import untrue
from core.time_limits import limited
from core.tool_commands import status
from core.variables import expanded
from fetching.used_pins import start_tools, with_pins

UNPACKED, PROGRAM, ALONE = '<package>', '<program>', [['{program}']]
PLACES = 'package', 'root', 'build', 'out', 'dist'


def shipped_programs(config, values):
    return [(one, output_of(config, values, one)[1].name) for one in artifacts(config)
            if is_kind(one, 'program') and not one.get('test')]


def start_forms(config, artifact):
    return config['kinds'][artifact['kind']].get('starts', ALONE)


def runs_alone(config, values):
    return {name for one, name in shipped_programs(config, values) if start_forms(config, one) == ALONE}


def starts_of(config):
    return config.get('package', {}).get('run', [])


def is_started(words, form, program):
    pairs = list(zip(form, words))
    return len(pairs) == len(form) and (PROGRAM, program) in pairs and all(
        wanted in ('', PROGRAM, word) for wanted, word in pairs)


def programs_left(config, values):
    names = {name: name for name in start_tools(values['root'])}
    mine, found = {**names, **values, 'package': UNPACKED, 'program': PROGRAM}, []
    commands = [expanded(one['run'], mine) for one in starts_of(config)]
    for one, name in shipped_programs(config, values):
        forms = start_forms(config, one)
        if not any(is_started(words, expanded(form, mine), '%s/%s' % (UNPACKED, name))
                   for words in commands for form in forms):
            ways = [' '.join(form).replace('{program}', '{package}/' + name) for form in forms]
            found.append('[package] run does not start %s, and each program of the package needs a command: %s' % (
                name, ' or '.join(ways)))
    return found


def program_end(argv, root, kept, most):
    late = threading.Event()
    with opened_own(kept, 'wb') as out:
        try:
            running = Program(argv, cwd=root, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
        except OSError as error:
            die('%s did not start: %s' % (argv[0], error))

        def stop():
            if not running.ended:
                late.set()
            running.kill()
        limit = limited(most, stop)
        code = running.wait()
        limit.forget()
    left, said = [*running.group.left, *lone_ended()], kept.read_text(encoding='utf-8', errors='replace')
    if late.is_set():
        die('%s did not end in %d seconds\n%s' % (' '.join(argv), most, said))
    if left:
        die('%s leaves programs that still run: %s\n%s' % (' '.join(argv), ', '.join(left), said))
    return code, said


def programs_started(config, values, clean):
    mine = {**with_pins(config, values, starts_of(config)), **dict.fromkeys(PLACES, clean.as_posix())}
    for one in starts_of(config):
        words = expanded(one['run'], mine)
        code, said = program_end(words, clean, clean.with_name('proof.txt'), time_limit(config))
        wrong = untrue(one['claims'], code, said, mine)
        if wrong:
            die('%s\n  ended with %s, and these claims are false: %s\n%s' % (
                ' '.join(words), status(code), ', '.join(wrong), said))


def proof_started(config, program, clean):
    code, said = program_end([program.as_posix()], clean, clean.with_name('proof.txt'), time_limit(config))
    if code:
        die('%s\n  ended with %s\n%s' % (program.as_posix(), status(code), said))
    print(said, end='')
