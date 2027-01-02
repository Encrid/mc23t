# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""outside_libraries checks that 1 folder of src speaks with each library of
others, so a change of the library touches 1 folder.

holders_of  Who holds the notices of our own files. A library whose file names
            the same holder is ours, and each folder can use it. A file with no
            notice proves nothing, so its library is one of others. The notice
            is in the first lines.
library_of  The name of the source in third_party, or of the file.
spread_of   The folder is a level of [check] layers, or a part of one. A src
            with no folders is 1 concern, so the rule only tells who can use
            the library.
"""
import os
import re
from pathlib import Path

from building.build_setup import ready
from checks.project.layers import place_of
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, classes, taken
from core.languages import LANGUAGES, language_module
from core.report import report

HOLDER = '<holder>'
TOP = 9


def holders_of(root, config, paths):
    lines = [line for line in config.get('project', {}).get('notice', []) if HOLDER in line]
    forms = [re.compile(re.escape(line).replace('<year>', r'[\d, -]+').replace(HOLDER, r'([^\n]+?)') + r'\s*$', re.M)
             for line in lines]
    texts = ['\n'.join((root / path).read_text(encoding='utf-8', errors='replace').split('\n')[:TOP]) for path in paths]
    return {holder for form in forms for text in texts for holder in form.findall(text)}


def library_of(values, file):
    base = Path(values['build']) / 'third_party'
    return Path(file).relative_to(base).parts[0] if Path(file).is_relative_to(base) else Path(file).stem


def of_others(root, file, holders):
    held = (root / file).read_bytes()
    return not any(holder.encode(form) in held for holder in holders for form in ('utf-8', 'utf-16-le'))


def users_of(args, values, paths):
    found, kinds = {}, classes(args.root)
    for language in LANGUAGES:
        module = language_module(language, 'file_uses')
        mine = [path for path in paths if kinds[path][1] == language]
        for path, files in (module.library_uses(args, mine) if module else {}).items():
            for file in files:
                found.setdefault((library_of(values, file), file), set()).add(path)
    return found


def spread_of(levels, name, users, paths):
    folder = os.path.commonpath([os.path.dirname(path) for path in users]).replace('\\', '/')
    if not any(path.startswith('src/') and path.count('/') > 1 for path in paths):
        print('%s is a library of others, and %d of the %d files of src can use it: src has no folders, so it is 1 '
              'concern' % (name, len(users), len(paths)))
        return []
    if folder.startswith('src/') and (not levels or place_of(levels, folder)):
        print('%s is a library of others, and only %s uses it' % (name, folder))
        return []
    return ['%s is a library of others, and these files use it from more than 1 folder: %s' % (
        name, ' '.join(sorted(users)[:8]) + ' ...' * (len(users) > 8))]


def main():
    args = arguments(*OF_BUILD)
    paths, (config, values) = taken(args.root, (CODE,)), ready(args)
    paths = [path for path in paths if path.startswith(('src/', 'include/'))]
    holders, users = holders_of(args.root, config, paths), {}
    for (name, file), mine in users_of(args, values, paths).items():
        if of_others(args.root, file, holders):
            users.setdefault(name, set()).update(mine)
    levels = config.get('check', {}).get('layers', [])
    found = [fault for name, mine in sorted(users.items()) for fault in spread_of(levels, name, mine, paths)]
    report(found, len(users), 'libraries', 'no file of src uses a library of others')
