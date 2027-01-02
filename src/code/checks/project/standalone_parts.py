# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""standalone_parts builds each part of the project in a folder that holds only
that part and the parts that it uses.

A part that includes a file of another one builds in the full tree, and fails
only for the person who gets it alone. This machine builds for each target. So
a fault in the code of 1 target shows here and not later in CI.

The folder gets a link to the libraries, so it needs no copy of them. The end
removes the link and never the files behind it.
"""
import subprocess

from core.arguments import arguments
from core.own_writes import cleared, linked_folder
from core.report import die, report
from core.settings import config_of
from core.tool_commands import tool_command
from core.variables import outputs_of

FOLDER = 'alone'


def alone(args, build, target, part):
    out = build / FOLDER
    cleared(out)
    out.mkdir(parents=True)
    linked_folder(build / 'third_party', out / 'third_party')
    words = ['--pack', '--root', str(args.root), '--target', target, '--part', part, '--out', str(out)]
    done = subprocess.run(tool_command('build') + words + ['--set=' + one for one in args.set],
                          capture_output=True, encoding='utf-8', errors='replace')
    cleared(out, sure=False)
    lines = (done.stdout + done.stderr).strip().splitlines() or ['no output']
    return [] if done.returncode == 0 else ['%s: the pack of the part alone for %s fails: %s' % (
        part, target, lines[-1])]


def main():
    args = arguments('--out', '--set')
    settings = config_of(args.root)
    parts = sorted(settings.get('parts', {}))
    if not parts:
        return report([], 0, 'parts', 'the project has no part')
    build = outputs_of(settings, args)
    if not (build / 'third_party').is_dir():
        die('%s is not there: run fetch first' % (build / 'third_party').as_posix())
    report([fault for part in parts for target in settings['targets'] for fault in alone(
        args, build, target, part)], len(parts), 'parts')
