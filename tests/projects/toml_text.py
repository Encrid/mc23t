# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""toml_text writes a value as TOML. Python reads TOML and does not write it.

written  A value on 1 line.
"""
import json


def written(value):
    if isinstance(value, dict):
        return '{ %s }' % ', '.join('%s = %s' % (json.dumps(key), written(one)) for key, one in value.items())
    return '[%s]' % ', '.join(map(written, value)) if isinstance(value, list) else json.dumps(value)


def toml_text(tables):
    plain = {key: one for key, one in tables.items() if not isinstance(one, dict)}
    rows = {key: plain.pop(key) for key in list(plain) if isinstance(plain[key], list) and plain[key]
            and all(isinstance(one, dict) for one in plain[key])}
    text = ''.join('%s = %s\n' % (json.dumps(key), written(one)) for key, one in plain.items())
    for key, one in tables.items():
        for table in rows.get(key, [one] if isinstance(one, dict) else []):
            text += ('\n[[%s]]\n' if key in rows else '\n[%s]\n') % json.dumps(key)
            text += ''.join('%s = %s\n' % (json.dumps(name), written(inner)) for name, inner in table.items())
    return text
