# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""settings reads toolchain.toml, then the settings of the project, as 1 table.

2 files never state 1 key, or the reader could not tell which one wins. Only
tables and lists of tables grow together. The files of .toolchain/config come
in the order of their paths.

tools_table  The settings of the tools alone, with each target.
config_of   Keeps only the targets that the project names. With every, it
            keeps each target of the tools.
kinds_of     A kind of the tools has 1 form for each language, as program.c. A
             kind of the project has 1 form only.
time_limit   The seconds that a case has, and so a program of a package.
branches_of  A project has releases if it or 1 of its parts states a package.
            A change then goes into the branch `work`, and a release comes from
            the branch `release`. With no releases, both are the same branch.
no_exception Stops if a table states an exception. No check reads one, so it
            would look as if the fault was excused.
own_debug   Stops if the debug build of a project changes a flag of the tools
            or a built-in variable. With `sanitize`, the run of the sanitizers
            would look for nothing.
part_of     The part whose folder holds the path. The longest folder wins.
no_unread   Stops at a table or a key that no tool reads, and at a value with
            another form. A wrong name would else turn a check off silently.
case_tables Each file of cases with its table. A folder with such a name would
            hide the cases that its writer meant, so it stops the run.
WORDS       git ignores each file with the end LOCAL. This one is read with the
            others, and can only refuse more words.
tables      Gives the table of the project, then the same table of each file
            of its key with. Such a file comes from a released package, so
            the names in it can never change. A file with no such table stops
            the run, since it would count nothing.
pinned_folder
            In the store, so all projects of the machine share it.
