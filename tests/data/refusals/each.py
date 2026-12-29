# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ast
import collections
import functools
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import toolset

# each.py <root>: each refusal in the code of the tools needs a test that states its text: a claim of a case, or a text
# of a rule program. So a new refusal with no test fails. Each line of the standard input is a change of the tools.
STOPS, HOLE, EDGE = ('die', 'exit', 'SystemExit'), '\0', '\0 \n:,.'
NEW = "\n\ndef never(what, *more):\n    %s\n"
SAID = 'is a refusal with no test'
MODES = {'kept': '', 'new': NEW % ("die('%%s %s' %% what)" % SAID), 'new exit': NEW % ("sys.exit('%%s %s' %% what)" % SAID),
         'raised': NEW % ("raise SystemExit('%s')" % SAID), 'joined': NEW % ("die('%%s' + ' %s')" % SAID),
         'f-string': NEW % ("die(f'{what} %s')" % SAID), 'either': NEW % ("die(what or 'it %s')" % SAID),
         'named': "\n\nLOST = {'a': 'a refusal by its name'}" + NEW % "die(LOST['a'])",
         'again': NEW % "die('no target runs here: name one')", 'short': NEW % "die('%s is empty' % what)",
         'variable': NEW % 'die(what)', 'formatted': NEW % "die('{} is new'.format(what))",
         'import': NEW % "from core.shared import die as stop\n    stop('a new text')",
         'other exit': NEW % "leave = sys.exit\n    leave('a new text')",
         'second': NEW % 'pass' + "\n\ndef one(settings):\n    die(settings)\n",
         'no text': NEW % "die(text='a')", 'other name': NEW % "stop = die\n    stop('a new text')"}
# The refusals whose text comes from their caller or from an error: the function that each one is in, and its places.
UNREAD = {('environment_variables.py', 'case_sets'): 1, ('environment_variables.py', 'list_of'): 1, ('fetch.py', 'unpacked'): 1,
          ('shared.py', 'die'): 1, ('shared.py', 'one'): 1, ('shared.py', 'report'): 1, ('test.py', 'script_stop'): 1}


def formats(node, names):
    # The texts of an expression, where each value that the text does not state is a hole.
    if isinstance(node, ast.Constant):
        return [re.sub(r'%(?:\.\d+)?[sdrf]', HOLE, str(node.value)).replace('%%', '%')]
    if isinstance(node, ast.JoinedStr):
        return [''.join(one.value if isinstance(one, ast.Constant) else HOLE for one in node.values)]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return formats(node.left, names)
    if isinstance(node, ast.BinOp):
        return [one + two for one in formats(node.left, names) for two in formats(node.right, names)]
    if isinstance(node, (ast.IfExp, ast.BoolOp, ast.Dict)):
        parts = [node.body, node.orelse] if isinstance(node, ast.IfExp) else node.values
        return [text for one in parts for text in formats(one, names)]
    if isinstance(node, ast.Subscript):
        return formats(node.value, names)
    if isinstance(node, ast.Name) and node.id in names:
        return formats(names[node.id], names)
    return [HOLE]


def named(tree):
    return {one.targets[0].id: one.value for one in tree.body
            if isinstance(one, ast.Assign) and isinstance(one.targets[0], ast.Name)}


def name_of(node):
    return getattr(node, 'attr', getattr(node, 'id', ''))


def called(tree):
    # Each function of the tool and each node of its own. A node in an inner function belongs to that one.
    waiting = [('', tree)]
    while waiting:
        where, node = waiting.pop()
        yield where, node
        inner = node.name if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else where
        waiting += [(inner, one) for one in ast.iter_child_nodes(node)]


@functools.cache
def refusals(name, text):
    # The refusals of a tool, each with its line and its text, and the places whose text nobody can read here.
    tree, found, unread = ast.parse(text), [], []
    names, nodes = named(tree), list(called(tree))
    calls = {id(node.func) for _, node in nodes if isinstance(node, ast.Call)}
    for where, node in nodes:
        place = '%s:%d' % (name, getattr(node, 'lineno', 0))
        if isinstance(node, ast.Call) and name_of(node.func) in STOPS:
            texts = [one for one in (formats(node.args[0], names) if node.args else []) if re.search(r'[a-z]{2}', one)]
            found += [(place, one) for one in texts]
            unread += [] if texts else [((name, where), place)]
        renamed = isinstance(node, ast.alias) and node.name in STOPS and node.asname
        if renamed or isinstance(node, (ast.Name, ast.Attribute)) and name_of(node) in STOPS[:2] and id(node) not in calls:
            unread.append(((name, where), place))
    return found, unread


