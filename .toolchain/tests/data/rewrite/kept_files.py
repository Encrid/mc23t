# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import errno
import io
import json
import subprocess
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'shared'))

import rules
import digests
import guard

REWRITE, SCAN = '.toolchain/tools/rewrite.py', '.toolchain/tools/scan.py'
SAID = ('src/a.c:3:1: error: no type', 'error: FileNotFound', 'lib/a.h:9:2: error: FileNotFound', 'src/a.c:4:2: note: here',
        'src/b.c:1:7: error: no name', 'zig: a warning', '')
WORDS = ('NDEBUG', 'UNICODE', '_WIN32', 'a1', 'x', 'NOMINMAX', 'Z_9')
FAILS = ('no failure', 'no failure', 'the folder refuses', 'the disk is full', 'the rename fails')
NAMES_CUT = "    if kept.is_file():\n        with contextlib.suppress(%s):\n            return kept.read_bytes()"
CUTS = {'no-bad': (REWRITE, '        top.replace(bad)\n', ''),
        'no-status': (REWRITE, 'status(done.returncode), size', 'status(0), size'),
        'no-size': (REWRITE, "top.with_suffix('.bad'), top.stat().st_size", "top.with_suffix('.bad'), 0"),
        'every-line': (REWRITE, 'said[-5:]', 'said'),
        'no-json': (REWRITE, '    except ValueError:\n        bad', '    except KeyError:\n        bad'),
        'no-unlink': (REWRITE, '        top.unlink(missing_ok=True)', '        pass'),
        'every-error': (REWRITE, "if ' error: ' in line and not line.endswith('FileNotFound')]", "if ' error: ' in line]"),
        'no-error': (REWRITE, '        if errors:\n', '        if False:\n'),
        'no-memory': (REWRITE, "    except MemoryError:\n        die('the tree", "    except KeyError:\n        die('the tree"),
        'no-guard': (SCAN, '    except OSError:\n        if part:', '    except KeyError:\n        if part:'),
        'rename-only': (SCAN, '    except OSError:\n        if part:', '    except PermissionError:\n        if part:'),
        'part-stays': (SCAN, '                os.unlink(part)', '                pass'),
        'no-rename': (SCAN, 'os.replace(part, kept)', 'os.unlink(part)'),
        'no-read': (SCAN, NAMES_CUT % 'OSError', '    if False:\n        pass'),
        'read-stops': (SCAN, NAMES_CUT % 'OSError', NAMES_CUT % 'KeyError'),
        'old-stays': (SCAN, '                old.unlink()', '                pass'),
        'new-goes': (SCAN, '        if old != kept:', '        if True:'),
        'old-stops': (SCAN, 'suppress(OSError):\n                old', 'suppress(KeyError):\n                old'),
        'no-libc': (SCAN, "(lib / 'include', lib / 'libc' / 'include')", "(lib / 'include',)")}
rules.CUTS = CUTS


def tree_of(draw):
    count = next(draw) % 4
    nodes = ['{"id":"0x%d","kind":"VarDecl","loc":{"offset":1,"file":"/r/src/a.c","line":%d,"col":1,"tokLen":1},'
             '"range":{"begin":{},"end":{}},"name":"v%d"}' % (at + 2, at + 1, at) for at in range(count)]
    text = '{"id":"0x1","kind":"TranslationUnitDecl","loc":{},"range":{"begin":{},"end":{}},"inner":[\n%s\n]}\n' \
        % ',\n'.join(nodes)
    kind = rules.pick(draw, ('whole', 'whole', 'cut', 'empty', 'no tree'))
    text = {'whole': text, 'cut': text[:next(draw) % text.rindex(']')], 'empty': '',
            'no tree': 'zig: %d\n' % (next(draw) % 99)}[kind]
    return kind if text else 'empty', count, text


