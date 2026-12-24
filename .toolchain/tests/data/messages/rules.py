# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import functools
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
WRITERS = ('say', 'warn', 'note')
WORDS = ('the', 'file', 'is', 'gone', 'not', 'there', 'name', 'part', '=', '"q"',
         'C:\\tmp', 'C:\\new', 'a\\"b', '(x)', ':)', '")')
CONVERSIONS = ('%s', '%d', '%5.2f', '%lu', '%-3x', '%zu', '%%s', '%u')
FORCED = [['%s', 'gone.'], ['%d', 'gone'], ['the', '%%s', 'gone'], ['the', '%u', 'gone'], ['the', 'file', '%u']]
DOCS = ('readme.md', 'docs/extern/p.md', 'docs/usage/p.md', 'docs/other/p.md')
CUTS = {'no-concat': ("r'%s(?:\\s*(?:%s|%s))*' % (LITERAL, LITERAL, MACRO)", 'LITERAL'),
        'no-macro': ("(?:%s|%s))*' % (LITERAL, LITERAL, MACRO)", "%s)*' % (LITERAL, LITERAL)"),
        'no-written': ("'%%(?:hh|h|ll|l|z|j|t)?[diouxXcsfgeEp]|%%|'", "'%%|'"),
        'no-unescape': ("'n': '\\n', ", ''),
        'old-order': ('said = ESCAPE.sub(lambda m: ESCAPES.get(m.group(1), m.group(0)), said)',
                      "said = said.replace('\\\\\"', '\"').replace('\\\\n', '\\n')"
                      ".replace('\\\\\\\\', '\\\\')"),
        'no-strip': ('said.strip()', 'said'),
        'no-quoted': ('elif c == \'"\':\n            quoted = True', 'elif False:\n            quoted = True'),
        'no-own': ("if own < settings['messages']['own']:", 'if False:'),
        'own-limit': ("if own < settings['messages']['own']:", "if own <= settings['messages']['own']:"),
        'no-conversion': ("'[^\\n]*?'.join(", "''.join("),
        'no-percent': ("part.replace('%%', '%')", 'part'),
        'no-extern': ("path.startswith(('docs/extern/', 'docs/usage/'))", "path.startswith(('docs/usage/',))"),
        'no-usage': ("path.startswith(('docs/extern/', 'docs/usage/'))", "path.startswith(('docs/extern/',))"),
        'no-writers': ('if writers and path.startswith', 'if path.startswith'),
        'no-include': ("path.startswith(('src/', 'include/')) and", "path.startswith(('src/',)) and"),
        'no-mine': ('and (mine is None or mine(path))', ''),
        'no-said': ('if not said.is_file():', 'if False:'),
        'no-boundary': ("r'\\b(?:%s)\\s*\\('", "r'(?:%s)\\s*\\('"),
        'no-quote-check': ('if not re.search(wanted, quoted):', 'if False:'),
        'any-name': ("'|'.join(map(re.escape, writers))", "'\\\\w+'"),
        'no-backslash-skip': ("i += 1 if c == '\\\\' else 0", 'i += 0'),
        'line-from-0': ("text.count('\\n', 0, m.start()) + 1", "text.count('\\n', 0, m.start())")}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


class Text:
    def __init__(self, files, path):
        self.files, self.path = files, path

    def is_file(self):
        return self.path in self.files

    def read_text(self, encoding):
        return self.files[self.path]

    def as_posix(self):
        return self.path

    def __truediv__(self, other):
        return Text(self.files, self.path + '/' + other)


def message(draw, kinds, forced=None):
    tokens = forced or [pick(draw, (pick(draw, WORDS), pick(draw, WORDS), pick(draw, CONVERSIONS), '%%,'))
                        for _ in range(1 + next(draw) % 5)]
    kinds |= {'conversion'} if set(tokens) & set(CONVERSIONS) else set()
    kinds |= {'written-format'} if '%%s' in tokens else set()
    kinds |= {'percent'} if '%%,' in tokens else set()
    kinds |= {'backslash-n'} if 'C:\\new' in tokens else set()
    kinds |= {'backslash-quote'} if 'a\\"b' in tokens else set()
    kinds |= {'lone-quote'} if '")' in tokens else set()
    text = ' '.join(tokens)
    if next(draw) % 3 == 0:
        middle = next(draw) % (len(tokens) + 1)
        text = ' '.join(tokens[:middle]) + '\n' + ' '.join(tokens[middle:])
        kinds.add('escape')
    return text, tokens


def encoded(text):
    return [{'"': '\\"', '\n': '\\n', '\\': '\\\\'}.get(char, char) for char in text]


