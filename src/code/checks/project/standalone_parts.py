# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""standalone_parts builds each part of the project in a folder that holds only
that part and the parts that it uses.

A part that includes a file of another one builds in the full tree, and fails
only for the person who gets it alone.

link    A link to a folder needs no copy of the files.
unlink  Removes the link and never the files behind it.
"""
import os
import shutil
import subprocess

from core.arguments import arguments
from core.report import die, report
from core.settings import config_of
from core.tool_commands import tool_command
from core.variables import this_target

if os.name == 'nt':
    import _winapi

FOLDER = 'alone'


def link(source, place):
    if os.name == 'nt':
        _winapi.CreateJunction(str(source), str(place))
    else:
        os.symlink(source, place, target_is_directory=True)


def unlink(place):
    if os.name == 'nt':
        os.rmdir(place)
    else:
        os.unlink(place)


def alone(root, build, target, part):
    out = build / FOLDER
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    link(build / 'third_party', out / 'third_party')
    done = subprocess.run(tool_command('build') + ['--pack', '--root', str(root), '--target', target, '--part', part,
                                              '--out', str(out)],
                          capture_output=True, text=True, encoding='utf-8', errors='replace')
    unlink(out / 'third_party')
    shutil.rmtree(out, ignore_errors=True)
    lines = (done.stdout + done.stderr).strip().splitlines() or ['no output']
    return [] if done.returncode == 0 else ['%s: the pack of the part alone fails: %s' % (part, lines[-1])]


def main():
    args = arguments()
    settings = config_of(args.root)
    parts = sorted(settings.get('parts', {}))
    target = this_target(settings['targets'])
    if not parts:
        return report([], 0, 'parts', 'the project has no part')
    if not target:
        die('this machine runs no target of the project')
    build = (args.out or args.root / settings['build']['folder']).resolve()
    if not (build / 'third_party').is_dir():
        die('%s is not there: run fetch first' % (build / 'third_party').as_posix())
    report([fault for part in parts for fault in alone(args.root, build, target, part)], len(parts), 'parts')
