# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""files finds files by a pattern. file_classes tells which files a project has.

own_places  Stops if a pattern names no file of the tools. Else a tool whose
            files moved would read nothing and pass.
write_whole A file that a later run reads. A run that stops in the middle
            leaves the old file or the new one, and never a part. A file with
            the same text stays, so nobody takes it for a new one.
toml_of     A table and its text. A file that is no TOML stops the tool with
            its name.
document    The page of a public header. Any other source file has a header.
"""
import hashlib
import os
import re
import tomllib
from pathlib import Path

from core.folders import HERE
from core.report import die

LICENSE = 'license'


def files(root, patterns):
    found = [p.relative_to(root).as_posix() for pattern in patterns
             for p in sorted(root.glob(pattern)) if p.is_file()]
    return list(dict.fromkeys(found))


def own_places(root, patterns):
    for pattern in patterns if HERE == Path(root).resolve() else []:
        if not any('__pycache__' not in path.split('/') for path in files(root, [pattern])):
            die('%s names no file of the toolchain, so nothing checks it' % pattern)


def write_whole(path, text):
    if path.is_file() and path.read_bytes() == text.encode():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + '.part')
    part.write_text(text, encoding='utf-8', newline='\n')
    os.replace(part, path)


def toml_of(path, name):
    try:
        text = path.read_text(encoding='utf-8')
        return tomllib.loads(text), text
    except OSError as error:
        return die('%s cannot be read: %s' % (name, error.strerror))
    except UnicodeDecodeError as error:
        return die('%s is no text in UTF-8: %s' % (name, error))
    except tomllib.TOMLDecodeError as error:
        return die('%s is no TOML: %s' % (name, error))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def document(path):
    return 'docs/%s.md' % path.partition('/')[2] if re.fullmatch(r'include/.+\.(?:h|hpp)', path) else None
