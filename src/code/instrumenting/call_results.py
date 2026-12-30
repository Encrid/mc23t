# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""call_results gives each result that a failing call can have.

A call can fail in more than 1 way, and each way has its name.
"""
import re

from core.report import die


def named_results(name, value):
    if not isinstance(value, dict):
        return [(name, value)]
    if not value or not all(re.fullmatch(r'[a-z]\w*', label) and isinstance(text, str) and text
                            for label, text in value.items()):
        die('[fail.calls] %s: each result has a name in lower case and a text' % name)
    return [('%s:%s' % (name, label), text) for label, text in value.items()]


def results_of_calls(calls):
    return {name: named_results(name, value) for name, value in calls.items()}
