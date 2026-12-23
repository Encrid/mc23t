# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

MASK = (1 << 64) - 1
NEW = chr(10)
OPTIONS = ('--debug', '--branches', '--leaks', '--break --masks all', '--build', '--sanitize', '--toolchain')
STOPS = ('"$BASE..$HEAD"', '${{ matrix.target }}', '"$TAG"', '$groups')
UNGATED = ('project.py fetch', 'project.py fetch --llvm', '.toolchain/tools/scope.py --changed x',
           'project.py join --out assets', '.toolchain/tools/repository.py')
CUTS = {'no-matrix': ('for one in GATE.findall(text)]', 'for one in []]'),
        'no-order': ('return tuple(sorted(command.split()))', 'return tuple(command.split())'),
        'no-stop': ('''if any(char in word for char in '$"<`'):''', 'if False:'),
        'whole-doc': (r"return rest.split('\n## ')[0] if mark else ''", "return rest if mark else ''"),
        'no-section': (r"return rest.split('\n## ')[0] if mark else ''", 'return text'),
        'no-tool': (r'|\.toolchain/tools/analyze\.py', ''),
        'all-verbs': ('(?:check|test|pack)', r'\w+')}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def shuffled(draw, items):
    return sorted(items, key=lambda _: next(draw))


def command(draw):
    if next(draw) % 6 == 0:
        return ['.toolchain/tools/analyze.py']
    verb = pick(draw, ('check', 'test', 'test', 'pack'))
    words = []
    for _ in range(next(draw) % 3):
        words += [word for word in pick(draw, OPTIONS).split() if word not in words]
    return ['project.py', verb] + words


def spoken(draw, words, kinds):
    tail = []
    if words[0] == 'project.py' and next(draw) % 3 == 0:
        tail = [pick(draw, STOPS)]
        kinds.add('stop')
    return ' '.join(words + tail)


def workflow(draw, gated, kinds):
    lines, runs = ['jobs:', '  gate:', '    steps:'], []
    for words in gated:
        place = pick(draw, ('run', 'run', 'block', 'matrix')) if words[0] == 'project.py' and words[1] == 'test' \
            else pick(draw, ('run', 'block'))
        if place == 'matrix':
            runs.append(' '.join(words[1:]))
            kinds.add('matrix')
        elif place == 'run':
            lines.append('      - run: python %s' % spoken(draw, words, kinds))
        else:
            lines += ['      - run: |', '          echo start', '          python %s' % spoken(draw, words, kinds)]
    for _ in range(next(draw) % 3):
        lines.append('      - run: python %s' % pick(draw, UNGATED))
        kinds.add('ungated')
    if runs:
        lines.append("        gate: ${{ fromJSON('[%s]') }}" % ','.join('{"name":"g%d","run":"%s"}' % (at, run)
                                                                       for at, run in enumerate(runs)))
    return NEW.join(lines) + NEW


def span(draw, words, kinds):
    head, rest = (words[:2], words[2:]) if words[0] == 'project.py' else (words, [])
    mixed = shuffled(draw, rest)
    kinds |= {'order'} if mixed != rest and len(rest) > 1 else set()
    tail = []
    if next(draw) % 4 == 0:
        tail = [pick(draw, ('<target>', '<base>..HEAD'))]
        kinds.add('placeholder')
    return '`python %s`' % ' '.join(head + mixed + tail)


def document(draw, gated, kinds):
    listed, outside = [], []
    for words in gated:
        where = next(draw) % 4
        (listed if where else outside).append(words)
    has = next(draw) % 8 != 0
    kinds |= {'no-section'} if not has else set()
    parts = ['# Tests', '', 'The text %s.' % ' and '.join(span(draw, words, kinds) for words in outside), '']
    if has:
        parts += ['## The full gate', '', '| Command | Where |', '| --- | --- |']
        parts += ['| %s | here |' % span(draw, words, kinds) for words in listed]
    if next(draw) % 2:
        later = [words for words in gated if words not in listed]
        parts += ['', '## The settings', '', 'Also %s.' % ' '.join(span(draw, words, kinds) for words in later)]
        kinds |= {'later-section'} if later and has else set()
    kinds |= {'outside'} if outside else set()
    return NEW.join(parts) + NEW, (listed if has else [])


def made(draw):
    kinds, gated = set(), []
    for _ in range(1 + next(draw) % 5):
        words = command(draw)
        if not any(sorted(words) == sorted(one) for one in gated):
            gated.append(words)
    kinds |= {'tool'} if any(words[0] != 'project.py' for words in gated) else set()
    count = 1 + next(draw) % 2
    texts = [workflow(draw, gated[at::count], kinds) for at in range(count)]
    doc, listed = document(draw, gated, kinds)
    missing = [' '.join(words) for words in gated if words not in listed]
    kinds |= {'missing'} if missing else {'listed'}
    want = ['docs/contributing/tests.md: The full gate does not name python %s' % one for one in sorted(missing)]
    return texts, doc, want, kinds


def checked(faults, seeds):
    reach, failed = {}, 0
    for seed in seeds:
        draw, lines = drawn(seed), []
        for _ in range(64):
            texts, doc, want, kinds = made(draw)
            for name in kinds:
                reach[name] = reach.get(name, 0) + 1
            got = faults(texts, doc)
            lines += ['%r and %r give %s, not %s' % (texts, doc, got, want)] if got != want else []
        failed += 1 if lines else 0
        for line in lines[:3]:
            print('seed %d: the full gate: %s' % (seed, line))
    for name in ('listed', 'missing', 'matrix', 'stop', 'order', 'placeholder', 'outside', 'no-section',
                 'later-section', 'tool', 'ungated'):
        print('the reach of %s: %d' % (name, reach.get(name, 0)))
    print('the full gate: %d seeds, %d fail' % (len(seeds), failed))


def main():
    root = Path(sys.argv[1])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    tools = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(tools))
    source = (tools / 'workflows.py').read_text(encoding='utf-8')
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        if mode in CUTS:
            old, new = CUTS[mode]
            if old not in text:
                print('the cut %s finds no text of workflows.py to change' % mode)
            text = text.replace(old, new)
        space = {'__name__': 'workflows'}
        exec(compile(text, str(tools / 'workflows.py'), 'exec'), space)
        checked(space['gate_faults'], seeds)
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    main()
