# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
import sys
from pathlib import Path

MASK = (1 << 64) - 1
WORDS = ('sum', 'part', 'list', 'case', 'name', 'file', 'line', 'text')
CUTS = {'no-lines': ("    found = ['the message has more than 1 line'] if '\\n' in message else []\n", '    found = []\n'),
        'no-type': ("    elif line.group(1) not in rules['types']:", '    elif False:'),
        'no-words': ("> rules['words']", "> rules['words'] + 1"),
        'no-ascii': ('not_ascii(message)[:1]', 'not_ascii(message)[:0]'),
        'no-verb': ("first not in rules['verbs'] + rules.get('added_verbs', [])", 'False'),
        'no-form': (r"LINE = re.compile(r'(\w+)\([^()\s]+\): (\S.*)')", r"LINE = re.compile(r'(?:(\w+)\([^()\s]+\): )?(\S.*)')"),
        'scope-space': (r"[^()\s]+\)", r"[^()]+\)"),
        'no-scope': (r"LINE = re.compile(r'(\w+)\([^()\s]+\): (\S.*)')", r"LINE = re.compile(r'(\w+)(?:\([^()]*\))?: (\S.*)')")}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def message(draw, rules):
    kind = pick(draw, rules['types'] + ['feature', 'Fix'])
    scope = pick(draw, ['sum', 'sum', 'a-b', '', 'a b', 'a(b'])
    first = pick(draw, rules['verbs'][:20] + ['the', 'Correct'])
    words = [first] + [pick(draw, WORDS) for _ in range(next(draw) % (rules['words'] + 4))]
    if next(draw) % 5 == 0:
        words[next(draw) % len(words)] += pick(draw, ['’', 'é', '中'])
    head = '%s(%s): %s' % (kind, scope, ' '.join(words)) if scope else '%s: %s' % (kind, ' '.join(words))
    if next(draw) % 7 == 0:
        head = ' '.join(words)
    return head + pick(draw, ['', '', '', '\n\nThe body.', '\nmore'])


def wanted(text, rules):
    head = text.split('\n')[0]
    found = ['the message has more than 1 line'] if '\n' in text else []
    kind, _, rest = head.partition('(')
    scope, shut, description = rest.partition('): ')
    form = (re.fullmatch(r'\w+', kind) is not None and shut != '' and scope != ''
            and not any(char in scope for char in '() \t') and description[:1] not in ('', ' '))
    if not form:
        found.append('the line is not type(scope): description')
    elif kind not in rules['types']:
        found.append('the type %s is not in the list' % kind)
    if form and len(description.split()) > rules['words']:
        found.append('the description has %d words, and %d is the most' % (len(description.split()), rules['words']))
    wide = [char for char in text if ord(char) > 127]
    found += ['the message has a character that is not ASCII: U+%04X' % ord(wide[0])] if wide else []
    if form and description.split()[0] not in rules['verbs'] + rules.get('added_verbs', []):
        found.append("the description starts with '%s', which is not a verb of [commits] verbs" % description.split()[0])
    return found


def main():
    root, mode = Path(sys.argv[1]), sys.argv[2]
    seeds = [int(one) for one in Path(sys.argv[3]).read_text(encoding='utf-8').split()]
    tools = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(tools))
    shared = __import__('shared')
    text = (tools / 'commits.py').read_text(encoding='utf-8')
    if mode in CUTS:
        old, new = CUTS[mode]
        if old not in text:
            sys.exit('the cut %s finds no text of commits.py to change' % mode)
        text = text.replace(old, new)
    space = {'__name__': 'commits'}
    exec(compile(text, str(tools / 'commits.py'), 'exec'), space)
    rules = shared.config_of(root, True)['commits']
    failed = 0
    for seed in seeds:
        draw, lines = drawn(seed), []
        for _ in range(64):
            one = message(draw, rules)
            got, want = space['faults'](one, rules), wanted(one, rules)
            lines += ['%r gives %s, not %s' % (one, got, want)] if got != want else []
        failed += 1 if lines else 0
        for line in lines:
            print(('seed %d: the messages: %s' % (seed, line)).encode('ascii', 'backslashreplace').decode())
    print('the messages: %d seeds, %d fail' % (len(seeds), failed))


if __name__ == '__main__':
    main()
