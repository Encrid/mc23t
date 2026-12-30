# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""folders holds the places of the tools, and keeps each run inside its tree.

Each tool gets a temporary folder and the 2 caches of zig below the build
folder. Thus 2 worktrees share no such file, and nothing goes into the folders
of the user. A child of a tool gets the same variables.

HERE        The folder of my_toolchain. It is not always the root of a project.
SOURCE      The folder of the tools and of their settings.
WAIT        Seconds between 2 looks at a thing that another run holds.
FOLD        True where 2 paths that differ only in their case are 1 file.
OUTSIDE     clean.py removes the build folder, so it makes none.
INSIDE      Holds the call that runs when a tool loads this file.
local       Reads the settings of 1 machine. It refuses the home folder and
            the caches of the user, since clean removes what is in it.
"""
import os
import sys
import tomllib
from pathlib import Path

from core.report import die

SOURCE = Path(__file__).resolve().parents[1]
HERE = SOURCE.parents[1]
WAIT = 0.2
LOCAL = 'toolchain.local.toml'
CACHES = {'ZIG_GLOBAL_CACHE_DIR': 'global', 'ZIG_LOCAL_CACHE_DIR': 'local'}
TEMPS = ('TMP', 'TEMP', 'TMPDIR')
OUTSIDE = ('clean.py',)
FOLD = os.name == 'nt'


def home_folder():
    try:
        return Path.home()
    except RuntimeError as error:
        die('the home folder of the user is not known (%s): set HOME, or USERPROFILE on Windows' % error)


def folded(path):
    text = path.as_posix().rstrip('/')
    return text.casefold() if FOLD else text


def user_caches(home, env=None):
    if env is None:
        env = {'LOCALAPPDATA': os.environ.get('LOCALAPPDATA'), 'XDG_CACHE_HOME': os.environ.get('XDG_CACHE_HOME')}
    return [Path(env.get('LOCALAPPDATA') or home / 'AppData' / 'Local'),
            Path(env.get('XDG_CACHE_HOME') or home / '.cache'), home / 'Library' / 'Caches']


def local(root=HERE, env=None):
    path, name = root / '.toolchain' / 'config' / LOCAL, '.toolchain/config/' + LOCAL
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding='utf-8')
    except UnicodeDecodeError as error:
        die('%s is not UTF-8: %s' % (name, error))
    except OSError as error:
        die('%s cannot be read: %s' % (name, error.strerror or error))
    try:
        table = tomllib.loads(text)
    except ValueError as error:
        die("%s is no TOML: %s. Write a path of Windows in '...', or with forward slashes" % (name, error))
    build = table.get('build', {})
    if set(table) - {'build'} or not isinstance(build, dict) or set(build) - {'zig_global_cache'}:
        die('%s holds only [build] zig_global_cache' % name)
    if 'zig_global_cache' not in build:
        return None
    given = build['zig_global_cache']
    if not isinstance(given, str):
        die('%s: zig_global_cache is a text, the path of a folder' % name)
    if not given.strip():
        die('%s: zig_global_cache is empty: write the path of a folder, or remove the key' % name)
    folder = Path(given)
    if not folder.is_absolute():
        die('%s: zig_global_cache is %s, a relative path: write the absolute path of a folder' % (name, given))
    home = home_folder().resolve()
    folder, kept = folder.resolve(), [folded(cache.resolve()) for cache in user_caches(home, env)]
    mine = folded(folder)
    if mine == folded(home) or any(mine == cache or mine.startswith(cache + '/') for cache in kept):
        die('%s: zig_global_cache names %s, which is the home folder or in a cache folder of the user: '
            'write a folder outside them' % (name, folder.as_posix()))
    if folder.exists() and not folder.is_dir():
        die('%s: zig_global_cache names %s, which is a file and not a folder' % (name, folder.as_posix()))
    return folder


def cache_made(folder):
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        die('.toolchain/config/%s: zig_global_cache names %s, and the folder cannot be made: %s'
            % (LOCAL, folder.as_posix(), error.strerror or error))


def caches(root, cache, given=None):
    found = {name: root / cache / leaf for name, leaf in CACHES.items()}
    if given:
        found['ZIG_GLOBAL_CACHE_DIR'] = given
    return found


def keep_inside(root=HERE):
    path = root / SOURCE.relative_to(HERE) / 'toolchain.toml'
    if not path.is_file():
        return
    build = tomllib.loads(path.read_text(encoding='utf-8'))['build']
    temp = root / build['folder'] / 'tmp'
    temp.mkdir(parents=True, exist_ok=True)
    os.environ.update({name: str(one) for name, one in caches(root, build['cache'], local(root)).items()})
    os.environ.update(dict.fromkeys(TEMPS, str(temp)))


INSIDE = Path(sys.argv[0]).name not in OUTSIDE and keep_inside()
