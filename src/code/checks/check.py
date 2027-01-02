# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""check runs each check, and tells which ones failed.

It runs 4 of them at the same time, and writes what they say in 1 order. A
check that fails does not stop the others, so 1 run shows all faults.

Servers     The processes that run the checks: check_server.py. A check takes a
            free one, or starts one. If the process ends in a check, that check
            fails, and the next one gets a new process. A process can also end
            between 2 checks. The next check on it fails then, or the run.

every_check Each tool in checks/ with a main. No list names them, so none can
            be forgotten. Those of the languages come last.
DEMAND      A tool with this name gives the reason why check does not run it.
own_checks  The checks of the project. They run after ours, and never in place
            of one.
own_words   What each of them gets: the root, the target and each --set. A
            machine of no target stops here, before the first check.
main        With --only, it runs the named checks. REMOTE is a check only with
            --remote. Each check takes the --target and the --set that it
            names. If no check takes one, the answer would be that of a run
            with no such option, so that is a fault.
"""
import concurrent.futures
import contextlib
import json
import queue
import re
import subprocess
import sys
from pathlib import Path

from checks.check_server import ENDED
from core.arguments import FOR_CHECKS, HANDED, arguments, hand_on
from core.folders import SOURCE
from core.languages import LANGUAGES
from core.own_writes import put_data
from core.report import die
from core.settings import config_of
from core.tool_commands import status, tool_command
from core.variables import target_of

DEMAND = re.compile(r'^DEMAND = ', re.M)
REMOTE, MESSAGES = 'github_settings', 'commit_messages'


def every_check():
    rank = {name: at for at, name in enumerate(LANGUAGES)}
    texts = {path: path.read_text(encoding='utf-8') for path in sorted(
        (SOURCE / 'checks').glob('*/*.py'), key=Path.as_posix)}
    found = [path for path, text in texts.items() if '\ndef main(' in text and not DEMAND.search(text)]
    return [path.stem for path in sorted(found, key=lambda path: rank.get(path.parent.name, -1))]


def own_checks(root):
    paths = config_of(root).get('check', {}).get('more', [])
    for path in paths:
        if not (isinstance(path, str) and path.startswith('tools/') and path.endswith('.py') and '..' not in path
                and (root / path).is_file()):
            die('[check] more: %s is not a file of Python in tools/' % path)
    return paths


def chosen_checks(args):
    every = [*every_check(), *own_checks(args.root)]
    named = args.only or every
    unknown = [name for name in named if name not in [*every, REMOTE]]
    if unknown:
        die('no check %s; the checks: %s' % (unknown[0], ' '.join(every)))
    if args.commits and MESSAGES not in named:
        die('--commits is for the check %s, and --only does not name it' % MESSAGES)
    return named + [REMOTE] * bool(args.remote and REMOTE not in named)


class Servers:
    def __init__(self, args):
        self.args, self.free, self.every, self.told, self.taken = args, queue.SimpleQueue(), [], [], set()

    def started(self):
        server = subprocess.Popen([*tool_command('check_server'), '--root', str(self.args.root), *HANDED],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.every.append(server)
        return server

    def answer_to(self, *words):
        try:
            server = self.free.get_nowait()
        except queue.Empty:
            server = self.started()
        with contextlib.suppress(OSError):
            put_data(server.stdin, json.dumps(words).encode() + b'\n')
            server.stdin.flush()
        said = []
        for line in server.stdout:
            text, ended, code = line.decode('utf-8', 'replace').replace('\r\n', '\n').partition(ENDED)
            said.append(text)
            if ended:
                self.free.put(server)
                code, *names = code.split()
                self.taken.update(names)
                return int(code), ''.join(said)
        self.told.append(server)
        return 1, '%sthe process of the check ended with %s\n' % (''.join(said), status(server.wait()))

    def end_servers(self):
        found = []
        for server in self.every:
            with contextlib.suppress(OSError):
                server.stdin.close()
            said = server.stdout.read().decode('utf-8', 'replace')
            if server not in self.told and (said or server.wait()):
                found.append('%s after its last check: %s' % (status(server.wait()), said))
        return found


def own_words(tools, args):
    if not any(tool.endswith('.py') for tool in tools):
        return []
    return ['--root', str(args.root), '--target', target_of(config_of(args.root), args),
            *(word for one in args.set for word in ('--set', one))]


def checked(tool, args, servers, words):
    if not tool.endswith('.py'):
        more = ['--commits', args.commits] if tool == MESSAGES and args.commits else []
        return servers.answer_to(tool, *more)
    servers.taken.update(FOR_CHECKS)
    done = subprocess.run([sys.executable, str(args.root / tool), *words], stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT)
    return done.returncode, done.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')


def main():
    args = arguments(*FOR_CHECKS, '--commits', ('--only', str, 'append'), remote='--remote')
    hand_on(args)
    tools, failed, servers = chosen_checks(args), [], Servers(args)
    words = own_words(tools, args)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for tool, (code, said) in zip(tools, pool.map(lambda tool: checked(tool, args, servers, words), tools)):
            print('%s\n%s' % (tool, said), end='', flush=True)
            failed += [tool] if code else []
    for late in servers.end_servers():
        print('a process of the checks ended with %s' % late)
        failed.append('check_server')
    unread = [word for word in HANDED if word.partition('=')[0] not in servers.taken]
    if unread:
        print('no check that ran takes %s' % ' '.join(unread))
        failed.append('the options of check')
    if failed:
        die('failed: ' + ' '.join(failed))
    print('every check passes')
