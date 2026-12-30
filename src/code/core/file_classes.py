# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_classes gives each file of a project 1 class, and its language.

Each check takes its files from here. So a file that no check reads has no
class, and unread_files tells it. No other place leaves a file out.

files_listed  The files that git tracks or does not ignore. Without git, it
              walks the folders.
MADE          A compiler or a tool made the file.
START         project.py is a file of my_toolchain in each other project.
              project_layout compares its bytes.
DATA          No tool reads it as code: a known name or end, JSON, or bytes.
shared_ones   C and C++ share the end of a header. Such a header is C++ if each
              source that reaches it is C++. A header that no source reaches
              is C, since C++ can include it too.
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

from core.c.includes import includers
from core.folders import holds_tools
from core.git import repository
from core.languages import ENDINGS, HEADERS, LANGUAGES, language_named, title_of
from core.settings import LOCAL, config_of

CODE, TEST, OTHERS, MADE, PAGE, DATA = 'code', 'test', 'the code of others', 'generated', 'page', 'data'
START = 'the start of the tools'
FOLDERS = {'third_party/': OTHERS, 'tests/': TEST}
MADE_NAME = re.compile(r'.*\.(?:o|obj|a|so|dll|exe|gch|d|pyc)|.*~|#.*#|a\.out')
NAMES = ('license', 'license_exception', '.gitattributes', '.gitignore', '.gitkeep', '.editorconfig')
SHARED = {end: name for name, row in LANGUAGES.items() for end in row.get('shares', [])}
SHARING = {*SHARED.values(), *(ENDINGS[end] for end in SHARED)}
ENDS = ('.toml', '.yml', '.txt', '.def', '.globalconfig', '.patch', '.vmat')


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


def json_table(data):
    try:
        found = json.loads(data)
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def class_of(root, path):
    if path.endswith('.md'):
        return PAGE
    last = path.rpartition('/')[2]
    if MADE_NAME.fullmatch(last):
        return MADE
    if last in NAMES or path.endswith(ENDS):
        return DATA
    data = (root / path).read_bytes()
    return DATA if b'\0' in data or json_table(data) else None


def shared_ones(root, found):
    paths = [path for path, (one, language) in found.items() if one in (CODE, TEST) and language in SHARING]
    if not any(found[path][1] in SHARED.values() for path in paths):
        return {}
    reached = includers(root, paths, HEADERS)
    return {path: other for path in paths for end, other in SHARED.items()
            if path.endswith(end) and {found[source][1] for source in reached[path]} == {other}}


@functools.cache
def classes(root):
    found, own = {}, holds_tools(root)
    for path in files_listed(root):
        language = language_named(path)
        folder = next((name for start, name in FOLDERS.items() if path.startswith(start)), None)
        folder = START if path == 'project.py' and not own else folder
        found[path] = (folder or (CODE if language else class_of(root, path)), language)
    return found | {path: (found[path][0], language) for path, language in shared_ones(root, found).items()}


def taken(root, wanted, languages=None):
    return [path for path, (one, language) in classes(root).items()
            if one in wanted and (languages is None or language in languages)]


def languages_in(root):
    return {language for one, language in classes(root).values() if language and one in (CODE, TEST)}


def none_of(languages):
    return 'the project has no code of %s' % ' or '.join(map(title_of, languages))
