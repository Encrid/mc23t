# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'shared'))

import rules
import digests
import guard

TOOL, CHECK = '.toolchain/tools/paths.py', '.toolchain/tools/check.py'
TAR = '.toolchain/tools/ci_setup.py'
CONFIG = '.toolchain/config/paths.toml'
SHAPE = '[[paths.exception]]: each exception states a list of paths, a list of texts or of keys, and why'
NO_PATH = '[[paths.exception]] %s: the text %s is no whole path of a machine: a drive or a root, a separator and a name'
NO_KEY = '[[paths.exception]] %s: the key %s is no key of a table: <table>.<key>'
FAULT = '%s:%d: a path of a machine: %s'
IDLE = '[[paths.exception]] %s: the %s %s excuses nothing'
C, B, S = chr(58), chr(92), chr(47)
NAMES = ('Work', 'notes', 'x1', 'Sdk', 'a.b', 'one-two', '~kept', '_low')
FILES = ('docs/a.md', 'docs/b.md', 'docs/sub/a.md', 'docs/c.toml', 'docs/sub/d.toml')
PATTERNS = {'docs/a.md': (0,), 'docs/*.md': (0, 1), 'docs/*/a.md': (2,), 'docs/*.toml': (3,), 'docs/sub/d.toml': (4,),
            'docs/*/*': (2, 4), 'docs/?.*': (0, 1, 3), 'docs/C.toml': (), '*.md': ()}
PLAIN = ('Read', 'https:##example.org#a/home#x', 'http:##[::1]/home#y', 'http:##ab:/home#z', '~#notes', '%d:@n', '(?i:@w+)',
         '%(n)s:@n', 'home#case', 'D#Work', 'c#Users#x', 'A:@n,', 'ab:#x', '9:#x', '_:#x', '%c:#x', 'D:', 'D:#', 'D:@@n,',
         '#home#', '#homes#x', '#c#other#x', 'a#home#x', '${H}#home#x', '$H#root#x', '@@s@share', '@@server@s', 'a@@server@share', '@@9a@share')
KEYS = ('engine.path', 'engine.sdks', 'other.path')
CUTS = {'no-lower': (TOOL, "[A-Za-z]:(?:/", "[A-Z]:(?:/"),
        'no-flag': (TOOL, "FLAGS = '(?<=-[IL])|(?<=-isystem)|(?<=-iquote)|(?<=-idirafter)|'", "FLAGS = ''"),
        'short-flags': (TOOL, '(?<=-isystem)|(?<=-iquote)|(?<=-idirafter)|', ''),
        'any-before': (TOOL, '(?<![A-Za-z0-9_%])', '(?<![A-Za-z0-9_])'),
        'no-name': (TOOL, "[A-Za-z]:(?:/(?=' + NAME + r')", "[A-Za-z]:(?:/(?=' + r')"),
        'one-escape': (TOOL, r"(?:\\{4}|\\{2}|\\)(?=' + NAME + '{2}))'", r"(?:\\)(?=' + NAME + '{2}))'"),
        'no-var': (TOOL, 'root|var/folders|', 'root|'),
        'any-home': (TOOL, r'(?<![A-Za-z0-9_.~#\]:}])/(?:home', '/(?:home'),
        'any-variable': (TOOL, r'~#\]:}])/(?:home', r'~#\]:])/(?:home'),
        'no-bash': (TOOL, '(DRIVE, ROOTS, BASH, SHARE)', '(DRIVE, ROOTS, SHARE)'),
        'no-wsl': (TOOL, r'wsl\$|wsl\.localhost|', ''),
        'no-share': (TOOL, '(DRIVE, ROOTS, BASH, SHARE)', '(DRIVE, ROOTS, BASH)'),
        'reads-bytes': (TOOL, "    if b'\\0' in data:\n        return []\n", ''),
        'within': (TOOL, 'if text.startswith(one, at)]', 'if one in text]'),
        'any-depth': (TOOL, 'return len(parts) == len(wanted) and all(', 'return fnmatch.fnmatchcase(path, pattern) or all('),
        'any-case': (TOOL, 'fnmatch.fnmatchcase(part, one)', 'fnmatch.fnmatchcase(part.lower(), one.lower())'),
        'any-file': (TOOL, "if path.endswith('.toml') and line in", 'if line in'),
        'any-line': (TOOL, "path.endswith('.toml') and line in key_lines(text, one)", "path.endswith('.toml')"),
        'one-line': (TOOL, "        depth += sum(code.count(one) for one in '[{')", "        depth += 0 * sum(code.count(one) for one in '[{')"),
        'text-counts': (TOOL, "QUOTED.sub('', bare).split('#', 1)[0]", "bare.split('#', 1)[0]"),
        'comment-counts': (TOOL, "QUOTED.sub('', bare).split('#', 1)[0]", "QUOTED.sub('', bare)"),
        'no-idle': (TOOL, "if (pattern, allowed) not in exception['used']]", 'if False]'),
        'no-list': (TOOL, "if not listed_texts(exception.get('paths')) or", 'if'),
        'both-kinds': (TOOL, 'len(kinds) != 1', 'not kinds'),
        'no-why': (TOOL, "                or not exception.get('why'):", ':'),
        'empty-list': (TOOL, 'isinstance(value, list) and value and all', 'isinstance(value, list) and all'),
        'any-text': (TOOL, '            if not whole(text):', '            if False:'),
        'short-text': (TOOL, " and re.match(r'\\\\*' + NAME, text[found.end():]) is not None", ''),
        'no-wsl-text': (TOOL, "re.match(r'\\\\*' + NAME, ", 're.match(NAME, '),
        'any-key': (TOOL, '            if not KEY.fullmatch(key):', '            if False:'),
        'no-tests': (TOOL, "ours(root, ('.toolchain/tests/',))", 'ours(root)'),
        'toolchain-idle': (TOOL, 'if not place_of(one).startswith(TOOLCHAIN)', 'if True'),
        'no-toolchain': (TOOL, "or any(fits(path, pattern) for path in paths for pattern in one['paths'])", ''),
        'not-in-check': (CHECK, "'copied', 'paths', ", "'copied', ")}
