# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""pin gives a project the tools of a different commit:

    python project.py pin <commit>

It writes the commit into .toolchain/project.toml. Then the tools of that
commit write the files that the project gets from them. With no commit, the
command does only this second step.

there    The commit goes into the settings only after its repository gave it.
repinned
         A folder of the machine that stands in for the commit would write the
         files of a different one.
"""
import argparse
import re
import subprocess
import sys

from checks.project.given_files import given_texts
from core.folders import HERE, build_folder, holds_tools, start_root
from core.git import answer
from core.own_writes import cleared, text_given
from core.report import die
from core.settings import STATED, config_of


def there(place, repository, commit):
    cleared(place)
    place.mkdir(parents=True)
    answer(place, 'init', '--quiet', '--bare')
    answer(place, 'fetch', '--quiet', '--depth', '1', repository, commit)
    cleared(place)


def repinned(root, commit):
    if not re.fullmatch('[0-9a-f]{40}', commit):
        die('%s is no commit: write its 40 characters' % commit)
    path, stated = root / STATED, config_of(root)['toolchain']
    old = stated['commit']
    if not (HERE.parent / commit).is_dir():
        there(build_folder(root) / 'tmp' / 'pin', stated['repository'], commit)
    text = path.read_text(encoding='utf-8')
    text_given(path, text.replace(old, commit), text)
    sys.exit(subprocess.run([sys.executable, str(root / 'project.py'), 'pin']).returncode)


def main():
    ap = argparse.ArgumentParser(prog='project.py pin', allow_abbrev=False)
    ap.add_argument('commit', nargs='?')
    asked, root = ap.parse_args(), start_root()
    if holds_tools(root):
        die('these are the tools themselves, and they name no commit')
    if asked.commit:
        repinned(root, asked.commit)
    config = config_of(root)
    if HERE.name != config['toolchain']['commit']:
        die('the tools come from %s, and not from the commit of the project' % HERE.as_posix())
    for name, text in given_texts(config, (root / 'cla.md').is_file()).items():
        path = root / name
        text_given(path, text, path.read_text(encoding='utf-8', errors='replace') if path.is_file() else None)
        print('wrote ' + name)
