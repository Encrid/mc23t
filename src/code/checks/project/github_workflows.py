# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""github_workflows checks the workflows of my_toolchain, which each project
calls. given_files checks that a project calls them.

target_faults The own tests run on each target that a project can name.
hashed_faults A key with a path of no file never changes, so CI keeps an old
              cache.
moving_faults
              GitHub moves a label that ends with -latest to a new system, and
              then a run can fail with no change of the project.

unread_faults Also for the files of a project. GitHub starts no job of a file
              that is no YAML, and a check that waits for the job sees nothing.
refused_faults
              A key of the file, of a job or of a step with a wrong name. Or
              a job in `needs` that is not there.
"""
import re

from core.arguments import arguments
from core.file_classes import classes
from core.files import files
from core.folders import holds_tools
from core.report import report
from core.settings import tools_table

WORKFLOW = re.compile(r'\.github/workflows/[^/]+\.yml')
READ = re.compile(r'\.github/(?:[^/]+/)*[^/]+\.ya?ml')
TOOLCHAIN = '.github/workflows/toolchain.yml'
TARGET = re.compile(r'^\s*- target: (\S+)\s*$', re.M)
KEY = re.compile(r'^(?P<before> *(?:- +)*)(?P<key>[\w.-]+):(?: +(?P<value>.*))?$')
KEYS = {
    'file': 'name run-name on permissions env defaults concurrency jobs'.split(),
    'job': ('name permissions needs if runs-on snapshot environment concurrency outputs env defaults steps '
            'timeout-minutes strategy continue-on-error container services uses with secrets').split(),
    'step': 'id if name uses run working-directory shell with env continue-on-error timeout-minutes'.split()}
BLOCK, QUOTED = re.compile(r'[|>][-+0-9]*'), ('"', "'", '[', '{', '|', '>', '&', '*', '!')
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


def yaml_values(text):
    above, block = [], None
    for number, line in enumerate(text.splitlines(), 1):
        if block is not None and (not line.strip() or line[:block + 1].isspace()):
            continue
        stated, block = KEY.match(line), None
        if not stated:
            continue
        depth, value = len(stated['before']), (stated['value'] or '').split(' #')[0].rstrip()
        above = [one for one in above if one[0] < depth] + [(depth, stated['key'])]
        block = depth if BLOCK.fullmatch(value) else None
        yield number, [key for _, key in above], value


def unread_faults(path, text):
    said = [(number, 'the value has a colon, so it needs quotes') for number, _, value in yaml_values(text)
            if not value.startswith(QUOTED) and (': ' in value or value.endswith(':'))]
    for number, line in enumerate(text.splitlines(), 1):
        said += [(number, 'a tab stands before the text')] * ('\t' in line[:len(line) - len(line.lstrip())])
        said += [(number, 'an expression has no end')] * (line.count('${{') > line.count('}}'))
    return ['%s:%d: GitHub cannot read this file: %s' % (path, *one) for one in said]


def known_keys(keys):
    if len(keys) == 1:
        return KEYS['file']
    if keys[0] != 'jobs' or len(keys) not in (3, 4) or len(keys) == 4 and keys[2] != 'steps':
        return keys
    return KEYS['job' if len(keys) == 3 else 'step']


def refused_faults(path, text):
    rows = list(yaml_values(text))
    jobs = {keys[1] for _, keys, _ in rows if keys[0] == 'jobs' and len(keys) == 2}
    said = [(number, 'no job has the name %s' % name) for number, keys, value in rows
            if keys[0] == 'jobs' and keys[2:] == ['needs'] for name in re.findall(r'[\w-]+', value) if name not in jobs]
    said += [(number, 'it knows no key %s here' % keys[-1]) for number, keys, _ in rows
             if keys[-1] not in known_keys(keys)]
    return ['%s:%d: GitHub refuses this file: %s' % (path, *one) for one in said]


def main():
    root = arguments().root
    texts = {path: (root / path).read_text(encoding='utf-8') for path in sorted(classes(root)) if READ.fullmatch(path)}
    unread = [fault for path, text in texts.items()
              for fault in unread_faults(path, text) + (refused_faults(path, text) if WORKFLOW.fullmatch(path) else [])]
    if not holds_tools(root):
        return report(unread, len(texts), 'files of GitHub', absent='the project has no file of GitHub')
    texts = {path: text for path, text in texts.items() if WORKFLOW.fullmatch(path)}
    found = unread + target_faults(TOOLCHAIN, texts.get(TOOLCHAIN, ''))
    for path, text in texts.items():
        found += hashed_faults(root, path, text) + moving_faults(path, text)
    for target, row in tools_table()['targets'].items():
        found += moving_faults('src/code/toolchain.toml: %s' % target, row['runner'])
    return report(found, len(texts), 'workflows')
