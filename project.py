# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""project starts each command of my_toolchain. A project runs this file, and
never a tool by its path.

COMMANDS  The words that a person types. Each other tool has its own name as
          the command.
run_tool  Runs the tool in this process. A tool that ends with a text writes it
          to the errors and gives 1, as Python does.
main      fetch also writes the hooks of git. check also reads the case files,
          as test does. Then it names the groups of cases that test the change.
          A person runs only those.
"""
import argparse
import importlib
import re
import sys
from pathlib import Path

COMMANDS = {'fetch': ['fetch'], 'build': ['build'], 'pack': ['build', '--pack'], 'join': ['build', '--join'],
            'test': ['test'], 'check': ['check'], 'clean': ['clean'], 'distclean': ['clean', '--all'],
            'cla': ['contributor_agreement'], 'message': ['commit_messages', '--hook']}
HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'src' / 'code'


def run_tool(tool, given):
    path = next(SOURCE.rglob(tool + '.py'), None) if re.fullmatch('[a-z0-9_]+', tool) else None
    if not path:
        sys.exit('project.py: name a command: ' + ' '.join(COMMANDS))
    sys.argv = [str(path)] + given
    try:
        importlib.import_module('.'.join(path.relative_to(SOURCE).with_suffix('').parts)).main()
    except SystemExit as end:
        if isinstance(end.code, str):
            print(end.code, file=sys.stderr, flush=True)
        return 1 if isinstance(end.code, str) else end.code or 0
    return 0


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else ''
    (tool, *first), given = COMMANDS.get(command, [command]), sys.argv[2:]
    sys.path.insert(0, str(SOURCE))
    status = run_tool(tool, first + given)
    more = ('git_hooks',) if command == 'fetch' and not status else ()
    if command == 'check' and '--only' not in given:
        more = ('case_files', 'affected_tests')
    rooted = argparse.ArgumentParser(allow_abbrev=False, add_help=False)
    rooted.add_argument('--root', default=str(HERE))
    for tool in more:
        if command == 'check':
            print(tool + '.py', flush=True)
        status = run_tool(tool, ['--root', rooted.parse_known_args(given)[0].root]) or status
    sys.exit(status)


if __name__ == '__main__':
    main()
