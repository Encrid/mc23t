# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import functools
import importlib.abc
import importlib.util
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
CO = '.toolchain/tools/content.py'
SH = '.toolchain/tools/shared.py'
CUTS = {'no-ascii': (CO, "    found = [] if unicode else [(n, 'a character that is not ASCII')",
                     "    found = [] and [(n, 'a character that is not ASCII')"),
        'no-unicode-flag': (CO, '    found = [] if unicode else [(n,', '    found = [(n,'),
        'no-notice': (CO, "    found = [] if start else [(1, 'the file does not start with the legal notice')]",
                      '    found = []'),
        'no-zig': (CO, "    if path.endswith('.zig') and not re.compile", '    if False and not re.compile'),
        'no-crlf': (CO, "text = data.decode('utf-8', 'replace').replace('\\r\\n', '\\n')",
                    "text = data.decode('utf-8', 'replace')"),
        'one-holder': (SH, "pattern += '(?:%s\\n)+' % text if '<holder>' in line", "pattern += '(?:%s\\n)' % text if "
                       "'<holder>' in line"),
        'fixed-holder': (SH, ".replace('<holder>', r'[^\\n]+')", ".replace('<holder>', 'Enkrid')"),
        'no-comment': (CO, 'if token.type == tokenize.COMMENT and token.start[0] > last]', 'if False]'),
        'no-string': (CO, 'and isinstance(node.value.value, str)]', 'and False]'),
        'no-again': (CO, '                if type(child) in DEFINED and child.name in first:',
                     '                if False:'),
        'no-orelse': (CO, "for field in ('body', 'orelse', 'finalbody')", "for field in ('body', 'finalbody')"),
        'no-finally': (CO, "for field in ('body', 'orelse', 'finalbody')", "for field in ('body', 'orelse')"),
        'shared-first': (CO, "    for node in ast.walk(tree):\n        for body in (getattr(node, field, None) "
                         "for field in ('body', 'orelse', 'finalbody')):\n            first = {}\n",
                         "    for node in ast.walk(tree):\n        first = {}\n        for body in (getattr(node, "
                         "field, None) for field in ('body', 'orelse', 'finalbody')):\n"),
        'no-markup': (CO, "for m in QUOTED.finditer(text) if m.group() == '#']",
                      "for m in QUOTED.finditer(text) if False]"),
        'loose-quotes': (CO, r'"(?:\\.|[^"\\\n])*"', r'"[^"\n]*"'),
        'no-triple': (CO, '"""[\\s\\S]*?"""|', ''),
        'no-md': (CO, "if '<!--' in line]", 'if False]'),
        'no-yml': (CO, "    if path.endswith(('.toml', '.yml')):", "    if path.endswith(('.toml',)):"),
        'no-bound': (CO, "r'\\b%s\\b' % re.escape(word)", "r'%s' % re.escape(word)"),
        'case-only': (CO, 'text, re.IGNORECASE)', 'text, 0)'),
        'no-new-text': (CO, '% (m.group(), new) if new else', '% (m.group(), new) if True else'),
        'no-lookbehind': (CO, r"r'(?<!\w)%s *\('", r"r'%s *\('"),
        'no-space': (CO, r"r'(?<!\w)%s *\('", r"r'(?<!\w)%s\('"),
        'no-worded': (CO, "    worded = ours(root, ('.toolchain/',))", '    worded = ours(root, ())'),
        'unworded-tests': (CO, "    worded = ours(root, ('.toolchain/',))", "    worded = ours(root, ('tests/', '.toolchain/'))"),
        'no-unicode': (CO, "    unicode = set(files(root, settings.get('check', {}).get('unicode', [])))",
                       '    unicode = set()'),
        'no-cases': (CO, '    cases = case_files(root, settings)\n', '    cases = []\n'),
        'no-outside': (CO, '        if not where.is_relative_to(root.resolve()):', '        if False:'),
        'no-list-check': (CO, "        if not path.is_file():\n            die('[check] refuse",
                          "        if False:\n            die('[check] refuse"),
        'no-blank': (CO, 'for name in path.read_text(encoding=\'utf-8\').splitlines() if name.strip()]',
                     'for name in path.read_text(encoding=\'utf-8\').splitlines()]'),
        'no-ignore': (SH, '    skipped = tuple(left_out) + ignored(root)', '    skipped = tuple(left_out)'),
        'no-tests': (SH, "def ours(root, left_out=('tests/', '.toolchain/tests/')):",
                     "def ours(root, left_out=('.toolchain/tests/',)):"),
        'no-fetched': ('.toolchain/tools/fetch.py', '        if not fetching:\n            die(',
                       '        if not fetching:\n            continue\n            die(')}
