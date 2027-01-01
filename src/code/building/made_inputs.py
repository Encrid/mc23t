# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""made_inputs builds what a check has to read and the build makes. A check runs
before a build, so a made header or a made source is not there.

makers_needed  The artifacts that make a file of these inputs, also through
               each other.
inputs_made    Builds only those. The artifacts of a check are readers of this
               build. So if a source beside an output is gone, its maker runs
               again, as in a build of these artifacts.
"""
import sys
from pathlib import Path

from building.build_graph import build_now, finish
from building.project_parts import artifacts
from building.step_inputs import output_of, read
from core.report import die


def input_files(artifact, mine):
    return [Path(file).resolve() for file in read(artifact, mine)]


def makers_needed(config, values, needing):
    rows = artifacts(config)
    named = [output_of(config, values, artifact) for artifact in rows]
    outputs = {output.resolve(): index for index, (_, output) in enumerate(named)}
    edges = [[outputs[file] for file in input_files(artifact, mine) if file in outputs]
             for artifact, (mine, _) in zip(rows, named)]
    for artifact, mine in needing:
        for file in input_files(artifact, mine):
            if file not in outputs:
                die('a check of %s needs %s, and no step of the build makes it'
                    % (name_of(config, values, artifact), file.as_posix()))
    chosen = set()
    for start in {index for artifact, _ in needing for index in edges[rows.index(artifact)]}:
        path, stack = [], [(start, False)]
        while stack:
            index, done = stack.pop()
            if done:
                path.remove(index)
                chosen.add(index)
            elif index in path:
                die('the made inputs of a check form a cycle: %s' % ', '.join(
                    name_of(config, values, rows[at]) for at in path[path.index(index):] + [index]))
            elif index not in chosen:
                path.append(index)
                stack += [(index, True)] + [(after, False) for after in edges[index]]
    return [rows[index] for index in sorted(chosen)]


def name_of(config, values, artifact):
    return output_of(config, values, artifact)[0]['name']


def inputs_made(config, values, needing):
    if not needing:
        return
    makers = makers_needed(config, values, needing)
    try:
        finish(build_now(config, values, makers, readers=[(artifact, None, mine, None) for artifact, mine in needing]))
    except SystemExit:
        print('the build of a made input of a check stopped: %s'
              % ', '.join(name_of(config, values, artifact) for artifact in makers), file=sys.stderr)
        raise
