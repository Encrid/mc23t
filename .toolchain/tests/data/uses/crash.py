# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import subprocess
import sys

root, folder, how = sys.argv[1], sys.argv[2], sys.argv[3]
holder = subprocess.Popen([sys.executable, os.path.join(root, 'project.py'), 'locks', folder, '60', 'gpu'],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE)
holder.stdout.readline()
if how == 'kill':
    holder.kill()
    holder.wait()
os.environ['MC23T_LOCKS'] = folder
sys.path.insert(0, os.path.join(root, '.toolchain', 'tests', 'data', 'shared'))
import toolset

locks = toolset.Tools(root).view('locks')

handle = locks.opened('gpu')
print('free' if locks.took(handle) else 'taken')
holder.kill()
holder.wait()
