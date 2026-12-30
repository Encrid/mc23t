# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""github_workflows checks the workflows of my_toolchain, which each project
calls. given_files checks that a project calls them.

target_faults The own tests run on each target that a project can name.
hashed_faults A key with a path of no file never changes, so CI keeps an old
              cache.
moving_faults
              GitHub moves a label that ends with -latest to a new system. A
              run can then fail with no change of the project.
"""
import re

from core.arguments import arguments
from core.file_classes import classes
from core.files import files
from core.folders import HERE
from core.report import report
from core.settings import tools_table

WORKFLOW = re.compile(r'\.github/workflows/[^/]+\.yml')
TOOLCHAIN = '.github/workflows/toolchain.yml'
TARGET = re.compile(r'^\s*- target: (\S+)\s*$', re.M)
MOVING = re.compile(r'\b\w+-latest\b')
HASHED = re.compile(r'hashFiles\(([^)]*)\)')


def target_faults(path, text):
    named, every = TARGET.findall(text), tools_table()['targets']
    return ['%s: the matrix does not test %s' % (path, target) for target in every if target not in named] + [
        '%s: %s is not a target of the tools' % (path, target) for target in named if target not in every]


def hashed_faults(root, path, text):
    names = dict.fromkeys(name for given in HASHED.findall(text) for name in re.findall(r"'([^']*)'", given))
    return ['%s: hashFiles names %s, which is no file, so the key never changes' % (path, name) for name in names
            if not files(root, [name])]


def moving_faults(path, text):
    return ['%s: the runner %s changes on its own: name its version' % (path, label)
            for label in dict.fromkeys(MOVING.findall(text))]


def main():
    root = arguments().root
    if root != HERE:
        return report([], 0, absent='the workflows of a project come from the tools')
    paths = sorted(path for path in classes(root) if WORKFLOW.fullmatch(path))
    texts = {path: (root / path).read_text(encoding='utf-8') for path in paths}
    found = target_faults(TOOLCHAIN, texts.get(TOOLCHAIN, ''))
    for path, text in texts.items():
        found += hashed_faults(root, path, text) + moving_faults(path, text)
    for target, row in tools_table()['targets'].items():
        found += moving_faults('src/code/toolchain.toml: %s' % target, row['runner'])
    return report(found, len(paths), 'workflows')
