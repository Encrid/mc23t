# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import fnmatch
import hashlib
import io
import os
import shutil
import sys
import tarfile
import types
import urllib.error
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
WORDS = ('alpha', 'beta', 'gamma', 'delta', '', 'zeta')
NAMES = ('run', 'tool', 'lib/core', 'note.txt', 'a b.txt', 'bin/x')
TARGETS = ('x86_64-linux-gnu', 'aarch64-macos', 'x86_64-windows-gnu')
MODES = (0o755, 0o644, 0o700, 0o600, 0o711, 0o744)
STAMP = (1980, 1, 1, 0, 0, 0)
WRONG = '1' * 64
MARK = '\\ No newline at end of file'
STAMPED = "    if not stamp.is_file() or stamp.read_text(encoding='utf-8') not in pinned:\n        return None\n"
NO_STAMP = "    if stamp.is_file() and stamp.read_text(encoding='utf-8') not in pinned:\n        return None\n"
OTHER = '    if not stamp.is_file():\n        return None\n'
ZIG, LLVM = '    found = [p for', '    found = [path for'
CUTS = {
    'no-shift': ('shift += len(new) - len(old)', 'shift += 0'),
    'no-crlf': (".replace('\\r\\n', '\\n'))[1:]", ")[1:]"),
    'count-default': ('int(m.group(2) or 1)', 'int(m.group(2) or 0)'),
    'no-check': ('if lines[at + shift:at + shift + len(old)] != old:', 'if False:'),
    'one-part': ("patch.read_text(encoding='utf-8').replace('\\r\\n', '\\n'))[1:]:",
                 "patch.read_text(encoding='utf-8').replace('\\r\\n', '\\n'))[1:2]:"),
    'insert-start': ("yield int(m.group(1)) - (0 if m.group(2) == '0' else 1), old, new, whole",
                     'yield int(m.group(1)) - 1, old, new, whole'),
    'no-end': ("return old + [''] * (ends[1] and not ends[0]), new + [''] * (ends[0] and not ends[1]), whole",
               'return old, new, whole'),
    'no-marker-skip': ("if body.startswith('\\\\'):", 'if False:'),
    'no-blank': ("body[:1] not in ('', ' ', '-', '+')", "body[:1] not in (' ', '-', '+')"),
    'no-whole': ('            if not whole:\n', '            if False:\n'),
    'no-expand-sha256': ("expand(source['sha256'], values)", "source['sha256']"),
    'no-expand-top': ("into / expand(source.get('top', ''), values)", "into / source.get('top', '')"),
    'no-rename': ('            part.replace(path)\n', '            pass\n'),
    'all-exec': ('if member.external_attr >> 16 & 0o111:\n                made.chmod(made.stat().st_mode | '
                 'member.external_attr >> 16 & 0o111)',
                 'if True:\n                made.chmod(made.stat().st_mode | 0o111)'),
    'zig-no-stamp': (STAMPED + ZIG, NO_STAMP + ZIG),
    'zig-other-digest': (STAMPED + ZIG, OTHER + ZIG),
    'zig-deep': ("folder.glob('*/zig*')", "folder.glob('**/zig*')"),
    'zig-never': ("return found[0].as_posix() if version == zig['version'] else None", 'return None'),
    'llvm-no-stamp': (STAMPED + LLVM, NO_STAMP + LLVM),
    'llvm-other-digest': (STAMPED + LLVM, OTHER + LLVM),
    'llvm-never': ('return found[0].parent.as_posix() if found else None', 'return None'),
    'llvm-missing': ('return found[0].parent.as_posix() if found else None',
                     'return found[0].parent.as_posix() if found else folder.as_posix()'),
    'no-kept': ("if (into / 'fetched.txt').is_file() and (into / 'fetched.txt').read_text(encoding='utf-8') == stamp:",
                'if False:'),
    'no-fetching': ('        if not fetching:\n', '        if False:\n'),
    'no-top': ("if 'top' in source and not tree.is_dir():", 'if False:'),
    'no-patch-stamp': ('[shared.sha256(patch.read_bytes()) for patch in patches]', '[]'),
    'no-top-stamp': ("[expand(source.get('top', ''), values)] * bool(patches and '{' in source.get('top', ''))", '[]'),
    'last-top-stamp': ("[expand(source.get('top', ''), values)] *", '[tree.name] *'),
    'tree-value': ("values[source['name']] = tree.as_posix()", "values[source['name']] = into.as_posix()"),
    'no-patches': ('        for patch in patches:\n            patched(tree, patch)',
                   '        for patch in []:\n            patched(tree, patch)'),
    'no-known': ("        shared.known(source, 'source', 'a source')\n", ''),
    'one-end': ("ends[1] or last in ' +'", "last in ' +'"),
    'no-llvm': ('    if args.llvm:', '    if False:'),
    'no-zig-fetch': (" or fetch_zig(config, home)\n    print(zig)", '\n    print(zig)'),
    'no-recheck': ('if path.is_file() and digest_of(path) != digest:', 'if False:'),
    'no-reuse': ('while not path.is_file():', 'while True:'),
    'no-maker': ('if found != digest:', 'if False:'),
    'append': ("'ab' if got.getcode() == 206 else 'wb'", "'ab'"),
    'no-stop': ('if now == had:', 'if now < had:'),
    'keep-part': ('part.unlink()\n                if kept:', 'if kept:'),
    'no-mirrors': ('if mirrors and not path.is_file():', 'if False:'),
    'mirror-only': ('            any(mirrored(address,',
                    '            return any(mirrored(address,'),
    'no-shuffle': ('random.sample(lines, len(lines))', 'lines'),
    'no-source': ("'%s/%s?source=%s' % (line, file, zig['source'])", "'%s/%s' % (line, file)"),
    'mirror-trusted': ('    if digest_of(part) == digest:', '    if True:'),
    'mirror-keep-bad': ('    part.unlink()\n    print(', '    print('),
    'mirror-raises': ('except (urllib.error.HTTPError, ValueError):', 'except ValueError:'),
    'mirror-restart': ('if not mirror_gives(url, part, had, fetch):', 'if not mirror_gives(url, part, 0, fetch):'),
    'mirror-odd': ('except (urllib.error.HTTPError, ValueError):', 'except urllib.error.HTTPError:'),
    'mirror-once': ('return had > 0 and mirrored(', 'return False and mirrored('),
    'maker-once': ('        kept = size_of(part) > 0\n', '        kept = False\n'),
    'maker-ever': ('                    kept = False\n', ''),
    'refuse-whole': ('if error.code != 416 or not had:', 'if error.code != 416:'),
    'no-rate': ('(spent > grace and size < rate * spent)', 'False'),
    'no-grace': ('(spent > grace and size < rate * spent)', '(size < rate * spent)'),
    'no-size': ('(most and size > most)', 'False'),
    'end-late': ("if getattr(got, 'length', None) == 0:", 'if False:'),
    'list-crash': ('        except OSError as error:', '        except KeyError as error:'),
    'list-odd': (' and line.isascii()', ''),
    'no-length': ("return not getattr(got, 'length', 0)", 'return True'),
    'no-age': (" or time.time() - kept.stat().st_mtime > fetch['mirrors_age']:", ':'),
    'always-list': ("if not kept.is_file() or time.time() - kept.stat().st_mtime > fetch['mirrors_age']:", 'if True:'),
    'empty-list': (" and mirror_lines(part):", ':'),
    'no-mode': ('if member.external_attr >> 16 & 0o111:', 'if False:'),
    'trusted': ("filter='data')", "filter='fully_trusted')"),
    'no-keep': ('if wanted(member.name, keep)', 'if True'),
    'tar-folder': ('packed.extractall(folder, ', 'packed.extractall(folder.parent, '),
    'zig-version': ("return found[0].as_posix() if version == zig['version'] else None",
                    'return found[0].as_posix() if found else None'),
}


