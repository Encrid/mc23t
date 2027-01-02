# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""build makes the artifacts of the project, then composes and packs what the
project ships.

build   Makes each artifact. The commands build and pack leave out the
        artifacts of the tests, and only test asks for them.
TAKES   What each command takes. A package that is no build of a release would
        take the name of one, and nothing in it would say so. So pack and join
        have no --debug and no --sanitize. join reads the zips of all targets.
tagged  The tag of a release can name a part, and the command then works on it
        alone. A project with parts releases each part alone, so a tag that
        names no part stops pack. join needs a part there with no tag too.
"""
import sys
from pathlib import Path

from building.build_graph import made
from building.build_setup import ready
from building.build_steps import build_one
from building.old_outputs import forget_old, output_names
from building.pack import composed, join, packed, proof_named
from building.project_parts import views
from core.arguments import OF_BUILD, arguments, mode_in
from core.git import TAG
from core.locks import folder_held
from core.report import die
from core.settings import config_of, project_name

TAKES = {'--join': ('--part', '--tag', '--out'), '--pack': ('--target', '--part', '--tag', '--out', '--set', '--leave'),
         '': (*OF_BUILD, '--leave')}


def build(args, here=False, tests=True):
    config, values = ready(args, here)
    folder_held(Path(values['build']).resolve())
    project = project_name(config)
    forget_old(values, 'out', {project: output_names(config_of(args.root), values)}, [project])
    return config, values, made(config, values, tests=tests)


def tagged(tag):
    named = TAG.fullmatch(tag) or die('the tag %s is not v<major>.<minor>.<patch> or '
                                      '<part>-v<major>.<minor>.<patch>' % tag)
    return [name for name in named.groups() if name]


def main():
    if sys.argv[1:2] == ['--one']:
        return build_one(sys.argv[2], sys.argv[3:])
    command = mode_in(TAKES)
    args = arguments(*TAKES[command], **{'command': command} if command else {})
    tag = getattr(args, 'tag', None)
    args.part = [*(args.part or []), *(tagged(tag) if tag else [])]
    if (tag or command == '--join') and not args.part and config_of(args.root).get('parts'):
        die('the project has parts, so %s must name a part: <part>-v<major>.<minor>.<patch>' % (
            'the tag ' + tag if tag else 'join with --part or --tag'))
    if command == '--join':
        return join(args)
    if command:
        for view in views(config_of(args.root), args.part):
            proof_named(view)
    config, values, built = build(args, tests=False)
    print('\n'.join(paths[0].as_posix() for _, paths in built if paths))
    kits = {}
    for view in views(config, args.part):
        kit = kits[project_name(view)] = composed(config, view, values, args.leave)
        if command:
            packed(view, values, kit, tag)
    forget_old(values, 'dist', kits, [project_name(view) for view in views(config_of(args.root), None)])