TARGETS = '[project]\ntargets = ["x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-macos", ' \
          '"x86_64-windows-gnu", "aarch64-windows-gnu"]\n'
WORD = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_')
NOTICE = 'the file does not start with the legal notice'


def drawn(seed):
    state = seed or 1
    for _ in range(8):
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def bit(draw, size):
    return (next(draw) >> 11) % size


def pick(draw, items):
    return items[bit(draw, len(items))]


class Tools(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, folder):
        self.folder, self.texts = folder, {}

    def find_spec(self, name, path, target=None):
        file = self.folder / (name + '.py')
        return importlib.util.spec_from_loader(name, self, origin=str(file)) if file.is_file() else None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        file = self.folder / (module.__name__ + '.py')
        module.__file__ = str(file)
        text = self.texts.get(file.name) or file.read_text(encoding='utf-8')
        exec(compiled(text, str(file)), module.__dict__)


@functools.cache
def compiled(text, name):
    return compile(text, name, 'exec')


def loaded(root, finder, mode):
    for name in [name for name in sys.modules if (finder.folder / (name + '.py')).is_file()]:
        del sys.modules[name]
    finder.texts = {}
    if mode in CUTS:
        where, old, new = CUTS[mode]
        text = (root / where).read_text(encoding='utf-8')
        if old not in text:
            print('the cut %s finds no text of %s to change' % (mode, where))
        finder.texts[Path(where).name] = text.replace(old, new)
    return __import__('content')


def stopped(call, *args):
    try:
        return 'gives', digests.gave(call(*args))
    except SystemExit as stop:
        text, head = str(stop.code), Path(sys.argv[0]).name + ': '
        return 'stops', digests.gave(text[len(head):] if text.startswith(head) else text)
    except Exception as error:
        return 'crashes', '%s: %s' % (type(error).__name__, error)


def once(given, key, make):
    if key not in given:
        given[key] = make()
    return given[key]


def judged(found, seed, line, kinds):
    reach, failed, faults = found
    if seed == 'forced':
        faults += [line] if line else []
        return
    if line:
        failed.add(seed)
        print('seed %d: %s' % (seed, line))
    for kind in kinds:
        reach[kind] = reach.get(kind, 0) + 1


def ascii_drawn(draw):
    lines, kinds = [], set()
    for _ in range(1 + bit(draw, 6)):
        line = pick(draw, (b'plain text', b'a = 1', b'', b'caf\xc3\xa9', b'x \xe2\x80\x94 y', b'\xff', b'tab\there'))
        lines.append(line)
    unicode = bit(draw, 3) == 0
    kinds |= {'unicode'} if unicode else set()
    kinds |= {'wide'} if any(byte >= 0x80 for line in lines for byte in line) else {'clean'}
    return b'\n'.join(lines) + pick(draw, (b'', b'\n')), unicode, kinds


def ascii_wanted(data, unicode):
    if unicode:
        return []
    return [(n, 'a character that is not ASCII') for n, line in enumerate(data.split(b'\n'), 1)
            if any(byte >= 0x80 for byte in line)]


def asciis(mods, given, seeds):
    content, found = mods[0], ({}, set(), [])
    for seed in seeds:
        digests.at(seed)
        draw = drawn(seed)
        for _ in range(8):
            data, unicode, kinds = ascii_drawn(draw)
            given['drawn'].append((seed, data, unicode))
            got = stopped(content.faults, 'docs/a.txt', data, content.notice(), unicode)
            want = ('gives', ascii_wanted(data, unicode))
            judged(found, seed, 'the ascii: %r with unicode %s gives %r, not %r' % (data, unicode, got, want)
                   if got != want else '', kinds)
    return found[0], len(found[1]), None


