# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import tempfile
from pathlib import Path

from core.arguments import arguments
from core.git import base, repository
from core.report import die
from core.settings import config_of
from core.tool_commands import tool_command

TOOLS = ('project_layout', 'github_workflows', 'forbidden_text', 'simplified_english', 'pseudo_code', 'document_links',
         'repeated_text', 'documented_names', 'license', 'commit_messages', 'handwritten_tests', 'copied',
         'machine_paths', 'style', 'call_graph', 'python_style', 'standalone_parts', 'environment_variables')
SWITCHES = ('contributor_agreement', 'license', 'github_workflows')


def without(settings):
    off = settings.get('check', {}).get('without', [])
    for name in off:
        if name not in SWITCHES:
            die('[check] without names %s, and it takes %s' % (name, ', '.join(SWITCHES)))
    return set(off)


def scope(root, into):
    since = repository(root) and base(root, into)
    if not since:
        return True
    changed = subprocess.run(['git', '-C', str(root), 'diff', '--name-only', since], capture_output=True, text=True)
    if changed.returncode:
        die('git diff %s: %s' % (since, changed.stderr.strip()))
    with tempfile.TemporaryDirectory() as folder:
        listed = Path(folder) / 'changed.txt'
        listed.write_text(changed.stdout, encoding='utf-8')
        done = subprocess.run(tool_command('affected_tests') + ['--root', str(root), '--changed', str(listed),
                                                               '--into', into], stdout=subprocess.DEVNULL)
    return done.returncode == 0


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
    print('affected_tests.py', flush=True)
    if not scope(args.root, settings['branches']['work']):
        failed.append('affected_tests')
    if failed:
        die('failed: ' + ' '.join(failed))
    print('every check passes')