class Loops(Exception):
    pass


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def called(function, *args):
    out, err = io.StringIO(), io.StringIO()
    result, stop = None, None
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            result = function(*args)
    except SystemExit as error:
        stop = str(error.code)
    except Loops as error:
        stop = 'the download goes on after %s tries' % error
    except Exception as error:
        stop = 'a stop by %s: %s' % (type(error).__name__, error)
    if not (stop and stop.startswith('a stop by')):
        digests.gave((result, stop, out.getvalue(), err.getvalue()))
    return result, stop, out.getvalue(), err.getvalue()


def said(why):
    return '%s: %s' % (Path(sys.argv[0]).name, why)


def tree_of(folder):
    if not folder.is_dir():
        return {}
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in sorted(folder.rglob('*'))
            if path.is_file()}


def writable(function, path, _):
    os.chmod(path, 0o700)
    function(path)


def fresh(folder):
    if folder.exists():
        shutil.rmtree(folder, onexc=writable)
    folder.mkdir(parents=True)
    return folder


def header(start, count):
    return '%d' % start if count == 1 else '%d,%d' % (start, count)


def hunk(draw, lines, start):
    count = len(lines)
    if next(draw) % 6 == 0:
        return [start, [], [], [pick(draw, WORDS) for _ in range(1 + next(draw) % 3)], []], start
    before = min(next(draw) % 3, count - start - 1)
    gone = min(next(draw) % 4, count - start - before)
    added = [pick(draw, WORDS) for _ in range(next(draw) % 4)]
    if not gone and not added:
        added = ['added']
    middle = start + before + gone
    after = min(next(draw) % 3, count - middle)
    return [start, lines[start:start + before], lines[start + before:middle], added,
            lines[middle:middle + after]], middle + after


def ended(draw, lines, hunks, pos, old_nl):
    new_nl, last = old_nl if next(draw) % 4 else not old_nl, hunks[-1]
    if new_nl != old_nl and pos == len(lines) - 1:
        last[2], last[3], last[4] = last[2] + last[4] + lines[-1:], last[3] + last[4] + lines[-1:], []
    elif new_nl != old_nl and pos < len(lines):
        hunks.append([len(lines) - 1, [], lines[-1:], lines[-1:], []])
    elif pos == len(lines) and (new_nl != old_nl or not old_nl):
        if last[4] and new_nl != old_nl:
            last[2], last[3], last[4] = last[2] + last[4], last[3] + last[4], []
        if not last[4] and not last[3]:
            last[3] = ['added']
    last = hunks[-1]
    if last[0] + len(last[1] + last[2] + last[4]) == len(lines) and not last[4] and last[3][-1:] == ['']:
        last[3][-1] = 'zeta'
    return new_nl


def body_of(draw, segments, final, ends, kinds):
    head, dropped, added, tail = segments
    old_nl, new_nl = ends
    minus = ['-' + line for line in dropped] + [MARK] * (final and not tail and not old_nl)
    plus = ['+' + line for line in added] + [MARK] * (final and not tail and not new_nl)
    kinds |= {'marker-mid'} if final and not tail and not old_nl and added else set()
    # Git writes the old lines first. A different tool can write the new ones first, and the hunk says the same.
    turned = bool(dropped and added) and next(draw) % 3 == 0
    kinds |= {'plus-first'} if turned and MARK in minus and MARK in plus else set()
    body = [' ' + line for line in head] + (plus + minus if turned else minus + plus)
    body += [' ' + line for line in tail]
    body += [MARK] if final and tail and not old_nl else []
    if '' in head + tail and next(draw) % 2:
        body = ['' if line == ' ' else line for line in body]
        kinds.add('blank')
    return body