rules.CUTS = CUTS


def plain(draw, reached):
    text = rules.pick(draw, PLAIN)
    reached.append('no path %s' % text)
    return text.replace('#', S).replace('@', B)


def machine(draw, reached, kind=None):
    kind = next(draw) % 5 if kind is None else kind
    name = rules.pick(draw, NAMES)
    if kind == 0:
        flag, drive = rules.pick(draw, ('', '', '-I', '-L', '-isystem', '-iquote', '-idirafter')), rules.pick(draw, 'CDZcdz') + C
        mark = rules.pick(draw, (S, B, B * 2, B * 4))
        reached += ['a drive and %d of %s' % (len(mark), 'slash' if mark == S else 'backslash')]
        reached += ['a drive after a flag'] * bool(flag) + ['a drive after a long flag'] * (len(flag) > 2)
        reached += ['a low drive'] * drive.islower()
        return flag + drive + mark + name, drive + mark, len(flag)
    if kind == 1:
        top = rules.pick(draw, ('home', 'Users', 'root', 'var/folders', 'mnt/c', 'mnt/z'))
        reached.append('the root %s' % top)
        return S + top + S + name, S + top + S, 0
    if kind == 2:
        top = rules.pick(draw, ('Users', 'Windows', 'Program Files', 'Work', 'Projects'))
        reached.append('the Git Bash folder %s' % top)
        return S + 'c' + S + top + S + name, S + 'c' + S + top + S, 0
    lead = rules.pick(draw, (B * 2, B * 4))
    if kind == 3:
        host, mark = rules.pick(draw, ('server', 'host-2', 'Nas')), rules.pick(draw, (B, B * 2))
        reached.append('a share after %d' % len(lead))
        return lead + host + mark + name, lead + host + mark, 0
    host = rules.pick(draw, ('wsl$', 'wsl.localhost'))
    reached.append('a share of %s' % host)
    return lead + host + B + 'Ubuntu', lead + host, 0


def words_of(draw, number, reached, found):
    words = []
    for _ in range(1 + next(draw) % 5):
        if next(draw) % 3:
            words.append(plain(draw, reached))
            continue
        text, shown, lead = machine(draw, reached)
        words.append(text)
        found.append({'line': number, 'shown': shown, 'text': text[lead:], 'key': None})
    return ' '.join(words)


def prose_file(draw, reached):
    found = []
    lines = [words_of(draw, number, reached, found) + ' .' for number in range(1, 2 + next(draw) % 4)]
    if next(draw) % 2:
        reached.append('a key in a file that is no TOML')
        text, shown, lead = machine(draw, reached, 1)
        lines += ['[engine]', 'path = %s' % quoted(text)]
        found.append({'line': len(lines), 'shown': shown, 'text': text[lead:], 'key': None})
    return '\n'.join(lines) + '\n', found


def quoted(text):
    return "'%s'" % text


