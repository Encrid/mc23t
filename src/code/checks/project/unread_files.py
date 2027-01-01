# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unread_files checks that no file falls out of the checks with no word.

NO_CLASS   A file that no tool knows can hold code that nobody reads.
VENDORED   The code of others comes from a [[source]] with its digest. A file
           of code that git tracks in third_party can be ours, and no check
           of the style reads it there.
unstyled   A language that lacks its checks. It is no fault of the project,
           so this only says it.
"""
from core.arguments import arguments
from core.file_classes import MADE, OTHERS, classes, languages_in
from core.languages import LANGUAGES, title_of
from core.report import report

NO_CLASS = '%s: no tool knows this kind of file, so no check reads it'
TEMPORARY = '%s: a compiled or temporary file'
VENDORED = '%s: code in third_party that no [[source]] brings: fetch it, or move it to src if it is ours'


def unstyled(root):
    return sorted(title_of(name) for name in languages_in(root)
                  if 'checks' in LANGUAGES[name]['lacks'])


def main():
    root = arguments().root
    found = classes(root)
    for title in unstyled(root):
        print('no check reads the style of %s' % title)
    faults = [NO_CLASS % path for path, (one, _) in found.items() if one is None]
    faults += [TEMPORARY % path for path, (one, _) in found.items() if one == MADE]
    faults += [VENDORED % path for path, (one, language) in found.items() if one == OTHERS and language]
    report(faults, len(found))
