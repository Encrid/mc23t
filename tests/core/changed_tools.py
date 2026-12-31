# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_tools: a planted fault runs, also right after another one in the same
file.

Python takes the compiled file of a source with the same size and the same
second. So the fault before could run again, and the rule of the second fault
would prove nothing. Here 2 texts of the same size go into 1 tool, 1 after the
other. Each one must be in what the tool says.

All rules share 1 copy of the tools with no change. A tool or a rule can write
there too, and all later rules would then run on changed tools.

SHARE    Makes the shared copy, or names what changed there.
WAYS     A change of 1 file, a new file and a lost file.
CHANGE   The change of a rule: Tools.put_change, from the files of the copy. What
         the copy does not have comes from the tests themselves.
ROUNDS   The 2 changes must come in the same second. If the clock goes on
         between them, the rule tries again.
"""
import subprocess
import sys
import time
from pathlib import Path

from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import HERE
from projects.tools import Tools

ACTS = 'each change of a tool runs'
NAMED, WHOLE = 'a change of the shared copy is named', 'no rule gets a shared copy that changed'
CLAIMS = ACTS, NAMED, WHOLE
FAULTS = {
    'a compiled file is good for each text of 1 second': (
        '../../tests/projects/tools.py', '        os.utime(file, (seconds, seconds))\n', '', ACTS),
    'a new file in the shared copy has no name': (
        '../../tests/projects/tools.py', 'for name in {*mine, *there} if', 'for name in mine if', NAMED),
    'the next rule gets the changed copy': (
        '../../tests/projects/tools.py', 'if place.is_dir() and self.changed_in(place):', 'if False:', WHOLE)}
SHARE = '''import sys
from pathlib import Path

sys.path[:0] = sys.argv[1:4]
from projects.tools import Tools

tools = Tools(sys.argv[4], sys.argv[5])
print(*(tools.changed_in(Path(sys.argv[6])) if sys.argv[6:] else [tools.shared_copy().home.as_posix()]))
'''
WAYS = 'changed', 'new', 'lost'
CHANGE = '''import sys

sys.path[:0] = sys.argv[1:4]
from projects.tools import Tools

Tools(sys.argv[4], sys.argv[5]).put_change(*sys.argv[6:])
'''
TOOL, OLD = 'core/tool_runs.py', 'name a command: '
SIZE, ROUNDS = 5, 40


def asked(world, script, tools, *words):
    done = subprocess.run([sys.executable, '-c', script, str(world.tools.home / 'tests'), str(HERE / 'tests'),
                           str(HERE / 'src' / 'code'), str(tools.store), str(tools.home), *map(str, words)],
                          capture_output=True, encoding='utf-8')
    if done.returncode:
        raise RuntimeError(done.stderr)
    return done.stdout.split()


def changed(world, tools, old, new):
    claim(not asked(world, CHANGE, tools, TOOL, old, new), '%s: the change of 1 text says something' % ACTS)
    return int(time.time())


def shared(draw, world):
    tools = Tools(world.place / 'store', world.tools.home)
    for way in draw.order(WAYS):
        place = Path(*asked(world, SHARE, tools))
        left = asked(world, SHARE, tools, place)
        claim(not left, '%s: it has the change %s of the rule before' % (WHOLE, left))
        path = place / 'src' / 'code' / ('core/%s.py' % draw.word() if way == 'new' else TOOL)
        if way == 'lost':
            path.unlink()
        else:
            put_text(path, '"%s"\n' % draw.word())
        found = asked(world, SHARE, tools, place)
        claim(found == [path.relative_to(place).as_posix()], '%s: %s: %s' % (NAMED, way, found))


def holds(draw, world):
    shared(draw.inner('shared'), world)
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