def notice_drawn(draw, mark):
    kind = pick(draw, ('good', 'two', 'range', 'crlf', 'other', 'none', 'year', 'blank', 'space', 'end'))
    year = {'range': '2025-2026', 'year': '26'}.get(kind, '2026')
    holders = ['Enkrid'] + (['Other One'] if kind == 'two' else [])
    holders = ['Someone'] if kind == 'other' else holders
    lines = ['%s SPDX-FileCopyrightText: %s %s' % (mark, year, holder) for holder in holders]
    lines += [mark, '%s SPDX-License-Identifier: AGPL-3.0-only' % mark]
    if kind == 'space':
        lines[0] = lines[0].replace(mark + ' ', mark, 1)
    text = '\n'.join(lines)
    text = {'none': '', 'blank': '\n' + text, 'end': text}.get(kind, text + '\n')
    text += '' if kind == 'end' else 'x = 1\n' if mark == '#' else 'const a = 1;\n'
    return (text.replace('\n', '\r\n') if kind == 'crlf' else text), kind


def notice_good(text, mark):
    lines = text.replace('\r\n', '\n').split('\n')
    count = 0
    while count < len(lines) and holder_line(lines[count], mark):
        count += 1
    rest = lines[count:count + 3]
    return count > 0 and len(rest) == 3 and rest[:2] == [mark, mark + ' SPDX-License-Identifier: AGPL-3.0-only']


def holder_line(line, mark):
    head = mark + ' SPDX-FileCopyrightText: '
    if not line.startswith(head):
        return False
    year, _, holder = line[len(head):].partition(' ')
    first, _, last = year.partition('-')
    years = [first] + ([last] if '-' in year else [])
    return holder != '' and all(len(one) == 4 and one.isdigit() for one in years)


FORCED_NOTICES = (('# SPDX-FileCopyrightText: 2026 Enkrid\n# SPDX-FileCopyrightText: 2025-2026 Other One\n#\n'
                   '# SPDX-License-Identifier: AGPL-3.0-only\nx = 1\n', '#', 'two'),
                  ('// SPDX-FileCopyrightText: 2026 Someone\r\n//\r\n// SPDX-License-Identifier: AGPL-3.0-only\r\n',
                   '//', 'crlf'),
                  ('# SPDX-FileCopyrightText: 2026 Enkrid\n#\n# SPDX-License-Identifier: AGPL-3.0-only', '#', 'end'),
                  ('x = 1\n', '#', 'none'), ('const a = 1;\n', '//', 'none'))


def notices_drawn(seed):
    draw = drawn(seed)
    for _ in range(10):
        mark = pick(draw, ('#', '#', '//'))
        yield notice_drawn(draw, mark) + (mark,)


def notices(mods, given, seeds):
    content, found = mods[0], ({}, set(), [])
    items = [(seed, one) for seed in seeds for one in notices_drawn(seed)]
    given['drawn'] = items
    for seed, (text, kind, mark) in items + [('forced', (text, kind, mark)) for text, mark, kind in FORCED_NOTICES]:
        digests.at(seed)
        path = 'a.py' if mark == '#' else 'build.zig'
        got = stopped(lambda: [fault for fault in content.faults(path, text.encode('utf-8'), content.notice(), True)
                               if fault[1] == NOTICE])
        want = ('gives', [] if notice_good(text, mark) else [(1, NOTICE)])
        line = 'the notice: %r gives %r, not %r' % (text, got, want) if got != want else ''
        judged(found, seed, line, {kind, 'zig' if mark == '//' else 'python'})
    return found[0], len(found[1]), found[2]


SNIPPETS = (('x = 1', [], None), ('x = 1  # note', [(0, 'a comment')], None), ("s = 'a # b'", [], None),
            ('"""text"""', [(0, 'a string statement')], None), ("'text'", [(0, 'a string statement')], None),
            ('def f():\n    return 1', [], ('function', 'f')), ('class A:\n    pass', [], ('class', 'A')),
            ('if x:\n    def g():\n        return 1\nelse:\n    def g():\n        return 2', [], None),
            ('if x:\n    pass\nelse:\n    def h():\n        return 1\n\n    def h():\n        return 2',
             [(6, 'the function h is defined again, first at line +3')], None),
            ('try:\n    pass\nfinally:\n    def k():\n        return 1\n\n    def k():\n        return 2',
             [(6, 'the function k is defined again, first at line +3')], None),
            ('def m():\n    """doc"""\n    return 1', [(1, 'a string statement')], ('function', 'm')))
