# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""failing_calls tells which calls can fail in a test, and the results that such a
call can give.

failing_calls   Each language has some calls that always can fail. [fail.calls]
                adds those of the project.
"""
from pathlib import Path

from core.file_classes import languages_in
from core.languages import language_module
from core.report import die
from core.settings import tables


def failing_calls(config, values):
    calls = {}
    for language in languages_in(Path(values['root'])):
        module = language_module(language, 'changed_copy')
        calls.update(module.BUILT if module else {})
    for table in tables(config, values, 'fail'):
        for name, value in table.get('calls', {}).items():
            if name in calls:
                die('[fail.calls] lists %s two times' % name)
            calls[name] = value
    return calls
