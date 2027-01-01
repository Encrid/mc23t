# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""files finds files by a pattern. file_classes tells which files a project has.

files       A pattern means the same here and in fits, on each system: * stays
            in 1 folder, and **/ is any number of folders. A pattern with ** at
            its end names all files below. A capital letter counts. The order
            is that of the text: the paths of Windows sort a capital letter as
            a small one.
fits        The same question for a path that needs no file.
own_places  Stops if a pattern names no file of the tools. Else a tool whose
            files moved would read nothing and pass.
write_whole A file that a later run reads. A run that stops in the middle
            leaves the old file or the new one, and never a part. A file with
            the same text stays, so nobody takes it for a new one. 2 runs can
            write the same file at the same time, also with no lock.

stored_text A kept answer. Its name is its key, so another run that writes it
            just then writes the same text. Windows can refuse its name, and
            then the answer is only not kept.
old_removed What a stopped run left in a folder, also of a name that nobody
            writes again. A store has many answers, so stored_text does not
            look for it: who removes old answers does.
read_whole  Reads a file that another run can replace at that moment.
only_newest Other runs can remove the same files.
own_name    A name beside a path for the work of 1 run, until the path gets it.
toml_of     A table and its text. A file that is no TOML stops the tool with
            its name.
document    The page of a public header. Any other source file has a header.
"""
import contextlib
import functools
import hashlib
import re
import tomllib
from pathlib import Path

from core.folders import HERE
from core.own_writes import cleared, old_parts, part_beside, put_whole, text_written, when_free
from core.report import die

LICENSE = 'license'
PIECES, FORMS = re.compile(r'(\*\*/|\*|\?|\[[^]]+\])'), {'**/': '(?:[^/]+/)*', '*': '[^/]*', '?': '[^/]'}


@functools.cache
def form_of(pattern):
    pattern = pattern + '/*' if pattern.endswith('**') else pattern
    return re.compile(''.join(FORMS.get(one) or (
        '[%s]' % re.sub('^!', '^', one[1:-1]) if one[:1] == '[' and len(one) > 1 else re.escape(one))
        for one in PIECES.split(pattern)))


def fits(path, pattern):
    return bool(form_of(pattern).fullmatch(path))


def files(root, patterns):
    found = [p.relative_to(root).as_posix() for pattern in patterns for p in sorted(
        root.glob(pattern + '/*' * pattern.endswith('**'), case_sensitive=True), key=Path.as_posix) if p.is_file()]
    return list(dict.fromkeys(found))


def own_places(root, patterns):
    for pattern in patterns if HERE == Path(root).resolve() else []:
        if not any('__pycache__' not in path.split('/') for path in files(root, [pattern])):
            die('%s names no file of the toolchain, so nothing checks it' % pattern)


def read_whole(path):
    return when_free(path.read_bytes)


def has_text(path, text):
    return path.is_file() and read_whole(path) == text.encode()


def write_whole(path, text):
    if has_text(path, text):
        return
    _put_by_part(own_name(path), path, text, contextlib.nullcontext())


def stored_text(path, text):
    _put_by_part(part_beside(path), path, text, contextlib.suppress(PermissionError))


def _put_by_part(part, path, text, refused):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        text_written(part, text, '\n')
        with refused:
            put_whole(part, path, lambda: has_text(path, text))
    finally:
        cleared(part)


def old_removed(folder):
    for left in old_parts(folder):
        with contextlib.suppress(OSError):
            cleared(left)


def own_name(path):
    old_removed(path.parent)
    return part_beside(path)


def only_newest(paths, most):
    found = []
    for path in paths:
        with contextlib.suppress(OSError):
            found.append((path.stat().st_mtime_ns, path))
    for _, path in sorted(found)[:-most]:
        with contextlib.suppress(OSError):
            cleared(path)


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