SNIPPET_KINDS = ('clean', 'comment', 'hash', 'string', 'string', 'function', 'class', 'branches', 'orelse', 'finally',
                 'doc')


def python_drawn(draw):
    text, start, faults, first, kinds = '# SPDX-FileCopyrightText: 2026 Enkrid\n#\n# SPDX-License-Identifier: ' \
                                        'AGPL-3.0-only\n', 4, [], {}, set()
    for _ in range(2 + bit(draw, 6)):
        index = bit(draw, len(SNIPPETS))
        body, own, defined = SNIPPETS[index]
        kinds.add(SNIPPET_KINDS[index])
        faults += [(start + at, what.replace('+3', str(start + 3))) for at, what in own]
        if defined and defined[1] in first:
            faults.append((start, 'the %s %s is defined again, first at line %d' % (defined[0], defined[1],
                                                                                    first[defined[1]])))
            kinds.add('again')
        elif defined:
            first[defined[1]] = start
        text += body + '\n'
        start += body.count('\n') + 1
    return text, sorted(faults), kinds


def pythons(mods, given, seeds):
    content, found = mods[0], ({}, set(), [])
    for seed in seeds:
        digests.at(seed)
        draw = drawn(seed)
        for _ in range(8):
            text, want, kinds = python_drawn(draw)
            given['drawn'].append((seed, text))
            got = stopped(lambda: sorted(content.python(text, content.notice())))
            judged(found, seed, 'the python: %r gives %r, not %r' % (text, got, want) if got != ('gives', want)
                   else '', kinds)
    return found[0], len(found[1]), None


TOMLS = ('a = 1', 'a = 1 # c', 'b = "x # y"', "c = 'x # y'", 'd = "x\\" # y"', 'e = """x\n# y\n"""',
         "f = '''x # y'''", '# top', 'g = "a" # c # d', 'h = "" # e')
MARKS = ('plain', '<!-- c -->', 'text <!-- x', '# Heading', 'a -- b')


def hashes(text):
    found, at, line = [], 0, 1
    while at < len(text):
        for quote in ('"""', "'''"):
            if text.startswith(quote, at) and text.find(quote, at + 3) >= 0:
                end = text.find(quote, at + 3) + 3
                break
        else:
            end = basic_end(text, at)
        if end is None:
            found += [line] if text[at] == '#' else []
            end = at + 1
        line += text.count('\n', at, end)
        at = end
    return found


def basic_end(text, at):
    if text[at] == "'":
        shut = text.find("'", at + 1)
        return shut + 1 if shut >= 0 and '\n' not in text[at:shut] else None
    if text[at] != '"':
        return None
    index = at + 1
    while index < len(text) and text[index] not in '"\n':
        index += 2 if text[index] == '\\' and index + 1 < len(text) and text[index + 1] != '\n' else 1
    return index + 1 if index < len(text) and text[index] == '"' else None


def markup_drawn(draw):
    path = pick(draw, ('a.toml', '.github/workflows/ci.yml', 'docs/a.md', 'a.txt'))
    pool = MARKS if path.endswith('.md') else TOMLS
    text = '\n'.join(pick(draw, pool) for _ in range(1 + bit(draw, 5))) + '\n'
    if path.endswith(('.toml', '.yml')):
        lines = hashes(text)
    elif path.endswith('.md'):
        lines = [n for n, line in enumerate(text.split('\n'), 1) if '<!--' in line]
    else:
        lines = []
    kinds = {path.rsplit('.', 1)[-1] + ('-comment' if lines else '-clean')}
    kinds |= {'escaped'} if '\\"' in text and path.endswith('.toml') else set()
    kinds |= {'triple'} if '"""' in text and path.endswith(('.toml', '.yml')) else set()
    return path, text, [(n, 'a comment') for n in lines], kinds


