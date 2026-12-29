# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess

from core.arguments import arguments
from core.report import die
from core.settings import config_of
from core.tool_commands import tool_command

TOOLS = ('project_layout', 'github_workflows', 'forbidden_text', 'simplified_english', 'pseudo_code', 'document_links',
         'repeated_text', 'file_headers', 'documented_names', 'license', 'commit_messages', 'handwritten_tests',
         'copied', 'machine_paths', 'style', 'call_graph', 'python_style', 'standalone_parts', 'environment_variables')
SWITCHES = ('contributor_agreement', 'license', 'github_workflows')


def without(settings):
    off = settings.get('check', {}).get('without', [])
    for name in off:
        if name not in SWITCHES:
            die('[check] without names %s, and it takes %s' % (name, ', '.join(SWITCHES)))
    return set(off)


def main():
    args = arguments('--commits', remote='--remote')
    settings = config_of(args.root)
    off = without(settings)
    failed = []
    for tool in (tool for tool in TOOLS if tool not in off):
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
