# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""environment_variables checks that no test reads a variable of the environment.

Such an input is in no case, so the result depends on the machine.

reads_of  text_rules of each language knows the names of its functions.
"""
from core.arguments import arguments
from core.file_classes import TEST, none_of, taken
from core.languages import LANGUAGES, language_module
from core.report import report


def reads_of(language, text):
    return [(text.count('\n', 0, m.start()) + 1, ' '.join(m.group().split())) for m in language_module(
        language, 'text_rules').ENVIRONMENT.finditer(text)]


def main():
    root = arguments().root
    known = [language for language in LANGUAGES if language_module(language, 'text_rules')]
    texts = [(path, language, (root / path).read_text(encoding='utf-8')) for language in known
             for path in taken(root, (TEST,), (language,))]
    report(['%s:%d: a test reads the environment: %s' % (path, line, what) for path, language, text in texts
            for line, what in reads_of(language, text)], len(texts), absent=none_of(known) + ' in its tests')
