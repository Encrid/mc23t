# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import importlib
import re
import sys
from pathlib import Path

COMMANDS = {'fetch': ['fetch'], 'build': ['build'], 'pack': ['build', '--pack'], 'join': ['build', '--join'],
            'test': ['test'], 'check': ['check'], 'clean': ['clean'], 'distclean': ['clean', '--all'],
            'cla': ['contributor_agreement'], 'message': ['commit_messages', '--hook']}
HERE = Path(__file__).resolve().parent
FOLDERS = ('core', 'syntax', 'building', 'checks', 'testing')


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else ''
    tool, *first = COMMANDS.get(command, [command])
    named = re.fullmatch('[a-z0-9_]+', tool)
    path = next((path for folder in FOLDERS for path in (HERE / folder).rglob(tool + '.py')), None) if named else None
    if not path:
        sys.exit('project.py: name a command: ' + ' '.join(COMMANDS))
    sys.argv = [str(path)] + first + sys.argv[2:]
    sys.path.insert(0, str(HERE))
    importlib.import_module('.'.join(path.relative_to(HERE).with_suffix('').parts)).main()


if __name__ == '__main__':
    main()
