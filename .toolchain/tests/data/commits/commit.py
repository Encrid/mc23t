# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import subprocess
import sys
from pathlib import Path

at = sys.argv.index('--')
folder, messages, command = Path(sys.argv[1]), sys.argv[2:at], sys.argv[at + 1:]
env = dict(os.environ, GIT_CONFIG_GLOBAL=str(folder / 'none'), GIT_CONFIG_NOSYSTEM='1',
           GIT_AUTHOR_NAME='c23', GIT_AUTHOR_EMAIL='c23@example.com',
           GIT_COMMITTER_NAME='c23', GIT_COMMITTER_EMAIL='c23@example.com')
folder.mkdir(parents=True, exist_ok=True)
subprocess.run(['git', 'init', '-q', '-b', 'dev', str(folder)], env=env, check=True)
for message in messages:
    if message.startswith('+'):
        step = ['checkout', '-q', '-b', message[1:]]
    elif message.startswith('@'):
        step = ['checkout', '-q', message[1:]]
    elif message.startswith('*'):
        branch, _, line = message[1:].partition(':')
        step = ['merge', '-q', '--no-ff', '-m', line, branch]
    else:
        step = ['commit', '-q', '--allow-empty', '-m', message]
    subprocess.run(['git', '-C', str(folder)] + step, env=env, check=True)
sys.exit(subprocess.run(command).returncode)
