# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import frame
import rules

TOOL, CHECK = 'citations', 'check'
CUTS = {'fence-paths': (TOOL, 'FENCE.sub(blank, raw)', 'raw'),
        'fence-headings': (TOOL, 'FENCE.sub(blank, text), re.M', 'text, re.M'),
        'one-line': (TOOL, r"re.sub(r'\n(?=\S)', ' ', FENCE.sub(blank, raw))", 'FENCE.sub(blank, raw)'),
        'all-lines': (TOOL, r"r'\n(?=\S)'", r"r'\n'"),
        'any-document': (TOOL, "        if not (root / path).is_file():\n            found.append((m.start(), '%s is not a file of the "
                         "project' % path))\n        elif", '        if'),
        'no-beside': (TOOL, 'meant(root, doc, m.group(1))', 'm.group(1)'),
        'root-first': (TOOL, ' and (root / beside).is_file() else path', ' and (root / beside).is_file() and not (root / path).is_file() else path'),
        'beside-lost': (TOOL, ' and (root / beside).is_file() else path', ' else path'),
        'any-heading': (TOOL, 'elif heading not in docs.get(path, ()):', 'elif False:'),
        'read-twice': (TOOL, '    text = CITED.sub(blank, text)\n', ''),
        'one-folder': (TOOL, "FOLDERS = ('.github', '.toolchain', 'docs', 'include', 'src', 'tests', 'third_party', "
                       "'tools')", "FOLDERS = ('docs', 'src')"),
        'any-folder': (TOOL, "path.startswith(folders) and ", ''),
        'no-own-folder': (TOOL, '(*FOLDERS, *own)', 'FOLDERS'),
        'no-extension': (TOOL, r"[\w-]*\.[\w.-]+')", r"[\w-]*(?:\.[\w.-]+)?')"),
        'part-of-path': (TOOL, 'PATH.fullmatch(path)', 'PATH.match(path)'),
        'any-reference': (TOOL, 'if m.group(1) not in docs[doc]:', 'if False:'),
        'code-reference': (TOOL, 'LOCAL.finditer(SPAN.sub(blank, text))', 'LOCAL.finditer(text)'),
        'bold': (TOOL, r"(?<![*\w])\*(?![*\s])", r"\*(?![*\s])"),
        'open-star': (TOOL, r"(?<![*\w])\*(?![*\s])", r"(?<![*\w])\*(?!\*)"),
        'close-space': (TOOL, r"(?<!\s)\*(?![*\w])", r"\*(?![*\w])"),
        'close-word': (TOOL, r"(?<!\s)\*(?![*\w])", r"(?<!\s)\*(?!\*)"),
        'seven': (TOOL, '#{1,6} ', '#+ '),
        'one-level': (TOOL, '#{1,6} ', '#{1,2} '),
        'end-space': (TOOL, r'(.+?)[ \t]*$', r'(.+)$'),
        'line-before': (TOOL, "raw.count('\\n', 0, at) + 1", "raw.count('\\n', 0, at)"),
        'no-order': (TOOL, 'in sorted(found)]', 'in found]'),
        'turned': (TOOL, 'for doc in sorted(docs)', 'for doc in sorted(docs, reverse=True)'),
        'tests-too': (TOOL, 'for path in ours(root)', 'for path in ours(root, ())'),
        'not-in-check': (CHECK, "'citations', ", '')}
FOLDERS = ('.github', '.toolchain', 'docs', 'include', 'src', 'tests', 'third_party', 'tools')
# A project can state 1 of these, and a path into it is then a path of the project.
OWN = ('content', 'content/deep/')
DOCS = ('.toolchain/docs/t.md', 'docs/a.md', 'docs/b.md', 'docs/readme.md', 'docs/sub/c.md', 'readme.md')
HEADS = ('Use', 'Usage', 'The checks', '[check]', 'A long name of a part')
FILES = ('a.c', 'b-1.tar.gz', 'sub/c.h', 'sub/x_y.toml')
GONE, HEADLESS, LOST = '%s is not a file of the project', '%s has no heading %s', 'this document has no heading %s'
SAFE = {'a path in build': '`build/gone.c`', 'a folder': '`src/gone`', 'a pattern': '`src/*.c`', 'a variable': '`src/<name>.c`',
        'a name with no folder': '`gone.c`', 'a command': '`src/gone.c --root x`', 'bold text': 'the **bold** word',
        'a product': '2 * 3 * 4', 'a star in a word': 'a*b*c', 'a star after a word': 'a*b* c',
        'a star before a space': '2 * 3* 4', 'a star after a space': '2 *3 * 4', 'a star before a word': 'a *b*c', 'a star in code': '`*gone*`',
        'a star of 2 paragraphs': 'the *left\n\nright* side', 'an address': '<https://example.org/src/gone.c>'}


