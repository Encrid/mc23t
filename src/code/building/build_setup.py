# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""build_setup makes the configuration and the variables that each build, check
and test starts from.

path_defines    A macro with the path of each library of the tests, so a case
                opens the library that this build made.
prepared        The configuration and the variables, with no source and no
                tool. A tool that reads the code of the project needs ready,
                because a flag can name the folder of a source.
ready           prepared, then the sources and the tools. It also looks at the
                made sources of the whole project, so each command refuses the
                same settings.
"""
import os
import shutil
from pathlib import Path

from building.made_sources import need_makers
from building.project_parts import artifacts, check_parts, is_kind, needed, parts_config
from building.sanitizers import sanitizer
from core.report import die
from core.settings import config_of
from core.variables import expand, given_variable, located, target_of, this_target, variables
from fetching import fetch
from fetching.pins import pinned


def tools(config, values):
    for name, path in config.get('tools', {}).items():
        found = shutil.which(located(path, values)) or die('the tool %s is not at %s' % (name, expand(path, values)))
        given_variable(values, name, Path(found).as_posix(), 'a program of [tools]')


def path_defines(config):
    found = ['BUILT_DIR="{out}/built"', 'BUILT_SUFFIX="{library}"']
    for artifact in artifacts(config):
        if not is_kind(artifact, 'library') or not artifact.get('path'):
            continue
        macro = artifact['name'].upper().replace('-', '_') + '_PATH'
        name = config['kinds'][artifact['kind']]['output'].replace('{name}', artifact['name'])
        found.append('%s="{out}/%s"' % (macro, '/'.join(part for part in (artifact.get('folder'), name) if part)))
    return found


def prepared(args, here=False):
    config = config_of(args.root, getattr(args, 'toolchain', False))
    home = this_target(config['targets'])
    target = target_of(config, args)
    if here and target != home:
        die('%s does not run here: build it, and test it where it runs' % target)
    values = variables(config, args, target, pinned(config, 'zig').as_posix())
    if getattr(args, 'sanitize', False):
        values.update(sanitizer(config, home, values))
    for name, value in fetch.language_values(config, values).items():
        given_variable(values, name, value, 'a tool of a language')
    if values.get('libraries_file'):
        os.environ['MTC_LIBRARIES'] = values['libraries_file']
    check_parts(config)
    values['paths'] = path_defines(config)
    return (parts_config(config, needed(config, args.part)) if args.part else config), values


def ready(args, here=False):
    config, values = prepared(args, here)
    need_makers(config, values)
    fetch.sources(config, values, False)
    tools(config, values)
    return config, values
