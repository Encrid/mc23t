# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
from pathlib import Path

from core.arguments import arguments
from core.files import ours
from core.report import die, report
from core.settings import config_of
from core.values import this_target, variables

SPEC = r'%[-+ #0]*(?:\*|\d+)?(?:\.(?:\*|\d+))?(?:hh|h|ll|l|z|j|t)?[diouxXcsfgeEp]'
TOKEN = re.compile(r'%%(?:hh|h|ll|l|z|j|t)?[diouxXcsfgeEp]|%%|' + SPEC)
LITERAL = r'"((?:[^"\\\n]|\\.)*)"'
MACRO = r'PRI([diouxX])\w+'
ESCAPE = re.compile(r'\\(.)')
ESCAPES = {'"': '"', 'n': '\n', '\\': '\\'}


def call_arguments(text, at):
    depth, i, quoted = 0, at, False
    while True:
        c = text[i]
        if quoted:
            i += 1 if c == '\\' else 0
            quoted = c != '"'
        elif c == '"':
            quoted = True
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if not depth:
                return text[at + 1:i]
        i += 1


def messages(text, writers):
    for m in re.finditer(r'\b(?:%s)\s*\(' % '|'.join(map(re.escape, writers)), text):
        run = re.search(r'%s(?:\s*(?:%s|%s))*' % (LITERAL, LITERAL, MACRO), call_arguments(text, m.end() - 1))
        if run:
            said = ''.join(one.group(1) or one.group(2) or ''
                           for one in re.finditer(LITERAL + '|' + MACRO, run.group(0)))
            said = ESCAPE.sub(lambda m: ESCAPES.get(m.group(1), m.group(0)), said)
            yield text.count('\n', 0, m.start()) + 1, said.strip()


def pattern(message):
    parts = TOKEN.sub(lambda m: m.group(0) if m.group(0) == '%%' else '\0', message).split('\0')
    return '[^\n]*?'.join(re.escape(part.replace('%%', '%')) for part in parts), sum(len(part) for part in parts)


def check_messages(root, out, mine=None):
    said = out / 'said.txt'
    if not said.is_file():
        die('%s is not there: run test first' % said.as_posix())
    written = said.read_text(encoding='utf-8')
    files = sorted(ours(root))
    quoted = '\n'.join((root / path).read_text(encoding='utf-8') for path in files
                       if path == 'readme.md' or path.startswith(('docs/extern/', 'docs/usage/')))
    settings = config_of(root)
    writers = settings.get('test', {}).get('writers', [])
    code = [path for path in files if writers and path.startswith(('src/', 'include/')) and path.endswith(('.c', '.h'))
            and (mine is None or mine(path))]
    found, count = [], 0
    for path in code:
        for line, message in messages((root / path).read_text(encoding='utf-8'), writers):
            wanted, own = pattern(message)
            if own < settings['messages']['own']:
                continue
            count += 1
            if not re.search(wanted, written):
                found.append('%s:%d: no case wrote: %s' % (path, line, message))
            if not re.search(wanted, quoted):
                found.append('%s:%d: no document quotes: %s' % (path, line, message))
    report(found, count, 'messages')


def main():
    args = arguments()
    settings = config_of(args.root)
    check_messages(args.root, Path(variables(settings, args, args.target or this_target(settings['targets']),
                                             '')['out']))
