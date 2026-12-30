# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""forbidden_text refuses what no file can hold. That is a character that is not
ASCII, a comment where none is allowed, and what the project itself refuses.

python         The first text of a file is its header. Any other string that
               stands alone is a comment with a different form.
QUOTED         A # in a string starts no comment.
CONTROL        git can take a file with one as binary, and shows no difference.
retired        A word that the project no longer uses. It reads the tests too.
refused_calls  The names can come from a file of a dependency, for example the
               functions that it does not have.
"""
import ast
import io
import re
import tokenize

from core.arguments import arguments
from core.file_classes import CODE, TEST, classes, taken
from core.report import die, report
from core.settings import config_of
from core.variables import located, this_target, variables
from fetching import fetch

QUOTED = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\\n])*"|\'[^\'\n]*\'|#')
CONTROL = re.compile(r'[\x00-\x08\x0b-\x1f\x7f]')
LEADING = re.compile(r'(?:#.*\n)*')


def python(text):
    last = LEADING.match(text).group().count('\n')
    found = [(token.start[0], 'a comment') for token in tokenize.generate_tokens(io.StringIO(text).readline)
              if token.type == tokenize.COMMENT and token.start[0] > last]
    tree = ast.parse(text)
    header = tree.body[0] if ast.get_docstring(tree) else None
    return found + [(node.lineno, 'a string statement') for node in ast.walk(tree)
                    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str) and node is not header]


def faults(path, data):
    text = data.decode('utf-8', 'replace').replace('\r\n', '\n')
    found = [(n, 'a character that is not ASCII') for n, line in enumerate(data.split(b'\n'), 1)
             if not line.isascii()]
    found += [(text.count('\n', 0, m.start()) + 1, 'a control character, U+%04X' % ord(m.group()))
              for m in CONTROL.finditer(text)]
    if path.endswith('.py'):
        found += python(text)
    if path.endswith(('.toml', '.yml')):
        found += [(text.count('\n', 0, m.start()) + 1, 'a comment') for m in QUOTED.finditer(text) if m.group() == '#']
    if path.endswith('.md'):
        found += [(n, 'a comment') for n, line in enumerate(text.split('\n'), 1) if '<!--' in line]
    return found


def retired(text, words):
    found = []
    for word, new in words.items():
        for m in re.finditer(r'\b%s\b' % re.escape(word), text, re.IGNORECASE):
            what = "'%s' is retired: write '%s'" % (m.group(), new) if new else "'%s' is retired" % m.group()
            found.append((text.count('\n', 0, m.start()) + 1, what))
    return found


def refused_names(args, settings):
    lists = settings.get('check', {}).get('refuse', [])
    if not lists:
        return []
    target = args.target or this_target(settings['targets']) or die('no target runs here: name one')
    values = variables(settings, args, target, '')
    fetch.sources(settings, values, False)
    names = []
    for written in lists:
        path = located(written, values)
        if not path.is_file():
            die('[check] refuse: %s is not there' % path.as_posix())
        names += [(name.strip(), written) for name in path.read_text(encoding='utf-8').splitlines() if name.strip()]
    return names


def refused_calls(text, names):
    return [(text.count('\n', 0, m.start()) + 1, "'%s' is refused by %s" % (name, written))
            for name, written in names for m in re.finditer(r'(?<!\w)%s *\(' % re.escape(name), text)]


def main():
    args = arguments()
    root = args.root
    settings = config_of(root)
    paths = [path for path, (one, _) in classes(root).items() if one != TEST]
    words = settings.get('check', {}).get('retired', {})
    worded = [path for path in classes(root) if not path.startswith('.toolchain/')]
    names = refused_names(args, settings)
    code = taken(root, (CODE,))
    found = sorted([(path, n, what) for path in paths
                    for n, what in faults(path, (root / path).read_bytes())]
                   + [(path, n, what) for path in worded
                      for n, what in retired((root / path).read_text(encoding='utf-8', errors='replace'), words)]
                   + [(path, n, what) for path in code
                      for n, what in refused_calls((root / path).read_text(encoding='utf-8', errors='replace'), names)])
    report(['%s:%d: %s' % fault for fault in found], len(paths))
