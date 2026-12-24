# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import hashlib

SEEN = []


def plain(one):
    # A set has no order of its own, and the name of an object holds its place in the memory. Both change in each run.
    if isinstance(one, dict):
        return '{%s}' % ', '.join('%s: %s' % (plain(key), plain(value)) for key, value in one.items())
    if isinstance(one, (set, frozenset)):
        return 'set(%s)' % ', '.join(sorted(map(plain, one)))
    if isinstance(one, (list, tuple)):
        return '[%s]' % ', '.join(map(plain, one))
    if not isinstance(one, (str, bytes, int, float, bool, type(None))):
        raise TypeError('no digest of %s' % type(one).__name__)
    return repr(one)


def bare(text, folder):
    for name in (folder.as_posix(), repr(str(folder))[1:-1]) if folder else ():
        text = text.replace(name, '')
    return text


def files_of(folder):
    return [(path.relative_to(folder).as_posix(), path.read_bytes()) for path in sorted(folder.rglob('*'))
            if path.is_file()]


def digest(text):
    return hashlib.sha256(text.encode('utf-8', 'surrogatepass')).hexdigest()[:16]


def by_seed(seeds, rows, folder=None):
    # A row starts with its seed. The rest of the row is what the seed drew. The folder of the case is no input.
    return line_of(digest(bare(plain([row[1:] for row in rows if row[0] == seed]), folder)) for seed in seeds)


def seen(*one, folder=None):
    # A rule that draws and judges in 1 step states its input here, before the judging can change it.
    SEEN.append(bare(plain(one), folder))


def taken():
    # The digest of the inputs that seen got from 1 seed. A seed with no input is a fault of the rule.
    text = '\n'.join(SEEN)
    SEEN.clear()
    if not text:
        raise ValueError('no input is seen')
    return digest(text)


def line_of(found):
    return 'inputs: ' + ' '.join(found)
