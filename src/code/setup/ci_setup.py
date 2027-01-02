# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""ci_setup writes the commands that install the packages of the system on a
machine of the CI. Write them to a file, then run the file:

    python project.py ci_setup --target <target> > runner.sh
    bash -e runner.sh

A pipe into bash is not safe: a command that reads its input takes the
commands after it, and they never run.

[ci.packages] of a project states the packages for each system: posix = [...].
`install` of a target holds the commands of its system.
"""
import sys

from core.arguments import arguments
from core.report import die
from core.settings import config_of, tools_table
from core.variables import expand, this_target


def installs(packages, row):
    for package in packages:
        if not package.partition('=')[2]:
            die('the package %s has no version: write %s=<version>' % (package, package))
    if packages and not row['install']:
        die('[ci.packages] %s: the tools have no command that installs a package there' % row['system'])
    return [expand(line, {'packages': ' '.join(sorted(packages))}) for line in row['install'] if packages]


def packages_of(settings):
    table = settings.get('ci', {}).get('packages', {})
    systems = {row['system'] for row in tools_table()['targets'].values()}
    if not isinstance(table, dict) or set(table) - systems:
        die('[ci.packages] states 1 list for each system: ' + ' '.join(sorted(systems)))
    return table


def main():
    args = arguments('--target')
    settings = config_of(args.root)
    target = args.target or this_target(settings['targets'])
    row = settings['targets'].get(target) or die('no machine runs the target %s' % target)
    lines = installs(packages_of(settings).get(row['system'], []), row)
    sys.stdout.reconfigure(newline='\n')
    print(''.join(line + '\n' for line in lines), end='')
