# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import checks
import rules

TOOL, CHECK = '.toolchain/tools/prose.py', '.toolchain/tools/check.py'
CUTS = {'any-sentence': (TOOL, 'if words > most:', 'if words > most and kind == "step":'),
        'any-step': (TOOL, "limits['step'] if kind == 'step' else limits['sentence']", "limits['sentence']"),
        'one-more': (TOOL, 'if words > most:', 'if words > most + 1:'),
        'spans': (TOOL, "bare = SPAN.sub('code', line)", 'bare = line'),
        'any-word': (TOOL, r"WORD = re.compile(r'\S*[A-Za-z0-9]\S*')", r"WORD = re.compile(r'\S+')"),
        'one-line': (TOOL, "            unit[1] += '\\n' + bare\n", "            unit = [n, bare, unit[2]]\n            found.append(unit)\n"),
        'cells': (TOOL, "bare.strip().strip('|').split('|')]", "[bare.strip()]]"),
        'loose-item': (TOOL, "(unit[2] == 'prose' or line.startswith(' '))", 'True'),
        'no-item': (TOOL, r"ITEM = re.compile(r'\s*(?:[-*+]|(\d+)\.)\s+(.*)')", r"ITEM = re.compile(r'\s*(?:-|(\d+)\.)\s+(.*)')"),
        'headings': (TOOL, "if not bare.strip() or bare.startswith('#'):", 'if not bare.strip():'),
        'first-line': (TOOL, "n + unit.count('\\n', 0, m.start())", 'n'),
        'any-paragraph': (TOOL, "if len(sentences) > limits['paragraph']:", 'if False:'),
        'only-stops': (TOOL, '(?:[.!?]', '(?:[.]'),
        'inner-stop': (TOOL, r"(?=\s|\Z)|\Z)', re.S)", r"|\Z)', re.S)"),
        'fences': (TOOL, "text[start:end + 1] = [''] * (end + 1 - start)", 'pass'),
        'any-tag': (TOOL, 'if tag not in tags:', 'if False:'),
        'no-more-tags': (TOOL, " + settings.get('check', {}).get('tags', [])", ''),
        'no-title': (TOOL, "[] if not name or lines[0] == '# ' + name else", '[] if True else'),
        'no-description': (TOOL, "if not rest or rest[0][1].startswith('#'):", 'if not rest:'),
        'long-description': (TOOL, 'elif len(rest[0][1]) > most:', 'elif False:'),
        'any-order': (TOOL, 'if rank < last[0]:', 'if False:'),
        'extra-last': (TOOL, 'EXTRA = 5', 'EXTRA = 11'),
        'any-section': (TOOL, 'for title in needed if title not in titles]', 'for title in needed if False]'),
        'no-link': (TOOL, 'and not LINK.search(section_text(lines, n))]', 'and False]'),
        'link-after': (TOOL, "        if line.startswith('## '):\n            break\n", ''),
        'part-needs-all': (TOOL, "PART_NEEDED = ('Install', 'Usage')", 'PART_NEEDED = NEEDED'),
        'no-part': (TOOL, 'if path in parts:', 'if False:'),
        'no-readme': (TOOL, "if path == 'readme.md':\n            found += [(path, n, what) for n", "if False:\n            found += [(path, n, what) for n"),
        'any-template': (TOOL, 'if template and lines[:1] != [PLACEHOLDER] else []', 'if False else []'),
        'each-template': (TOOL, 'if template and lines[:1] != [PLACEHOLDER] else []', 'if template else []'),
        'no-name': (TOOL, "unnamed = [] if name or template or 'readme.md' not in dict(read) else [", 'unnamed = [] if True else ['),
        'one-folder': (TOOL, r'(?:docs|\.toolchain/docs)/.+\.md', r'docs/.+\.md'),
        'no-order': (TOOL, 'in sorted(found)]', 'in found]'),
        'not-in-check': (CHECK, "'prose', ", '')}
TAGS, LIMITS = ('pseudo', 'c', 'cpp', 'toml', 'sh', 'text', 'mermaid', 'dot'), {'sentence': 25, 'step': 20, 'paragraph': 6}
WORDS = ('run', 'the', 'tool', 'v1.2', 'a-b', "it's", '(see', 'it)', '`a b. c d`', '`x`')
SECTIONS = ('Table of Contents', 'Security', 'Background', 'Install', 'Usage', 'Design', 'API', 'Maintainers', 'Thanks',
            'Contributing', 'License')
