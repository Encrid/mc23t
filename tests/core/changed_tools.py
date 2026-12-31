# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_tools: a planted fault runs, also right after another one in the same
file.

Python takes the compiled file of a source with the same size and the same
second. So the fault before could run again, and the rule of the second fault
would prove nothing. Here 2 texts of the same size go into 1 tool, 1 after the
other. Each one must be in what the tool says.

CHANGE   The change of a rule: Tools.put_change, from the files of the copy. What
         the copy does not have comes from the tests themselves.
ROUNDS   The 2 changes must come in the same second. If the clock goes on
         between them, the rule tries again.
"""
import subprocess
import sys
import time

from projects.claims import claim
from projects.small_projects import HERE

ACTS = 'each change of a tool runs'
CLAIMS = (ACTS,)
FAULTS = {
    'a compiled file is good for each text of 1 second': (
        '../../tests/projects/tools.py', '        os.utime(file, (seconds, seconds))\n', '', ACTS)}
CHANGE = '''import sys

sys.path[:0] = sys.argv[1:3]
from projects.tools import Tools

Tools(sys.argv[3], sys.argv[4]).put_change(*sys.argv[5:])
'''
TOOL, OLD = 'core/tool_runs.py', 'name a command: '
SIZE, ROUNDS = 5, 40


def changed(world, tools, old, new):
    done = subprocess.run([sys.executable, '-c', CHANGE, str(world.tools.home / 'tests'), str(HERE / 'tests'),
                           str(tools.store), str(tools.home), TOOL, old, new], capture_output=True, encoding='utf-8')
    if done.returncode:
        raise RuntimeError(done.stderr)
    return int(time.time())


def holds(draw, world):
    tools, old, moments, words = world.tools.copied(world.place / 'tools'), OLD, [], []
    for at in range(ROUNDS):
        words.append(draw.word()[:SIZE - 2].ljust(SIZE - 2, '_') + '%02d' % at)
        new = OLD.replace('command', words[-1])
        moments.append(changed(world, tools, old, new))
        said, old = tools.end(tools.begin(world.place, 'none')).text, new
        claim(new in said, '%s: not %s, and it says %s' % (ACTS, new, said))
        if at and moments[-1] == moments[-2]:
            return repr(words[0])
    raise RuntimeError('no 2 changes came in 1 second')
