# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""build_setup makes the configuration and the variables that each build, check
and test starts from.

path_defines    A macro with the path of each library of the tests, so a case
                opens the library that this build made.
caches_of       Each cache of zig is a whole path, because a step can run in a
                different folder. It comes from the text of the path: on
                Windows, resolve can answer in a different form while another
                process makes the folder.
prepared        The configuration and the variables, with no source and no
                tool. A tool that reads the code of the project needs ready,
                because a flag can name the folder of a source.
ready           prepared, then the sources and the tools.
"""
import os
import platform
import shutil
from pathlib import Path

from building.project_parts import artifacts, check_parts, needed, parts_config
from building.sanitizers import sanitizer
from core.folders import HERE, cache_made, caches, local
from core.report import die
from core.settings import config_of
from core.variables import expand, located, this_target, variables
from fetching import fetch
from fetching.dotnet_sdk import dotnet_values


def tools(config, values):
    for name, path in config.get('tools', {}).items():
        found = shutil.which(located(path, values)) or die('the tool %s is not at %s' % (name, expand(path, values)))
        values[name] = Path(found).as_posix()


def path_defines(config):
    found = ['BUILT_DIR="{out}/built"', 'BUILT_SUFFIX="{library}"']
    for artifact in artifacts(config):
        if artifact.get('kind') != 'library' or not artifact.get('path'):
            continue
        macro = artifact['name'].upper().replace('-', '_') + '_PATH'
        place = '/'.join(part for part in (artifact.get('folder'), artifact['name']) if part)
        found.append('%s="{out}/%s{library}"' % (macro, place))
    return found


def caches_of(config, given=None):
    return {name: os.path.abspath(path) for name, path in caches(HERE, config['build']['cache'],
                                                                      given).items()}


def prepared(args, here=False):
    config = config_of(args.root, getattr(args, 'toolchain', False))
    home = this_target(config['targets'])
    target = args.target or home or die('no target runs on %s %s: name one' % (platform.system(), platform.machine()))
    if target not in config['targets']:
        die('no target %s; the targets: %s' % (target, ' '.join(config['targets'])))
    if here and target != home:
        die('%s does not run here: build it, and test it where it runs' % target)
    given = local(HERE)
    os.environ.update(caches_of(config, given))
    if given:
        cache_made(given)
    zig = fetch.zig_found(config['zig']) or die('zig %s is not fetched: run fetch' % config['zig']['version'])
    values = variables(config, args, target, zig)
    if getattr(args, 'sanitize', False):
        values['clang'] = sanitizer(config, home, target)
    values.update(dotnet_values(config, values))
    if values.get('libraries'):
        folders = dict.fromkeys(os.path.dirname(one) for one in values['libraries'])
        os.environ['C23_LIBRARIES'] = os.pathsep.join(folders)
    check_parts(config)
    values['paths'] = path_defines(config)
    return (parts_config(config, needed(config, args.part)) if args.part else config), values


def ready(args, here=False):
    config, values = prepared(args, here)
    fetch.sources(config, values, False)
    tools(config, values)
    return config, values
