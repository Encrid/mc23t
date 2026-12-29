# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""settings reads toolchain.toml, then the settings of the project, as 1 table.

2 files never state 1 key, or the reader could not tell which one wins. Only
tables and lists of tables grow together. The files of .toolchain/config come
in the order of their paths.

config_of   Keeps only the targets that the project names. With every, it
            keeps each target of the tools.
trace_places Keeps the line of each exception, so that a fault of it names
            the place to repair.
part_of     The part whose folder holds the path. The longest folder wins.
tables      Gives the table of the project, then the same table of each file
            of its key with. Such a file comes from a released package, so
            the names in it can never change. A file with no such table stops
            the run, since it would count nothing.
zig_folder  Below the folder of the tools, and not of the project.
"""
import re
import tomllib

from core.folders import HERE, LOCAL
from core.report import ORIGIN, die
from core.variables import located

EXCEPTION = re.compile(r'^[ \t]*\[\[[ \t]*([a-z0-9_]+)\.exception[ \t]*\]\]', re.M)


def merged(into, more, name, whence, above=()):
    for key, value in more.items():
        at = above + (key,)
        if isinstance(into.get(key), dict) and isinstance(value, dict):
            merged(into[key], value, name, whence, at)
        elif isinstance(into.get(key), list) and isinstance(value, list) \
                and all(isinstance(item, dict) for item in into[key] + value):
            into[key] = into[key] + value
        elif key in into:
            first = next(whence[at[:n]] for n in range(len(at), 0, -1) if at[:n] in whence)
            die('%s states %s, and %s states it too' % (name, '.'.join(at), first))
        else:
            into[key], whence[at] = value, name
    return into


def config_of(root, every=False):
    whole, whence = {}, {}
    own = root / '.toolchain' / 'project.toml'
    matched = [('toolchain.toml', HERE / 'toolchain.toml')] + [('project.toml', own)] * own.is_file()
    where = root / '.toolchain' / 'config'
    for path in sorted(where.rglob('*.local.toml')):
        if path != where / LOCAL:
            die('.toolchain/config/%s: only .toolchain/config/%s holds the settings of one machine'
                % (path.relative_to(where).as_posix(), LOCAL))
    matched += [('config/' + path.relative_to(where).as_posix(), path) for path in sorted(where.rglob('*.toml'))
                if path != where / LOCAL]
    for name, path in matched:
        text = path.read_text(encoding='utf-8')
        more = tomllib.loads(text)
        trace_places(more, name if path == HERE / name else '.toolchain/' + name, text)
        merged(whole, more, name, whence)
    if own.is_file() and not every:
        whole['targets'] = targets_of(whole)
    return whole


def trace_places(more, name, text):
    heads = {}
    for m in EXCEPTION.finditer(text):
        heads.setdefault(m.group(1), []).append(text.count('\n', 0, m.start()) + 1)
    for table, value in more.items():
        entries = value.get('exception', []) if isinstance(value, dict) else []
        lines = heads.get(table, [])
        for k, entry in enumerate(entries if isinstance(entries, list) else []):
            ORIGIN[id(entry)] = '%s:%d' % (name, lines[k] if len(lines) == len(entries) else 1)


def targets_of(whole):
    names = whole.get('project', {}).get('targets')
    if names is None:
        die('.toolchain/project.toml: write the targets of the project in [project] targets')
    for name in names:
        if name not in whole['targets']:
            die('[project] targets: %s is not a target of the toolchain' % name)
        if names.count(name) > 1:
            die('[project] targets: %s comes 2 times' % name)
    return {name: row for name, row in whole['targets'].items() if name in names}


def in_part(path, folder):
    return path == folder or path.startswith(folder + '/')


def part_of(config, path):
    found = [(len(table['folder']), part) for part, table in config.get('parts', {}).items()
             if in_part(path, table['folder'])]
    return max(found)[1] if found else None


def tables(config, values, name):
    own = config.get(name, {})
    found = [own]
    for one in own.get('with', []):
        path = located(one, values)
        if not path.is_file():
            die('[%s] with: %s is not there' % (name, path.as_posix()))
        more = tomllib.loads(path.read_text(encoding='utf-8'))
        if name not in more:
            die('[%s] with: %s has no table [%s]' % (name, path.as_posix(), name))
        found.append(more[name])
    return found


def zig_folder(zig):
    return HERE / zig['folder'].format(version=zig['version'])


def project_name(config):
    return config.get('project',
                      {}).get('name') or die('.toolchain/project.toml: write the name of the project in [project] name')
