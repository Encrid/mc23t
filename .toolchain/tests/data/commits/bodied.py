# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

BODY = '## Change\n\nThe sum adds each value.\n\n## Reason\n\nThe sum was wrong.\n\n## Cases\n\nThe group sum.\n'


def main():
    root, case, more = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    tools = root
    if len(sys.argv) > 4:
        tools = case / 'tools'
        shutil.rmtree(tools, ignore_errors=True)
        shutil.copytree(root / '.toolchain' / 'tools', tools / '.toolchain' / 'tools',
                        ignore=shutil.ignore_patterns('__pycache__'))
        text = (root / '.toolchain' / 'toolchain.toml').read_text(encoding='utf-8')
        key = sys.argv[4].split(' =')[0]
        text, count = re.subn(r'(?m)^%s = .*$' % re.escape(key), lambda _: sys.argv[4], text, count=1)
        if count != 1:
            sys.exit('bodied.py: toolchain.toml has no line %s' % key)
        (tools / '.toolchain' / 'toolchain.toml').write_text(text, encoding='utf-8', newline='\n')
    event = case / 'event.json'
    body = BODY + more.replace('<CR>', '\r').replace('<LF>', '\n')
    event.write_text(json.dumps({'pull_request': {'title': 'fix(sum): correct the sum', 'body': body}}),
                     encoding='utf-8')
    sys.exit(subprocess.run([sys.executable, str(tools / '.toolchain' / 'tools' / 'commits.py'), '--root', str(root),
                             '--event', str(event)]).returncode)


main()
