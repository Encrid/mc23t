# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import fnmatch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import checks
import rules

TOOL, CHECK = '.toolchain/tools/repeats.py', '.toolchain/tools/check.py'
ENTRIES = '.toolchain/tools/exceptions.py'
CUTS = {'one-fewer': (TOOL, "settings['repeats']['words'])", "settings['repeats']['words'] - 1)"),
        'one-more': (TOOL, "settings['repeats']['words'])", "settings['repeats']['words'] + 1)"),
        'one-document': (TOOL, 'return len({name for name, _ in', 'return len({name for name in'),
        'each-part': (TOOL, "if not any(run != other and ' %s ' % run in ' %s ' % other and places <= more for other, more in kept)]", ']'),
        'first-words': (TOOL, 'while end < len(said_words) - size and shared(said_words, end + 1):', 'while False:'),
        'whole-unit': (TOOL, 'for m in prose.SENTENCE.finditer(unit):', "for m in re.finditer(r'(?s).+', unit):"),
        'fences': (TOOL, "text[start:end + 1] = [''] * (end + 1 - start)", 'pass'),
        'no-quotes': (TOOL, 'if not quoted(places)]', ']'),
        'any-quote': (TOOL, 'return all(spans) and len(set(spans)) == len(spans)', 'return any(spans)'),
        'same-quote': (TOOL, ' and len(set(spans)) == len(spans)', ''),
        'citations': (TOOL, "CITATION.sub(' ', line)", 'line'),
        'letters': (TOOL, "PUNCTUATION.sub('', piece.lower())", "PUNCTUATION.sub('', piece)"),
        'signs': (TOOL, "PUNCTUATION.sub('', piece.lower())", 'piece.lower()'),
        'one-scope': (TOOL, 'return [{path: lines for path, lines in documents if path not in toolchain}, toolchain]',
                      'return [dict(documents)]'),
        'no-excuse': (TOOL, ' if not excused(places, listed)]', ']'),
        'one-name': (TOOL, 'if all(exceptions.is_path(entry, name) for name in names):',
                     'if any(exceptions.is_path(entry, name) for name in names):'),
        'no-stale': (TOOL, ' + exceptions.stale(listed)', ''),
        'no-why': (ENTRIES, "NEEDED = ('rule', 'path', 'why')", "NEEDED = ('rule', 'path')"),
        'turned': (TOOL, 'sorted(found, key=lambda item: item[1])', 'sorted(found, key=lambda item: item[1], reverse=True)'),
        'not-in-check': (CHECK, "'repeats', ", '')}
PATHS = ('readme.md', 'docs/a.md', 'docs/sub/b.md', 'docs/c.md', '.toolchain/docs/d.md', '.toolchain/docs/e.md')
FORMS = ('a line', 'a line', 'an item', 'a cell', 'a line with other signs', 'a sentence on 2 lines')
HIDDEN = ('2 sentences', '2 cells', 'a fenced block', 'a citation')
WHY = "why = 'The 2 documents need the text.'\n"


class Page:
    def __init__(self, number):
        self.lines, self.count, self.number = ['# A', ''], 0, number

    def filler(self, count):
        # No other place has these words.
        self.count += count
        return ['f%dx%d' % (self.number, at) for at in range(self.count - count, self.count)]

    def put(self, *lines):
        self.lines += [*lines, '']
        return len(self.lines) - len(lines)

    def said(self, draw, words, form):
        before, after = self.filler(next(draw) % 3), self.filler(next(draw) % 3)
        text = ' '.join(before + words + after)
        if form == 'an item':
            return self.put('- %s.' % text)
        if form == 'a cell':
            return self.put('| %s | %s |' % (self.filler(1)[0], text))
        if form == 'a line with other signs':
            return self.put(' '.join(before + ['(%s),' % one.upper() for one in words] + after) + '!')
        if form == 'a sentence on 2 lines':
            at = 1 + next(draw) % (len(words) - 1)
            return self.put(' '.join(before + words[:at]), ' '.join(words[at:] + after) + '.')
        return self.put(' '.join(self.filler(2)) + '. ' + text + '.')

    def hid(self, draw, words, form):
        at = 4 + next(draw) % 2
        if form == '2 sentences':
            self.put('%s. %s.' % (' '.join(words[:at]), ' '.join(words[at:])))
        elif form == '2 cells':
            self.put('| %s | %s |' % (' '.join(words[:at]), ' '.join(words[at:])))
        elif form == 'a fenced block':
            self.put('```text', ' '.join(words), '```')
        else:
            self.put('See `docs/z.md`, *%s*.' % ' '.join(words))

    def quoted(self, span):
        return self.put('%s `%s` %s.' % (*self.filler(1), span, *self.filler(1)))


