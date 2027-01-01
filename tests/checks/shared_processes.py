# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shared_processes: 1 process runs many checks, and no check sees that.

The rule gives a project with faults to 2 processes. The first one runs each
check 2 times, in a drawn order. The second one runs them in the other order. So
each check runs before each other one, after it, and after itself. The rule
misses 2 checks that change a third one in the same way, 1 in each order. The
time limit begins again with each line of a process, since a slow machine needs
minutes for all the answers together.

READER   In a copy of the tools, MANY drawn checks each start a program that
         reads its input to the end. The input is empty. If it held the next
         requests, the program would take them, or wait for ever. These checks
         do nothing more, so a slow machine is also far from PATIENCE. A run
         for this claim alone ends after a third of it.
         If this run has no end, the rule tells what each program of it waits
         for, before it stops them.
OWN      check_server empties the input at 1 place, and each program that a check
         starts takes that one. A tool can also state the input of a program.
         Then it is empty or a new pipe, in the text of each tool. So the
         drawn checks say the same as all of them.
DEAD     A process that ended gets a request. The rule asks the class of the
         tools, since no command can force that moment. The next process then
         says what is true: the licenses are good, and a link goes nowhere.
BEATER   In a copy of the tools, MANY drawn checks each start a program that
         writes again and again. The rule stops the whole run then. No program
         writes after that. A program of the rule writes in the same way, and
         the rule waits for BEATEN letters of it. A slow machine slows both, so
         no number of seconds is a claim. Each program is 2 commands below the
         stopped one: check starts check_server, and that command has a group of
         its own. The rule holds all of them in 1 group more, and ends that one
         last. So a planted fault leaves no program after the rule.
