# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import tempfile
from pathlib import Path

from core.arguments import arguments
from core.git import base, repository
from core.programs import tool_command
from core.report import die
from core.settings import config_of

TOOLS = ('layout', 'workflows', 'content', 'prose', 'pseudo', 'citations', 'repeats', 'public_names', 'license',
         'commits', 'reasons', 'copied', 'paths', 'style', 'calls', 'python_style', 'c23', 'parts', 'environment')
SWITCHES = ('cla', 'license', 'workflows')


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
        done = subprocess.run(tool_command('scope') + ['--root', str(root), '--changed', str(listed), '--into', into],
                              stdout=subprocess.DEVNULL)
    return done.returncode == 0


def main():
    args = arguments('--commits', remote='--remote')
    settings = config_of(args.root)
    off = without(settings)
    failed = []
    for tool in (tool for tool in TOOLS if tool not in off):
        print(tool + '.py', flush=True)
        more = ['--commits', args.commits] if tool in ('commits', 'reasons') and args.commits else []
        done = subprocess.run(tool_command(tool) + ['--root', str(args.root)] + more)
        if done.returncode:
            failed.append(tool)
    if args.remote:
        print('repository.py', flush=True)
        done = subprocess.run(tool_command('repository') + ['--root', str(args.root)])
        if done.returncode:
            failed.append('repository')
    print('scope.py', flush=True)
    if not scope(args.root, settings['branches']['work']):
        failed.append('scope')
    if failed:
        die('failed: ' + ' '.join(failed))
    print('every check passes')
