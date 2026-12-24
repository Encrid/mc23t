# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import itertools
import json
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import checks
import line_rule
import rules

TOOL = '.toolchain/tools/commits.py'
CUTS = {'any-title': (TOOL, "found = ['the title: %s' % fault for fault in faults(title.strip(), rules)]", 'found = []'),
        'any-heading': (TOOL, 'for head in wanted if head not in heads]', 'for head in wanted if False]'),
        'any-order': (TOOL, 'if not found and [head for head in heads if head in wanted] != wanted:', 'if False:'),
        'own-headings': (TOOL, '[head for head in heads if head in wanted] != wanted', 'heads != wanted'),
        'any-sign': (TOOL, 'for wide in not_ascii(text)[:1]]', 'for wide in ()]'),
        'each-sign': (TOOL, 'for wide in not_ascii(text)[:1]]', 'for wide in not_ascii(text)]'),
        'any-line': (TOOL, 'for mark in attributed(text, starts, anywhere)[:1]]', 'for mark in ()]'),
        'each-mark': (TOOL, 'attributed(text, starts, anywhere)[:1]]', 'attributed(text, starts, anywhere)]'),
        'from-0': (TOOL, "enumerate(body.split('\\n'), 1)", "enumerate(body.split('\\n'))"),
        'lone-return': (TOOL, r"re.sub(r'\r\n?', '\n', pull.get('body') or '')", r"(pull.get('body') or '').replace('\r\n', '\n')"),
        'one-case': (TOOL, ' + end, re.I)', ' + end)'),
        'one-spelling': (TOOL, r"r'[\s-]*'.join(re.escape(char) for char in chars)", 're.escape(mark)'),
        'longer-word': (TOOL, r"end = r'(?![A-Za-z0-9])' if chars[-1].isalnum() else ''", "end = ''"),
        'each-place': (TOOL, 'mark_pattern(mark).match(start)]', 'mark_pattern(mark).search(line)]'),
        'only-start': (TOOL, 'mark_pattern(mark).search(line)])', 'mark_pattern(mark).match(start)])'),
        'no-signs': (TOOL, r'(?:[\s>*_#+|-]|', r'(?:[\s]|'),
        'no-bar': (TOOL, r'(?:[\s>*_#+|-]|', r'(?:[\s>*_#+-]|'),
        'no-hash': (TOOL, r'(?:[\s>*_#+|-]|', r'(?:[\s>*_+|-]|'),
        'no-box': (TOOL, r'|\[[ xX]\]|', '|'),
        'no-tag': (TOOL, r"""|<(?:[^<>"\']|"[^"]*"|\'[^\']*\')*>)*'""", ")*'"),
        'plain-tag': (TOOL, r"""<(?:[^<>"\']|"[^"]*"|\'[^\']*\')*>""", '<[^<>]*>'),
        'no-number': (TOOL, "(?:[0-9]+[.)]' + marks + r')?'", "'")}
STATED = tomllib.loads((Path(sys.argv[1]) / '.toolchain/toolchain.toml').read_text(encoding='utf-8'))['commits']
LEADS = {'no lead': ('',), 'the sign >': ('> ', '> - '), 'the sign *': ('* ', '**'), 'the sign _': ('_',),
         'the sign #': ('### ',), 'the sign +': ('+ ',), 'the sign |': ('| ',), 'the sign -': ('- ',), 'spaces': ('   ',),
         'a box': ('- [ ] ', '* [x] ', '[X] '), 'a tag': ('<sub>', '<p><b class="x">'),
         'a tag with < and > in a quote': ('<span data-x="a<b" title=\'x>y\'>', '<a title="a > b">'),
         'a number': ('1. ', '2) ', '> 12. **')}
PLAIN = ('', '', 'The sum adds each value.', 'Thanks to A <a@example.com>.', '| Reviewed by | A |', '- [ ] Review the change.')


def spelled(draw, mark):
    # The same mark with other capital letters, spaces and hyphens.
    if next(draw) % 2:
        return mark, 'the text of a mark'
    text = mark.swapcase() if next(draw) % 2 else mark
    return ''.join(rules.pick(draw, (' ', '-', '', ' - ')) if one in ' -' else one for one in text), 'a mark with a different form'