def edited(draw, lines, old_nl, kinds):
    count, pos, hunks = len(lines), 0, []
    if not old_nl and lines[-1] == '':
        lines[-1] = 'zeta'
    for _ in range(1 + next(draw) % 3):
        start = next(draw) % min(3, count) if not hunks else pos + 1 + next(draw) % 2
        if start >= count:
            break
        one, pos = hunk(draw, lines, start)
        hunks.append(one)
    new_nl = ended(draw, lines, hunks, pos, old_nl)
    kinds |= {'newline-add'} if new_nl and not old_nl else {'newline-drop'} if old_nl and not new_nl else set()
    new, parts, shift, prev = [], [], 0, 0
    for at, (start, head, dropped, added, tail) in enumerate(hunks):
        old, made = head + dropped + tail, head + added + tail
        final = at == len(hunks) - 1 and start + len(old) == count
        body = body_of(draw, (head, dropped, added, tail), final, (old_nl, new_nl), kinds)
        kinds |= {'insert'} if not old else set()
        kinds |= {'one'} if len(old) == 1 else set()
        kinds |= {'shift'} if parts and shift else set()
        head_line = '@@ -%s +%s @@%s' % (header(start + 1 if old else start, len(old)),
                                         header(start + shift + 1 if made else start + shift, len(made)),
                                         pick(draw, ('', ' def x():')))
        parts.append([head_line] + body)
        new += lines[prev:start] + made
        shift, prev = shift + len(made) - len(old), start + len(old)
    return new + lines[prev:], new_nl, parts


def text_of(lines, newline):
    return '\n'.join(lines) + ('\n' if newline and lines else '')


def part_of(name, hunks):
    head = ['diff --git a/%s b/%s' % (name, name), 'index 0000000..1111111 100644', '--- a/%s' % name,
            '+++ b/%s' % name]
    return '\n'.join(head + [line for one in hunks for line in one]) + '\n'


def spoiled(hunks, draw):
    olds = [(at, row) for at, one in enumerate(hunks) for row, line in enumerate(one)
            if row and line[:1] in (' ', '-', '')]
    if not olds:
        return None
    at, row = pick(draw, olds)
    hunks[at][row] = (hunks[at][row][:1] or ' ') + 'nothing like it'
    return hunks


def cut_short(hunks, draw):
    at = next(draw) % len(hunks)
    rows = [row for row, line in enumerate(hunks[at]) if row and not line.startswith('\\')]
    if not rows:
        return None
    hunks[at] = hunks[at][:rows[-1]]
    return hunks


class Held:
    def __init__(self, store, name):
        self.store, self.name = store, name

    def __truediv__(self, more):
        return Held(self.store, '%s/%s' % (self.name, more))

    def read_bytes(self):
        if self.name not in self.store:
            raise FileNotFoundError(self.name)
        return self.store[self.name]

    def read_text(self, encoding):
        return self.read_bytes().decode(encoding)

    def write_bytes(self, data):
        self.store[self.name] = data

    def as_posix(self):
        return self.name


def patch_sample(draw):
    kinds, files, parts, wrong = set(), [], [], None
    fault = pick(draw, (None, None, None, 'refused', 'truncated'))
    for index in range(1 + next(draw) % 3):
        name = '%s%d.txt' % (pick(draw, ('a', 'b/c', 'd e')), index)
        lines = [pick(draw, WORDS) for _ in range(3 + next(draw) % 10)]
        newline = next(draw) % 4 != 0
        new, new_nl, hunks = edited(draw, lines, newline, kinds)
        if fault and wrong is None and (spoiled if fault == 'refused' else cut_short)(hunks, draw):
            wrong = index
        files.append((name, text_of(lines, newline), text_of(new, new_nl)))
        parts.append(part_of(name, hunks))
    patch_text = ''.join(parts)
    if next(draw) % 4 == 0:
        patch_text, kinds = patch_text.replace('\n', '\r\n'), kinds | {'crlf'}
    kinds |= {'files'} if len(files) > 1 else set()
    kinds |= {fault} if wrong is not None else set()
    tree, patch = Held({}, 'tree'), Held({}, 'third_party/p.patch')
    for name, old, _ in files:
        (tree / name).write_bytes(old.encode('utf-8'))
    patch.write_bytes(patch_text.encode('utf-8'))
    return tree, patch, files, (wrong, fault), kinds


def patches(space, draw, where, number):
    tree, patch, files, (wrong, fault), kinds = patch_sample(draw)
    digests.seen(files, wrong, fault, patch.read_bytes())
    _, stop, _, _ = called(space['patched'], tree, patch)
    faults, want = [], None
    if wrong is not None:
        text = 'does not apply to %s' if fault == 'refused' else 'has a hunk of %s that ends before its lines'
        want = said('%s %s' % (patch.as_posix(), text % files[wrong][0]))
    if stop != want:
        faults.append('the stop is %r, not %r' % (stop, want))
    for index, (name, old, new) in enumerate(files):
        expected = new if wrong is None or index < wrong else old
        got = (tree / name).read_bytes().decode('utf-8')
        if got != expected:
            faults.append('%s holds %r, not %r' % (name, got, expected))
    return faults, kinds