"""
import functools
import re
import tomllib
from pathlib import Path

from core.files import files, own_places, toml_of
from core.folders import DEFAULTS, store_folder
from core.forms import SETTINGS, TEXTS, WHOLE, fault, known, need_known
from core.report import die
from core.variables import located, this_target

STATED = '.toolchain/project.toml'
LOCAL = '.local.toml'
WORDS = 'words.local.toml'
OWN, LONGEST = 'own', 600
EXCEPTION = re.compile(r'^[^#\n]*\bexception\b', re.M)


def merged(whole, more, name, whence):
    left = [(whole, (key,), value) for key, value in reversed(more.items())]
    while left:
        into, at, value = left.pop()
        key = at[-1]
        if isinstance(into.get(key), dict) and isinstance(value, dict):
            left += [(into[key], (*at, one), inner) for one, inner in reversed(value.items())]
        elif isinstance(into.get(key), list) and isinstance(value, list) \
                and all(isinstance(item, dict) for item in into[key] + value):
            into[key] = into[key] + value
        elif key in into:
            first = next(whence[at[:n]] for n in range(len(at), 0, -1) if at[:n] in whence)
            die('%s states %s, and %s states it too' % (name, '.'.join(at), first))
        else:
            into[key], whence[at] = value, name


@functools.cache
def tools_table():
    return tomllib.loads(DEFAULTS.read_text(encoding='utf-8'))


def need_project(root):
    if not (root / STATED).is_file():
        die('%s is no project: it has no file %s' % (root.as_posix(), STATED))


def config_of(root, every=False):
    whole, whence = {}, {}
    if not every:
        need_project(root)
    own = root / STATED
    matched = [('toolchain.toml', DEFAULTS)] + [('project.toml', own)] * own.is_file()
    where = root / '.toolchain' / 'config'
    matched += [('config/' + path.relative_to(where).as_posix(), path) for path in sorted(
        where.rglob('*.toml'), key=Path.as_posix)
                if path.name == WORDS or not path.name.endswith(LOCAL)]
    for name, path in matched:
        name = name if path == DEFAULTS else '.toolchain/' + name
        more, text = toml_of(path, name)
        no_exception(more, name, text)
        if path != DEFAULTS:
            no_unread(more, name)
        merged(whole, more, name, whence)
    if not every:
        whole['targets'] = targets_of(whole)
    own_debug(whole)
    whole['kinds'], whole['test'] = kinds_of(whole['kinds']), whole.get('test', {})
    return whole


def branches_of(config):
    named = tools_table()['branches']
    released = any('package' in table for table in (config, *config.get('parts', {}).values()))
    return named if released else dict.fromkeys(named, named['release'])


def time_limit(config):
    limit = config['test'].get('timeout')
    if not limit or limit > LONGEST:
        die('[test] timeout is a count of seconds from 1 to %d' % LONGEST)
    return limit


def own_debug(whole):
    tools = tools_table()
    for name in whole['debug']:
        if name not in tools['debug'] and (name in tools['variables'] or name not in whole.get('variables', {})):
            die('[debug] states %s, and it can change only a variable that the project states in [variables]' % name)


def kinds_of(table):
    found = {}
    for name, row in table.items():
        found.update({name: row} if 'output' in row else {'%s.%s' % (name, one): form for one, form in row.items()})
    for name, form in found.items():
        need_known(form, 'form of a kind', '[kinds.%s]' % name)
    return found


def no_exception(whole, name, text):
    left = [(whole, '')]
    while left:
        table, above = left.pop()
        if 'exception' in table:
            found = EXCEPTION.search(text)
            die('%s:%d: [%s] states an exception, and no rule has one: repair the code'
                % (name, text.count('\n', 0, found.start()) + 1 if found else 1, above[:-1]))
        left += [(value, above + key + '.') for key, value in reversed(table.items()) if isinstance(value, dict)]


def no_unread(more, name):
    own = {one: row['settings'] for one, row in tools_table()['languages'].items() if 'settings' in row}
    for table, value in more.items():
        if table not in {**SETTINGS, **WHOLE, **own}:
            die('%s: my_toolchain takes no table [%s] from a project. A tool of the project reads [%s.%s]'
                % (name, table, OWN, table))
        found = fault(value, ('each', TEXTS) if table in own else WHOLE.get(table, table), '%s: [%s]' % (name, table))
        unknown = sorted(set(value) - set(own[table])) if table in own and not found else []
        if unknown:
            die('%s: [%s] has no key %s' % (name, table, ' '.join(unknown)))
        if found:
            die(found)
    if name.endswith(LOCAL) and (set(more) != {'check'} or set(more['check']) != {'retired'}):
        die('%s: it states only [check.retired], the words that no file of this machine can have' % name)


def case_tables(root, config):
    found, folder = [], config['test'].get('cases', 'tests/cases')
    if not (root / folder).resolve().is_relative_to(root.resolve()):
        die('[test] cases names %s, which is outside the project' % folder)
    own_places(root, [folder + '/**/*.toml'])
    for path in root.glob(folder + '/**/*.toml'):
        if path.is_dir():
            die('%s is a folder, and only a file of cases can have such a name' % path.relative_to(root).as_posix())
    for path in files(root, [folder + '/**/*.toml']):
        found.append((path, known(toml_of(root / path, path)[0], 'file of cases', path)))
    return found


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


def part_of_file(config, path):
    top, _, inner = path.partition('/')
    return part_of(config, inner) if top in ('src', 'include', 'tests') else None


def tables(config, values, name):
    own = config.get(name, {})
    found = [own]
    for one in own.get('with', []):
        path = located(one, values)
        if not path.is_file():
            die('[%s] with: %s is not there' % (name, path.as_posix()))
        more, text = toml_of(path, path.as_posix())
        no_exception(more, path.as_posix(), text)
        if name not in more:
            die('[%s] with: %s has no table [%s]' % (name, path.as_posix(), name))
        found.append(known(more[name], name, path.as_posix() + ': [%s]' % name))
    return found


def pinned_folder(pin):
    return store_folder() / pin['folder'].format(version=pin['version'], target=this_target(tools_table()['targets']))


def project_name(config):
    return config.get('project',
                      {}).get('name') or die('.toolchain/project.toml: write the name of the project in [project] name')
