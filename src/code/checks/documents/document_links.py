# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""document_links checks that each file and each heading that a document or a
header names is there.

FOLDERS     Only a path that starts with a folder of the layout is checked. A
            path in the build folder is there only after a build.
OF_MACHINE  git ignores such a file, so a new clone does not have it.
STARTED     A program of Python in an example, also in a block of code.
COMMANDED   A command that has a new name leaves its old name in the documents,
            and so does an option that its tool no more takes. SHORT is the
            command alone, as in `check --only <check>`. A name can also be one
            of the system, as in `test -f <file>`, so there only an option with
            2 signs counts.
WORD        A word of a shell: a text in quotes is 1, and a backslash joins 2
            lines. What ends the command ends the words.
OWNED       An option that has a command of its own. A page shows that one.
wrong_commands
            In a page, only code has options. The text around it goes on after
            the name of a command.
meant       A name with no folder is first the file beside the document, so a
            folder of pages stays correct in another place.
blank       Puts spaces in place of a text. The line of a fault then stays
            its line in the file.
"""
import posixpath
import re

from core.arguments import arguments
from core.file_classes import CODE, PAGE, taken
from core.headers import header_of
from core.report import report
from core.tool_commands import COMMANDS, tool_path
from core.tool_runs import options_of

FOLDERS = ('.github', '.toolchain', 'docs', 'include', 'src', 'tests', 'third_party', 'tools')
OF_MACHINE = '.local.toml'
FENCE = re.compile(r'^```.*?^```', re.S | re.M)
CITED = re.compile(r'`([^`\n]+)`, \*([^*\n]+)\*')
SPAN = re.compile(r'`([^`\n]+)`')
LOCAL = re.compile(r'(?<![*\w])\*(?![*\s])([^*\n]+?)(?<!\s)\*(?![*\w])')
PATH = re.compile(r'(?:[\w.-]+/)+[\w-]*\.[\w.-]+')
LINK = re.compile(r'\[[^\]\n]*\]\((?!https?://|mailto:)([^)\s]+)\)')
STARTED = re.compile(r'\bpython ((?:[\w.-]+/)*[\w-]+\.py)\b')
COMMANDED = re.compile(r"""\bpython[\d.]*(?:\.exe)?(?: +-\S+)* +(?:(?:[^\s"'`]*[\\/])?project\.py|"""
                       r""""[^"\n]*\bproject\.py"|'[^'\n]*\bproject\.py') +([\w-]+)""")
SHORT, OPTION = re.compile(r'`([a-z_]+)(?= [^`\n]*`)'), re.compile(r'--?[a-z][\w-]*')
WORD = re.compile(r"""(?:[ \t]|\\\n)+((?:"(?:\\.|[^"\\\n])*"|'[^'\n]*'|\$\{\{.*?\}\}|\$\([^()\n]*\)|>&\d|\\[^\n]|"""
                  r"""[^\s"'`|&;()\\])+)""")
HELP, OWNED = ('--help', '-h'), {tuple(words) for words in COMMANDS.values() if len(words) > 1}
BARE = re.compile(r'(?<![\w.:/<>-])(?:[\w.-]+/)+[\w-]*\.[a-z]+(?![\w<*/])')


def blank(match):
    return re.sub(r'[^\n]', ' ', match.group(0))


def headings(text):
    return set(re.findall(r'^#{1,6} (.+?)[ \t]*$', FENCE.sub(blank, text), re.M))


def meant(root, doc, path):
    beside = doc.rpartition('/')[0] + '/' + path
    return beside if '/' not in path and '/' in doc and (root / beside).is_file() else path


def options_at(text, match):
    before, at, found = text[match.start() - 1:match.start()], match.end(), []
    end = text.find(before, at) if before and before in '"\'`' else len(text)
    while (word := WORD.match(text, at, end)) and word[1] != '--' and word[1][0] != '#':
        quoted = re.findall(r"'([^']*)'", word[1]) if word[1].startswith('${{') else [word[1].strip('"\'')]
        found += [one.partition('=')[0] for one in quoted]
        at = word.end()
    return [one for one in found if OPTION.fullmatch(one) and one not in HELP]


def wrong_commands(text, page=False):
    code = [(0, len(text))]
    if page:
        code = [m.span() for m in (*FENCE.finditer(text), *SPAN.finditer(FENCE.sub(blank, text)))]
    for m in sorted([*COMMANDED.finditer(text), *SHORT.finditer(text)], key=lambda one: one.start()):
        command, whole = m.group(1), m.re is COMMANDED
        given = options_at(text, m) if any(first <= m.start() < last for first, last in code) else []
        given = [one for one in given if whole or one.startswith('--')]
        known = (whole or given) and (command in COMMANDS or tool_path(command))
        if whole and not known:
            yield m.start(), 'project.py has no command %s' % command
        takes = options_of(command, given) if known and given else given
        tool = COMMANDS.get(command, [command])
        yield from ((m.start(), 'the command %s takes no %s' % (command, one)) for one in given
                    if one not in takes or (*tool, one) in OWNED)


def is_here(root, path):
    return path.endswith(OF_MACHINE) or (root / path).is_file()


def faults(root, docs, doc, folders):
    raw = (root / doc).read_text(encoding='utf-8')
    text = re.sub(r'\n(?=\S)', ' ', FENCE.sub(blank, raw))
    found = []
    for m in CITED.finditer(text):
        path, heading = meant(root, doc, m.group(1)), m.group(2)
        if not (root / path).is_file():
            found.append((m.start(), '%s is not a file of the project' % path))
        elif heading not in docs.get(path, ()):
            found.append((m.start(), '%s has no heading %s' % (path, heading)))
    for m in LINK.finditer(text):
        path = posixpath.normpath(posixpath.join(posixpath.dirname(doc), m.group(1).partition('#')[0]))
        if not is_here(root, path):
            found.append((m.start(), 'the link goes to %s, which is not a file of the project' % path))
    found += [(m.start(), 'it starts %s, which is not a file of the project' % m.group(1))
              for m in STARTED.finditer(raw) if not is_here(root, m.group(1))]
    found += wrong_commands(raw, True)
    text = CITED.sub(blank, text)
    for m in SPAN.finditer(text):
        path = m.group(1)
        if PATH.fullmatch(path) and path.startswith(folders) and not is_here(root, path):
            found.append((m.start(), '%s is not a file of the project' % path))
    for m in LOCAL.finditer(SPAN.sub(blank, text)):
        if m.group(1) not in docs[doc]:
            found.append((m.start(), 'this document has no heading %s' % m.group(1)))
    return ['%s:%d: %s' % (doc, raw.count('\n', 0, at) + 1, what) for at, what in sorted(found)]


def header_faults(root, path, lines, folders):
    return ['%s:%d: %s is not a file of the project' % (path, n, m.group()) for n, line in enumerate(lines, 1)
            for m in BARE.finditer(line) if m.group().startswith(folders) and not is_here(root, m.group())]


def main():
    root = arguments().root
    docs = {path: headings((root / path).read_text(encoding='utf-8')) for path in taken(root, (PAGE,))}
    folders = tuple(folder + '/' for folder in FOLDERS)
    found = [line for doc in sorted(docs) for line in faults(root, docs, doc, folders)]
    for path in taken(root, (CODE,)):
        header = header_of(path, (root / path).read_text(encoding='utf-8'))
        found += header_faults(root, path, header[0], folders) if header else []
    report(found, len(docs))
