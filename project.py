# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""project starts each command of my_toolchain: python project.py <command>.

Each project has this file, with the same bytes. It holds no tool: the project
names 1 commit of my_toolchain, and the tools of that commit do the work.

PYTHON      The oldest Python that CI proves. No other place states it. An
            older one reads this file and gets 1 sentence. So the file has
            only what Python 3.8 can read, and main asks for the version first.

ask_git     A hook of git gives its own variables to this program. They would
            send each call of git below to the wrong repository.
main_clone  All worktrees of a clone share its store. The files of git name it,
            so no program starts.
local       The settings of 1 machine: the folder of the tools in work, in the
            place of the commit, and the folder of the store.
tools_of    The hash of a commit proves each byte of its files. A rename gives
            the folder its name, so another run never sees it half made.
            No file of it can change later.
main        Python keeps the compiled form of the tools in the store, also for
            a person who switched that off. Else each command takes 2 times as
            long.
chosen_tools
            my_toolchain itself has the tools in its own files. Their settings
            are the sign of it, since a project can have a file of any other
            name.
"""
import importlib
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CODE = Path('src') / 'code'
SIGN = CODE / 'toolchain.toml'
PYTHON = 3, 13
PARTS = (CODE.as_posix(), 'project.py', 'license', '.gitattributes', '.gitignore')
STATED = Path('.toolchain') / 'project.toml'
LOCAL = Path('.toolchain') / 'config' / 'toolchain.local.toml'
OF_HOOKS = ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR', 'GIT_OBJECT_DIRECTORY', 'GIT_PREFIX')


def stop(text):
    sys.exit('project.py: ' + text)


def ask_git(folder, *words):
    env = {name: value for name, value in os.environ.items() if name not in OF_HOOKS}
    try:
        return subprocess.run(['git', '-C', str(folder), *words], capture_output=True, encoding='utf-8', env=env)
    except OSError as error:
        stop('git does not start: %s' % error)


def main_clone():
    link = ROOT / '.git'
    place = link.read_text(encoding='utf-8').removeprefix('gitdir:').strip() if link.is_file() else ''
    shared = ROOT / place / 'commondir'
    whole = (shared.parent / shared.read_text(encoding='utf-8').strip()).resolve() if shared.is_file() else link
    return whole.parent if whole.name == '.git' else ROOT


def table(path, keys):
    try:
        found = importlib.import_module('tomllib').loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    except (OSError, ValueError) as error:
        stop('%s cannot be read: %s' % (path.as_posix(), error))
    mine = found.get('toolchain', {})
    if not isinstance(mine, dict) or set(mine) - set(keys) or not all(isinstance(one, str) for one in mine.values()):
        stop('%s: [toolchain] holds only %s, each one a text' % (path.as_posix(), ' and '.join(keys)))
    return mine


def local(clone):
    path = next((root / LOCAL for root in (ROOT, clone) if (root / LOCAL).is_file()), ROOT / LOCAL)
    found = {key: Path(value) for key, value in table(path, ('folder', 'store')).items()}
    for key, folder in found.items():
        if not folder.is_absolute():
            stop('%s: %s is no whole path of a folder: %s' % (path.as_posix(), key, folder))
    return found


def tools_of(repository, commit, store):
    place = store / 'commits' / commit
    if place.is_dir():
        return place
    print('project.py: gets the tools of commit %s' % commit, file=sys.stderr, flush=True)
    place.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=place.parent, ignore_cleanup_errors=True) as work:
        bare, packed, tree = (Path(work) / name for name in ('git', 'tools.tar', 'tools'))
        bare.mkdir()
        for words in (('init', '--quiet', '--bare'), ('fetch', '--quiet', '--depth', '1', repository, commit),
                      ('archive', '--format=tar', '--output=' + str(packed), commit, '--', *PARTS)):
            done = ask_git(bare, *words)
            if done.returncode:
                stop('no tools of commit %s from %s: %s' % (commit, repository, done.stderr.strip()))
        with tarfile.open(packed) as archive:
            archive.extractall(tree, filter='data')
        for path in tree.rglob('*'):
            if path.is_file():
                path.chmod(0o444)
        named(tree, place)
    return place


def named(tree, place):
    end = time.monotonic() + 60
    while not place.is_dir():
        try:
            os.rename(tree, place)
        except OSError as error:
            if time.monotonic() > end:
                stop('%s cannot be made: %s' % (place.as_posix(), error))
            time.sleep(0.2)


def chosen_tools(given, store):
    stated = table(ROOT / STATED, ('repository', 'commit'))
    if (ROOT / SIGN).is_file():
        return stop('the project names a commit of my_toolchain and holds a copy of it: remove %s' % CODE.as_posix()) \
            if stated else ROOT
    if 'folder' in given:
        print('project.py: the tools come from %s, and not from the commit of the project'
              % given['folder'].as_posix(), file=sys.stderr, flush=True)
        return given['folder'] if (given['folder'] / SIGN).is_file() \
            else stop('that folder has no %s' % SIGN.as_posix())
    if not re.fullmatch('[0-9a-f]{40}', stated.get('commit', '')) or 'repository' not in stated:
        stop('%s: write the repository of my_toolchain and 1 commit of it, with its 40 characters, in [toolchain]'
             % STATED.as_posix())
    return tools_of(stated['repository'], stated['commit'], store)


def main():
    if sys.version_info < PYTHON:
        stop('this Python is %d.%d, and the tools need %d.%d or a later one' % (sys.version_info[:2] + PYTHON))
    if len(sys.argv) < 2:
        stop("name a command, for example 'fetch', 'check' or 'message'")
    clone = main_clone()
    given = local(clone)
    store = given.get('store', clone.parent / '.my_toolchain')
    place = chosen_tools(given, store)
    sys.pycache_prefix, sys.dont_write_bytecode = str(store / 'python'), False
    if 'PYTHONDONTWRITEBYTECODE' in os.environ:
        del os.environ['PYTHONDONTWRITEBYTECODE']
    os.environ.update(PYTHONPYCACHEPREFIX=sys.pycache_prefix, MTC_STORE=str(store))
    sys.path.insert(0, str(place / CODE))
    sys.exit(importlib.import_module('commands').main(ROOT))


if __name__ == '__main__':
    main()
