# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
import tomllib

from building.project_parts import check_parts
from core.arguments import arguments
from core.files import document, ours, own_places
from core.report import die, report
from core.settings import config_of

GUIDES = ('agreement', 'coding_style', 'coding_style_python', 'commits', 'decisions', 'documentation_style', 'needs',
          'pull_request', 'tests')
NEEDED = (('.github/workflows/ci.yml', '.github/workflows/release.yml', '.github/workflows/cla.yml',
           '.github/workflows/warm.yml', '.github/workflows/pull_request.yml', '.gitattributes',
           '.gitignore', 'project.py', '.toolchain/project.toml', 'readme.md')
          + tuple('docs/contributing/%s.md' % guide for guide in GUIDES))
DOCUMENT = r'docs/(?:extern|intern|tools)/.+\.md'
ALLOWED = (r'architecture\.md|cla\.md|license|docs/contributing/coding_style_cxx\.md|\.github/workflows/toolchain\.yml'
           r'|' + DOCUMENT + r'|include/.+\.(h|hpp)|src/.+|tools/.+'
           r'|\.toolchain/config/.+\.toml|\.toolchain/docs/[^/]+\.md'
           r'|(?:docs/extern|docs/intern|include)/\.gitkeep'
           r'|docs/(?!contributing/|extern/|intern/|tools/).+')
SWITCHED = {'contributor_agreement': ('.github/workflows/cla.yml', 'docs/contributing/agreement.md'),
            'github_workflows': ('.github/workflows/ci.yml', '.github/workflows/release.yml',
                                 '.github/workflows/cla.yml', '.github/workflows/warm.yml',
                                 '.github/workflows/pull_request.yml')}
SNAKE = re.compile(r'[a-z0-9_]+(?:\.[a-z0-9]+)*')
DOTTED = ('.github', '.gitattributes', '.gitignore', '.gitkeep', '.toolchain')
LOCAL = '.local.toml'
PLACE = re.compile(r' \(at line (\d+), column \d+\)$')
MADE = re.compile(r'.*\.(?:o|obj|a|so|dll|dylib|exe|gch|d|pyc)|.*~|#.*#|a\.out')


def own(root):
    settings = config_of(root)
    check_parts(settings)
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
    found += ['%s/: the layout needs this folder' % folder for folder in folders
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
                  if name not in DOTTED and not SNAKE.fullmatch(name)]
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


def case_files(root, settings):
    folder = settings.get('test', {}).get('cases', 'tests/cases')
    where = (root / folder).resolve()
    if not where.is_relative_to(root.resolve()):
        die('[test] cases names %s, which is outside the project' % folder)
    prefix = where.relative_to(root.resolve()).as_posix() + '/'
    own_places(root, [prefix + '**/*.toml'])
    return sorted(path for path in ours(root, ()) if path.endswith('.toml') and path.startswith(prefix))


def unparsed(text):
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        place = PLACE.search(str(error))
        line = getattr(error, 'lineno', None) or (int(place.group(1)) if place else 1)
        return [(line, 'the case file is not TOML: %s' % PLACE.sub('', str(error)))]
    return []


def main():
    root = arguments().root
    paths = ours(root)
    cases = case_files(root, config_of(root))
    broken = ['%s:%d: %s' % (path, n, what) for path in cases
              for n, what in unparsed((root / path).read_text(encoding='utf-8', errors='replace'))]
    report(sorted(faults(root, set(paths))) + broken, len(paths) + len(cases))
