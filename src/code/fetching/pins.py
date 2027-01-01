# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""pins gets the tools of others that my_toolchain needs: [pins] in its settings.

A tool on the path of the machine never counts. The digest of the archive
proves what is in the folder.

pin_found  The folder counts only if its stamp and its file are right, for the
           machine that the tool runs on.
found_later
           A run that puts a new folder in the place of an old one has a moment
           with none. Its lock says when it is done.
pinned     Stops if the tool is not there. `system_libraries` of a pin are
           those that the tool needs of a Linux.
missing    A maker can have no archive for a machine. So what needs the tool
           cannot run there, and each command says it in the same words.
packs_of   The archives of a pin for 1 target. A target can state a list of
           them, if a tool comes from several makers. All go into 1 folder.
licensed   A pin that states license files must have them in the folder.
"""
from pathlib import Path

from core.files import read_whole
from core.machine import machine_file
from core.report import die
from core.settings import pinned_folder, tools_table
from core.variables import this_target
from fetching.download import mirrors_of
from fetching.unpack import STAMP, Pack, folder_stamp, lock_of, made_whole, one_run

FILLS, SYSTEM = ('host', 'format', 'archive'), machine_file('fetching')


def missing(config, name, home):
    pin = config['pins'][name]
    if home and home not in pin.get('archives', {home: None}):
        return '%s %s has no archive for %s' % (pin['title'], pin['version'], home)
    return None


def packs_of(config, name, home):
    pin = config['pins'][name]
    rows, found = pin.get('archives', {home: pin})[home], []
    for row in rows if isinstance(rows, list) else [rows]:
        url = row.get('url', pin.get('url')).format(version=pin['version'],
                                                    **{key: value for key, value in row.items() if key in FILLS})
        mirrors = (lambda: mirrors_of(pin, config['fetch'], url.rsplit('/', 1)[1])) if 'mirrors' in pin else None
        found.append(Pack(url, row['digest'], row.get('keep', pin.get('keep')), mirrors))
    return found


def pin_found(config, name):
    pin, targets = config['pins'][name], tools_table()['targets']
    folder, home = pinned_folder(pin), this_target(targets)
    stamp = folder / STAMP
    if home not in pin.get('archives', {home: None}) or not stamp.is_file():
        return None
    if read_whole(stamp).decode() != folder_stamp(packs_of(config, name, home)):
        return None
    file = pin['file'].format(exe=targets[home]['exe'] if home else '')
    return next((path for path in sorted(folder.glob(file), key=Path.as_posix) if path.is_file()), None)


def looked_up(config, name):
    pin = config['pins'][name]
    lacks = SYSTEM.libraries_missing(pin.get('system_libraries', []))
    if lacks:
        die('%s needs %s of the system, and it is not there: install the package that has it' % (
            pin['title'], ' and '.join(lacks)))
    return pin_found(config, name) or found_later(config, name)


def need_pin(config, name):
    if not looked_up(config, name):
        pin, home = config['pins'][name], this_target(tools_table()['targets'])
        die(missing(config, name, home) or '%s %s is not fetched: run fetch%s' % (
            pin['title'], pin['version'], ' --' + pin['option'] if 'option' in pin else ''))


def pinned(config, name):
    need_pin(config, name)
    return pin_found(config, name)


def found_later(config, name):
    folder = pinned_folder(config['pins'][name])
    if not lock_of(folder).is_file():
        return None
    with one_run(folder):
        return pin_found(config, name)


def fetch_pin(config, name, home):
    need_fetched(config, name, home)
    return pin_found(config, name)


def need_fetched(config, name, home):
    pin, folder = config['pins'][name], pinned_folder(config['pins'][name])
    if pin_found(config, name):
        return
    if missing(config, name, home):
        die(missing(config, name, home))
    packs = packs_of(config, name, home)
    with one_run(folder):
        if not pin_found(config, name):
            made_whole(packs, folder, config['fetch'], lambda: pin_found(config, name))
    licensed(pin, home, folder)
    if not pin_found(config, name):
        die('the archive %s has no %s' % (packs[-1].url, pin['file']))


def licensed(pin, home, folder):
    rows = pin.get('archives', {home: pin})[home]
    for row in rows if isinstance(rows, list) else []:
        if not any(path.is_file() for path in folder.glob(row['license'])):
            die('%s: the archive %s has no license at %s' % (pin['title'], row['url'], row['license']))
