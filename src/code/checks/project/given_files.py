# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""given_files checks the files that a project gets from the tools. They have the
bytes of the commit that the project names, so no project can weaken a gate.

The command `pin` writes them again.

given_texts
          Each path with its text. A project on a different server than GitHub
          gets only project.py.
compared  The files whose bytes this check compares, so no other check reads
          them. my_toolchain itself gets none.
CALLERS   A workflow of a project only says when it runs. The work is in the
          workflow with the same name, at the commit that the project names. A
          changed base branch starts no gate: the name of the check holds the
          branch, so the ruleset still waits for one.
AGREED    A project has this workflow only if it has cla.md.
"""
import re

from core.arguments import arguments
from core.folders import HERE, holds_tools
from core.report import report
from core.settings import branches_of, config_of

STARTER = 'project.py'
FOLDER = '.github/workflows/'
AGREED = 'cla'
SERVER = re.compile(r'https://github\.com/([^/]+/[^/]+?)(?:\.git)?/?')
CALL = '''name: %s

on:
%s
permissions:
%s
jobs:
  %s:
    uses: %s/.github/workflows/%s.yml@%s
'''
READS = '  contents: read\n'
CALLERS = {
    'ci': ('  pull_request:\n', READS + '  actions: read\n'),
    'pull_request': ('  pull_request:\n    types: [opened, edited, synchronize, reopened]\n', READS),
    'warm': ('  push:\n    branches: [%(branches)s]\n', READS),
    'release': ("  push:\n    tags: ['v*', '*-v*']\n",
                '  contents: write\n  id-token: write\n  attestations: write\n'),
    AGREED: ('  workflow_run:\n    workflows: [ci]\n    types: [requested]\n'
             '  issue_comment:\n    types: [created]\n',
             '  contents: write\n  pull-requests: write\n  statuses: write\n')}


def given_texts(config, agreed):
    pin, texts = config['toolchain'], {STARTER: (HERE / STARTER).read_text(encoding='utf-8')}
    server = SERVER.fullmatch(pin['repository'])
    named = {'branches': ', '.join(dict.fromkeys(branches_of(config).values()))}
    for name, (when, allowed) in CALLERS.items() if server else ():
        if agreed or name != AGREED:
            texts['%s%s.yml' % (FOLDER, name)] = CALL % (name, when % named, allowed, name,
                                                        server.group(1), name, pin['commit'])
    return texts


def compared(root, config):
    if holds_tools(root) or set(config.get('toolchain', ())) != {'repository', 'commit'}:
        return {}
    folder, texts = root / FOLDER, given_texts(config, (root / 'cla.md').is_file())
    mine = folder.is_dir() and any(folder.iterdir())
    return {path: text for path, text in texts.items() if path == STARTER or mine}


def main():
    root = arguments().root
    if holds_tools(root):
        return report([], 0, absent='these are the tools themselves')
    config = config_of(root)
    if set(config.get('toolchain', ())) != {'repository', 'commit'}:
        return report(['.toolchain/project.toml: write the repository of my_toolchain and 1 commit of it in '
                       '[toolchain]'], 1)
    texts, found = given_texts(config, (root / 'cla.md').is_file()), []
    folder = root / FOLDER
    mine = sorted(FOLDER + path.name for path in folder.iterdir()) if folder.is_dir() else []
    for path, text in compared(root, config).items():
        if not (root / path).is_file():
            found.append('%s is not there: python project.py pin writes it' % path)
        elif (root / path).read_text(encoding='utf-8', errors='replace') != text:
            found.append('%s is not the file of the commit that the project names: python project.py pin '
                         'writes it' % path)
    found += ['%s: the tools give no workflow with this name. A check of the project goes in [check] more' % path
              for path in mine if path not in texts]
    return report(found, len(texts))