def call(draw, writer, text, kinds):
    pieces, cuts = encoded(text + ('\n' if next(draw) % 2 else '')), []
    kinds |= {'trailing'} if pieces and pieces[-1] == '\\n' else set()
    if len(pieces) > 2 and next(draw) % 2:
        cuts = sorted({1 + next(draw) % (len(pieces) - 1) for _ in range(1 + next(draw) % 2)})
        kinds.add('concat')
    literals = [''.join(pieces[start:end]) for start, end in zip([0] + cuts, cuts + [len(pieces)])]
    joined = pick(draw, (' ', '\n    ', '')).join('"%s"' % literal for literal in literals)
    if '%u' in joined:
        joined = joined.replace('%u', '%" PRIu32 "')
        joined = joined.removesuffix(' ""')
        kinds.add('macro')
    rest = pick(draw, ('', ', path', ', name(path)', ', f(")", x)'))
    kinds |= {'paren-in-string'} if ':)' in text else set()
    return '%s%s(%s%s);' % (writer, pick(draw, ('', ' ')), joined, rest)


def segments(text):
    parts, at, literal = [], 0, ''
    while at < len(text):
        hit = next((one for one in CONVERSIONS if text.startswith(one, at)), None)
        if hit:
            parts.append(literal)
            literal, at = '', at + len(hit)
        elif text.startswith('%%', at):
            literal, at = literal + '%', at + 2
        else:
            literal, at = literal + text[at], at + 1
    return parts + [literal]


def found_in(parts, text):
    start = text.find(parts[0])
    while start >= 0:
        at, held = start + len(parts[0]), True
        for part in parts[1:]:
            hit = text.find(part, at)
            if hit < 0 or '\n' in text[at:hit]:
                held = False
                break
            at = hit + len(part)
        if held:
            return True
        start = text.find(parts[0], start + 1)
    return False


def instance(draw, text, quote):
    parts = segments(text)
    fill = [pick(draw, ('<path>', '<n>')) if quote else pick(draw, ('a.txt', '7', '', 'b c')) for _ in parts[1:]]
    said = parts[0] + ''.join(one + part for one, part in zip(fill, parts[1:]))
    if next(draw) % 5 == 0:
        said = said.replace(pick(draw, ('the', 'file', 'is', 'gone', 'name')), 'zzz')
    return pick(draw, ('', 'x: ', '`')) + said + pick(draw, ('', '`', ' and more'))


def project(draw, forced):
    kinds, files, calls = set(), {}, []
    writers = [name for name in WRITERS if next(draw) % 3] if next(draw) % 8 else []
    writers = ['say'] if forced else writers
    kinds |= set() if writers else {'no-writers'}
    paths = sorted({pick(draw, ('src/a.c', 'src/b.c', 'include/g.h', 'tests/t.c', 'src/n.txt'))
                    for _ in range(1 + next(draw) % 3)})
    paths = ['src/a.c'] if forced else paths
    said, docs = [], {doc: ['# p', ''] for doc in DOCS if next(draw) % 2}
    for path in paths:
        lines = ['#include "g.h"', 'void say(const char *format, ...);']
        for number in range(1 + next(draw) % 3):
            writer = pick(draw, writers + ['puts', 'my_' + pick(draw, WRITERS)]) if writers else pick(draw, WRITERS)
            writer = 'say' if forced and number == 0 else writer
            text, tokens = message(draw, kinds, forced if number == 0 else None)
            lines += [''] * (next(draw) % 2)
            if next(draw) % 6 == 0 and not (forced and number == 0):
                lines.append('%s(text);' % writer)
            else:
                calls.append((path, sum(one.count('\n') + 1 for one in lines) + 1, writer, text.strip()))
                lines.append(call(draw, writer, text, kinds))
            if next(draw) % 4:
                said.append(instance(draw, text.strip(), False))
            if docs and next(draw) % 4:
                docs[pick(draw, sorted(docs))].append(instance(draw, text.strip(), True))
        files['/p/' + path] = '\n'.join(lines) + '\n'
    files.update({'/p/' + doc: '\n'.join(lines) + '\n' for doc, lines in docs.items()})
    if next(draw) % 12 or forced:
        files['/o/said.txt'] = '\n'.join(said) + '\n'
    mine = None if next(draw) % 4 or forced else 'src/b.c'
    return {'writers': writers, 'files': files, 'calls': calls, 'mine': mine}, kinds