NEEDED, PART_NEEDED = ('Security', 'Install', 'Usage', 'Contributing', 'License'), ('Install', 'Usage')


class Text:
    # A document as its lines, and the faults that its writer knows, each with its line.
    def __init__(self, draw, reached, wrong):
        self.draw, self.reached, self.wrong, self.lines, self.faults = draw, reached, wrong, [], []

    def pick(self, items):
        return rules.pick(self.draw, items)

    def fault(self, line, what, kind):
        self.faults.append((line, what))
        self.reached.append(kind)

    def sentence(self, most):
        # The words of a sentence. A sign with no letter and no digit is no word.
        count = most + self.pick((1, 1, 2, 9)) if self.wrong and next(self.draw) % 4 == 0 else self.pick((1, 5, most - 1, most))
        words = [self.pick(WORDS) for _ in range(count)]
        if next(self.draw) % 3 == 0:
            words.insert(next(self.draw) % count, self.pick(('-', '&', '=')))
            self.reached.append('a sign that is no word')
        self.reached += ['a code span with a stop'] * ('`a b. c d`' in words)
        return words, count

    def unit(self, kind, lead, indent):
        # The sentences of a paragraph, an item, a step or a cell. A sentence can go on in the next line.
        most, first = LIMITS['step' if kind == 'step' else 'sentence'], len(self.lines) + 1
        amount = self.pick((7, 8)) if self.wrong and next(self.draw) % 6 == 0 else 1 + next(self.draw) % 6
        line, texts = lead, []
        for at in range(amount):
            words, count = self.sentence(most)
            if count > most:
                self.fault(first + len(texts), '%d words in a sentence, and %d is the most' % (count, most),
                           'a long sentence of a ' + kind)
            # A paragraph that starts with this sign is an item.
            words[0] = '&' if words[0] == '-' and not lead and not at else words[0]
            for number, word in enumerate(words):
                if number and kind != 'cell' and word != '-' and next(self.draw) % 9 == 0:
                    texts.append(line)
                    line = indent
                    self.reached.append('a sentence on 2 lines')
                line += ('' if line in (lead, indent) else ' ') + word
            last = at == amount - 1 and next(self.draw) % 3 == 0
            line += '' if last else self.pick('..!?')
        if amount > 6:
            self.fault(first, '%d sentences in a paragraph, and 6 is the most' % amount, 'a long paragraph')
        return texts + [line]

    def block(self):
        kind = self.pick(('prose', 'item', 'step', 'cell', 'fence', 'heading'))
        self.reached.append('a block: ' + kind)
        if kind == 'heading':
            words = ' '.join(['word'] * 30)
            self.lines += ['### ' + words, 'A line after it.']
        elif kind == 'fence':
            tag = self.pick(('zig', '')) if self.wrong and next(self.draw) % 2 else self.pick(TAGS[-3:])
            if tag not in TAGS:
                self.fault(len(self.lines) + 1, "the tag '%s' is not one of %s" % (tag, ' '.join(TAGS)), 'a tag of no list')
            self.reached += ['a tag of the project'] * (tag == 'dot')
            self.lines += ['```' + tag, ' '.join(['word'] * 40), '```']
        elif kind == 'cell':
            for _ in range(1 + next(self.draw) % 2):
                self.lines.append('| %s | %s |' % (self.unit('cell', '', '')[0], self.unit('cell', '', '')[0]))
        elif kind == 'prose':
            self.lines += self.unit(kind, '', '')
        else:
            for number in range(1 + next(self.draw) % 3):
                lead = '%d. ' % (number + 1) if kind == 'step' else self.pick('-*+') + ' '
                self.lines += self.unit(kind, lead, '  ')
            if next(self.draw) % 3 == 0:
                self.reached.append('a paragraph after an item with no empty line')
                self.lines += self.unit('prose', '', '')
        self.lines.append('')

    def head(self, name, needed, most=119, named=True):
        # The title, the description and the sections of a readme.
        title = name if name and not (named and self.wrong and next(self.draw) % 4 == 0) else 'other'
        self.lines.append('# ' + title)
        if named and name and title != name:
            self.fault(1, 'the title is not # ' + name, 'a title with a different name')
        state = self.pick(('gone', 'long', 'good', 'good')) if self.wrong else 'good'
        if state == 'gone':
            self.fault(1, 'no description after the title', 'no description')
        else:
            size = most + self.pick((1, 5)) if state == 'long' else most - self.pick((0, 50))
            self.lines += ['', ('word ' * 40)[:size - 1] + '.']
            if state == 'long':
                self.fault(3, '%d characters in the description, and %d is the most' % (size, most), 'a long description')
        self.lines.append('')
        self.sections(needed)

    def sections(self, needed):
        wanted = [one for one in SECTIONS if one in needed or next(self.draw) % 3 == 0]
        if self.wrong and next(self.draw) % 3 == 0:
            lost = self.pick(needed)
            wanted.remove(lost)
            self.fault(1, 'no section ' + lost, 'a section that is not there')
        if self.wrong and next(self.draw) % 3 == 0 and len(wanted) > 1:
            at = next(self.draw) % (len(wanted) - 1)
            wanted[at], wanted[at + 1] = wanted[at + 1], wanted[at]
        rank = (-1, '')
        for title in wanted:
            line = len(self.lines) + 1
            if SECTIONS.index(title) < rank[0]:
                self.fault(line, 'the section %s must come before %s' % (title, rank[1]), 'a section after its place')
            else:
                rank = SECTIONS.index(title), title
            linked = not (self.wrong and next(self.draw) % 3 == 0)
            if title in ('Security', 'Contributing') and title in needed and not linked:
                self.fault(line, 'the section %s gives no link' % title, 'a section with no link')
            self.lines += ['## ' + title, '', 'See https://example.com for it.' if linked else 'See it.', '']


