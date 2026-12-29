# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ast
import io
import re
import tokenize

from building import fetch
from core.arguments import arguments
from core.files import files, ours
from core.report import die, report
from core.settings import config_of
from core.variables import located, this_target, variables

QUOTED = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\\n])*"|\'[^\'\n]*\'|#')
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


def faults(path, data, unicode):
    text = data.decode('utf-8', 'replace').replace('\r\n', '\n')
    found = [] if unicode else [(n, 'a character that is not ASCII')
                                for n, line in enumerate(data.split(b'\n'), 1) if not line.isascii()]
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
    paths = ours(root)
    unicode = set(files(root, settings.get('check', {}).get('unicode', [])))
    words = settings.get('check', {}).get('retired', {})
    worded = ours(root, ('.toolchain/',))
    names = refused_names(args, settings)
    code = [path for path in paths if path.startswith(('src/', 'include/')) and path.endswith(('.c', '.h'))]
    found = sorted([(path, n, what) for path in paths
                    for n, what in faults(path, (root / path).read_bytes(), path in unicode)]
                   + [(path, n, what) for path in worded
                      for n, what in retired((root / path).read_text(encoding='utf-8', errors='replace'), words)]
                   + [(path, n, what) for path in code
                      for n, what in refused_calls((root / path).read_text(encoding='utf-8', errors='replace'), names)])
    report(['%s:%d: %s' % fault for fault in found], len(paths))
