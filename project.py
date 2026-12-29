# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import importlib
import re
import sys
from pathlib import Path

COMMANDS = {'fetch': ['fetch'], 'build': ['build'], 'pack': ['build', '--pack'], 'join': ['build', '--join'],
            'test': ['test'], 'check': ['check'], 'clean': ['clean'], 'distclean': ['clean', '--all'], 'cla': ['cla'],
            'message': ['commits', '--hook']}
TOOLS = Path(__file__).resolve().parent / '.toolchain' / 'tools'


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else ''
    tool, *first = COMMANDS.get(command, [command])
    path = TOOLS / (tool + '.py')
    if not re.fullmatch('[a-z0-9_]+', tool) or not path.is_file():
        sys.exit('project.py: name a command: ' + ' '.join(COMMANDS))
    sys.argv = [str(path)] + first + sys.argv[2:]
    sys.path.insert(0, str(TOOLS))
    importlib.import_module(tool).main()


if __name__ == '__main__':
    main()
