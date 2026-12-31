# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""files finds files by a pattern. file_classes tells which files a project has.

own_places  Stops if a pattern names no file of the tools. Else a tool whose
            files moved would read nothing and pass.
write_whole A file that a later run reads. A run that stops in the middle
            leaves the old file or the new one, and never a part. A file with
            the same text stays, so nobody takes it for a new one. 2 runs can
            write the same file at the same time, also with no lock.
when_free   Windows refuses a file for a moment while another run gives it its
            name, and a new text for a file that somebody reads. So it tries
            again. `enough` tells that the other run did the same work.
read_whole  Reads a file that another run can replace at that moment.
put_whole   Gives a finished part its name. All such files go through these 2.
only_newest Other runs can remove the same files.
own_word    A word that no other run has. The number of a process is no such
            word: in 2 containers with 1 store, 2 processes can have the same.
own_name    A name beside a path for the work of 1 run, until the path gets it.
            A run that stopped leaves its file or folder there. Nobody has that
            name again, so this function removes what is OLD.
OLD         The seconds after which no run still works on such a file.
toml_of     A table and its text. A file that is no TOML stops the tool with
            its name.
document    The page of a public header. Any other source file has a header.
"""
import contextlib
import glob
import hashlib
import os
import re
import shutil
import time
import tomllib
from pathlib import Path

from core.folders import HERE
from core.report import die

LICENSE = 'license'
OLD, HELD = 86400, 5


def files(root, patterns):
    found = [p.relative_to(root).as_posix() for pattern in patterns
             for p in sorted(root.glob(pattern)) if p.is_file()]
    return list(dict.fromkeys(found))


def own_places(root, patterns):
    for pattern in patterns if HERE == Path(root).resolve() else []:
        if not any('__pycache__' not in path.split('/') for path in files(root, [pattern])):
            die('%s names no file of the toolchain, so nothing checks it' % pattern)


def when_free(act, enough=lambda: False):
    end = time.monotonic() + HELD
    while True:
        try:
            return act()
        except PermissionError:
            if enough():
                return None
            if time.monotonic() > end:
                raise
        time.sleep(0.01)


def read_whole(path):
    return when_free(path.read_bytes)


def put_whole(part, path, enough=lambda: False):
    when_free(lambda: os.replace(part, path), enough)


def has_text(path, text):
    return path.is_file() and read_whole(path) == text.encode()


def write_whole(path, text):
    if has_text(path, text):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part = own_name(path)
    part.write_text(text, encoding='utf-8', newline='\n')
    try:
        put_whole(part, path, lambda: has_text(path, text))
    finally:
        part.unlink(missing_ok=True)


def own_word():
    return os.urandom(8).hex()


def own_name(path):
    for left in path.parent.glob(glob.escape(path.name) + '.*.part'):
        with contextlib.suppress(OSError):
            if time.time() - left.stat().st_mtime > OLD:
                shutil.rmtree(left) if left.is_dir() else left.unlink()
    return path.with_name('%s.%s.part' % (path.name, own_word()))


def only_newest(paths, most):
    found = []
    for path in paths:
        with contextlib.suppress(OSError):
            found.append((path.stat().st_mtime_ns, path))
    for _, path in sorted(found)[:-most]:
        with contextlib.suppress(OSError):
            path.unlink()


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