def zip_bytes(members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as packed:
        for name, data, mode in members:
            member = zipfile.ZipInfo(name, STAMP)
            member.external_attr = mode << 16
            packed.writestr(member, data)
    return buffer.getvalue()


def source_tree(draw, kinds, forced):
    if next(draw) % 4 == 0 and not forced:
        kinds.add('target')
        inner = pick(draw, ('', '/pkg'))
        tops = [target + inner for target in TARGETS]
        top, expr = pick(draw, tops), '{place}' + inner
        kinds |= {'target-inner'} if inner else set()
    else:
        tops = [pick(draw, ('pkg', 'lib-1.2'))]
        top, expr = tops[0], pick(draw, (tops[0], tops[0], '{top}', None if not forced else tops[0]))
    kinds |= {'top-variable'} if expr and '{' in expr else set()
    files = {}
    for folder in tops:
        files[folder + '/name.txt'] = folder.encode('utf-8')
        for index in range(1 + next(draw) % 3):
            lines = [pick(draw, WORDS[:4]) for _ in range(3 + next(draw) % 6)]
            files['%s/f%d.txt' % (folder, index)] = text_of(lines, True).encode('utf-8')
    return files, top, expr


def source_patches(draw, files, top, expr, where, kinds):
    made = []
    for index in range(next(draw) % 3):
        names = sorted(name for name in files if name.startswith(top + '/f'))
        name = pick(draw, names)
        text = files[name].decode('utf-8')
        if not text:
            break
        # A patch before this one can take the last line end away.
        newline = text.endswith('\n')
        kinds |= set() if newline else {'patched-with-no-line-end'}
        new, new_nl, hunks = edited(draw, text.split('\n')[:-1] if newline else text.split('\n'), newline, set())
        inner = name[len(top) + 1:] if expr else name
        (where / ('p%d.patch' % index)).write_text(part_of(inner, hunks), encoding='utf-8', newline='\n')
        files[name] = text_of(new, new_nl).encode('utf-8')
        made.append('p%d.patch' % index)
    kinds |= {'patched'} if made else set()
    return made


def source_sample(draw, where, archives, forced):
    kinds, name = set(), pick(draw, ('sample', 'other'))
    proj = fresh(where / 'proj')
    files, top, expr = source_tree(draw, kinds, forced)
    archive = zip_bytes([(path, data, 0o644) for path, data in sorted(files.items())])
    (proj / 'a.zip').write_bytes(archive)
    real = hashlib.sha256(archive).hexdigest()
    missing = forced == 'top' or expr is not None and 'target' not in kinds and next(draw) % 6 == 0
    plain = dict(files)
    made = [] if missing else source_patches(draw, files, top, expr, proj, kinds)
    digest = WRONG if forced == 'maker' or next(draw) % 7 == 0 else real
    variable = next(draw) % 3 == 0
    kinds |= {'digest-variable'} if variable else set()
    source = {'name': name, 'url': 'a.zip' if next(draw) % 3 else (proj / 'a.zip').as_uri(),
              'sha256': '{digest}' if variable else digest, 'into': '{build}/third_party/' + name, 'patches': made}
    if expr is not None:
        source['top'] = 'nowhere' if missing else expr
    if not forced and next(draw) % 8 == 0:
        source['patchs'] = []
        kinds.add('unknown-key')
    values = {'root': proj.as_posix(), 'build': (proj / 'out').as_posix(), 'target': top.split('/')[0], 'place': '{target}',
              'top': top, 'digest': digest}
    config = {'source': [source], 'fetch': {'archives': archives.as_posix(), 'timeout': 5}}
    stamp = ' '.join([digest] + [hashlib.sha256((proj / one).read_bytes()).hexdigest() for one in made]
                     + [top] * bool(made and expr and '{' in expr))
    sample = {'name': name, 'into': proj / 'out' / 'third_party' / name, 'files': files, 'plain': plain,
              'unknown': 'patchs' in source, 'stamp': stamp, 'real': real, 'digest': digest, 'missing': missing, 'expr': expr, 'top': top}
    return config, values, sample, kinds


def prior(draw, sample, kinds, forced):
    into, state = sample['into'], 'none' if forced else pick(draw, ('none', 'none', 'kept', 'stale'))
    if state != 'none':
        into.mkdir(parents=True)
        (into / 'mark.txt').write_text('a file of an older fetch', encoding='utf-8')
        stale = sample['stamp'].split(' ')[0] if ' ' in sample['stamp'] else '0' * 64
        (into / 'fetched.txt').write_text(sample['stamp'] if state == 'kept' else stale, encoding='utf-8')
        kinds.add(state)
    return state


def source_want(sample, state, fetching):
    into, name = sample['into'], sample['name']
    if sample['unknown']:
        return said('a source: a source has no key patchs'), None
    if state == 'kept':
        return None, None
    if not fetching:
        return said('%s is not fetched as project.toml states: run fetch' % name), None
    if sample['digest'] != sample['real']:
        return said('a.zip is not what the maker publishes: its sha256 is %s' % sample['real']), None
    if sample['missing']:
        return said('%s: the archive has no folder nowhere' % name), dict(sample['plain'])
    return None, dict(sample['files'], **{'fetched.txt': sample['stamp'].encode('utf-8')})


def source_kinds(sample, state, fetching, made):
    if sample['unknown']:
        return set()
    live = fetching and state != 'kept'
    kinds = {'unfetched'} if not fetching and state != 'kept' else set()
    kinds |= {'maker'} if live and sample['digest'] != sample['real'] else set()
    kinds |= {'top'} if live and sample['missing'] and sample['digest'] == sample['real'] else set()
    kinds |= {'stale-patched'} if state == 'stale' and made and live and sample['digest'] == sample['real'] \
        else set()
    return kinds


def sources(space, draw, where, number):
    fresh(where)
    forced = {1: 'top', 2: 'maker'}.get(number)
    config, values, sample, kinds = source_sample(draw, where, where.parent / 'archives', forced)
    state = prior(draw, sample, kinds, forced)
    fetching = forced is not None or next(draw) % 4 != 0
    kinds |= source_kinds(sample, state, fetching, config['source'][0]['patches'])
    digests.seen(config['source'], sample['files'], sample['stamp'], state, fetching, folder=where)
    before = tree_of(sample['into'])
    _, stop, _, _ = called(space['sources'], config, values, fetching)
    want, tree = source_want(sample, state, fetching)
    faults = [] if stop == want else ['the stop is %r, not %r' % (stop, want)]
    got = tree_of(sample['into'])
    if got != (before if tree is None else tree):
        faults.append('the folder holds %s, not %s' % (sorted(got), sorted(before if tree is None else tree)))
    top = sample['into'] / (sample['top'] if sample['expr'] else '')
    top = sample['into'] / 'nowhere' if sample['missing'] else top
    if values.get(sample['name']) != (None if sample['unknown'] else top.as_posix()):
        faults.append('{%s} is %r, not %r' % (sample['name'], values.get(sample['name']), top.as_posix()))
    if 'target' in kinds and not faults and stop is None:
        top_name = sample['top']
        kinds |= {'target-patched'} | ({'inner-patched'} if '/' in top_name else set()) if ' ' in sample['stamp'] else set()
        faults += other_target(space, config, values, sample)
    return faults, kinds


def other_target(space, config, values, sample):
    other = next(one for one in TARGETS if one != values['target'])
    again = dict(values, target=other)
    _, stop, _, _ = called(space['sources'], config, again, False)
    want = (sample['into'] / (other + sample['top'][len(values['target']):])).as_posix()
    if len(sample['stamp'].split(' ')) > 1:
        lost = said('%s is not fetched as project.toml states: run fetch' % sample['name'])
        return [] if stop == lost else ['the target %s has no patches, and the stop is %r' % (other, stop)]
    if stop is not None or again.get(sample['name']) != want:
        return ['for the target %s, the stop is %r, and {%s} is %r, not %r' % (other, stop, sample['name'],
                                                                               again.get(sample['name']), want)]
    return []


def archive_state(draw, folder, name, data):
    state = pick(draw, ('none', 'archive', 'changed', 'part', 'part', 'junk'))
    part = b''
    if state == 'archive':
        (folder / name).write_bytes(data)
    if state == 'changed':
        (folder / name).write_bytes(b'not the archive')
    if state in ('part', 'junk'):
        part = data[:1 + next(draw) % (len(data) - 1)] if state == 'part' else b'xyz'
        (folder / (name + '.part')).write_bytes(part)
    return state, part


def archive_want(state, part, name, data, digest, present):
    real, lines = hashlib.sha256(data).hexdigest(), []
    if state in ('archive', 'changed') and not (state == 'archive' and real == digest):
        lines.append('%s in the archives has a different sha256: downloading it again' % name)
    elif state == 'archive':
        return None, lines, {name: data}
    lines.append('downloading %s from byte %d' % (name, len(part)))
    if not present:
        return said('%s stops at %d bytes: run fetch again' % (name, len(part))), lines, \
            {name + '.part': part} if part else {}
    if real != digest:
        lines += ['downloading %s from byte 0' % name] if part else []
        return said('%s is not what the maker publishes: its sha256 is %s' % (name, real)), lines, {}
    return None, lines, {name: data}


def archives(space, draw, where, number):
    fresh(where)
    kinds, name = set(), 'pkg%d.%s' % (next(draw) % 9, pick(draw, ('zip', 'tar.gz', 'tar.xz')))
    data = bytes(next(draw) % 256 for _ in range(20 + next(draw) % 200))
    real = hashlib.sha256(data).hexdigest()
    digest = WRONG if next(draw) % 6 == 0 else real
    folder = fresh(where / digest)
    state, part = archive_state(draw, folder, name, data)
    present = next(draw) % 3 != 0
    source = fresh(where / 'site') / name
    if present:
        source.write_bytes(data)
    digests.seen(name, data, digest, state, part, present)
    want, lines, files = archive_want(state, part, name, data, digest, present)
    kinds.add('kept' if state == 'archive' and digest == real else 'changed' if state in ('archive', 'changed')
              else 'fresh' if state == 'none' else 'part')
    kinds |= {'rewrite'} if state in ('part', 'junk') and present and digest == real else set()
    kinds |= {'stops'} if want and 'stops at' in want else set()
    kinds |= {'maker'} if want and 'maker' in want else set()
    tries = []
    real_download = space['downloaded']

    def counted(*args):
        tries.append(1)
        if len(tries) > 3:
            raise Loops(len(tries))
        return real_download(*args)
    space['downloaded'] = counted
    got, stop, _, err = called(space['shared_archive'], source.as_uri(), digest, folder, {'timeout': 5})
    space['downloaded'] = real_download
    faults = [] if stop == want else ['the stop is %r, not %r' % (stop, want)]
    faults += [] if want or (got and got.name == name) else ['it gives %r, not %s' % (got, name)]
    faults += [] if err.splitlines() == lines else ['it writes %r, not %r' % (err.splitlines(), lines)]
    found = {key: value for key, value in tree_of(folder).items() if key != 'lock'}
    faults += [] if found == files else ['the folder holds %s, not %s' % (sorted(found), sorted(files))]
    return faults, kinds


NOW = 2000000000
LIMITS = {'timeout': 60, 'mirror_timeout': 10, 'mirror_rate': 100, 'mirror_size': 2000, 'mirrors_age': 86400}
ZIG = {'mirrors': 'https://maker/list.txt', 'source': 'zig-fetch'}
SENT = {'good': (64, 0), 'range': (64, 0), 'open': (64, 0), 'bad': (64, 0), 'short': (100, 0), 'short-bad': (100, 0),
        'drop': (64, 0), 'drop-bad': (64, 0), 'slow': (50, 6), 'late': (700, 9), 'crawl': (700, 20), 'endless': (64, 0)}
DROPS = {'drop': lambda data: data, 'drop-bad': lambda data: b'!' * len(data)}
RANGES = ('range', *DROPS)
WAYS = tuple(SENT) + ('error', 'gone', 'refuse', 'odd')
RAISED = {'error': lambda url: urllib.error.HTTPError(url, 403, 'Forbidden', {}, None),
          'refuse': lambda url: urllib.error.HTTPError(url, 416, 'Range', {}, None),
          'gone': lambda url: urllib.error.URLError('timed out'), 'odd': lambda url: ValueError('Invalid IPv6 URL')}


class Answer:
    def __init__(self, clock, code, data, sent, length):
        self.clock, self.code, self.data, self.sent, self.length = clock, code, data, sent, length

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def getcode(self):
        return self.code

    def read1(self, _):
        step, wait = self.sent
        block, self.data = self.data[:step], self.data[step:]
        self.clock[0] += wait if block else 0
        self.length = self.length if self.length is None else self.length - len(block)
        return block


class Net:
    def __init__(self, sites, data):
        self.sites, self.data, self.clock, self.asked = sites, data, [0], []

    def urlopen(self, asked, timeout):
        start, url = int(asked.headers.get('Range', 'bytes=0-')[6:-1]), asked.full_url
        self.asked.append((url, start, timeout))
        if len(self.asked) > 60:
            raise Loops(len(self.asked))
        way, data = self.sites.get(url, 'gone'), self.data
        if isinstance(way, bytes):
            return Answer(self.clock, 200, way, (64, 0), len(way))
        if way in RANGES and start >= len(data):
            way = 'refuse'
        if way in RAISED:
            raise RAISED[way](url)
        if way == 'range' and start:
            return Answer(self.clock, 206, data[start:], SENT[way], len(data) - start)
        if way in DROPS:
            whole = DROPS[way](data)[start:]
            return Answer(self.clock, 206 if start else 200, whole[:250], SENT[way], len(whole))
        body = {'bad': b'!' * len(data), 'short': data[:100], 'short-bad': b'!' * 100, 'endless': b'?' * 9999}
        return Answer(self.clock, 200, body.get(way, data), SENT[way],
                      None if way in ('open', 'endless') else len(data))


def site_model(way, part, data):
    if way == 'refuse' or (way in RANGES and len(part) >= len(data)):
        return bool(part), part
    if way in RAISED:
        return False, part
    if way in DROPS:
        got = part + DROPS[way](data)[len(part):][:250]
        return len(got) == len(data), got
    ends = {'short': data[:100], 'slow': data[:100], 'short-bad': b'!' * 100, 'endless': b'?' * 2048}
    if way in ends:
        return False, ends[way]
    return True, b'!' * len(data) if way == 'bad' else part + data[len(part):] if way == 'range' else data


def mirror_model(ways, part, data, maker, sent):
    asked = []
    for url, way in ways:
        again = True
        while again:
            asked.append((url, len(part), LIMITS['mirror_timeout']))
            done, got = site_model(way, part, data)
            if done and got == data:
                return asked, 'mirror', got
            again, part = done and len(part) > 0, b'' if done else got
    kept = len(part) > 0
    while True:
        asked.append((maker, len(part), LIMITS['timeout']))
        done, part = site_model(sent, part, data)
        if done and (part == data or not kept):
            return asked, 'maker' if part == data else 'wrong', part
        kept, part = kept and not done, b'' if done else part


def mirror_lists(draw, where, number, kinds):
    names = ['https://m%d/zig' % at for at in range(next(draw) % 5)]
    state, sent = ('none', 'young', 'old', 'stuck')[number % 4], pick(draw, ('list', 'list', 'error', 'page'))
    kept = ['https://k%d' % at for at in range(1 + next(draw) % 3)] if state in ('young', 'old') else []
    if kept:
        (where / 'zig-mirrors.txt').write_text('\n'.join(kept) + '\n', encoding='ascii')
        os.utime(where / 'zig-mirrors.txt', (NOW - (100 if state == 'young' else 90000),) * 2)
    if state == 'stuck':
        (where / 'zig-mirrors.txt').mkdir()
        kinds |= {'list-stuck'} if sent == 'list' and names else set()
    page = ''.join(name + '\n' for name in names) + 'https://m\u00e9\n' if sent == 'list' else '<html> no list </html>'
    asks = state != 'young'
    used = names if asks and state != 'stuck' and sent == 'list' and names else kept
    kinds |= {'list-' + state} if state != 'stuck' else set()
    kinds |= {'list-bad'} if state == 'old' and used is kept else set()
    kinds |= {'list-odd'} if used is names else set()
    return used, asks, 'error' if sent == 'error' else page.encode('utf-8')


def net_called(space, net, call):
    kept = {key: space[key] for key in ('urllib', 'time', 'random')}
    space['urllib'] = types.SimpleNamespace(error=urllib.error, request=types.SimpleNamespace(
        Request=kept['urllib'].request.Request, urlopen=net.urlopen))
    space['time'] = types.SimpleNamespace(monotonic=lambda: net.clock[0], time=lambda: NOW)
    space['random'] = types.SimpleNamespace(sample=lambda items, count: items[::-1][:count])
    try:
        return called(space['shared_archive'], *call)
    finally:
        space.update(kept)


def mirror_kinds(ways, asked, end, used):
    urls = [url for url, _, _ in asked]
    kinds = {'way-' + way for url, way in ways if url in urls} | {{'maker': 'fallback'}.get(end, end)}
    kinds |= {'order'} if len(used) > 1 else set()
    kinds |= {'resume'} if any(had for _, had, _ in asked) else set()
    kinds |= {'again'} if any(urls.count(url) > 1 for url, _ in ways) else set()
    return kinds | ({'maker-again'} if end == 'maker' and [had for url, had, _ in asked if url == urls[-1]][1:].count(0) else set())


def mirrors(space, draw, where, number):
    fresh(where)
    kinds, name, maker = set(), 'zig-%d.zip' % (next(draw) % 9), 'https://maker/'
    data = bytes(next(draw) % 256 for _ in range(300 + next(draw) % 300))
    digest = hashlib.sha256(data).hexdigest()
    used, asks, page = mirror_lists(draw, where, number, kinds)
    ways = [('%s/%s?source=zig-fetch' % (line, name), pick(draw, WAYS)) for line in reversed(used)]
    part = pick(draw, (b'', b'', data[:150], b'xyz'))
    sent = pick(draw, ('range', 'range', 'drop', 'drop-bad'))
    digests.seen(name, data, used, asks, page, ways, part, sent)
    asked, end, whole = mirror_model(ways, part, data, maker + name, sent)
    kinds |= mirror_kinds(ways, asked, end, used)
    net = Net(dict(ways, **{maker + name: sent, ZIG['mirrors']: page}), data)
    folder, fetch = fresh(where / digest), dict(LIMITS, archives=where.as_posix())
    if part:
        (folder / (name + '.part')).write_bytes(part)
    call = (maker + name, digest, folder, fetch)
    got, stop, _, _ = net_called(space, net, call + (lambda: space['mirrors_of'](ZIG, fetch, name),))
    want = ([(ZIG['mirrors'], 0, LIMITS['mirror_timeout'])] if asks else []) + asked
    wrong = said('%s is not what the maker publishes: its sha256 is %s' % (name, hashlib.sha256(whole).hexdigest()))
    right = (None, wrong) if end == 'wrong' else (folder / name, None)
    faults = [] if (got, stop) == right else ['it gives %r and the stop %r' % (got, stop)]
    faults += [] if net.asked == want else ['it asks for %r, not for %r' % (net.asked, want)]
    files = {key: value for key, value in tree_of(folder).items() if key != 'lock'}
    faults += [] if files == ({} if end == 'wrong' else {name: data}) else [
        'the folder holds %s, not only the right archive' % sorted(files)]
    if end == 'wrong':
        return faults, kinds
    again = called(space['shared_archive'], *call, lambda: 1 // 0)[1]
    return faults + ([] if again is None else ['an archive that is there asks for the mirrors: %s' % again]), kinds


class Recorded(type(Path())):
    modes = {}

    def chmod(self, mode, *, follow_symlinks=True):
        Recorded.modes[self.as_posix()] = mode
        return super().chmod(mode, follow_symlinks=follow_symlinks)


def bits_of(path):
    if os.name != 'nt':
        return os.stat(path).st_mode & 0o111
    return Recorded.modes.get(Path(path).as_posix(), 0) & 0o111


def zipped(space, draw, where, kinds):
    names = sorted({pick(draw, NAMES) for _ in range(1 + next(draw) % 4)})
    members = [('pkg/' + name, name.encode('utf-8') * (1 + next(draw) % 3), pick(draw, MODES)) for name in names]
    (where / 'a.zip').write_bytes(zip_bytes(members))
    digests.seen(members)
    out = fresh(where / 'out')
    Recorded.modes = {}
    space['Path'] = Recorded
    _, stop, _, _ = called(space['unpacked'], where / 'a.zip', out)
    space['Path'] = Path
    kinds |= {'zip-exec'} if any(mode & 0o111 for _, _, mode in members) else set()
    kinds |= {'zip-plain'} if any(not mode & 0o111 for _, _, mode in members) else set()
    faults = [] if stop is None else ['the stop is %r' % stop]
    for name, data, mode in members:
        if not (out / name).is_file() or (out / name).read_bytes() != data:
            faults.append('%s is not unpacked' % name)
        elif bits_of(out / name) != mode & 0o111:
            faults.append('%s has the execute bits %o, not %o' % (name, bits_of(out / name), mode & 0o111))
    return faults


def tar_members(draw, kinds):
    names = sorted({pick(draw, NAMES) for _ in range(1 + next(draw) % 4)})
    members = [('pkg/' + name, name.encode('utf-8'), tarfile.REGTYPE, '') for name in names]
    keep = None
    outside = next(draw) % 4 == 0
    if outside:
        link = next(draw) % 2 == 0
        kinds.add('tar-link' if link else 'tar-outside')
        members.insert(next(draw) % (len(members) + 1), ('pkg/out', b'', tarfile.SYMTYPE, '../../outside.txt')
                       if link else ('pkg/../../outside.txt', b'x', tarfile.REGTYPE, ''))
    elif next(draw) % 2:
        keep = sorted({pick(draw, ('*.txt', 'bin/*', 'lib/*', 'run')) for _ in range(1 + next(draw) % 2)})
    return members, keep, outside


def tarred(space, draw, where, kinds):
    members, keep, outside = tar_members(draw, kinds)
    archive = where / ('a.tar.gz' if next(draw) % 2 else 'a.tar')
    with tarfile.open(archive, 'w:gz' if archive.suffix == '.gz' else 'w') as packed:
        for name, data, kind, link in members:
            member = tarfile.TarInfo(name)
            member.type, member.linkname, member.size, member.mode = kind, link, len(data), 0o644
            packed.addfile(member, io.BytesIO(data))
    digests.seen(members, keep, archive.name)
    out = fresh(where / 'deep' / 'out')
    _, stop, _, _ = called(space['unpacked'], archive, out, keep)
    faults = []
    if outside:
        bad = next(name for name, _, kind, link in members if '..' in name + link)
        if not (stop and stop.startswith(said(archive.name + ': ')) and bad in stop):
            faults.append('the stop is %r, not the refusal of %s by the filter' % (stop, bad))
        if (where / 'deep' / 'outside.txt').exists():
            faults.append('outside.txt is outside the folder')
        return faults
    wanted = {name[4:]: data for name, data, _, _ in members if keep is None or any(
        fnmatch.fnmatchcase(name[4:], glob) for glob in keep)}
    kinds.add('tar-keep' if len(wanted) < len(members) else 'tar')
    got = {name[4:]: data for name, data in tree_of(out).items()}
    if stop is not None or got != wanted:
        faults.append('the stop is %r, and the folder holds %s, not %s' % (stop, sorted(got), sorted(wanted)))
    return faults


def unpack(space, draw, where, number):
    fresh(where)
    kinds = set()
    if number % 2:
        return zipped(space, draw, where, kinds), kinds
    return tarred(space, draw, where, kinds), kinds


class Ran:
    def __init__(self, stdout):
        self.stdout, self.returncode = stdout, 0


def zig_sample(draw, where, kinds, forced):
    folder = fresh(where / 'zig')
    pinned = {'a': {'sha256': 'a' * 64}, 'b': {'sha256': 'b' * 64}}
    zig = {'folder': folder.as_posix(), 'version': '0.9.%d' % (next(draw) % 3), 'archives': pinned}
    stamp = 'a' if forced else pick(draw, ('none', 'other', 'a', 'b'))
    if stamp != 'none':
        (folder / 'fetched.txt').write_text('c' * 64 if stamp == 'other' else stamp * 64, encoding='utf-8')
    place = 'one' if forced else pick(draw, ('none', 'one', 'one', 'deep'))
    name = pick(draw, ('zig', 'zig.exe'))
    binary = folder / 'zig-x' / name if place == 'one' else folder / 'zig-x' / 'bin' / name
    if place != 'none':
        binary.parent.mkdir(parents=True)
        binary.write_bytes(b'')
    said_version = zig['version'] if next(draw) % 4 and not forced else '0.0.1'
    good = stamp in ('a', 'b') and place == 'one' and said_version == zig['version']
    kinds.add('zig-found' if good else 'zig-none' if stamp == 'none' else 'zig-other' if stamp == 'other'
              else 'zig-place' if place == 'deep' else 'zig-absent' if place == 'none' else 'zig-version')
    return zig, said_version, binary.as_posix() if good else None


def llvm_sample(draw, where, kinds):
    folder = fresh(where / 'llvm')
    llvm = {'folder': folder.as_posix(), 'version': '1', 'archives': {'a': {'sha256': 'a' * 64}}}
    stamp = pick(draw, ('none', 'other', 'a', 'a'))
    if stamp != 'none':
        (folder / 'fetched.txt').write_text('c' * 64 if stamp == 'other' else 'a' * 64, encoding='utf-8')
    has = next(draw) % 4 != 0
    clang = folder / 'clang-x' / 'bin' / pick(draw, ('clang', 'clang.exe'))
    if has:
        clang.parent.mkdir(parents=True)
        clang.write_bytes(b'')
    good = stamp == 'a' and has
    kinds.add('llvm-found' if good else 'llvm-' + ('none' if stamp == 'none' else 'other' if stamp == 'other'
                                                   else 'missing'))
    return llvm, clang.parent.as_posix() if good else None


def found(space, draw, where, number):
    fresh(where)
    kinds, faults = set(), []
    zig, version, want = zig_sample(draw, where, kinds, number == 1)
    space['subprocess'] = type('Fake', (), {'run': staticmethod(lambda *a, **k: Ran(version + '\n'))})
    got, stop, _, _ = called(space['zig_found'], zig)
    space['subprocess'] = __import__('subprocess')
    if (got, stop) != (want, None):
        faults.append('zig_found gives %r and the stop %r, not %r' % (got, stop, want))
    llvm, want = llvm_sample(draw, where, kinds)
    digests.seen(zig, version, llvm, digests.files_of(where), folder=where)
    got, stop, _, _ = called(space['llvm_found'], llvm)
    if (got, stop) != (want, None):
        faults.append('llvm_found gives %r and the stop %r, not %r' % (got, stop, want))
    return faults + started(space, draw, number, kinds), kinds


STEPS = ('zig_found', 'fetch_zig', 'llvm_found', 'fetch_llvm', 'sources', 'hooked')


def started(space, draw, number, kinds):
    # What the program does, with a stand-in for each of its steps.
    llvm, there, target = number % 2, number // 2 % 2, pick(draw, (None, 'b', 'c'))
    kinds |= set() if there else {'start-llvm' if llvm else 'start-zig'}
    done, kept = [], {name: space[name] for name in ('shared', 'dependencies', *STEPS)}

    def step(name, gives=None):
        return lambda *_: done.append(name) or gives
    for name in STEPS:
        space[name] = step(name, name if there or name.startswith('fetch') else None)
    args = types.SimpleNamespace(root='root', toolchain=False, llvm=bool(llvm), target=target)
    space['shared'] = types.SimpleNamespace(
        arguments=lambda **_: args, config_of=lambda *_: {'targets': {'a': {}, 'b': {}}, 'zig': {}, 'llvm': {}},
        this_target=lambda _: 'a', variables=lambda *more: done.append('variables of ' + more[2]) or {})
    space['dependencies'] = types.SimpleNamespace(take=step('dependencies'))
    try:
        _, stop, out, _ = called(space['main'])
    finally:
        space.update(kept)
    tool = 'llvm' if llvm else 'zig'
    want = ['%s_found' % tool] + ['fetch_%s' % tool] * (not there)
    text, lost = want[-1] + '\n', not llvm and target == 'c'
    want += [] if llvm or lost else ['variables of ' + (target or 'a'), 'sources', 'dependencies', 'hooked']
    end = said('no target c; the targets: a b') if lost else None
    digests.gave((want, end))
    return [] if (done, stop, out) == (want, end, text) else ['the start does %s and stops with %r, not %s and %r' % (
        done, stop, want, end)]


RULES = {'patches': patches, 'sources': sources, 'archives': archives, 'unpack': unpack, 'found': found, 'mirrors': mirrors}
SAMPLES = {'patches': 32, 'sources': 6, 'archives': 8, 'unpack': 8, 'found': 8, 'mirrors': 12}


def checked(space, rule, seeds, work, first=False):
    reach, failed, ran, given = {}, 0, 0, []
    digests.fresh()
    for seed in seeds:
        if first and failed:
            break
        ran += 1
        draw, lines = drawn(seed), []
        for number in range(SAMPLES[rule]):
            faults, kinds = RULES[rule](space, draw, work / ('s%d' % seed) / str(number), number)
            for kind in kinds:
                reach[kind] = reach.get(kind, 0) + 1
            lines += ['sample %d: %s' % (number, fault) for fault in faults]
            if first and faults:
                break
        given.append(digests.taken(work))
        failed += 1 if lines else 0
        for line in lines:
            print(('seed %d: the %s: %s' % (seed, rule, line)).encode('ascii', 'backslashreplace').decode())
    print(digests.line_of(given))
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))
    print('the %s: %d seeds, %d fail' % (rule, ran, failed))


