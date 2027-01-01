# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""states lets a rule wait for a state that it sees, and not for some seconds.

until   Ends when the state is there, or when the program has ended. `what`
        begins with the name of a claim, and then names the state.
GUARD   The seconds after which a state that never comes breaks that claim. It
        only keeps a rule from waiting for ever. So it is far more than a slow
        machine needs, and it is the same in a run with a fault.
with_stand_ins
        The words that run a command of the tools with stand-ins for calls of
        the system. The stand-ins see what the tools do. If that is the broken
        form, `seen` says so and ends the command at once. So no rule waits for
        the end of a command that never ends.
need_unseen
        Breaks the claim if a stand-in saw the broken form.
need_met
        A stand-in knows some functions of the tools by their names. It calls
        `met` when such a function comes. If the name changes, the stand-in sees
        nothing more, and then the good form breaks the claim with that name.
second_look
        A stand-in for the look at the programs that a case left. It makes the
        file after 2 looks that found one. A program that waits for the file
        ends then, so it always ends after the tools have seen it. 1 look is not
        enough. The clock can stand still between a limit of 0 seconds and the
        look, and the tools look 2 times at a program with no environment. With
        `lone` it is the look at the programs that are in no group.
"""
import time

from projects.claims import claim

GUARD, PAUSE = 100, 0.02
SEEN, MET = 'the rule saw: ', 'the rule met: '
RUNNER = '''import collections, os, runpy, sys, threading, time
from pathlib import Path
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))


def seen(text, ends=os._exit):
    os.write(1, ('\\n%s' + text + '\\n').encode())
    ends(9)


def met(name):
    if name not in came:
        came.add(name)
        os.write(1, ('\\n%s' + name + '\\n').encode())


came = set()
''' % (SEEN, MET)
LOOKS = '''from core.machine import SYSTEM
times = collections.Counter()


def looked(whose, found):
    times[whose] += bool(found)
    if times[whose] > 1:
        Path(%r).touch()


'''
GROUPED = '''look_at = SYSTEM.group_programs


def group_programs(group, pid, known):
    found = look_at(group, pid, known)
    looked(pid, found)
    return found


SYSTEM.group_programs = group_programs
'''
LONE = '''look_at = SYSTEM.Programs


def every_program(*given):
    found = look_at(*given)
    if sys._getframe(1).f_code.co_name == 'end_lone':
        looked('no group', found.lone)
    return found


SYSTEM.Programs = every_program
'''


def until(what, happens, running):
    end = time.monotonic() + GUARD
    while running.poll() is None and not happens():
        claim(time.monotonic() < end, '%s: this state did not come in %d s' % (what, GUARD))
        time.sleep(PAUSE)


def with_stand_ins(text):
    return '-c', RUNNER + text + "\n\nrunpy.run_path(sys.argv[0], run_name='__main__')\n"


def second_look(place, lone=False):
    return LOOKS % place.as_posix() + (LONE if lone else GROUPED)


def need_unseen(what, said):
    _, seen, text = said.text.partition(SEEN)
    claim(not seen, '%s: %s' % (what, text))


def need_met(what, said, name):
    claim(MET + name in said.text, '%s: the tools did not come to %s, so the stand-in sees nothing: %s' % (
        what, name, said.text[-900:]))
