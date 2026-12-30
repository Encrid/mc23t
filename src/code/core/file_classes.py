# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_classes gives each file of a project 1 class, and its language.

Each check takes its files from here. So a file that no check reads has no
class, and unread_files tells it. No other place leaves a file out.

files_listed  The files that git tracks or does not ignore. Without git, it
              walks the folders.
MADE          A compiler or a tool made the file.
DATA          No tool reads it as code: a known name or end, JSON, or bytes.
of_unreal     The folders of Unreal. The file that Unreal needs there names a
              module, and the build file of 1 module is below it. A file with
              only the right end proves nothing. A header there is C++, and
              Unreal compiles the .cs files itself.
languages_in  The languages of the code and of the tests. No setting states
              them, since a wrong one would turn checks off.
none_of       Why a check has no file to read. It is true, since each file has
              its class.
"""
import functools
import json
import os
import re
import subprocess
from pathlib import Path

from core.git import repository
from core.languages import language_named, title_of
from core.settings import LOCAL, config_of

CODE, TEST, OTHERS, MADE, PAGE, DATA = 'code', 'test', 'the code of others', 'generated', 'page', 'data'
FOLDERS = {'third_party/': OTHERS, 'tests/': TEST}
MADE_NAME = re.compile(r'.*\.(?:o|obj|a|so|dll|exe|gch|d|pyc)|.*~|#.*#|a\.out')
NAMES = ('license', 'license_exception', '.gitattributes', '.gitignore', '.gitkeep', '.editorconfig')
ENDS = ('.toml', '.yml', '.txt', '.def', '.globalconfig', '.patch', '.vmat')
UNREAL = ('.uplugin', '.uproject')
UNREAL_ENDS = {'.cs': None, '.h': 'cxx'}


def files_listed(root):
    if repository(root):
        found = subprocess.run(['git', 'ls-files', '-z', '-co', '--exclude-standard'], cwd=root, capture_output=True,
                               encoding='utf-8').stdout.split('\0')
    else:
        found = []
        for folder, subfolders, names in os.walk(root):
            subfolders[:] = [name for name in subfolders
                             if name != '__pycache__' and not (name == 'build' and Path(folder) == root)]
            found += [(Path(folder) / name).relative_to(root).as_posix() for name in names
                      if not name.endswith(LOCAL)]
    left_out = tuple(name.rstrip('/') + '/' for name in config_of(root).get('check', {}).get('ignore', []))
    return sorted(path for path in found if path and not path.startswith(left_out) and (root / path).is_file())


def of_unreal(root, paths):
    return tuple(path.rpartition('/')[0] + '/' for path in paths if path.endswith(UNREAL)
                 and any(names_module(root / path, other) for other in paths
                         if other.startswith(path.rpartition('/')[0] + '/')))


def names_module(described, path):
    rows = json_table(described.read_bytes()).get('Modules', [])
    names = [row.get('Name') for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    return any(path.endswith('/%s.Build.cs' % name) for name in names)


def json_table(data):
    try:
        found = json.loads(data)
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def class_of(root, path, inside):
    if path.endswith('.md'):
        return PAGE
    last = path.rpartition('/')[2]
    if MADE_NAME.fullmatch(last):
        return MADE
    if last in NAMES or path.endswith(ENDS) or inside and path.endswith(('.cs', *UNREAL)):
        return DATA
    data = (root / path).read_bytes()
    return DATA if b'\0' in data or json_table(data) else None


@functools.cache
def classes(root):
    paths, found = files_listed(root), {}
    unreal = of_unreal(root, paths)
    for path in paths:
        inside = path.startswith(unreal)
        end = path[path.rfind('.'):]
        language = UNREAL_ENDS[end] if inside and end in UNREAL_ENDS else language_named(path)
        folder = next((name for start, name in FOLDERS.items() if path.startswith(start)), None)
        found[path] = (folder or (CODE if language else class_of(root, path, inside)), language)
    return found


def taken(root, wanted, languages=None):
    return [path for path, (one, language) in classes(root).items()
            if one in wanted and (languages is None or language in languages)]


def languages_in(root):
    return {language for one, language in classes(root).values() if language and one in (CODE, TEST)}


def none_of(languages):
    return 'the project has no code of %s' % ' or '.join(map(title_of, languages))
