# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re

import build
from shared import LICENSE, arguments, config_of, document, ours, report

GUIDES = ('agreement', 'coding_style', 'coding_style_python', 'commits', 'decisions', 'documentation_style', 'needs',
          'pull_request', 'tests')
NEEDED = (('.github/workflows/ci.yml', '.github/workflows/release.yml', '.github/workflows/cla.yml',
           '.github/workflows/warm.yml', '.github/workflows/pull_request.yml', '.gitattributes',
           '.gitignore', 'cla.md', LICENSE, 'project.py', '.toolchain/project.toml', 'readme.md')
          + tuple('docs/contributing/%s.md' % guide for guide in GUIDES))
FOLDERS = ('.toolchain/tools',)
DOCUMENT = r'docs/(?:extern|intern|tools)/.+\.md'
ALLOWED = (r'architecture\.md|docs/contributing/coding_style_cxx\.md|REUSE\.toml|LICENSES/[A-Za-z0-9.+-]+\.txt'
           r'|\.github/workflows/toolchain\.yml|' + DOCUMENT + r'|include/.+\.(h|hpp)|src/.+|tools/.+'
           r'|\.toolchain/tools/[^/]+\.py|\.toolchain/(?:toolchain|env_exempt)\.toml|\.toolchain/config/.+\.toml'
           r'|\.toolchain/header\.txt|\.toolchain/graph\.zig|\.toolchain/docs/[^/]+\.md'
           r'|\.toolchain/runtime/[^/]+\.[ch]|(?:docs/extern|docs/intern|include)/\.gitkeep'
           r'|docs/(?!contributing/|extern/|intern/|tools/).+')
SWITCHED = {'cla': ('.github/workflows/cla.yml', 'cla.md', 'docs/contributing/agreement.md'),
            'license': (LICENSE,),
            'workflows': ('.github/workflows/ci.yml', '.github/workflows/release.yml', '.github/workflows/cla.yml',
                          '.github/workflows/warm.yml', '.github/workflows/pull_request.yml')}
SNAKE = re.compile(r'[a-z0-9_]+(?:\.[a-z0-9]+)*')
REUSE = re.compile(r'REUSE\.toml|LICENSES/[A-Za-z0-9.+-]+\.txt')
DOTTED = ('.github', '.gitattributes', '.gitignore', '.gitkeep', '.toolchain')
LOCAL = '.local.toml'
MADE = re.compile(r'.*\.(?:o|obj|a|so|dll|dylib|exe|gch|d|pyc)|.*~|#.*#|a\.out')


def own(root):
    settings = config_of(root)
    build.check_parts(settings)
    check = settings.get('check', {})
    guides = tuple('docs/contributing/%s' % name for name in check.get('guides', []))
    readmes = tuple('docs/usage/%s.md' % part['folder'] for part in settings.get('parts', {}).values()
                    if 'folder' in part)
    off = {path for name in check.get('without', []) for path in SWITCHED.get(name, ())}
    needed = tuple(path for path in NEEDED if path not in off) + tuple(check.get('files', []))
    return guides, readmes, needed, tuple(folder.rstrip('/') for folder in check.get('folders', []))


def faults(root, paths):
    guides, readmes, needed, folders = own(root)
    inside = ''.join('|%s/.+' % re.escape(folder) for folder in folders)
    allowed = re.compile('|'.join(map(re.escape, NEEDED + needed + guides)) + inside + '|' + ALLOWED)
    found = ['%s: the layout needs this file' % path for path in needed + readmes if path not in paths]
    found += ['%s/: the layout needs this folder' % folder for folder in FOLDERS
              if not any(path.startswith(folder + '/') for path in paths)]
    described = {}
    for path in paths:
        if path.startswith('third_party/'):
            continue
        if not allowed.fullmatch(path):
            found.append('%s: the layout does not allow this file' % path)
        if MADE.fullmatch(path.rsplit('/', 1)[-1]):
            found.append('%s: a compiled or temporary file' % path)
        if path.endswith(LOCAL):
            found.append('%s: the settings of one machine: git must ignore this file' % path)
        found += ["%s: '%s' is not in snake_case" % (path, name) for name in path.split('/')
                  if name not in DOTTED and not SNAKE.fullmatch(name) and not REUSE.fullmatch(path)]
        mirror = document(path)
        if mirror:
            described[mirror] = path
            if mirror not in paths:
                found.append('%s: no document %s' % (path, mirror))
    found += ['%s: no file has this document' % path for path in paths
              if re.fullmatch(DOCUMENT, path) and path not in described]
    for mirror in described.keys() & paths:
        if (root / mirror).read_text(encoding='utf-8', errors='replace').split('\n')[0] != '# ' + described[mirror]:
            found.append('%s: the first line is not # %s' % (mirror, described[mirror]))
    return found


def main():
    root = arguments().root
    paths = ours(root)
    report(sorted(faults(root, set(paths))), len(paths))


if __name__ == '__main__':
    main()
