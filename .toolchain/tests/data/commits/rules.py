# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
NEW = chr(10)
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


def reached(text, rules):
    head, found = text.split(NEW)[0], wanted(text, rules)
    kind, _, rest = head.partition('(')
    scope, shut, description = rest.partition('): ')
    count = len(description.split()) if shut else -1
    kinds = {'valid': not found, 'lines': NEW in text, 'ascii': any(ord(char) > 127 for char in text),
             'form': any(one.startswith('the line is not') for one in found),
             'type': any(one.startswith('the type') for one in found),
             'verb': any(one.startswith('the description starts') for one in found),
             'words-limit': count == rules['words'], 'words-over-1': count == rules['words'] + 1,
             'scope-space': ' ' in scope and shut != '', 'scope-paren': '(' in scope and shut != '',
             'scope-none': re.match(r'\w+: ', head) is not None}
    return [name for name, hit in kinds.items() if hit]


def forced(rules):
    verb, kind = rules['verbs'][0], rules['types'][0]
    return ['%s(sum): %s the sum' % (kind, verb), '%s(sum): %s the sum%sThe body.' % (kind, verb, NEW * 2),
            '%s the sum' % verb.capitalize(), 'feature(sum): %s the sum' % verb, '%s: %s the sum' % (kind, verb),
            '%s(a b): %s the sum' % (kind, verb), '%s(a(b): %s the sum' % (kind, verb),
            '%s(sum): %s' % (kind, ' '.join([verb] + ['x'] * (rules['words'] - 1))),
            '%s(sum): %s' % (kind, ' '.join([verb] + ['x'] * rules['words'])),
            '%s(sum): %s the sum%ss part' % (kind, verb, chr(0x2019)), '%s(sum): the sum is right' % kind]


def checked(faults, rules, seeds):
    reach, failed, given = {}, 0, []
    for seed in seeds:
        digests.at(seed)
        draw, lines = drawn(seed), []
        for _ in range(64):
            one = message(draw, rules)
            given.append((seed, one))
            for name in reached(one, rules):
                reach[name] = reach.get(name, 0) + 1
            got, want = digests.gave(faults(one, rules)), wanted(one, rules)
            lines += ['%r gives %s, not %s' % (one, got, want)] if got != want else []
        failed += 1 if lines else 0
        for line in lines:
            print(('seed %d: the messages: %s' % (seed, line)).encode('ascii', 'backslashreplace').decode())
    lines = ['%r gives %s, not %s' % (one, faults(one, rules), wanted(one, rules)) for one in forced(rules)
             if faults(one, rules) != wanted(one, rules)]
    for line in lines:
        print(('the forced messages: %s' % line).encode('ascii', 'backslashreplace').decode())
    names = sorted({name for one in forced(rules) for name in reached(one, rules)})
    for name in names:
        print('the reach of %s: %d' % (name, reach.get(name, 0)))
    print('the forced messages: %d, %d fail' % (len(forced(rules)), len(lines)))
    print(digests.by_seed(seeds, given))
    print('the messages: %d seeds, %d fail' % (len(seeds), failed))


def main():
    root = Path(sys.argv[1])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    tools = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(tools))
    shared = __import__('shared')
    rules = shared.config_of(root, True)['commits']
    source = (tools / 'commits.py').read_text(encoding='utf-8')
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        if mode in CUTS:
            old, new = CUTS[mode]
            if old not in text:
                print('the cut %s finds no text of commits.py to change' % mode)
            text = text.replace(old, new)
        space = {'__name__': 'commits'}
        exec(compile(text, str(tools / 'commits.py'), 'exec'), space)
        checked(space['faults'], rules, seeds)
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded()
    main()