LINKED   Each seed has a fault for the check that the planted fault changes.
STATE    What a run says about its trees and its time can differ.
"""
import contextlib
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from checks.all_shown import PLANTS, documents
from core.process_groups import Program
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.made_headers import started_made
from projects.put_files import put_text, send_data
from projects.small_projects import draw_project
from projects.stuck_programs import stuck, with_stacks
from projects.tools import LIMIT, need_ended

SAME, READ = 'a check says the same before and after each other one', 'a program of a check has an empty input'
LOST = 'a check on a process that ended is red'
STOPPED = 'a check that a person stops leaves no program'
OWN = 'no tool gives a program an input that it did not make for that program'
CLAIMS = SAME, READ, LOST, STOPPED, OWN
FAULTS = {
    'a check keeps its faults for its next run': (
        'checks/documents/document_links.py', '    found = []\n    for m in CITED',
        "    faults.kept = found = getattr(faults, 'kept', [])\n    for m in CITED", SAME),
    'a program of a check gets the requests': (
        'checks/check_server.py', '        need_turned(empty.fileno(), sys.stdin)\n', '        pass\n', READ),
    'a request that nobody takes stops the run': (
        'checks/check.py', '        with contextlib.suppress(OSError):\n            put_data(server.stdin',
        '        with contextlib.suppress(KeyError):\n            put_data(server.stdin', LOST),
    'a tool gives its own input to a program': (
        'core/tool_commands.py', 'stdin=subprocess.DEVNULL', 'stdin=sys.stdin', OWN),
    'a stop of a command ends only its own process': (
        'commands.py', '    own_group()\n', '', STOPPED)}
FAULTS_OF = {'Linux': {
    'a stop of the command does not find what it started': (
        'core/process_tree.py', 'self.pid in (one, row.leader):\n            return OURS',
        'self.pid in (one, row.leader):\n            return OTHERS', STOPPED)}}
INPUT = re.compile(r'(?<![\w.])stdin=(?!subprocess\.(?:DEVNULL|PIPE)\b).*|\b(?:pass_fds|close_fds|set_inheritable)\b.*')
ENDED = re.compile(r'(.*?)\0ended (\d+)\n', re.S)
READER = '''

def main():
    import subprocess
    subprocess.run([sys.executable, '-c', 'import sys; print("%s", len(sys.stdin.read()))'])
'''
BEATER = '''

def main():
    import subprocess
    subprocess.run([sys.executable, '-c', %r, %r])
'''
BEATS = '''import sys
import time

end = time.monotonic() + 200
while time.monotonic() < end:
    with open(sys.argv[1], 'a', encoding='ascii') as file:
        file.write('.')
    time.sleep(0.05)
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
print(*servers.answer_to('license'), [servers.answer_to(one)[0] for one in ('license', 'document_links')],
      servers.end_servers())
'''
STATE = re.compile(r'\b[\d.]+ s\b|^(?:the trees: |slangc: |waits for another run in ).*\n', re.M)
MOST, PATIENCE, LINKED = 3, 90, 'docs/links.md'
BEATEN, MANY = 20, 8


def answers(world, root, order):
    run, said, seen = world.tools.begin(root, 'check_server', given=subprocess.PIPE), [], -1
    reader = threading.Thread(target=lambda: said.extend(run.stdout), daemon=True)
    reader.start()
    with contextlib.suppress(OSError), run.stdin as given:
        send_data(given, ''.join(json.dumps([name]) + '\n' for name in order).encode())
    while reader.is_alive() and len(said) > seen:
        seen = len(said)
        reader.join(LIMIT)
    if reader.is_alive():
        world.tools.over(run)
    else:
        need_ended(run)
    found = ENDED.findall(b''.join(said).decode('utf-8', 'replace').replace('\r\n', '\n'))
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


def with_checks(world, folder, names, text):
    tools = world.tools.copied(world.place / folder)
    for name in names:
        path = next((tools.home / 'src' / 'code' / 'checks').glob('*/%s.py' % name))
        put_text(path, 'import sys\n' + text)
    return tools


def size_of(beats):
    return beats.stat().st_size if beats.is_file() else 0


def until(happens):
    end = time.monotonic() + PATIENCE
    while not happens() and time.monotonic() < end:
        time.sleep(0.05)


def after_more(world, beats):
    mine = world.place / 'mine.txt'
    before = size_of(beats)
    with subprocess.Popen([sys.executable, '-c', BEATS, str(mine)], stdin=subprocess.DEVNULL) as other:
        until(lambda: size_of(mine) >= BEATEN)
        other.kill()
    claim(size_of(mine) >= BEATEN, '%s: the program of the rule did not write' % STOPPED)
    return size_of(beats) - before


def stopped(draw, world, root, names):
    beats, few = world.place / 'beats.txt', draw.order(names)[:MANY]
    tools = with_checks(world, 'beaten', few, BEATER % (BEATS, beats.as_posix()))
    words = [word for name in few for word in ('--only', name)]
    run = tools.begin(root, 'check', *words, kind=Program)
    until(lambda: size_of(beats) or run.poll() is not None)
    claim(size_of(beats), '%s: %s started no program' % (STOPPED, few))
    run.terminate()
    until(lambda: run.poll() is not None)
    status, more = run.poll(), after_more(world, beats)
    run.kill()
    said = tools.end(run)
    claim(status is not None and not more, '%s: it ended with %s, and %d letters of %s came later: %s' % (
        STOPPED, status, more, few, said.text[-900:]))


def read(draw, world, root, names):
    few, word = draw.order(names)[:MANY], draw.word()
    tools = with_stacks(with_checks(world, 'tools', few, READER % word), world.place)
    start, most = time.monotonic(), PATIENCE // 3 if world.aimed == READ else PATIENCE
    run = tools.begin(root, 'check', *(part for one in few for part in ('--only', one)))
    try:
        said, waits = run.communicate(timeout=most)[0].decode('utf-8', 'replace'), ''
    except subprocess.TimeoutExpired as late:
        said, waits = (late.stdout or b'').decode('utf-8', 'replace'), stuck(run.pid, world.place)
        tools.over(run)
    print('%d checks took %.1f s' % (MANY, time.monotonic() - start), flush=True)
    claim(said.replace('\r\n', '\n').count('%s 0\n' % word) == MANY and not waits, '%s: %s: %s\n%s' % (
        READ, few, said[-2000:], waits))
    return few


def own_inputs(world):
    home = world.tools.home
    found = ['%s: %s' % (path.relative_to(home).as_posix(), text) for top in ('src/code', 'tools')
             for path in sorted((home / top).rglob('*.py'), key=Path.as_posix)
             for text in INPUT.findall(path.read_text(encoding='utf-8'))]
    claim(not found, '%s: %s' % (OWN, found[:5]))


def dead(world, root):
    done = subprocess.run([sys.executable, '-c', DEAD, str(world.tools.home / 'src' / 'code'), str(root)],
                          capture_output=True, encoding='utf-8', env=world.tools.env(root), timeout=PATIENCE)
    claim(re.search(r'^1 the process of the check ended with .+\n \[0, 1\] \[\]$', done.stdout), '%s: %s%s' % (
        LOST, done.stdout[-900:], done.stderr[-900:]))


def holds(draw, world):
    project, plants = started_made(draw, draw_project(draw, languages=draw.order(LANGUAGES)[:MOST])), documents(draw)
    plants.append(('', LINKED, '# The page of links\n\n%s\n' % PLANTS[0][1].replace('{word}', draw.word())))
    root = world.folder('project', project.changed(more=(*project.more, *((path, text) for _, path, text in plants))))
    names = [path.stem for path in sorted(
        (world.tools.home / 'src' / 'code' / 'checks').glob('*/*.py'), key=Path.as_posix)
             if '\ndef main(' in (text := path.read_text(encoding='utf-8')) and '\nDEMAND = ' not in text]
    found = []
    if world.aimed in ('', SAME):
        found.append(same(draw, world, root, names))
    if world.aimed in ('', READ):
        found.append(read(draw, world, root, names))
    if world.aimed in ('', OWN):
        own_inputs(world)
    if world.aimed in ('', LOST):
        dead(world, root)
    if world.aimed in ('', STOPPED):
        stopped(draw.inner('stopped'), world, root, names)
    return repr(found)
