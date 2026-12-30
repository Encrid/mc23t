# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""license checks the text of the license and the notice of each source file. It
asks each [[source]] and each folder of third_party for a license too.

published  The bytes are compared with the text of its authors, since 1 changed
           word makes it a different license.
RESERVED   Such a sentence says the opposite of each license here.
faults     If cla.md is there, the readme names it. A project with no such file
           asks for no signature.
of_parts   A part states the licenses in its package. Code of others in it with
           no license there is a fault here, and not only in pack.
MARKS      The notice for each form of a comment.
"""
import re

from building.build_setup import ready
from building.code_of_others import license_of, makers, unlicensed, unlisted
from building.project_parts import views
from core.arguments import arguments
from core.file_classes import TEST, classes
from core.files import LICENSE
from core.folders import SOURCE
from core.languages import LANGUAGES, language_named
from core.report import die, report
from core.settings import config_of

TEXTS = SOURCE / 'checks' / 'project' / 'licenses'
C = (r'/\*\n', '**', r'\*/\n')
SLASHES = ('', '//', '(?!//)')
MARKS = {'block': C, 'docstring': ('', '#', '(?!#)'), 'slashes': SLASHES, 'tabbed': SLASHES,
         'semicolons': ('', ';;', '(?!;;)')}
RESERVED = re.compile(r'All\s+rights\s+reserved', re.I)


def header(config, mark):
    pattern = ''
    for line in required_of(config, 'notice', list):
        text = re.escape((mark + ' ' + line).rstrip())
        text = text.replace('<year>', r'\d{4}(?:-\d{4})?').replace('<holder>', r'[^\n]+')
        pattern += '(?:%s\n)+' % text if '<holder>' in line else text + '\n'
    return pattern


def required_of(config, key, kind):
    value = config.get('project', {}).get(key)
    return value if value and isinstance(value, kind) else die('.toolchain/project.toml: write [project] ' + key)


def silent_of(config):
    notice, name = '\n'.join(required_of(config, 'notice', list)), required_of(config, 'license', str)
    title = next(line.strip('# ') for line in published(name).decode('utf-8').splitlines() if line.strip())
    found = [] if '<holder>' in notice else ['[project] notice does not say who holds the rights: write <holder>']
    return found + ([] if name in notice or title.lower() in notice.lower() else
                    ['[project] notice does not say the license: write %s' % name])


def notices(config):
    return {form: re.compile(first + header(config, mark) + last) for form, (first, mark, last) in MARKS.items()}


def published(name):
    path = TEXTS / (re.sub(r'\W', '_', name.lower()) + '.txt')
    return path.read_bytes() if path.is_file() else die('[project] license: the toolchain has no text of %s' % name)


def faults(root, config, files):
    readme = (root / 'readme.md').read_text(encoding='utf-8') if 'readme.md' in files else ''
    named = makers(config, files)
    others = [license_of(maker) for maker in named]
    found, legal = silent_of(config), notices(config)
    signed = 'cla.md' in files
    if LICENSE not in files:
        found.append('%s is not there' % LICENSE)
    elif (root / LICENSE).read_bytes() != published(required_of(config, 'license', str)):
        found.append('%s is not the published text of the licence' % LICENSE)
    for path in sorted(files):
        raw = (root / path).read_bytes()
        if path == LICENSE or path.startswith('third_party/') or b'\0' in raw[:4096]:
            continue
        text = raw.decode('utf-8', 'replace').replace('\r\n', '\n')
        language = language_named(path)
        if language and not legal[LANGUAGES[language]['comment']].match(text):
            found.append('%s:1: the file does not start with the legal notice' % path)
        reserved = RESERVED.search(text)
        if reserved:
            found.append('%s:%d: says that all rights are reserved' % (path, text.count('\n', 0, reserved.start()) + 1))
    found += unlicensed(named, files)
    found += ['readme.md does not name %s' % name for name in ['cla.md'] * signed + others
              if '`%s`' % name not in readme]
    return found


def of_parts(args):
    config, values = ready(args)
    return [fault for view in views(config, None) for fault in unlisted(config, view, values)]


def main():
    args = arguments()
    root, config = args.root, config_of(args.root)
    files = {path for path, (one, _) in classes(root).items() if one != TEST}
    found = faults(root, config, files) + (of_parts(args) if config.get('parts') else [])
    report(list(dict.fromkeys(found)), len(files))