def claimed(value):
    # Each text in the claims of a case. A pattern gives its text with no sign of a pattern. The texts of one list can
    # be the parts of one text.
    if isinstance(value, dict):
        return [text for one in value.values() for text in claimed(one)]
    if isinstance(value, list):
        joined = [HOLE.join(value)] if len(value) > 1 and all(isinstance(one, str) for one in value) else []
        return joined + [text for one in value for text in claimed(one)]
    if not isinstance(value, str):
        return []
    return [value, re.sub(r'\\(.)|\[(\W)\]', r'\1\2', re.sub(r'(?<!\\)(?:\.|\[\^\\n\])[+*]\??', HOLE, value))]


def stated(root):
    # The texts of each test: the claims of a row, and each text of a rule program that is not in its cuts. The claims
    # about this program state the refusals that it adds.
    found, tests = [], root / 'tests'
    for path in sorted(one for one in (tests / 'cases').glob('*.toml') if one.name != 'refusals.toml'):
        for case in tomllib.loads(path.read_text(encoding='utf-8')).get('case', []):
            found += [claimed(one.get('claims', {})) for one in [case, *case.get('rows', [])]]
    for path in sorted(one for one in (tests / 'data').rglob('*.py') if one != Path(__file__).resolve()):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        names = named(tree)
        for one in tree.body:
            if not (isinstance(one, ast.Assign) and 'CUTS' in ast.unparse(one.targets[0])):
                found += [formats(node, names) for node in ast.walk(one)
                          if isinstance(node, (ast.Constant, ast.BinOp, ast.JoinedStr))]
    return [[text for text in texts if ' ' in text.strip()] for texts in found]


@functools.cache
def matched(refusal, text):
    # How well a text states a refusal: not at all, by its longest part, or by all its parts. Then the more words.
    way, longest = matcher(refusal)
    if longest not in text:
        return ()
    whole = bool(way.fullmatch(text))
    return (whole, len(refusal.replace(HOLE, ''))) if whole or len(longest.split()) > 5 else ()


@functools.cache
def matcher(refusal):
    # The form of a text that states the refusal, and the longest part of the refusal. The text can leave out a value at the start or at the end, and it can
    # start with the name of the tool. It can also state only the longest part, when that part has 6 words or more.
    parts = refusal.rstrip(EDGE).lstrip(EDGE[:-1]).split(HOLE)
    lead = re.match('[%s]*' % EDGE[:-1], refusal)[0]
    # A value at the start of a text holds no comma and no colon with a space after it.
    first = r'(?:(?:(?![:,] )[^\n])*?%s)?' % re.escape(lead.rpartition(HOLE)[2]) if HOLE in lead else ''
    last = r'(?:[ \n:,.].*)?' if refusal.rstrip(' \n:,.').endswith(HOLE) else '[ :,.]*'
    form = re.compile(r'(?:stops: |an error: |\0)*(?:[\w.]+\.py: )?' + first + '.*?'.join(map(re.escape, parts)) + last, re.S)
    return form, max(parts, key=len).strip(EDGE)


@functools.cache
def fits(texts, one):
    return {text: found for text in texts if (found := matched(text, one))}


def counts(texts, kept, tests):
    # The count of the tests of each refusal. A text that states 2 refusals is a test of the one with the most words.
    # The texts in kept are the same for each mode.
    found, new = dict.fromkeys(texts, 0), tuple(text for text in texts if text not in kept)
    for stated_texts in tests:
        mine = set()
        for one in set(stated_texts):
            fit = {**fits(kept, one), **fits(new, one)}
            most = max(fit.values(), default=())
            mine |= {text for text in fit if most and fit[text] == most}
        for text in mine:
            found[text] += 1
    return found


def told(tools, tests, change):
    # Each place that refuses with 1 text needs a test of its own.
    found, lines, seen = [], [], collections.Counter()
    for name, text in tools.items():
        mine, unread = refusals(name, text + change if name == 'shared.py' else text)
        found += mine
        for key, place in unread:
            seen[key] += 1
            lines += ['%s: the text of a refusal cannot be read' % place] * (seen[key] > UNREAD.get(key, 0))
    lines += ['%s: %s has no refusal whose text cannot be read' % key for key in sorted(UNREAD) if seen[key] < UNREAD[key]]
    places = {}
    kept = tuple(sorted({one for name, text in tools.items() if name != 'shared.py' for _, one in refusals(name, text)[0]}))
    for place, text in found:
        places.setdefault(text, []).append(place)
    for text, count in counts(list(places), kept, tests).items():
        mine = places[text]
        lines += ['%s: %d tests have the refusal of %d places: %s' % (
            ', '.join(mine), count, len(mine), text.replace(HOLE, '<value>').replace('\n', ' '))] * (count < len(mine))
    return len(found), lines


def main():
    root = Path(sys.argv[1]).resolve()
    tests = stated(root)
    tools = {name + '.py': text for name, text in sorted(toolset.Tools(root).whole().items())}
    for number, line in enumerate(sys.stdin, 1):
        count, lines = told(tools, tests, MODES[line.strip()])
        print('row %d:\n%s\nthe refusals: %d\n%d faults\nrow %d done' % (number, '\n'.join(lines), count, len(lines), number),
              flush=True)


if __name__ == '__main__':
    main()
