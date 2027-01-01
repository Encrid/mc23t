# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""lone_programs: if a case leaves a program that nothing ties to it, the run is
not good, and no other case has the fault.

2 cases run at the same time. The first one ends soon, and leaves a program with
an empty environment and a session of its own. The other one ends later, so it
is the last one that runs.

WAYS     In `leaves`, the program goes on. In `soon`, it ends by itself after
         the tools have seen it, and `none` starts no such program. The run is
         good then.
TIED     On Windows, no program can leave the group of its case. So the first
         case has the fault there.
second_look
         In `soon`, the program waits for a file, and this stand-in makes it. So
         tools that give no time always end the program themselves.
ALONE    The program ends itself after so many seconds, also if the rule fails.
"""
import sys

from projects.claims import claim
from projects.small_projects import SETTINGS as STATED
from projects.small_projects import Project
from projects.states import second_look, with_stand_ins
from projects.toml_text import toml_text

WINDOWS = sys.platform == 'win32'
RED, BLAMED = 'a run that leaves a program is not good', 'the case that left nothing has no fault'
TOLD, GOOD = 'the output has the command of the program', 'a run that leaves nothing is good'
CLAIMS = RED, BLAMED, GOOD, *(() if WINDOWS else (TOLD,))
TIED, ALONE = ': leaves programs that still run: ', 40
FAULTS = {}
FAULTS_OF = {'Windows': {
    'a case that leaves programs is good': ('testing/claims.py', 'if mine[ALIVE]:', 'if False:', RED),
    'all cases are 1 group': (
        'core/systems/windows.py', 'CreateJobObjectW(None, None)',
        "CreateJobObjectW(None, 'all%d' % os.getpid())", BLAMED),
    'a program has no time to end': ('core/process_groups.py', 'SOON = 10', 'SOON = 0', GOOD)}, 'Linux': {
    'a program with no case is good': (
        'testing/test_runner.py', '    if NOBODYS:\n', '    if False:\n', RED),
    'the last case has the program': (
        'core/process_tree.py', 'in given) else LONE', 'in given) else OURS', BLAMED),
    'the output only counts the programs': (
        'testing/test_runner.py', "LONE % command + '\\n'", "''", TOLD),
    'a program has no time to end': ('testing/test_runner.py', 'lone_ended()', 'lone_ended(0)', GOOD)}}
LIVES = '''import os, sys, time
end = time.monotonic() + %d
while time.monotonic() < end and not os.path.exists(sys.argv[1]):
    time.sleep(0.02)
''' % ALONE
START = '''import subprocess, sys, time
way, seconds, *words = sys.argv[1], float(sys.argv[2]), *sys.argv[3:]
own = {'creationflags': 0x208} if sys.platform == 'win32' else {'start_new_session': True, 'env': {}}
if way != 'none':
    subprocess.Popen(
        [sys.executable, '-c', %r, *words],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **own)
time.sleep(seconds)
''' % LIVES


def case_of(name, *words):
    return {'name': name, 'process': 'status', 'kind': 'whole', 'catches': 'a program that goes on',
            'claims': {'status': 0}, 'run': ['{python}', 'tests/data/start.py', *words],
            'false': {'run': ['{python}', '-c', 'raise SystemExit(5)'], 'breaks': 'status'}}


def judged(world, way, names, word):
    (first, last), seen = names, world.place / ('seen_' + way)
    cases = [case_of(first, way, '0.2', seen.as_posix(), word), case_of(last, 'none', '1.5')]
    root = world.folder('project_' + way, Project(word, (), (
        ('.toolchain/project.toml', STATED.format(name='lone', layers='"src"')), ('tests/data/start.py', START),
        ('tests/cases/main.toml', toml_text({'case': cases})))))
    hook = with_stand_ins(second_look(seen, lone=not WINDOWS)) if way == 'soon' else ()
    said = world.tools.end(world.tools.begin(root, 'test', hook=hook), 60)
    text = '%s: %s' % (way, said.text[-1500:])
    if way != 'leaves':
        claim(said.status == 0, '%s: %s' % (GOOD, text))
        return
    claim(said.status, '%s: %s' % (RED, text))
    blamed = [line for line in said.text.splitlines() if TIED in line]
    claim(len(blamed) == WINDOWS and not any(last in line for line in blamed), '%s: %s' % (BLAMED, text))
    claim(WINDOWS or word in said.text.replace(str(root), ''), '%s: %s' % (TOLD, text))


def holds(draw, world):
    names, word = ['first_' + draw.word(), 'last_' + draw.word()], 'word%d' % draw.below(10 ** 9)
    for way in ('leaves', 'soon', 'none'):
        judged(world, way, names, word)
    return repr((names, word))