def markups(mods, given, seeds):
    content, found = mods[0], ({}, set(), [])
    for seed in seeds:
        digests.at(seed)
        draw = drawn(seed)
        for _ in range(12):
            path, text, want, kinds = markup_drawn(draw)
            given['drawn'].append((seed, path, text))
            got = stopped(lambda: [one for one in content.faults(path, text.encode('utf-8'), content.notice(), True)
                                   if one[1] == 'a comment'])
            judged(found, seed, 'the markup: %s %r gives %r, not %r' % (path, text, got, want)
                   if got != ('gives', want) else '', kinds)
    return found[0], len(found[1]), None


WORDS = {'utilise': 'use', 'whilst': ''}
TOKENS = ('utilise', 'Utilise', 'UTILISE', 'utilised', 'reutilise', 'utilise_x', 'whilst', 'Whilst', 'x', 'a.utilise',
          'utilise.', '(whilst)', 'while', 'use')


def retired_wanted(text):
    found = []
    for word, new in WORDS.items():
        for at in range(len(text) - len(word) + 1):
            match = text[at:at + len(word)]
            before = text[at - 1] if at else ' '
            after = text[at + len(word)] if at + len(word) < len(text) else ' '
            if match.lower() == word and before not in WORD and after not in WORD:
                what = "'%s' is retired: write '%s'" % (match, new) if new else "'%s' is retired" % match
                found.append((text.count('\n', 0, at) + 1, what))
    return sorted(found)


def retireds(mods, given, seeds):
    content, found = mods[0], ({}, set(), [])
    for seed in seeds:
        digests.at(seed)
        draw = drawn(seed)
        for _ in range(8):
            text = ''.join(pick(draw, TOKENS) + pick(draw, (' ', ' ', '\n')) for _ in range(1 + bit(draw, 8)))
            given['drawn'].append((seed, text))
            want = retired_wanted(text)
            got = stopped(lambda: sorted(content.retired(text, WORDS)))
            kinds = {'retired' if want else 'clean'} | {'new' for _, what in want if 'write' in what}
            kinds |= {'bare' for _, what in want if 'write' not in what}
            kinds |= {'inside'} if any(one in text for one in ('utilised', 'reutilise', 'utilise_x')) else set()
            kinds |= {'case'} if any(one in text for one in ('Utilise', 'UTILISE', 'Whilst')) else set()
            judged(found, seed, 'the retired: %r gives %r, not %r' % (text, got, want) if got != ('gives', want)
                   else '', kinds)
    return found[0], len(found[1]), None


NAMED = (('wgpuA', 'list.txt'), ('b', 'x/y.txt'))
CALLS = ('wgpuA(0);', 'wgpuA (0);', 'wgpuA  (0);', 'my_wgpuA(0);', 'wgpuALater(0);', 'x.wgpuA(0);', 'wgpuA;', 'b(1);',
         'ab(1);', '(b)(1);', 'b (2);')


def calls_wanted(text):
    found = []
    for name, written in NAMED:
        for at in range(len(text)):
            if not text.startswith(name, at) or at and text[at - 1] in WORD:
                continue
            end = at + len(name)
            while end < len(text) and text[end] == ' ':
                end += 1
            if end < len(text) and text[end] == '(':
                found.append((text.count('\n', 0, at) + 1, "'%s' is refused by %s" % (name, written)))
    return sorted(found)


def calls(mods, given, seeds):
    content, found = mods[0], ({}, set(), [])
    for seed in seeds:
        digests.at(seed)
        draw = drawn(seed)
        for _ in range(8):
            text = '\n'.join(pick(draw, CALLS) for _ in range(1 + bit(draw, 5))) + '\n'
            given['drawn'].append((seed, text))
            want = calls_wanted(text)
            got = stopped(lambda: sorted(content.refused_calls(text, list(NAMED))))
            kinds = {'refused' if want else 'clean'} | ({'spaced'} if ' (' in text and want else set())
            kinds |= {'prefixed'} if 'my_' in text or 'ab(' in text or 'Later' in text else set()
            judged(found, seed, 'the calls: %r gives %r, not %r' % (text, got, want) if got != ('gives', want)
                   else '', kinds)
    return found[0], len(found[1]), None