def dump(draw):
    kind, count, text = tree_of(draw)
    calm = next(draw) % 3
    lines = [rules.pick(draw, SAID[1:4] + SAID[5:] if calm else SAID) for _ in range(next(draw) % 9)]
    memory = next(draw) % 6 == 0
    return {'kind': kind, 'count': count, 'text': text, 'lines': lines, 'memory': memory,
            'code': rules.pick(draw, (0, 1, 3, 139, 3221225477)), 'source': 'src/%s.c' % rules.pick(draw, 'abc')}


def verdict_of(one, bad):
    errors = [line for line in one['lines'] if line.startswith('src/') and 'error' in line]
    if errors:
        return 'an error', ('stops', 'the tree of %s cannot be read:\n%s' % (one['source'], '\n'.join(errors)))
    if one['memory']:
        return 'no memory', ('stops', 'the tree of %s needs more memory than this machine has free' % one['source'])
    if one['kind'] == 'whole':
        return 'a tree', ('gives', one['count'])
    code = one['code']
    return 'no JSON', ('stops', 'the tree of %s is not JSON: zig ended with %d (0x%08X) and wrote %d bytes, kept in %s. '
                                'Its last lines:\n%s' % (one['source'], code, code, len(one['text']), bad,
                                                         '\n'.join('\n'.join(one['lines']).splitlines()[-5:])))


def dumped(tools, base, one):
    rewrite, work = tools['rewrite'], base / 'work' / 'a'
    command = ['zig', 'cc', '-o', 'work/a/tree.dump', one['source']]

    def run(argv, cwd, stdout, stderr):
        stdout.write(one['text'].encode())
        good = argv == command and cwd == base and stderr == subprocess.PIPE
        return types.SimpleNamespace(returncode=one['code'] if good else -1, stderr='\n'.join(one['lines']).encode())

    def refused(*given):
        raise MemoryError

    rewrite.subprocess = types.SimpleNamespace(run=run, PIPE=subprocess.PIPE)
    rewrite.parsed = refused if one['memory'] else rewrite.parsed
    got = rules.stopped(lambda: len(rewrite.dumped(command, base)['inner']))
    left = {path.name: path.read_bytes() for path in work.iterdir()}
    bad = next(((work / name).as_posix() for name in left if name.endswith('.bad')), 'no file')
    kind, want = verdict_of(one, bad)
    must = [one['text'].encode()] if kind == 'no JSON' else []
    return kind, ['%s, not %s' % (got, want)] * (got != want) \
        + ['the folder holds %s after %s' % (sorted(left.items()), kind)] * (list(left.values()) != must)


def headers(draw):
    words, files = set(), {}
    for number in range(1 + next(draw) % 4):
        mine = [rules.pick(draw, WORDS) + str(next(draw) % 9) for _ in range(next(draw) % 4)]
        top = rules.pick(draw, ('include', 'include/sys', 'libc/include/x'))
        files['lib/%s/h%d.h' % (top, number)] = '#if %s > 12\n' % ' + '.join(mine or ['3'])
        words |= {'if', *mine}
    files['lib/std/%s.zig' % rules.pick(draw, 'abc')] = 'OUTSIDE'
    old = ['mc23t-names-%s.txt' % name for name in ('0' * 16, 'f' * 16) if next(draw) % 2]
    return {'files': dict(files, **dict.fromkeys(old, 'old'), **{'other.txt': 'other'}), 'words': sorted(words),
            'old': old, 'kept': rules.pick(draw, ('none', 'none', 'read', 'held', 'gone')),
            'fails': rules.pick(draw, FAILS), 'held': old[0] if old and next(draw) % 3 == 0 else None}


class Full:
    def __init__(self, out):
        self.out, self.name = out, out.name

    def __enter__(self):
        return self

    def __exit__(self, *failed):
        self.out.close()

    def write(self, data):
        self.out.write(data[:3])
        raise OSError(errno.ENOSPC, 'No space left on device')


