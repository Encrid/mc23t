# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unmeasured_files finds each file with a condition that no run measures.

Else the report says that all is reached, and is silent about that file.

elsewhere  A file that only another target compiles is measured there. The
           report names it, and that is no fault.
"""
import re
from pathlib import Path

from building.project_parts import artifacts
from building.step_inputs import output_of
from core.file_classes import CODE, taken
from core.files import files
from core.variables import expanded
from instrumenting.branch_places import ELSEWHERE, UNPROBED
from syntax.c import included_files

KEPT = ('src/', 'include/')
STATIC = re.compile(rb'\bstatic_assert\s*\(.*?\)\s*;', re.S)
LINES = re.compile(rb'^[ \t]*#.*$', re.M)
CONDITION = re.compile(rb'\b(?:if|while|for|switch)\s*\(|\(if\b|\bbr_(?:if|table)\b|&&|\|\||\?')


def has_condition(text, condition=CONDITION):
    bare = included_files.COMMENT.sub(b' ', included_files.SPLICE.sub(b'', text))
    return bool(condition.search(STATIC.sub(b' ', LINES.sub(b'', bare))))


def conditioned(root, forms):
    return {path for path in taken(root, (CODE,), (forms.language,))
            if path.startswith(KEPT) and has_condition((root / path).read_bytes(), forms.condition)}


def read_by(root, start, folders, memo):
    top, first = included_files.full(root), included_files.full(root / start)
    return {path.relative_to(top).as_posix() for path in included_files.reached(first, folders, memo) or [first]
            if path.is_relative_to(top)}


def compiled(config, values, row, memo):
    root, given, found = Path(values['root']), {**values, **row}, set()
    for artifact in artifacts(config):
        if 'target' in artifact or 'each' not in config['kinds'][artifact['kind']]:
            continue
        mine = output_of(config, given, artifact)[0]
        folders = [included_files.full(root / folder) for folder in expanded(artifact.get('include', []), mine)]
        for source in files(root, expanded(artifact['sources'], mine)):
            found |= read_by(root, source, folders, memo)
    return found


def elsewhere(config, values):
    memo, here = {}, values['target']
    there = [compiled(config, values, dict(row, target=name), memo) for name, row in config['targets'].items()
             if name != here]
    return set().union(*there) - compiled(config, values, {}, memo)


def reads(root, command, headers, memo):
    dirs, _, forced, embeds = included_files.split(root, command[:command.index('-o')])
    wanted = {included_files.full(root / path) for path in headers}
    found = [included_files.reached(one, dirs, memo, embeds)
             for one in [included_files.full(root / command[-1])] + forced if one.is_file()]
    return any(one is None or not one.isdisjoint(wanted) for one in found)


def tests_reading(root, headers):
    memo = {}
    return lambda source, command: source.startswith('tests/') and reads(root, command, headers, memo)


def rows_of(config, values, missing):
    other = missing and missing & elsewhere(config, values)
    return {path: [{'kind': ELSEWHERE if path in other else UNPROBED, 'line': 0, 'col': 0}] for path in sorted(missing)}
