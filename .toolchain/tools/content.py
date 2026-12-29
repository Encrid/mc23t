# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ast
import io
import re
import tokenize
import tomllib

import fetch
import shared
from shared import arguments, config_of, die, files, header, located, ours, report

DEFINED = {ast.FunctionDef: 'function', ast.AsyncFunctionDef: 'function', ast.ClassDef: 'class'}
QUOTED = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\\n])*"|\'[^\'\n]*\'|#')
PLACE = re.compile(r' \(at line (\d+), column \d+\)$')


def notice():
    return re.compile(header('#'))


def again(tree):
    found = []
    for node in ast.walk(tree):
        for body in (getattr(node, field, None) for field in ('body', 'orelse', 'finalbody')):
            first = {}
            for child in body if isinstance(body, list) else []:
                if type(child) in DEFINED and child.name in first:
                    found.append((child.lineno, 'the %s %s is defined again, first at line %d'
                                  % (DEFINED[type(child)], child.name, first[child.name])))
                if type(child) in DEFINED:
                    first.setdefault(child.name, child.lineno)
    return found


def python(text, pattern):
    start = pattern.match(text)
    last = text.count('\n', 0, start.end()) if start else 0
    found = [] if start else [(1, 'the file does not start with the legal notice')]
    found += [(token.start[0], 'a comment') for token in tokenize.generate_tokens(io.StringIO(text).readline)
              if token.type == tokenize.COMMENT and token.start[0] > last]
    tree = ast.parse(text)
    return found + again(tree) + [(node.lineno, 'a string statement') for node in ast.walk(tree)
                                  if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                                  and isinstance(node.value.value, str)]


def faults(path, data, pattern, unicode):
    text = data.decode('utf-8', 'replace').replace('\r\n', '\n')
    found = [] if unicode else [(n, 'a character that is not ASCII')
                                for n, line in enumerate(data.split(b'\n'), 1) if not line.isascii()]
    if path.endswith('.py'):
        found += python(text, pattern)
    if path.endswith('.zig') and not re.compile(header('//')).match(text):
        found.append((1, 'the file does not start with the legal notice'))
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
    target = args.target or shared.this_target(settings['targets']) or die('no target runs here: name one')
    values = shared.variables(settings, args, target, '')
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


def case_files(root, settings):
    prefixes = []
    for folder in (settings.get('test', {}).get('cases', 'tests/cases'), '.toolchain/tests/cases'):
        where = (root / folder).resolve()
        if not where.is_relative_to(root.resolve()):
            die('[test] cases names %s, which is outside the project' % folder)
        prefixes.append(where.relative_to(root.resolve()).as_posix() + '/')
    return sorted(path for path in ours(root, ()) if path.endswith('.toml') and path.startswith(tuple(prefixes)))


def unparsed(text):
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        place = PLACE.search(str(error))
        line = getattr(error, 'lineno', None) or (int(place.group(1)) if place else 1)
        return [(line, 'the case file is not TOML: %s' % PLACE.sub('', str(error)))]
    return []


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
    legal = notice()
    shared.own_places(root, ['.toolchain/tests/cases/**/*.toml'])
    cases = case_files(root, settings)
    found = sorted([(path, n, what) for path in paths
                    for n, what in faults(path, (root / path).read_bytes(), legal, path in unicode)]
                   + [(path, n, what) for path in worded
                      for n, what in retired((root / path).read_text(encoding='utf-8', errors='replace'), words)]
                   + [(path, n, what) for path in code
                      for n, what in refused_calls((root / path).read_text(encoding='utf-8', errors='replace'), names)]
                   + [(path, n, what) for path in cases
                      for n, what in unparsed((root / path).read_text(encoding='utf-8', errors='replace'))])
    report(['%s:%d: %s' % fault for fault in found], len(paths) + len(cases))


if __name__ == '__main__':
    main()
