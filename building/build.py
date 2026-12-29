# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""build makes the artifacts of the project, then composes and packs what the
project ships.

build   Makes each artifact. The commands build and pack leave out the
        artifacts of the tests, and only test asks for them.
main    A project with parts releases each part alone, so a tag that names no
        part stops it.
"""
import sys
from pathlib import Path

from building.build_graph import made
from building.build_setup import ready
from building.build_steps import build_one
from building.pack import composed, join, packed, prove
from building.project_parts import views
from core.arguments import arguments
from core.locks import folder_held
from core.report import die
from core.settings import config_of


def build(args, here=False, tests=True):
    config, values = ready(args, here)
    folder_held(Path(values['build']).resolve())
    return config, values, made(config, values, tests=tests)


def main():
    if sys.argv[1:2] == ['--one']:
        return build_one(sys.argv[2], sys.argv[3:])
    args = arguments('--leave', pack='--pack', join='--join')
    if args.join:
        return join(args)
    if args.tag and not args.part and config_of(args.root).get('parts'):
        die('the project has parts, so the tag %s must name a part: <part>-v<major>.<minor>.<patch>' % args.tag)
    config, values, built = build(args, tests=False)
    print('\n'.join(paths[0].as_posix() for _, paths in built if paths))
    for view in views(config, args.part):
        kit = composed(view, values, args.leave)
        if args.pack:
            packed(view, values, kit)
            prove(view, values)