def patched(scan, one, kept):
    def opened(*given, **named):
        if one['fails'] == 'the folder refuses':
            raise OSError(errno.EROFS, 'Read-only file system')
        out = tempfile.NamedTemporaryFile(*given, **named)
        return Full(out) if one['fails'] == 'the disk is full' else out

    def replace(old, new):
        if one['fails'] == 'the rename fails':
            raise PermissionError(errno.EACCES, 'Access is denied')
        return Path(old).replace(new)

    real = {'read_bytes': Path.read_bytes, 'unlink': Path.unlink}

    def read_bytes(path):
        if path == kept and one['kept'] != 'read':
            raise {'held': PermissionError, 'gone': FileNotFoundError}[one['kept']](13, 'the names')
        return real['read_bytes'](path)

    def unlink(path, *given):
        if path.name == one['held']:
            raise PermissionError(errno.EACCES, 'Access is denied')
        return real['unlink'](path, *given)

    scan.tempfile = types.SimpleNamespace(NamedTemporaryFile=opened)
    scan.os = types.SimpleNamespace(replace=replace, unlink=lambda path: real['unlink'](Path(path)))
    return rules.StandIn({'read_bytes': read_bytes, 'unlink': unlink})


def named(tools, base, one):
    scan = tools['scan']
    kept, own = base / ('mc23t-names-%s.txt' % scan.OWN.hex()[:16]), b'\nMINE\n'
    rules.written(base, one['files'])
    if one['kept'] != 'none':
        kept.write_bytes(own)
    files = {path.name: path.read_bytes() for path in base.iterdir() if path.is_file()}
    with patched(scan, one, kept):
        got = rules.stopped(scan.names_kept, base / 'lib')
    names = b'\n' + b'\n'.join(sorted(word.encode() for word in one['words'])) + b'\n'
    want = own if one['kept'] == 'read' else names
    if one['kept'] != 'read' and one['fails'] == 'no failure':
        files = {name: text for name, text in files.items() if name not in one['old'] or name == one['held']}
        files[kept.name] = names
    left = {path.name: path.read_bytes() for path in base.iterdir() if path.is_file()}
    kind = 'the kept names' if one['kept'] == 'read' else one['fails']
    return kind, ['%s, not %s' % (got, want)] * (got != ('gives', want)) \
        + ['the folder holds %s, not %s, with %s' % (sorted(left), sorted(files), kind)] * (left != files)


def reach_of(rule, one):
    if rule == 'trees':
        return ['the output %s' % one['kind']]
    return ['names that are %s' % one['kept']] + ['old names'] * bool(one['old']) + ['old names in use'] * bool(one['held'])


def run_mode(tools, rule, made, work):
    reach, failed = {}, 0
    parsed = tools['rewrite'].parsed
    for seed, inputs in made:
        digests.at(seed)
        found = []
        for number, one in enumerate(inputs):
            base = work / ('%d-%d' % (seed, number))
            base.mkdir(parents=True)
            tools['rewrite'].parsed = parsed
            kind, faults = (dumped if rule == 'trees' else named)(tools, base, one)
            found += faults
            rules.counted(reach, [kind] + reach_of(rule, one))
        for line in found[:3]:
            print('seed %d: %s' % (seed, line))
        failed += bool(found)
    print(digests.by_seed([seed for seed, _ in made], made, work))
    for name in sorted(reach):
        print('the reach of %s: %d' % (name, reach[name]))
    print('the kept %s: %d seeds, %d fail' % (rule, len(made), failed))


def main():
    root, work, rule = Path(sys.argv[1]), Path(sys.argv[3]).resolve(), sys.argv[4]
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, told, made = rules.Tools(root / '.toolchain' / 'tools'), {}, []
    sys.meta_path.insert(0, finder)
    for seed in seeds:
        draw = rules.drawn(seed)
        made.append((seed, [(dump if rule == 'trees' else headers)(draw) for _ in range(40)]))
    for number, line in enumerate(sys.stdin, 1):
        mode, out = line.strip(), io.StringIO()
        print('row %d:' % number)
        if mode not in told:
            rules.loaded(root, finder, mode)
            tools = {name: __import__(name) for name in ('rewrite', 'scan')}
            with contextlib.redirect_stdout(out):
                run_mode(tools, rule, made, work / mode)
            told[mode] = out.getvalue()
        print('%srow %d done' % (told[mode], number), flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
