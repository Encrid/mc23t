# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys
import tempfile
from pathlib import Path

from shared import HERE, arguments, base, config_of, die, repository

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
        program = HERE / '.toolchain' / 'tools' / 'scope.py'
        done = subprocess.run([sys.executable, str(program), '--root', str(root), '--changed', str(listed),
                               '--into', into], stdout=subprocess.DEVNULL)
    return done.returncode == 0


def main():
    args = arguments('--commits', remote='--remote')
    settings = config_of(args.root)
    off = without(settings)
    failed = []
    for tool in (tool for tool in TOOLS if tool not in off):
        print(tool + '.py', flush=True)
        more = ['--commits', args.commits] if tool in ('commits', 'reasons') and args.commits else []
        program = HERE / '.toolchain' / 'tools' / (tool + '.py')
        done = subprocess.run([sys.executable, str(program), '--root', str(args.root)] + more)
        if done.returncode:
            failed.append(tool)
    if args.remote:
        print('repository.py', flush=True)
        done = subprocess.run([sys.executable, str(HERE / '.toolchain' / 'tools' / 'repository.py'), '--root',
                               str(args.root)])
        if done.returncode:
            failed.append('repository')
    print('scope.py', flush=True)
    if not scope(args.root, settings['branches']['work']):
        failed.append('scope')
    if failed:
        die('failed: ' + ' '.join(failed))
    print('every check passes')


if __name__ == '__main__':
    main()
