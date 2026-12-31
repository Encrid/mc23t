# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""header_readers asks each language that includes the headers of a different
one what it takes of them. The key includes of [languages] names their ends.

lines_of_others  For each header of paths that a command of such a language
                 reads: the lines of the branches of #if that it takes.
"""
from core.file_classes import CODE, TEST, taken
from core.languages import LANGUAGES, language_module


def lines_of_others(args, config, paths):
    found = {}
    for language, row in LANGUAGES.items():
        mine = [path for path in paths if path.endswith(tuple(row.get('includes', ())))]
        if mine and taken(args.root, (CODE, TEST), (language,)):
            lines = language_module(language, 'taken_headers').lines_taken(args, config)
            for path in mine:
                found.setdefault(path, set()).update(lines.get(path, ()))
    return found
