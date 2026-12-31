# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""folders holds the places of the tools, and keeps each run inside its folders.

A run writes into the build folder of its project and into the store. The store
holds what all projects of the machine can share: the tools of each commit, the
compilers, the archives and the cache of zig. Nothing goes into the folders of
the user. A child of a tool gets the same variables.

SOURCE       The folder of the tools and of their settings.
HERE         The folder that holds SOURCE. It is the root of the project only
             in my_toolchain itself.
WAIT         Seconds between 2 looks at a thing that another run holds.
DEFAULTS     The settings of all projects. This file is the sign of the tools,
             so holds_tools finds also the tools of a different version.
machine_folder, lock_folder
             The slots of the machine, and the uses. A case of the tools sets
             MC23T_MACHINE and MC23T_LOCKS to different folders. These 2 names
             and that of the folder stay. Older copies of the tools have them,
             and all copies must see the same locks.
start_root   The project of this run. --root names a different one.
keep_inside  Gives each program that this run starts its temporary folder and
             the 2 caches of zig.
"""
import functools
import os
import tomllib
from pathlib import Path

from core.machine import SYSTEM
from core.report import die

SOURCE = Path(__file__).resolve().parents[1]
HERE = SOURCE.parents[1]
DEFAULTS = SOURCE / 'toolchain.toml'
WAIT = 0.2
TEMPS = ('TMP', 'TEMP', 'TMPDIR')


def holds_tools(root):
    return (Path(root) / DEFAULTS.relative_to(HERE)).is_file()


def folder_in(name):
    return Path(os.environ.get(name) or die('the tools start with python project.py <command>'))


def start_root():
    return folder_in('C23_ROOT')


def store_folder():
    return folder_in('C23_STORE')


@functools.cache
def build_names():
    return tomllib.loads(DEFAULTS.read_text(encoding='utf-8'))['build']


def build_folder(root):
    return Path(root) / build_names()['folder']


def machine_folder():
    return Path(os.environ.get('MC23T_MACHINE') or SYSTEM.temp_folder()) / 'mc23t-locks'


def lock_folder():
    return Path(os.environ.get('MC23T_LOCKS') or machine_folder())


def keep_inside(root, temporary=True):
    build = build_names()
    os.environ.update(C23_ROOT=str(root), ZIG_GLOBAL_CACHE_DIR=str(store_folder() / 'zig-cache'),
                      ZIG_LOCAL_CACHE_DIR=str(root / build['cache']))
    if temporary:
        temp = root / build['folder'] / 'tmp'
        temp.mkdir(parents=True, exist_ok=True)
        os.environ.update(dict.fromkeys(TEMPS, str(temp)))