GAPS = '\n[[source]]\nname = "gaps"\nurl = "gaps.zip"\nsha256 = "0"\ninto = "{build}/third_party/gaps"\n'
SOURCE = 'void a(void)\n{\n    wgpuA(0);\n    other (1);\n}\n'
BAD_CASE = '[[case]]\nname = "twice"\nclaims = { status = 0, line = ["a"], line = ["b"] }\n'
FORCED_PROJECTS = ((True, True, True, True, 'tests/cases', 'ok', True, True),
                   (False, True, False, False, 'tests/cases', 'none', False, False),
                   (False, True, False, False, 'checks', 'ok', False, False),
                   (False, False, False, False, '../elsewhere', 'none', False, False),
                   (False, False, False, False, 'tests/cases', 'unfetched', False, True),
                   (False, False, False, False, 'tests/cases', 'nolist', False, False))


def project_drawn(draw):
    return (bit(draw, 2) == 0, bit(draw, 2) == 0, bit(draw, 2) == 0, bit(draw, 2) == 0,
            pick(draw, ('tests/cases', 'tests/cases', 'checks', '../elsewhere')),
            pick(draw, ('none', 'ok', 'ok', 'unfetched', 'nolist')), bit(draw, 2) == 0, bit(draw, 2) == 0)


def project_settings(spec):
    retired, wide, unicode, bad, cases, refuse, more, ignore = spec
    check = ['unicode = ["docs/*.md"]'] if unicode else []
    check += ['ignore = ["vendor"]'] if ignore else []
    check += ['refuse = ["{gaps}/gaps.txt"]'] if refuse != 'none' else []
    text = TARGETS + ('\n[check]\n' + '\n'.join(check) + '\n' if check else '')
    text += '\n[check.retired]\nutilise = "use"\n'
    text += '\n[test]\ncases = "%s"\n' % cases if cases != 'tests/cases' else ''
    return text + (GAPS if refuse != 'none' else '')


def project_made(base, spec):
    retired, wide, unicode, bad, cases, refuse, more, ignore = spec
    files = {'.toolchain/project.toml': project_settings(spec), 'src/a.c': SOURCE,
             'docs/a.md': '# A\n\nWe %s it%s.\n' % ('utilise' if retired else 'use', ' caf\u00e9' if wide else ''),
             'tests/c.md': '# C\n\nWe utilise it caf\u00e9.\n', 'vendor/d.md': '# D\n\nWe utilise it caf\u00e9.\n',
             '.toolchain/docs/b.md': '# B\n\nWe utilise it.\n'}
    if cases != '../elsewhere':
        files['%s/x.toml' % cases] = BAD_CASE if bad else '[[case]]\nname = "x"\n'
    if refuse in ('ok', 'nolist'):
        files['build/third_party/gaps/fetched.txt'] = '0'
    if refuse in ('ok', 'unfetched'):
        files['build/third_party/gaps/gaps.txt'] = 'wgpuA\n\n' + ('other\n' if more else '')
    for name, text in files.items():
        (base / name).parent.mkdir(parents=True, exist_ok=True)
        (base / name).write_text(text, encoding='utf-8', newline='\n')
    return base


def project_wanted(base, spec):
    retired, wide, unicode, bad, cases, refuse, more, ignore = spec
    if refuse == 'unfetched':
        return 'stops', 'gaps is not fetched as project.toml states: run fetch'
    if refuse == 'nolist':
        return 'stops', '[check] refuse: %s/build/third_party/gaps/gaps.txt is not there' % base.as_posix()
    if cases == '../elsewhere':
        return 'stops', '[test] cases names ../elsewhere, which is outside the project'
    found = ["tests/c.md:3: 'utilise' is retired: write 'use'"]
    found += ["docs/a.md:3: 'utilise' is retired: write 'use'"] if retired else []
    found += ['docs/a.md:3: a character that is not ASCII'] if wide and not unicode else []
    found += ["vendor/d.md:3: 'utilise' is retired: write 'use'", 'vendor/d.md:3: a character that is not ASCII'] \
        if not ignore else []
    found += ["src/a.c:3: 'wgpuA' is refused by {gaps}/gaps.txt"] if refuse == 'ok' else []
    found += ["src/a.c:4: 'other' is refused by {gaps}/gaps.txt"] if refuse == 'ok' and more else []
    if bad:
        try:
            tomllib.loads(BAD_CASE)
        except tomllib.TOMLDecodeError as error:
            found.append('%s/x.toml:3: the case file is not TOML: %s' % (cases, str(error).rpartition(' (at line ')[0]))
    count = 4 + (0 if ignore else 1) + (2 if cases == 'checks' else 1)
    return 'gives', (sorted(found), count)


