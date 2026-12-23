# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
import sys
from pathlib import Path


def main():
    root, mode = Path(sys.argv[1]), sys.argv[2]
    tools = root / '.toolchain' / 'tools'
    hook = re.search(r'grep -q -F -e "([^"]+)"', (tools / 'fetch.py').read_text(encoding='utf-8'))
    if not hook:
        sys.exit('grepped.py: the hook of fetch.py has no grep -q -F -e "<text>"')
    text = (tools / 'commits.py').read_text(encoding='utf-8')
    if mode == 'double':
        text = text.replace("'--hook'", '"--hook"')
    print('the hook looks for %s: %s in commits.py' % (hook.group(1), 'found' if hook.group(1) in text else 'not found'))


if __name__ == '__main__':
    main()
