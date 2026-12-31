# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shared_processes: 1 process runs many checks, and no check sees that.

The rule gives a project with faults to 2 processes. The first one runs each
check 2 times, in a drawn order. The second one runs them in the other order. So
each check runs before each other one, after it, and after itself. The rule
misses 2 checks that change a third one in the same way, 1 in each order.

READER   In a copy of the tools, 1 drawn check starts a program that reads its
         input to the end. The input is empty. If it held the next requests,
         the program would take them, or wait for ever.
DEAD     A process that ended gets a request. The rule asks the class of the
         tools, since no command can force that moment.
LINKED   Each seed has a fault for the check that the planted fault changes.
STATE    What a run says about its trees and its time can differ.
"""
import json
import re
import subprocess
import sys

from building.same_as_new import started_made
from checks.all_shown import PLANTS, documents
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import draw_project

SAME, READ = 'a check says the same before and after each other one', 'a program of a check has an empty input'
LOST = 'a check on a process that ended is red'
CLAIMS = SAME, READ, LOST
FAULTS = {
    'a check keeps its faults for its next run': (
        'checks/documents/document_links.py', '    found = []\n    for m in CITED',
        "    faults.kept = found = getattr(faults, 'kept', [])\n    for m in CITED", SAME),
    'a program of a check gets the requests': (
        'checks/check_server.py', '        os.dup2(empty.fileno(), sys.stdin.fileno())\n', '        pass\n', READ),
    'a request that nobody takes stops the run': (
        'checks/check.py', '        with contextlib.suppress(OSError):\n            server.stdin.write',
        '        with contextlib.suppress(KeyError):\n            server.stdin.write', LOST)}
ENDED = re.compile(r'(.*?)\0ended (\d+)\n', re.S)
READER = '''

def main():
    import subprocess
    subprocess.run([sys.executable, '-c', 'import sys; print("%s", len(sys.stdin.read()))'])
'''
DEAD = '''import sys

sys.path.insert(0, sys.argv[1])
from checks.check import Servers
from core.arguments import arguments

sys.argv = ['check.py', '--root', sys.argv[2]]
servers = Servers(arguments())
servers.free.put(servers.started())
servers.every[0].kill()
servers.every[0].wait()
print(*servers.asked('license'), servers.asked('license')[0], servers.end())
'''
STATE = re.compile(r'\b[\d.]+ s\b|^(?:the trees: |waits for another run in ).*\n', re.M)
MOST, PATIENCE, LINKED = 3, 60, 'docs/links.md'


def answers(world, root, order):
    run = world.tools.start(root, 'check_server', given=subprocess.PIPE)
    said = run.communicate(''.join(json.dumps([name]) + '\n' for name in order).encode(), PATIENCE)[0]
    found = ENDED.findall(said.decode('utf-8', 'replace').replace('\r\n', '\n'))
    return ['%s%s' % (STATE.sub('', text), status) for text, status in found]


def same(draw, world, root, names):
    first = draw.order(names)
    texts = {}
    for order in (first * 2, first[::-1]):
        found = answers(world, root, order)
        claim(len(found) == len(order), '%s: only %d of %d answers' % (SAME, len(found), len(order)))
        for name, text in zip(order, found):
            texts.setdefault(name, []).append(text)
    for name, found in texts.items():
        claim(len(set(found)) == 1, '%s: %s says %s' % (SAME, name, '\n--- and '.join(dict.fromkeys(found))))
    return sorted(texts.items())


def read(draw, world, root, names):
    tools, name, word = world.tools.copied(world.place / 'tools'), draw.pick(names), draw.word()
    path = next((tools.home / 'src' / 'code' / 'checks').glob('*/%s.py' % name))
    path.write_text('import sys\n' + READER % word, encoding='utf-8', newline='\n')
    said = tools.end(tools.start(root, 'check'), PATIENCE)
    claim('%s 0\n' % word in said.text, '%s: %s: %s' % (READ, name, said.text[-2000:]))
    return name


def dead(world, root):
    done = subprocess.run([sys.executable, '-c', DEAD, str(world.tools.home / 'src' / 'code'), str(root)],
                          capture_output=True, encoding='utf-8', env=world.tools.env(root), timeout=PATIENCE)
    claim(re.search(r'^1 the process of the check ended with .+\n 1 \[\]$', done.stdout), '%s: %s%s' % (
        LOST, done.stdout[-900:], done.stderr[-900:]))


def holds(draw, world):
    project, plants = started_made(draw, draw_project(draw, languages=draw.order(LANGUAGES)[:MOST])), documents(draw)
    plants.append(('', LINKED, '# The page of links\n\n%s\n' % PLANTS[0][1].replace('{word}', draw.word())))
    root = world.folder('project', project.changed(more=(*project.more, *((path, text) for _, path, text in plants))))
    names = [path.stem for path in sorted((world.tools.home / 'src' / 'code' / 'checks').glob('*/*.py'))
             if '\ndef main(' in (text := path.read_text(encoding='utf-8')) and '\nDEMAND = ' not in text]
    found = []
    if world.aimed in ('', SAME):
        found.append(same(draw, world, root, names))
    if world.aimed in ('', READ):
        found.append(read(draw, world, root, names))
    if world.aimed in ('', LOST):
        dead(world, root)
    return repr(found)