def reference(draw, doc, heads, reached):
    head = rules.pick(draw, HEADS)
    reached.append('a reference to a heading that is %s' % ('there' if head in heads[doc] else 'gone'))
    text = '*%s*' % head
    if ' ' in head and next(draw) % 2:
        reached.append('a reference on 2 lines')
        text = text.replace(' ', '\n', 1)
    return text, [] if head in heads[doc] else [LOST % head]


def path_span(draw, files, own, reached):
    if next(draw) % 4 == 0:
        path = '%s/%s' % (rules.pick(draw, ('content', 'content/deep')), rules.pick(draw, FILES))
        stated = bool(own) and path.startswith(own.rstrip('/') + '/')
        known = path in files or not stated
        reached.append('a path into a folder that the project %s' % ('states' if stated else 'does not state'))
        return '`%s`' % path, [] if known else [GONE % path]
    path = '%s/%s' % (rules.pick(draw, FOLDERS), rules.pick(draw, FILES))
    known = path in files
    reached += ['a path that is %s' % ('there' if known else 'gone'), 'a path of %s' % path.split('/')[0]]
    return '`%s`' % path, [] if known else [GONE % path]


def beside(doc, path, files, reached):
    # A name with no folder is the file beside the document, if it is there.
    near = doc.rpartition('/')[0] + '/' + path
    if '/' in path or '/' not in doc or near not in files:
        return path
    reached.append('a citation of a page beside %s' % ('one of the root' if path in files else 'the document'))
    return near


def citation(draw, doc, files, heads, reached):
    path = rules.pick(draw, DOCS + ('docs/gone.md', 'notes.md', 'src/a.c', 'tests/n.md', 'a.md', 'b.md', 'readme.md'))
    head = rules.pick(draw, HEADS)
    split = next(draw) % 3 == 0
    text = '`%s`,%s*%s*' % (path, '\n' if split else ' ', head)
    path = beside(doc, path, files, reached)
    kind = 'a file that is gone' if path not in files else 'a heading that is %s' % (
        'there' if head in heads.get(path, ()) else 'gone')
    reached += ['a citation of ' + kind] + ['a citation on 2 lines'] * split
    if path not in files:
        return text, [GONE % path]
    return text, [] if head in heads.get(path, ()) else [HEADLESS % (path, head)]


def document(draw, doc, files, heads, own, reached):
    # Each piece starts at a known line of the text. Its faults have this line, in the order of the pieces.
    text, faults = '# %s\n\n' % doc, []
    for head in heads[doc]:
        level = 2 + next(draw) % 5
        text += '%s %s%s\n\n' % ('#' * level, head, rules.pick(draw, ('', '', ' ', '\t')))
        reached.append('a heading of level %d' % level)
    text += '####### %s\n\n' % rules.pick(draw, HEADS)
    for _ in range(next(draw) % 7):
        kind = next(draw) % 6
        text += rules.pick(draw, ('Read ', 'See\n', 'The words of ', 'Then (', 'One, two and\nthree '))
        if kind == 0:
            name = rules.pick(draw, sorted(SAFE))
            reached.append(name)
            piece, found = SAFE[name], []
        elif kind == 1:
            piece, found = reference(draw, doc, heads, reached)
        elif kind < 4:
            piece, found = path_span(draw, files, own, reached)
        else:
            piece, found = citation(draw, doc, files, heads, reached)
        faults += ['%s:%d: %s' % (doc, text.count('\n') + 1, one) for one in found]
        text += piece + rules.pick(draw, (' too.', '.', ' and more', ').\n', '.\n\n', '.\n'))
        if next(draw) % 5 == 0:
            reached.append('a fenced block')
            text += '\n\n```text\n## %s\n1 ` and\n`src/gone.c` and *gone*\n```\n\n' % rules.pick(draw, HEADS)
    return text + '\n', faults


def project(draw, number):
    reached, own = [], rules.pick(draw, ('', *OWN))
    files = {'%s/%s' % (folder, name): 'x\n' for folder in FOLDERS for name in FILES if next(draw) % 2}
    heads = {doc: [head for head in HEADS if next(draw) % 2] for doc in DOCS if next(draw) % 5}
    files.update(dict.fromkeys(heads, ''))
    if next(draw) % 2:
        files['tests/n.md'] = '# n\n\n## Use\n\n## Usage\n\n`src/gone.c` and *gone*\n'
        reached.append('a document of the tests')
    faults = []
    for doc in sorted(heads):
        files[doc], found = document(draw, doc, files, heads, own, reached)
        faults += found
    if own:
        files['.toolchain/project.toml'] = '[project]\ntargets = ["x86_64-linux-gnu"]\n\n[check]\nfolders = ["%s"]\n' % own
    reached.append('a project with %s' % ('faults' if faults else 'no fault'))
    return files, frame.reported(faults, len(heads)), reached


if __name__ == '__main__':
    frame.main('citations', project, CUTS)
