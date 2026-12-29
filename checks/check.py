# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""check runs each check, and tells which ones failed.

A check that fails does not stop the others, so 1 run shows all faults.

TOOLS  Each check, in the order of its run. The cheap ones come first.
main   Runs github_settings only with --remote, since it needs gh and a login.
"""
import subprocess

from core.arguments import arguments
from core.report import die
from core.tool_commands import tool_command

TOOLS = ('project_layout', 'github_workflows', 'forbidden_text', 'simplified_english', 'pseudo_code', 'document_links',
         'repeated_text', 'file_headers', 'documented_names', 'license', 'commit_messages', 'handwritten_tests',
         'copied', 'machine_paths', 'style', 'call_graph', 'python_style', 'standalone_parts', 'environment_variables',
         'compiler_flags', 'layers')


def main():
    args = arguments('--commits', remote='--remote')
    failed = []
    for tool in TOOLS:
        print(tool + '.py', flush=True)
        more = ['--commits', args.commits] if tool in ('commit_messages', 'handwritten_tests') and args.commits else []
        done = subprocess.run(tool_command(tool) + ['--root', str(args.root)] + more)
        if done.returncode:
            failed.append(tool)
    if args.remote:
        print('github_settings.py', flush=True)
        done = subprocess.run(tool_command('github_settings') + ['--root', str(args.root)])
        if done.returncode:
            failed.append('github_settings')
    if failed:
        die('failed: ' + ' '.join(failed))
    print('every check passes')
