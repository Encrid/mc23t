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
import shutil
import subprocess

from core.arguments import arguments
from core.machine import SYSTEM
from core.report import die, report
from core.settings import config_of
from core.tool_commands import tool_command

FOLDER = 'alone'


def alone(root, build, target, part):
    out = build / FOLDER
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    SYSTEM.link_folder(build / 'third_party', out / 'third_party')
    done = subprocess.run(tool_command('build') + ['--pack', '--root', str(root), '--target', target, '--part', part,
                                              '--out', str(out)],
                          capture_output=True, text=True, encoding='utf-8', errors='replace')
    SYSTEM.unlink_folder(out / 'third_party')
    shutil.rmtree(out, ignore_errors=True)
    lines = (done.stdout + done.stderr).strip().splitlines() or ['no output']
    return [] if done.returncode == 0 else ['%s: the pack of the part alone for %s fails: %s' % (
        part, target, lines[-1])]


def main():
    args = arguments()
    settings = config_of(args.root)
    parts = sorted(settings.get('parts', {}))
    if not parts:
        return report([], 0, 'parts', 'the project has no part')
    build = (args.out or args.root / settings['build']['folder']).resolve()
    if not (build / 'third_party').is_dir():
        die('%s is not there: run fetch first' % (build / 'third_party').as_posix())
    report([fault for part in parts for target in settings['targets'] for fault in alone(
        args.root, build, target, part)], len(parts), 'parts')
