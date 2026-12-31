# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""compile_commands gives each command of the build as it runs, for each target,
with and without --debug and --sanitize.

A check of the flags reads these commands, and not the settings. So it does not
matter in which table a project states a flag, or which table comes later.

builds_of     The values of each such build, and if it is one with --debug. The
              sources and tools of other targets are not fetched here, so each
              path is only a text.
SOURCE_MARK   Stands for the source in the command. All sources of an artifact
              have the same one, but for their macros.
commands_run  The commands of 1 build: the artifact, its sources, the command,
              and if it compiles a source.
"""
import argparse
from pathlib import Path

from building.build_setup import path_defines
from building.project_parts import artifacts
from building.sanitizers import sanitized
from building.step_inputs import made_source, output_of, step_values
from core.files import files
from core.variables import expand, expanded, given_variable, located, variables
from fetching.fetch import language_values

SOURCE_MARK = '<source>'
BUILDS = ((False, False), (True, False), (True, True))


def builds_of(args, config):
    more = None
    for target in config['targets']:
        for debug, sanitize in BUILDS if config['targets'][target]['sanitize'] else BUILDS[:2]:
            given = argparse.Namespace(**{**vars(args), 'debug': debug, 'sanitize': sanitize, 'set': []})
            values = variables(config, given, target, 'zig')
            more = language_values(config, values) if more is None else more
            values.update(more, clang='clang' if sanitize else None, paths=path_defines(config))
            for source in config.get('source', []):
                tree = located(source['into'], values) / expand(source.get('top', ''), values)
                given_variable(values, source['name'], tree.as_posix(), 'a [[source]]')
            for name, path in config.get('tools', {}).items():
                given_variable(values, name, expand(path, values), 'a program of [tools]')
            yield debug, values


def commands_run(config, values, memo):
    root = Path(values['root'])
    for artifact in artifacts(config):
        mine, output = output_of(config, values, artifact)
        patterns = tuple(expanded(artifact['sources'], mine))
        if patterns not in memo:
            memo[patterns] = files(root, [one for one in patterns if not made_source(values, one)])
        kind = config['kinds'][artifact['kind']]
        mine = step_values(values, artifact, kind, dict(mine, inputs=[]), output, memo[patterns])
        mine.update(source=SOURCE_MARK, sources=[SOURCE_MARK], object='<object>', deps='<deps>', objects=['<object>'])
        for step in [kind.get('each', {}), *kind.get('steps', [])]:
            command = sanitized(expanded(step['run'], mine), mine) if 'run' in step else []
            if command:
                yield artifact, memo[patterns], command, SOURCE_MARK in command
