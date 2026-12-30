# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""check runs each check, and tells which ones failed.

It runs 4 of them at the same time, and writes what they say in 1 order. A
check that fails does not stop the others, so 1 run shows all faults.

every_check Each tool in checks/ with a main. No list names them, so none can
            be forgotten. Those of the languages come last.
DEMAND      A tool with this name gives the reason why check does not run it.
own_checks  The checks of the project. They run after ours, and never in place
            of one.
main        With --only, it runs the named checks. REMOTE is a check only with
            --remote.
"""
import concurrent.futures
import re
import subprocess
import sys

from core.arguments import arguments
from core.folders import SOURCE
from core.languages import LANGUAGES
from core.report import die
from core.settings import config_of
from core.tool_commands import tool_command

DEMAND = re.compile(r'^DEMAND = ', re.M)
OF_COMMITS = ('commit_messages', 'handwritten_tests')
REMOTE = 'github_settings'


def every_check():
    rank = {name: at for at, name in enumerate(LANGUAGES)}
    texts = {path: path.read_text(encoding='utf-8') for path in sorted((SOURCE / 'checks').glob('*/*.py'))}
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
    return named + [REMOTE] * bool(args.remote and REMOTE not in named)


def checked(tool, args):
    command = [sys.executable, str(args.root / tool)] if tool.endswith('.py') else tool_command(tool)
    more = ['--commits', args.commits] if tool in OF_COMMITS and args.commits else []
    done = subprocess.run([*command, '--root', str(args.root), *more], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return done.returncode, done.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')


def main():
    args = arguments('--commits', ('--only', str, 'append'), remote='--remote')
    tools, failed = chosen_checks(args), []
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for tool, (status, said) in zip(tools, pool.map(lambda tool: checked(tool, args), tools)):
            print('%s\n%s' % (tool, said), end='', flush=True)
            failed += [tool] if status else []
    if failed:
        die('failed: ' + ' '.join(failed))
    print('every check passes')
