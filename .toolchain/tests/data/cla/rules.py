# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
NAMES = ('ann', 'bob', 'cy', 'dee')
SENTENCE = 'I have read cla.md and I sign it.'
USAGE = 'usage: cla.py --decide <author> <signed> [<by> <said>]'
CUTS = {'no-signed': ('if author in signed:', 'if False:'),
        'no-by': ('by == author and ', ''),
        'no-strip': ('said.strip() == SENTENCE', 'said == SENTENCE'),
        'no-usage': ('if len(sys.argv) not in (4, 6):', 'if False:')}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def said(draw):
    pad = ' \t\n'[next(draw) % 3] * (1 + next(draw) % 2)
    return (SENTENCE, pad + SENTENCE + pad, SENTENCE + pad, SENTENCE[:-1], SENTENCE.upper(), 'I sign, more or less.',
            '')[next(draw) % 7]


def wanted(author, signed, by, text):
    if author in signed:
        return 'nothing, passes: %s has signed cla.md' % author
    if by == author and text is not None and text.strip() == SENTENCE:
        return 'record, passes: %s signs cla.md' % author
    return 'ask, fails: %s has not signed cla.md' % author


def ran(code, argv):
    out, err, old = io.StringIO(), io.StringIO(), sys.argv
    sys.argv = ['cla.py', '--decide'] + argv
    status = 0
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            exec(code, {'__name__': '__main__'})
    except SystemExit as stop:
        status = stop.code if isinstance(stop.code, int) else 1
        err.write('' if isinstance(stop.code, int) or stop.code is None else str(stop.code))
    except Exception as error:
        status = 'a stop by %s' % type(error).__name__
    finally:
        sys.argv = old
    if not isinstance(status, str):
        digests.gave((status, out.getvalue(), err.getvalue()))
    return status, out.getvalue(), err.getvalue()


def kinds_of(author, signed, by, text):
    if author in signed:
        return ['nothing']
    if by is None:
        return ['ask-no-comment']
    if text.strip() == SENTENCE:
        if by != author:
            return ['ask-other-author']
        return ['record'] + (['record-spaced'] if text != SENTENCE else [])
    return ['ask-other-text']


def decision(draw):
    author = NAMES[next(draw) % len(NAMES)]
    signed = [name for name in NAMES if next(draw) % 3 == 0]
    if next(draw) % 2:
        by = author if next(draw) % 2 else NAMES[next(draw) % len(NAMES)]
        return author, [name for name in signed if name != author or next(draw) % 4 == 0], by, said(draw)
    return author, signed, None, None


def decided(code, author, signed, by, text):
    argv = [author, ','.join(signed)] + ([by, text] if by is not None else [])
    status, out, err = ran(code, argv)
    want = wanted(author, signed, by, text)
    if status != 0 or out != want + '\n':
        return ['%r gives status %s and %r, not %r' % (argv, status, out + err, want)]
    return []


def refused(code, count):
    argv = list(NAMES[:count]) + ['x'] * max(0, count - len(NAMES))
    status, out, err = ran(code, argv)
    if status == 0 or out or err.strip() != 'cla.py: ' + USAGE:
        return ['%d values give status %s, the output %r and the error %r, not the usage' % (count, status, out, err)]
    return []


FORCED = [('ann', ['ann'], None, None), ('ann', [], 'ann', SENTENCE), ('ann', [], 'ann', ' ' + SENTENCE + '\n'),
          ('ann', [], 'bob', SENTENCE), ('ann', [], 'ann', 'I sign, more or less.'), ('ann', ['bob'], None, None)]
COUNTS = (0, 1, 3, 5, 6)


def checked(code, seeds):
    reach, failed, given = {}, {'the decisions': 0, 'the refusals': 0}, []
    for seed in seeds:
        digests.at(seed)
        draw, lines = drawn(seed), {'the decisions': [], 'the refusals': []}
        for _ in range(16):
            one = decision(draw)
            for kind in kinds_of(*one):
                reach[kind] = reach.get(kind, 0) + 1
            lines['the decisions'] += decided(code, *one)
            count = COUNTS[next(draw) % len(COUNTS)]
            given.append((seed, one, count))
            reach['usage-%d' % count] = reach.get('usage-%d' % count, 0) + 1
            lines['the refusals'] += refused(code, count)
        for rule, found in lines.items():
            failed[rule] += 1 if found else 0
            for line in found:
                print('seed %d: %s: %s' % (seed, rule, line))
    digests.at(None)
    forced = [line for one in FORCED for line in decided(code, *one)]
    forced += [line for count in COUNTS for line in refused(code, count)]
    for line in forced:
        print('the forced inputs: %s' % line)
    kinds = sorted({kind for one in FORCED for kind in kinds_of(*one)} | {'usage-%d' % count for count in COUNTS})
    for kind in kinds:
        print('the reach of %s: %d' % (kind, reach.get(kind, 0)))
    print('the forced inputs: %d, %d fail' % (len(FORCED) + len(COUNTS), len(forced)))
    print(digests.by_seed(seeds, given))
    for rule, count in failed.items():
        print('%s: %d seeds, %d fail' % (rule, len(seeds), count))


def main():
    root = Path(sys.argv[1])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    tools = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(tools))
    __import__('shared')
    source = (tools / 'cla.py').read_text(encoding='utf-8')
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        if mode in CUTS:
            old, new = CUTS[mode]
            if old not in text:
                print('the cut %s finds no text of cla.py to change' % mode)
            text = text.replace(old, new)
        checked(compile(text, str(tools / 'cla.py'), 'exec'), seeds)
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded()
    main()
