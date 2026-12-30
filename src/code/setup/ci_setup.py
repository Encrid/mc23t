# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""ci_setup writes the commands that install the packages of the system on a
machine of the CI. Write them to a file, then run the file:

    python project.py ci_setup --target <target> > runner.sh
    bash -e runner.sh

A pipe into bash is not safe: a command that reads its input takes the
commands after it, and they never run.
"""
import sys

from core.arguments import arguments
from core.report import die
from core.settings import config_of
from core.variables import this_target


def installs(packages):
    for package in packages:
        if not package.partition('=')[2]:
            die('the package %s of apt has no version: write %s=<version>' % (package, package))
    return ['sudo apt-get update', 'sudo apt-get install -y ' + ' '.join(sorted(packages))] if packages else []


def main():
    args = arguments()
    settings = config_of(args.root)
    target = args.target or this_target(settings['targets'])
    machine = settings['targets'].get(target, {}).get('runs_on') or die('no machine runs the target %s' % target)
    lines = installs(settings.get('ci', {}).get('packages', [])) if machine[0] == 'Linux' else []
    sys.stdout.buffer.write(''.join(line + '\n' for line in lines).encode('utf-8'))
