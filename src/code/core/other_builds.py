# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""other_builds finds the files that a build system of others compiles.

An artifact whose steps name no tool of [pins] is the work of an other system.
Its sources in a compiled language, which no artifact of ours compiles, are for
that system. So their names follow its rules, and so do those of its sources
with no code beside or above them. Nothing else in them is free.

A header is for that system only if no source of ours reaches it.
"""
import functools
import re

from core.c.includes import includers
from core.file_classes import CODE, SHARING, TEST, classes
from core.files import files
from core.languages import HEADERS
from core.settings import config_of

VARIABLE = re.compile(r'\{[^{}]*\}')


def runs_of(kind):
    return [word for step in [kind.get('each', {}), *kind.get('steps', [])] for word in step.get('run', [])]


def artifact_rows(config):
    for row in config.get('artifact', []):
        yield row
        yield from (dict(row, **variant) for variant in row.get('variants', []))


def globbed(root, row):
    return set(files(root, [VARIABLE.sub('*', one) for one in row['sources'] if '{out}' not in one]))


@functools.cache
def other_builds(root):
    config, found, ours, given = config_of(root), classes(root), set(), {}
    compiled = {name.partition('.')[2] for name in config['kinds']} - {''}
    tools = {'{%s}' % name for name in config['pins']}
    for row in artifact_rows(config):
        forms = [kind for name, kind in config['kinds'].items() if name.partition('.')[0] == row['kind']]
        if any(run in tools for form in forms for run in runs_of(form)):
            ours |= globbed(root, row)
        elif forms and row['name'] not in given:
            given[row['name']] = globbed(root, row)
    paths = [path for path, (one, language) in found.items() if one in (CODE, TEST) and language in SHARING]
    reached = includers(root, paths, HEADERS) if given else {}
    others = {}
    for name, sources in given.items():
        mine = {path for path in sources - ours if path in found and found[path][1] in compiled
                and not reached.get(path, set()) & ours}
        others.update({path: name for path in sources if path in mine or path in found and not found[path][1]
                       and any(one.startswith(path.rpartition('/')[0] + '/') for one in mine)})
    return others