def project_kinds(spec):
    retired, wide, unicode, bad, cases, refuse, more, ignore = spec
    kinds = {'refuse-' + refuse, 'outside' if cases == '../elsewhere' else 'cases-' + cases.split('/')[0]}
    kinds |= {name for name, on in (('retired', retired), ('wide', wide), ('unicode', unicode and wide),
                                    ('bad-case', bad), ('more', more and refuse == 'ok'), ('ignore', ignore)) if on}
    return kinds


def project_run(mods, base, configs):
    content, shared = mods[0], mods[1]
    old, got, config_of, reads = sys.argv, [], shared.config_of, (Path.read_bytes, Path.read_text)
    Path.read_bytes = lambda path: once(configs, (path, 'bytes'), lambda: reads[0](path))
    Path.read_text = lambda path, encoding=None, errors=None: once(configs, (path, encoding, errors),
                                                                   lambda: reads[1](path, encoding, errors))
    real = shared.repository, shared.macos_sdk, content.report, content.config_of
    shared.repository, shared.macos_sdk = (lambda root: False), (lambda: (None, 'a stand-in'))
    shared.config_of = content.config_of = lambda root, every=False: once(configs, (root, every),
                                                                          lambda: config_of(root, every))
    content.report = lambda lines, count: got.append((sorted(lines), count))
    sys.argv = ['content.py', '--root', str(base), '--target', 'x86_64-linux-gnu']
    try:
        stop = stopped(content.main)
    finally:
        sys.argv = old
        shared.repository, shared.macos_sdk, content.report, content.config_of = real
        shared.config_of = config_of
        Path.read_bytes, Path.read_text = reads
    return stop if stop[0] != 'gives' else ('gives', got[0] if got else None)


def projects(mods, given, seeds):
    found, work = ({}, set(), []), given['work']
    made = once(given, 'projects', lambda: [(seed, index, project_drawn(draw)) for seed in seeds
                                            for draw in [drawn(seed)] for index in range(4)]
                + [('forced', index, spec) for index, spec in enumerate(FORCED_PROJECTS)])
    given['drawn'] = made
    for seed, index, spec in made:
        digests.at(seed)
        base = once(given, ('project', seed, index), lambda: project_made(work / ('p%s_%d' % (seed, index)), spec))
        got, want = project_run(mods, base, once(given, 'configs', dict)), project_wanted(base, spec)
        judged(found, seed, 'the project: %s gives %r, not %r' % (spec, got, want) if got != want else '',
               project_kinds(spec))
    return found[0], len(found[1]), found[2]


def main():
    root, work = Path(sys.argv[1]).resolve(), Path(sys.argv[3])
    work.mkdir(parents=True, exist_ok=True)
    work = work.resolve()
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, given, kept, cut = Tools(root / '.toolchain' / 'tools'), {'work': work}, {}, None
    sys.meta_path.insert(0, finder)
    rules = {'ascii': asciis, 'notice': notices, 'python': pythons, 'markup': markups, 'retired': retireds,
             'calls': calls, 'project': projects}
    for number, line in enumerate(sys.stdin, 1):
        group, _, mode = line.strip().partition(' ')
        print('row %d:' % number)
        key = (group, mode if mode in CUTS else '')
        if key not in kept:
            if key[1] != cut:
                content, cut = loaded(root, finder, key[1]), key[1]
                mods = content, sys.modules['shared'], sys.modules['fetch']
            given['drawn'] = []
            reach, failed, faults = rules[group](mods, given, seeds)
            lines = ['the forced %s: %s' % (group, fault) for fault in faults or []]
            lines += ['the reach of %s: %d' % (kind, reach[kind]) for kind in sorted(reach)]
            lines += [] if faults is None else ['the forced %s: %d faults' % (group, len(faults))]
            lines.append(digests.by_seed(seeds, given['drawn'], work))
            kept[key] = lines + ['the %s: %d seeds, %d fail' % (group, len(seeds), failed)]
        print('\n'.join(kept[key]))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