def project(draw, number):
    wrong, reached, faults, files = number % 4 != 0, [], [], {}
    name = rules.pick(draw, ('sample', 'sample', 'sample', ''))
    template = next(draw) % 4 == 0
    settings = '[project]\nname = "%s"\n%stargets = ["x86_64-linux-gnu"]\n\n[check]\ntags = ["dot"]\n' % (
        name, 'template = true\n' if template else '')
    files['.toolchain/project.toml'] = settings + '\n[parts.a]\nname = "Part"\nfolder = "a"\n'
    for path in ('readme.md', 'docs/a.md', 'docs/usage/a.md', 'docs/usage/b.md', '.toolchain/docs/c.md', 'notes/d.md'):
        if next(draw) % 3 == 0:
            continue
        text = Text(draw, reached, wrong)
        if path == 'readme.md':
            plain = template and next(draw) % 2 == 0
            text.head('Project Name' if plain else name, NEEDED, named=not plain)
            reached += ['a readme'] + ['a template with no name'] * (plain and not name)
            if plain and name:
                text.fault(1, 'the title is not # ' + name, 'a title with a different name')
            if template and not plain:
                text.fault(1, 'the readme names a project: remove [project] template, and write the name in '
                           '[project] name', 'a template that names a project')
        elif path == 'docs/usage/a.md':
            text.head('Part', PART_NEEDED)
            reached.append('a readme of a part')
        else:
            text.lines += ['# %s' % path, '']
        for _ in range(next(draw) % 4):
            text.block()
        files[path] = '\n'.join(text.lines) + '\n'
        if path != 'notes/d.md':
            faults += [(path,) + one for one in text.faults]
        reached += ['a document out of the folders'] * (path == 'notes/d.md')
    unnamed = not name and not template and 'readme.md' in files
    reached += ['a project with no name'] * unnamed
    lines = ['.toolchain/project.toml: write the name of the project in [project] name'] * unnamed
    lines += ['%s:%d: %s' % one for one in sorted(faults)]
    reached.append('a project with %s' % ('faults' if lines else 'no fault'))
    return files, checks.reported(lines, sum(path.endswith('.md') and path != 'notes/d.md' for path in files)), reached


if __name__ == '__main__':
    checks.main('prose', project, CUTS)
