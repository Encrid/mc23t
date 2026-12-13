# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import shutil
import subprocess
import sys
from pathlib import Path

from shared import HERE, arguments, config_of, die, report, this_target

if os.name == 'nt':
    import _winapi

FOLDER = 'parts'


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
    out = build / FOLDER / part
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    link(build / 'third_party', out / 'third_party')
    program = HERE / '.toolchain' / 'tools' / 'build.py'
    done = subprocess.run([sys.executable, str(program), '--pack', '--root', str(root), '--target', target, '--part',
                           part,
                           '--out', str(out)], capture_output=True, text=True, encoding='utf-8', errors='replace')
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
        return report([], 0, 'parts')
    if not target:
        die('this machine runs no target of the project')
    build = (args.out or args.root / settings['build']['folder']).resolve()
    if not (build / 'third_party').is_dir():
        die('%s is not there: run fetch first' % (build / 'third_party').as_posix())
    report([fault for part in parts for fault in alone(args.root, build, target, part)], len(parts), 'parts')


if __name__ == '__main__':
    main()