def line(draw, wrong, turn):
    # A line of the description, the fault that it has, and its kind. turn gives each lead in its turn.
    starts, anywhere = STATED['attribution'], STATED['attribution_anywhere']
    kind = next(draw) % (7 if wrong else 4)
    if kind == 0:
        return rules.pick(draw, PLAIN), None, 'a plain line'
    if kind == 1:
        return 'See the text %s in a line.' % rules.pick(draw, starts), None, 'a mark in the middle of a line'
    if kind == 2:
        mark = rules.pick(draw, starts + anywhere)
        return mark[:-1] + 'x of it', None, 'a text that is not the whole mark'
    if kind == 3:
        mark = rules.pick(draw, [one for one in starts + anywhere if one[-1].isalnum()])
        return spelled(draw, mark)[0] + rules.pick(draw, ('s', '2')) + ' end.', None, 'a longer word'
    if kind == 4:
        mark = rules.pick(draw, anywhere)
        return 'See %s for it.' % mark, mark, 'a mark for each place'
    lead = next(turn)
    mark = rules.pick(draw, starts)
    text, form = spelled(draw, mark)
    more = rules.pick(draw, ('', ': A', ' ' + rules.pick(draw, anywhere)))
    return rules.pick(draw, LEADS[lead]) + text + more, mark, (form, 'a mark after ' + lead, *['2 marks in a line'] * ('/' in more or '@' in more))


def headings(draw, wrong, reached):
    held = list(STATED['headings'])
    kind = rules.pick(draw, ('good', 'gone', 'turned', 'twice')) if wrong else 'good'
    at = next(draw) % (len(held) - 1)
    if kind == 'gone':
        held.pop(at)
    elif kind == 'turned':
        held[at], held[at + 1] = held[at + 1], held[at]
    elif kind == 'twice':
        held.append(held[at])
    reached.append('the headings: ' + kind)
    if next(draw) % 3 == 0:
        held.insert(next(draw) % len(held), 'Notes')
        reached.append('a heading of its own')
    return held, kind


def project(draw, number):
    wrong, reached, turn = number % 4 != 0, [], itertools.cycle(LEADS)
    for _ in range(number):
        next(turn)
    title = line_rule.message(draw, STATED) if wrong and next(draw) % 3 == 0 else 'fix(sum): correct the sum'
    found = ['the title: ' + one for one in line_rule.wanted(title.strip(), STATED)]
    reached += ['a wrong title'] * bool(found)
    held, kind = headings(draw, wrong, reached)
    found += ['the description has no heading ## ' + one for one in STATED['headings'] if one not in held]
    if not found and kind in ('turned', 'twice'):
        found.append('the headings of the description are not in the order ' + ', '.join(STATED['headings']))
        reached.append('the fault of the order')
    lines = []
    for head in held:
        lines += ['## ' + head, '']
        for _ in range(next(draw) % 4):
            text, mark, kinds = line(draw, wrong, turn)
            reached += kinds if isinstance(kinds, tuple) else [kinds]
            if wrong and next(draw) % 5 == 0:
                text += ' ’' + rules.pick(draw, ('', 'é'))
                found.append('the description line %d has a character that is not ASCII: U+2019' % (len(lines) + 1))
                reached += ['a character that is not ASCII'] + ['2 of these characters'] * text.endswith('é')
            if mark:
                found.append('the description line %d is a line of attribution: %s' % (len(lines) + 1, mark))
            lines.append(text)
    end = rules.pick(draw, ('\n', '\r\n', '\r'))
    reached += ['lines that end with ' + {'\n': 'LF', '\r\n': 'CR LF', '\r': 'CR'}[end]]
    event = {'pull_request': {'title': title, 'body': end.join(lines)}}
    reached.append('a pull request with %s' % ('faults' if found else 'no fault'))
    files = {'event.json': json.dumps(event), '.toolchain/project.toml': '[project]\ntargets = ["x86_64-linux-gnu"]\n'}
    return files, checks.reported(found, 1, 'pull request'), reached, ['--event', '{root}/event.json']


if __name__ == '__main__':
    checks.main('commits', project, CUTS)