def remembered(path, make):
    try:
        return path.read_text(encoding='utf-8')
    except OSError:
        text = make()
    part = path.with_name('%s.%d.part' % (path.name, os.getpid()))
    part.write_text(text, encoding='utf-8')
    try:
        os.replace(part, path)
    except OSError:
        part.unlink()
    return text


def space_of(text, tools):
    space = {'__name__': 'fetch'}
    exec(compile(text, str(tools / 'fetch.py'), 'exec'), space)
    space['archive_folder'] = lambda fetch: Path(fetch['archives'])
    return space


def ran(text, tools, rule, seeds, work, first):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        checked(space_of(text, tools), rule, seeds, fresh(work / rule), first)
    return out.getvalue()


def main():
    root, seeds_file, work, rule = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]).resolve(), sys.argv[4]
    seeds = [int(one) for one in seeds_file.read_text(encoding='utf-8').split()]
    tools = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools))
    __import__('shared')
    source, memo = (tools / 'fetch.py').read_text(encoding='utf-8'), {}
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        if mode in CUTS:
            old, new = CUTS[mode]
            if text.count(old) != 1:
                print('the cut %s finds no text of fetch.py to change' % mode)
            text = text.replace(old, new)
        if text not in memo:
            shared = mode not in CUTS and not memo and any(part.startswith('world_') for part in work.parts[-2:])
            key = hashlib.sha256((text + repr(seeds)).encode()).hexdigest()[:16]
            memo[text] = remembered(seeds_file.parent / 'store' / ('kept_%s_%s.txt' % (rule, key)), lambda: ran(
                text, tools, rule, seeds, work, False)) if shared else ran(text, tools, rule, seeds, work, mode in CUTS)
        print(memo[text], end='')
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    # The worlds of 1 case share a result in the folder of the seeds.
    guard.guarded(sys.argv[3], Path(sys.argv[2]).parent / 'store')
    main()