def wanted(case, kinds):
    files, writers, mine = case['files'], case['writers'], case['mine']
    if '/o/said.txt' not in files:
        kinds.add('no-said')
        return ['/o/said.txt is not there: run test first'], 1
    quoted = '\n'.join(files[path] for path in sorted(files) if path[3:] in DOCS[:3])
    lines, count = [], 0
    for path, line, writer, text in case['calls']:
        short = path
        if writer not in writers or not short.startswith(('src/', 'include/')) or not short.endswith(('.c', '.h')):
            kinds |= {'prefixed'} if writer.startswith('my_') and writer[3:] in writers else set()
            checked = short.startswith('src/') and short.endswith('.c') and short != mine
            kinds |= {'other-call'} if writers and writer not in writers and checked else set()
            continue
        if mine is not None and short == mine:
            kinds.add('mine')
            continue
        kinds |= {'include'} if short.startswith('include/') else set()
        parts = segments(text)
        own = sum(map(len, parts)) + text.count('%%,')
        kinds |= {'few-own'} if own < 6 else {'own-limit'} if own == 6 else set()
        if own < 6:
            continue
        count += 1
        if not found_in(parts, files['/o/said.txt']):
            kinds.add('unwritten')
            lines.append('%s:%d: no case wrote: %s' % (short, line, text))
        if not found_in(parts, quoted):
            kinds.add('unquoted')
            lines.append('%s:%d: no document quotes: %s' % (short, line, text))
        for doc, kind in (('docs/extern/p.md', 'extern-doc'), ('docs/usage/p.md', 'usage-doc')):
            others = '\n'.join(files[one] for one in sorted(files) if one[3:] in DOCS[:3] and one[3:] != doc)
            kinds |= {kind} if found_in(parts, quoted) and not found_in(parts, others) else set()
    if lines:
        return lines + ['faults: %d' % len(lines)], 1
    return ['no fault in %d messages' % count], 0


def ran(space, case):
    files = case['files']
    space['ours'] = lambda root: [path[3:] for path in files if path.startswith('/p/')]
    space['config_of'] = lambda root: {'test': {'writers': case['writers']}, 'messages': {'own': 6}}
    out, err, old = io.StringIO(), io.StringIO(), sys.argv
    sys.argv, status = ['messages.py'], 0
    mine = (lambda path: path != case['mine']) if case['mine'] else None
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            space['check_messages'](Text(files, '/p'), Text(files, '/o'), mine)
    except SystemExit as stop:
        status = stop.code if isinstance(stop.code, int) else 1
        err.write('' if isinstance(stop.code, int) or stop.code is None else str(stop.code))
    except Exception as error:
        status = 'a stop by %s: %s' % (type(error).__name__, error)
    finally:
        sys.argv = old
    if not isinstance(status, str):
        digests.gave((status, out.getvalue(), err.getvalue()))
    return status, out.getvalue() + (err.getvalue() + '\n' if err.getvalue() else '')


def fault(space, case, want):
    lines, code = want
    if lines and lines[0].endswith('run test first'):
        lines = ['messages.py: ' + lines[0]]
    status, said = ran(space, case)
    if status == code and said == ''.join(line + '\n' for line in lines):
        return None
    return 'writers %s, mine %s, calls %s: status %s, %r, not %s, %r' % (
        case['writers'], case['mine'], [one[:3] for one in case['calls']], status, said, code, lines)


@functools.cache
def compiled(tools, mode):
    text = (tools / 'messages.py').read_text(encoding='utf-8')
    if mode in CUTS:
        old, new = CUTS[mode]
        if old not in text:
            print('the cut %s finds no text of messages.py to change' % mode)
        text = text.replace(old, new)
    space = {'__name__': 'messages'}
    exec(compile(text, str(tools / 'messages.py'), 'exec'), space)
    return space


def main():
    root, seeds = Path(sys.argv[1]), Path(sys.argv[2])
    seeds = [int(one) for one in seeds.read_text(encoding='utf-8').split()]
    tools = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools))
    __import__('shared')
    made, reach = [], {}
    for seed in seeds:
        draw = drawn(seed)
        for index in range(24):
            case, kinds = project(draw, (FORCED + [None] * 19)[index])
            made.append((seed, case, wanted(case, kinds)))
            for kind in kinds:
                reach[kind] = reach.get(kind, 0) + 1
    answers = {}
    for number, line in enumerate(sys.stdin, 1):
        mode = line.strip()
        if mode not in answers:
            held = io.TextIOWrapper(io.BytesIO(), encoding='utf-8')
            with contextlib.redirect_stdout(held):
                answer(compiled(tools, mode), made, reach, seeds)
            held.flush()
            answers[mode] = held.buffer.getvalue().decode('utf-8')
        print('row %d:' % number)
        sys.stdout.write(answers[mode])
        print('row %d done' % number, flush=True)


def answer(space, made, reach, seeds):
    failed = set()
    for seed, case, want in made:
        digests.at(seed)
        found = fault(space, case, want)
        if found:
            failed.add(seed)
            print('seed %d: the messages: %s' % (seed, found))
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))
    print(digests.by_seed(seeds, [one[:2] for one in made]))
    print('the messages: %d seeds, %d fail' % (len(seeds), len(failed)))

if __name__ == '__main__':
    guard.guarded()
    main()
