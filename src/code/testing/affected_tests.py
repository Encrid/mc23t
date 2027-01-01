# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""affected_tests gives the groups of cases that test the files of a change, so a
pull request runs only those.

A file of the code that no group tests stops it. Thus no code stays untested.

scope_groups  A change of the tools or of a setting can change each artifact,
              so it gives the groups of the whole project. A group with no key
              code tests the setting too, and it does not stand for them.
checked_only  A change of a table that only check reads gives no group.
failed_only   A changed entry of [fail.calls] acts only on the code that calls
              that function.
deleted       A deleted file that no group names now gives the groups of the
              whole project, since another part can still need it.
beside        Into the branch of the releases, the branches are measured. A
              file is measured only when each group that tests it runs.
"""
import sys
import tomllib
from pathlib import Path

from core.arguments import arguments
from core.file_classes import files_listed
from core.files import files, fits, own_places
from core.git import answer, base, changed_files, held, paths_in, repository
from core.report import die
from core.settings import branches_of, case_tables, config_of, part_of

TOPS = ('src/', 'include/', 'tests/')
CONFIG = '.toolchain/config/'
MEASURED = ['src/**/*', 'include/**/*']
CODE = TOPS + ('tools/',)
BUILT = (CONFIG,)
PROJECT = '.toolchain/project.toml'
FILES = (PROJECT, 'project.py')
CHECKED = ('check',)


def stated(root, path):
    try:
        found = tomllib.loads((root / path).read_text(encoding='utf-8')).get('parts', {})
    except (OSError, ValueError):
        return None
    return next(iter(found)) if len(found) == 1 else None


def part_of_path(settings, root, path):
    if path.startswith(CONFIG):
        return stated(root, path)
    top = next((top for top in TOPS if path.startswith(top)), None)
    return part_of(settings, path[len(top):]) if top else None


def at_base(root, path, into):
    shared = repository(root) and base(root, into)
    return held(root, shared, path) if shared else None


def versions(root, path, into):
    before = at_base(root, path, into)
    if not before:
        return None
    try:
        return [tomllib.loads(text) for text in (before.decode('utf-8'), (root / path).read_text(encoding='utf-8'))]
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def deleted(root, path, into):
    return not (root / path).exists() and at_base(root, path, into) is not None


def checked_only(root, into):
    tables = versions(root, PROJECT, into)
    if not tables:
        return False
    kept = [{name: value for name, value in table.items() if name not in CHECKED} for table in tables]
    return kept[0] == kept[1]


def failed_only(root, path, into):
    tables = versions(root, path, into) if path.startswith(CONFIG) else None
    if not tables:
        return None
    calls = [table['fail'].pop('calls', None) if isinstance(table.get('fail'), dict) else None
             for table in tables]
    if tables[0] != tables[1] or not all(isinstance(one, dict) for one in calls):
        return None
    return sorted(name for name in calls[0].keys() | calls[1].keys() if calls[0].get(name) != calls[1].get(name))


def calling(root, names):
    if not names:
        return []
    found = answer(root, 'grep', '-l', '-z', '-w', '-F', '--untracked',
                   *(item for name in names for item in ('-e', name)), fine=(0, 1))
    return [path for path in paths_in(found) if not path.startswith(CONFIG)]


def groups(settings, root):
    found = []
    for file, table in case_tables(root, settings):
        if table.get('case'):
            found.append(group_of(settings, root, file, table))
    return found


def folder_of(settings, root):
    return root / settings['test'].get('cases', 'tests/cases')


def group_of(settings, root, file, table):
    name = (root / file).relative_to(folder_of(settings, root)).with_suffix('').as_posix()
    return {'name': name, 'file': file, 'code': table.get('code'), 'whole': table.get('whole', False),
            'part': part_of(settings, name)}


def old_groups(settings, root, paths, into):
    found, folder = [], folder_of(settings, root)
    for path in paths:
        text = at_base(root, path, into) if path.endswith('.toml') and folder in (root / path).parents else None
        try:
            table = tomllib.loads((text or b'').decode('utf-8'))
        except ValueError:
            continue
        found += [group_of(settings, root, path, table)] if table.get('case') else []
    return found


def tests(settings, root, found, group, path):
    if path in [other['file'] for other in found]:
        return path == group['file']
    if group['code'] is not None:
        return any(fits(path, pattern) for pattern in group['code'])
    if group['whole']:
        return False
    built = path.startswith(CODE + (CONFIG,)) or path == PROJECT
    return built and part_of_path(settings, root, path) == group['part']


def testers_of(settings, root, found, path):
    return [group['name'] for group in found if tests(settings, root, found, group, path)]


def group_filter(settings, root, names, left):
    found = groups(settings, root)

    def measured(path):
        testers = testers_of(settings, root, found, path)
        absent = [name for name in testers if name not in names]
        if absent and len(absent) < len(testers):
            left[path] = absent
        return bool(testers) and not absent
    return measured


def beside(settings, root, found, names, old, code):
    sides = [(path, testers_of(settings, root, found, path)) for path in code] if names or old else []
    return {name for path, testers in sides for name in testers
            if names & set(testers) or any(tests(settings, root, found, group, path) for group in old)}


def is_document(path):
    return path.endswith('.md') and not path.startswith(CODE)


def scope_groups(settings, root, paths, into):
    found = groups(settings, root)
    wholes = [group['name'] for group in found if group['whole']] or [group['name'] for group in found]
    if not found:
        return [], False
    release = into == branches_of(settings)['release']
    code = files(root, MEASURED) if release else []
    picked, touched = set(wholes) if release else set(), set()
    for path in paths:
        if path == PROJECT and checked_only(root, into):
            continue
        mine = testers_of(settings, root, found, path)
        if not mine and path.startswith(CODE) and not deleted(root, path, into):
            die('%s: no case group tests this file' % path)
        setting = (path.startswith(BUILT) or path in FILES) and part_of_path(settings, root, path) is None
        if setting or not mine and path.startswith(CODE + BUILT):
            mine = sorted({*mine, *wholes})
        names = failed_only(root, path, into) if mine else None
        if names is not None:
            callers = calling(root, names)
            mine = [group['name'] for group in found
                    if any(tests(settings, root, found, group, caller) for caller in callers)]
        picked.update(mine)
        if path not in code:
            touched.update(mine)
    more = beside(settings, root, found, touched, old_groups(settings, root, paths, into) if release else [], code)
    rest = [path for path in paths if not is_document(path) or testers_of(settings, root, found, path)]
    if release and (any(not path.startswith(CODE) and not is_document(path) for path in rest)
                    or rest and not more and not set(rest) & set(code)):
        more = {group['name'] for group in found}
    return sorted(picked | more), release and not rest


def given_text(path):
    try:
        return Path(path).read_text(encoding='utf-8')
    except OSError:
        die('cannot read the list %s' % path)


def own_changes(root, into):
    if not repository(root):
        print('this folder is no repository of git, so its change is not known')
        return []
    since = base(root, into)
    return changed_files(root, since) if since else files_listed(root)


def main():
    args = arguments('--changed', '--into')
    settings = config_of(args.root)
    into = args.into or branches_of(settings)['work']
    paths = [line.strip().replace('\\', '/') for line in given_text(args.changed).splitlines() if line.strip()] \
        if args.changed else own_changes(args.root, into)
    own_places(args.root, [*(top + '**/*' for top in BUILT[1:]), *FILES])
    found, bare = scope_groups(settings, args.root, paths, into) if paths else ([], False)
    if not args.changed:
        print('case groups that test the change: %d' % len(found))
    elif found:
        words = ['--group %s' % group for group in found] + ['--unmeasured'] * bare
        sys.stdout.reconfigure(newline='\n')
        print(' '.join(words))
