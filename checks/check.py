# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""check runs each check, and tells which ones failed.

It runs 4 of them at the same time, and writes what they say in the order of
TOOLS. A check that fails does not stop the others, so 1 run shows all faults.

own_checks  The checks of the project. They run after ours, and never in place
            of one.
main        With --only, it runs the named checks. It runs github_settings only
            with --remote, since that needs gh and a login.
"""
import concurrent.futures
import subprocess
import sys

from core.arguments import arguments
from core.report import die
from core.settings import config_of
from core.tool_commands import tool_command

TOOLS = ('project_layout', 'github_workflows', 'forbidden_text', 'simplified_english', 'pseudo_code', 'document_links',
         'repeated_text', 'file_headers', 'documented_names', 'license', 'commit_messages', 'handwritten_tests',
         'copied', 'machine_paths', 'style', 'call_graph', 'python_style', 'standalone_parts', 'environment_variables',
         'compiler_flags', 'layers', 'csharp_style', 'csharp_analyzers',
         'shader_comments')
OF_COMMITS = ('commit_messages', 'handwritten_tests')


def own_checks(root):
    paths = config_of(root).get('check', {}).get('more', [])
    for path in paths:
        if not (isinstance(path, str) and path.startswith('tools/') and path.endswith('.py') and '..' not in path
                and (root / path).is_file()):
            die('[check] more: %s is not a file of Python in tools/' % path)
    return paths


def chosen_checks(args):
    every = [*TOOLS, *own_checks(args.root)]
    named = args.only or every
    unknown = [name for name in named if name not in [*every, 'github_settings']]
    if unknown:
        die('no check %s; the checks: %s' % (unknown[0], ' '.join(every)))
    return named + ['github_settings'] * bool(args.remote and 'github_settings' not in named)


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
