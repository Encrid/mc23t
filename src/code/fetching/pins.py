# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""pins gets the tools of others that my_toolchain needs: [pins] in its settings.

A tool on the path of the machine never counts. The digest of the archive
proves what is in the folder.

pin_found  The folder counts only if its stamp and its file are right.
pinned     Stops if the tool is not there.
missing    A maker can have no archive for a machine. So what needs the tool
           cannot run there, and each command says it in the same words.
"""
from core.report import die
from core.settings import pinned_folder, tools_table
from core.variables import this_target
from fetching.download import mirrors_of
from fetching.unpack import STAMP, made_whole, one_run

FILLS = ('host', 'format', 'archive')


def missing(config, name, home):
    pin = config['pins'][name]
    if home and home not in pin.get('archives', {home: None}):
        return '%s %s has no archive for %s' % (pin['title'], pin['version'], home)
    return None


def pin_found(config, name):
    pin, targets = config['pins'][name], tools_table()['targets']
    folder, home = pinned_folder(pin), this_target(targets)
    digests = [archive['digest'] for archive in pin.get('archives', {'': pin}).values()]
    stamp = folder / STAMP
    if not stamp.is_file() or stamp.read_text(encoding='utf-8') not in digests:
        return None
    file = pin['file'].format(exe=targets[home]['exe'] if home else '')
    return next((path for path in sorted(folder.glob(file)) if path.is_file()), None)


def pinned(config, name):
    pin = config['pins'][name]
    return pin_found(config, name) or die(missing(config, name, this_target(tools_table()['targets']))
                                          or '%s %s is not fetched: run fetch%s'
                                          % (pin['title'], pin['version'],
                                             ' --' + pin['option'] if 'option' in pin else ''))


def fetch_pin(config, name, home):
    pin, folder = config['pins'][name], pinned_folder(config['pins'][name])
    if pin_found(config, name):
        return pin_found(config, name)
    if missing(config, name, home):
        die(missing(config, name, home))
    archive = pin.get('archives', {home: pin})[home]
    url = pin['url'].format(version=pin['version'], **{key: value for key, value in archive.items() if key in FILLS})
    with one_run(folder):
        if not pin_found(config, name):
            made_whole(url, archive['digest'], folder, config['fetch'], lambda: pin_found(config, name),
                       pin.get('keep'), (lambda: mirrors_of(pin, config['fetch'], url.rsplit('/', 1)[1]))
                       if 'mirrors' in pin else None)
    return pin_found(config, name) or die('the archive %s has no %s' % (url, pin['file']))