def passage(draw, pages, number, reached):
    # 1 passage of words that only it has, in 1 to 3 documents. Gives its places, each with the words that it holds there.
    words = ['p%dx%d' % (number, at) for at in range(8 + next(draw) % 4)]
    names = list(pages)
    first, second, third = (names.pop(next(draw) % len(names)) for _ in range(3))
    kind = rules.pick(draw, ('shared', 'shared', 'shared', 'in part', 'in part', 'short', '1 document', 'hidden', 'hidden', 'quotes',
                             'a quote', 'equal quotes'))
    reached.append('a passage: ' + kind)
    if kind == 'short':
        words = words[:7]
    if kind == 'in part':
        words += ['p%dx%d' % (number, at) for at in (90, 91)]
    if kind in ('quotes', 'equal quotes'):
        spans = [' '.join(words), ' '.join(words) + ' more' * (kind == 'quotes')]
        places = [(one, pages[one].quoted(span), words) for one, span in zip((first, second), spans)]
        return places if kind == 'equal quotes' else []
    form = rules.pick(draw, FORMS)
    reached.append('a passage as ' + form)
    places = [(first, pages[first].said(draw, words, form), words)]
    if kind == '1 document':
        pages[first].said(draw, words, 'a line')
    elif kind == 'hidden':
        way = rules.pick(draw, HIDDEN)
        reached.append('a passage in ' + way)
        tools = first.startswith('.toolchain/')
        second = rules.pick(draw, [one for one in pages if one != first and one.startswith('.toolchain/') == tools])
        pages[second].hid(draw, words, way)
    elif kind == 'a quote':
        places.append((second, pages[second].quoted(' '.join(words)), words))
    else:
        places.append((second, pages[second].said(draw, words, rules.pick(draw, FORMS)), words))
    if kind == 'in part':
        part = words[1:9]
        places.append((third, pages[third].said(draw, part, 'a line'), part))
    return places


def found_in(places, tools):
    # The fault of 1 scope: the longest words that 2 of its documents share, and each place that holds a part of them.
    mine = [one for one in places if one[0].startswith('.toolchain/') == tools]
    if len({name for name, _, _ in mine}) < 2:
        return []
    words = sorted((one[2] for one in mine), key=len)[-2]
    return [(sorted((name, line) for name, line, _ in mine), ' '.join(words))] if len(words) >= 8 else []


def excuses(draw, reached):
    # The entries of the settings. Each has a pattern, and 1 of them can have no reason.
    entries, text = [], '[project]\ntargets = ["x86_64-linux-gnu"]\n'
    for _ in range(next(draw) % 3):
        pattern = rules.pick(draw, ('docs/*', '*', 'docs/a.md', '.toolchain/docs/*', 'nowhere/*'))
        good = next(draw) % 5 > 0
        text += '\n'
        line = text.count('\n') + 1
        text += "[[repeats.exception]]\nrule = 'repeats'\npath = '%s'\n%s" % (pattern, WHY if good else '')
        entries.append({'line': line, 'path': pattern, 'good': good, 'hits': 0})
        reached += ['an exception with no reason'] * (not good)
    return entries, text


def project(draw, number):
    reached = []
    pages = {path: Page(at) for at, path in enumerate(PATHS)}
    entries, settings = excuses(draw, reached)
    # Half of the projects have few passages, so some have no fault.
    passages = [passage(draw, pages, at, reached) for at in range(next(draw) % (3 if number % 2 else 9))]
    lines = []
    for tools in (False, True):
        for places, words in sorted(one for each in passages for one in found_in(each, tools)):
            names = {name for name, _ in places}
            taken = [one for one in entries if one['good'] and all(fnmatch.fnmatch(name, one['path']) for name in names)]
            for one in taken:
                one['hits'] += 1
            if taken:
                reached.append('a passage that an exception excuses')
            else:
                lines.append('%s: %s' % (', '.join('%s:%d' % one for one in places), words))
                if any(one['good'] and any(fnmatch.fnmatch(name, one['path']) for name in names) for one in entries):
                    reached.append('an exception for a part of the documents')
    reached += ['a passage of 2 scopes'] * any(places and not found_in(places, False) + found_in(places, True)
                                               and len(places) > 1 for places in passages)
    lines += [".toolchain/project.toml:%d: the exception for '%s' states no why" % (one['line'], one['path'])
              for one in entries if not one['good']]
    for one in entries:
        if one['good'] and not one['hits']:
            lines.append(".toolchain/project.toml:%d: repeats the exception for '%s' excuses nothing" % (one['line'], one['path']))
            reached.append('an exception that excuses nothing')
    reached.append('a project with %s' % ('faults' if lines else 'no fault'))
    files = {path: '\n'.join(page.lines) + '\n' for path, page in pages.items()}
    return {**files, '.toolchain/project.toml': settings}, checks.reported(lines, len(pages), 'documents'), reached


if __name__ == '__main__':
    checks.main('repeats', project, CUTS)