def toml_file(draw, reached):
    lines, found = ['# A file.'], []

    def put(line, key=None, held=None):
        lines.append(line)
        if held:
            found.append({'line': len(lines), 'shown': held[1], 'text': held[0][held[2]:], 'key': key})

    for key in ('path',) * (next(draw) % 2):
        held = machine(draw, reached, 1)
        put('%s = %s' % (key, quoted(held[0])), key, held)
    for table in ('engine', 'other'):
        put('[%s]%s' % (table, rules.pick(draw, ('', ' # The table.'))))
        held = machine(draw, reached, next(draw) % 3)
        odd = rules.pick(draw, ('', '[1', '{', '# x'))
        reached.append('a text with "%s"' % odd)
        put('path = %s' % quoted(held[0] + odd), table + '.path', held)
        held = machine(draw, reached, next(draw) % 3)
        put('root = %s' % quoted(held[0]), table + '.root', held)
        note = rules.pick(draw, ('', ' # [ a note', ' # ] a note'))
        reached.append('a list with the note "%s"' % note)
        put('sdks = [' + note)
        for _ in range(next(draw) % 3):
            held = machine(draw, reached, next(draw) % 3)
            put('    %s,' % quoted(held[0]), table + '.sdks', held)
        put(']')
        held = machine(draw, reached, 1)
        put('last = { at = %s }' % quoted(held[0]), table + '.last', held)
    return '\n'.join(lines) + '\n', found


def escaped(text):
    return '"%s"' % ''.join(c if c.isalnum() else B + 'u%04X' % ord(c) for c in text)


def stated(entry):
    lines = ['[[paths.exception]]']
    for key, value in entry.items():
        lines.append('%s = %s' % (key, escaped(value) if isinstance(value, str)
                                  else '[%s]' % ', '.join(escaped(one) if isinstance(one, str) else str(one)
                                                          for one in value)))
    return '\n'.join(lines) + '\n'


def entries(draw, held, reached):
    texts = [one['text'] for found in held.values() for one in found if one['text'][len(one['shown']):]]
    made = []
    for _ in range(next(draw) % 4):
        entry = {'paths': sorted({rules.pick(draw, sorted(PATTERNS)) for _ in range(1 + next(draw) % 2)})}
        if next(draw) % 2:
            entry['keys'] = sorted({rules.pick(draw, KEYS) for _ in range(1 + next(draw) % 2)})
        else:
            entry['texts'] = sorted({rules.pick(draw, texts + ['Z' + C + S + 'gone']) for _ in range(1 + next(draw) % 3)})
        made.append(dict(entry, why='A case.'))
    return made


def refused(draw, number, reached):
    good = {'paths': ['docs/a.md'], 'texts': ['D' + C + '/Work'], 'why': 'A case.'}
    keyed = {'paths': ['docs/a.md'], 'keys': ['engine.path'], 'why': 'A case.'}
    short = rules.pick(draw, ('D' + C, 'D' + C + S, '', S + 'home' + S, 'Work', B * 2 + 'wsl$' + B))
    key = rules.pick(draw, ('path', 'engine.', '', 'engine path', '.path'))
    shapes = {'no paths': (dict(good, paths=[]), SHAPE), 'paths that are a text': (dict(good, paths='docs/a.md'), SHAPE),
              'a path that is a number': (dict(good, paths=[3]), SHAPE), 'an empty list': (dict(good, texts=[]), SHAPE),
              'both kinds': (dict(good, keys=['engine.path']), SHAPE), 'no why': (dict(good, why=''), SHAPE),
              'no kind': ({'paths': ['docs/a.md'], 'why': 'A case.'}, SHAPE), 'an empty list of keys': (dict(keyed, keys=[]), SHAPE),
              'a short text': (dict(good, texts=[short]), NO_PATH % ('docs/a.md', short)),
              'a share alone': (dict(good, texts=[B * 2 + 'wsl$']), NO_PATH % ('docs/a.md', B * 2 + 'wsl$')),
              'a key of no table': (dict(keyed, keys=[key]), NO_KEY % ('docs/a.md', key))}
    name = sorted(shapes)[number % len(shapes)]
    reached.append('refused: ' + name)
    return shapes[name]


def excuse(entry, path, one):
    for pattern in entry['paths']:
        if FILES.index(path) not in PATTERNS[pattern]:
            continue
        for text in entry.get('texts', []):
            if one['text'].startswith(text):
                return pattern, text
        if one['key'] in entry.get('keys', []):
            return pattern, one['key']
    return None


def wanted(held, made, reached):
    faults, used = [], set()
    for path, found in held.items():
        for one in found:
            by = next(((k, excuse(entry, path, one)) for k, entry in enumerate(made) if excuse(entry, path, one)), None)
            if by:
                used.add(by)
                reached.append('excused by a %s' % ('key' if 'keys' in made[by[0]] else 'text'))
            else:
                faults.append((path, one['line'], 'a path of a machine: ' + one['shown']))
    lines = ['%s:%d: %s' % fault for fault in sorted(faults)]
    for k, entry in enumerate(made):
        for kind in ('texts', 'keys'):
            idle = [(pattern, one) for pattern in entry['paths'] for one in entry.get(kind, [])
                    if (k, (pattern, one)) not in used]
            reached += ['an idle %s' % kind[:-1]] * bool(idle)
            lines += [IDLE % (pattern, kind[:-1], one) for pattern, one in idle]
    return lines


