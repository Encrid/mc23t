# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""project_layout checks that each file has a place in the layout, and that each
needed file is there.

NEEDED     The files that each project has.
AGREED     Both files or none: the agreement is asked for by its workflow.
FLOWS      Needed as soon as the project has 1 workflow.
own        A readme for each part that the project releases apart.
MADE       A file that a tool made. It is there only by mistake.
misnamed   The files of C# are in PascalCase. If C# is the only language, so
           are their folders in src, and an engine gives such names to other
           folders of src too. A project that also has C has 1 form for all
           its folders: snake_case.
unparsed   A case file that is no TOML tests nothing.
"""
import re
import tomllib

from building.project_parts import check_parts
from core.arguments import arguments
from core.files import document, of_unreal, ours, own_places
from core.report import die, report
from core.settings import config_of, languages_of

NEEDED = ('.gitattributes', '.gitignore', 'project.py', '.toolchain/project.toml', 'readme.md', 'license')
FLOWS = ('ci', 'release', 'warm', 'pull_request')
AGREED = ('.github/workflows/cla.yml', 'cla.md')
PAGE = r'docs/.+\.(?:h|hpp)\.md'
ALLOWED = (r'cla\.md|license_exception|docs/.+|include/.+\.(?:h|hpp)|src/.+|tools/.+'
           r'|\.github/workflows/(?:cla|toolchain)\.yml|\.toolchain/config/.+\.toml')
SNAKE = re.compile(r'[a-z0-9_]+(?:\.[a-z0-9]+)*')
PASCAL = re.compile(r'[A-Z][A-Za-z0-9]*')
CSHARP = re.compile(r'[A-Z][A-Za-z0-9]*(?:\.razor)?\.(?:cs|razor|scss|config)')
OF_CSHARP = ('.cs', '.razor', '.scss', '.config')
DOTTED = ('.github', '.gitattributes', '.gitignore', '.toolchain')
LOCAL = '.local.toml'
PLACE = re.compile(r' \(at line (\d+), column \d+\)$')
MADE = re.compile(r'.*\.(?:o|obj|a|so|dll|exe|gch|d|pyc)|.*~|#.*#|a\.out')


def own(root, paths):
    settings = config_of(root)
    check_parts(settings)
    readmes = ['docs/usage/%s.md' % part['folder'] for part in settings.get('parts', {}).values() if 'folder' in part]
    flows = ['.github/workflows/%s.yml' % flow for flow in FLOWS] \
        if any(path.startswith('.github/workflows/') for path in paths) else []
    return [*NEEDED, *readmes, *flows, *(AGREED if any(path in paths for path in AGREED) else ())]


def misnamed(path, csharp):
    *folders, last = path.split('/')
    of_csharp, start = path.endswith(OF_CSHARP), 1 if csharp and folders[:1] == ['src'] else len(folders)
    outer, inner = folders[:start], folders[start:]
    pascal = [name for name in inner if of_csharp and not PASCAL.fullmatch(name)]
    pascal += [last] * (of_csharp and not CSHARP.fullmatch(last))
    snake = [name for name in outer + [last] * (not of_csharp) if name not in DOTTED and not SNAKE.fullmatch(name)]
    snake += [name for name in inner if not of_csharp and not SNAKE.fullmatch(name) and not PASCAL.fullmatch(name)]
    return ["%s: '%s' is not in PascalCase" % (path, name) for name in pascal] + [
        "%s: '%s' is not in snake_case" % (path, name) for name in snake]


def faults(root, paths):
    needed = own(root, paths)
    allowed = re.compile('|'.join(map(re.escape, needed)) + '|' + ALLOWED)
    found = ['%s: the layout needs this file' % path for path in needed if path not in paths]
    described, unreal, csharp = {}, of_unreal(paths), languages_of(config_of(root)) == ['csharp']
    for path in paths:
        if path.startswith('third_party/'):
            continue
        if not allowed.fullmatch(path):
            found.append('%s: the layout does not allow this file' % path)
        if MADE.fullmatch(path.rsplit('/', 1)[-1]):
            found.append('%s: a compiled or temporary file' % path)
        if path.endswith(LOCAL):
            found.append('%s: the settings of one machine: git must ignore this file' % path)
        found += misnamed(path, csharp) if not path.startswith(unreal) else []
        mirror = document(path)
        if mirror:
            described[mirror] = path
            if mirror not in paths:
                found.append('%s: no document %s' % (path, mirror))
    found += ['%s: no file has this document' % path for path in paths
              if re.fullmatch(PAGE, path) and path not in described]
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