def project(draw, number):
    files, held, reached = {}, {}, []
    for path in FILES:
        if next(draw) % 4 == 0:
            continue
        text, held[path] = (toml_file if path.endswith('.toml') else prose_file)(draw, reached)
        files[path] = text.replace('\n', '\r\n') if next(draw) % 4 == 0 else text
    if next(draw) % 3 == 0:
        reached.append('a file with the byte 0')
        files['docs/b.bin'] = 'D' + C + '/Work\0'
    if next(draw) % 3 == 0:
        reached.append('a file of the tests')
        files['tests/x.md'] = S + 'home/x\n'
    if next(draw) % 3 == 0:
        reached.append('a file of an exception of the toolchain')
        files[TAR] = "TAR = '%sc%sWindows/System32/tar.exe'\n" % (S, S)
    made = entries(draw, held, reached)
    if next(draw) % 4 == 0:
        made.append({'paths': ['docs/*.toml'], 'keys': [rules.pick(draw, KEYS)], 'why': 'A case.'})
        made.append({'paths': ['docs/*.md'], 'keys': ['engine.path'], 'why': 'A case.'})
        made.append({'paths': ['docs/C.toml'], 'keys': ['engine.path'], 'why': 'A case.'})
    stop = None
    if number % 2:
        entry, stop = refused(draw, number // 2, reached)
        made.append(entry)
    files[CONFIG] = '# The exceptions.\n' + ''.join(stated(entry) for entry in made)
    if stop:
        return files, ('stops', stop, []), reached
    held = dict(held, **{'tests/x.md': None}) if 'tests/x.md' in files else held
    tests = [FAULT % ('tests/x.md', 1, S + 'home' + S)] if held.pop('tests/x.md', 0) is None else []
    lines = wanted(held, made, reached)
    at = sum(line.split(':')[0] < 'tests' and not line.startswith('[') for line in lines)
    lines[at:at] = tests
    reached += ['no fault'] * (not lines)
    if lines:
        return files, ('stops', '1', lines + ['faults: %d' % len(lines)]), reached
    return files, ('gives', 'None', ['no fault in %d files' % len(files)]), reached


def judged(tool, root, want):
    sys.modules['shared'].repository = lambda root: False
    out, sys.argv = io.StringIO(), ['paths.py', '--root', str(root)]
    with contextlib.redirect_stdout(out):
        verdict, said = rules.stopped(tool.main)
    got = (verdict, str(said), out.getvalue().splitlines())
    if got == want:
        return []
    more = [line for line in got[2] if line not in want[2]], [line for line in want[2] if line not in got[2]]
    return ['%s %s in %s: more %r, less %r' % (*got[:2], root.name, *more)]


def run_mode(tool, check, made):
    reach, failed = {}, 0
    for seed, projects in made:
        digests.at(seed)
        found = [line for root, one in projects for line in judged(tool, root, one[1])]
        found += ['check runs paths.py %d times' % check.TOOLS.count('paths')] * (check.TOOLS.count('paths') != 1)
        for line in found[:3]:
            print('seed %d: %s' % (seed, line))
        failed += bool(found)
        for _, one in projects:
            rules.counted(reach, one[2])
    print(digests.by_seed([one[0] for one in made], [(seed, one) for seed, projects in made for _, one in projects]))
    for name in sorted(reach):
        print('the reach of %s: %d' % (name, reach[name]))
    print('the paths of a machine: %d seeds, %d fail' % (len(made), failed))


def main():
    root, work = Path(sys.argv[1]), Path(sys.argv[3])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, told, made = rules.Tools(root / '.toolchain' / 'tools'), {}, []
    sys.meta_path.insert(0, finder)
    for seed in seeds:
        draw, projects = rules.drawn(seed), []
        for number in range(24):
            one = project(draw, number)
            projects.append((rules.written(work / ('%d-%d' % (seed, number)), one[0]), one))
        made.append((seed, projects))
    for number, line in enumerate(sys.stdin, 1):
        mode, out = line.strip(), io.StringIO()
        print('row %d:' % number)
        if mode not in told:
            rules.loaded(root, finder, mode)
            tools = [__import__(name) for name in ('paths', 'check')]
            with contextlib.redirect_stdout(out):
                run_mode(*tools, made)
            told[mode] = out.getvalue()
        print('%srow %d done' % (told[mode], number), flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
