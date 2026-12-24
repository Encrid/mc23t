# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ast
import re
import sys
import tomllib
from pathlib import Path

# each.py <root>: each refusal in the code of the tools needs a test that states its text: a claim of a case, or a text
# of a rule program. So a new refusal with no test fails. Each line of the standard input is a change of the tools.
STOPS, HOLE, EDGE = ('die', 'exit'), '\0', '\0 \n:,.'
NEW = "\n\ndef never():\n    die('%s is a refusal with no test' % 1)\n"
MODES = {'kept': '', 'new': NEW, 'new exit': NEW.replace('die', 'sys.exit'), 'joined': NEW.replace("'%s is", "'%s' + ' is"),
         'named': "\n\nLOST = {'a': 'a refusal by its name'}\n\n\ndef never():\n    die(LOST['a'])\n"}


def formats(node, names):
    # The texts of an expression, where each value that the text does not state is a hole.
    if isinstance(node, ast.Constant):
        return [re.sub(r'%(?:\.\d+)?[sdrf]', HOLE, str(node.value)).replace('%%', '%')]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return formats(node.left, names)
    if isinstance(node, ast.BinOp):
        return [one + two for one in formats(node.left, names) for two in formats(node.right, names)]
    if isinstance(node, ast.IfExp):
        return formats(node.body, names) + formats(node.orelse, names)
    if isinstance(node, ast.Dict):
        return [text for value in node.values for text in formats(value, names)]
    if isinstance(node, ast.Subscript):
        return formats(node.value, names)
    if isinstance(node, ast.Name) and node.id in names:
        return formats(names[node.id], names)
    return [HOLE]


def named(tree):
    return {one.targets[0].id: one.value for one in tree.body
            if isinstance(one, ast.Assign) and isinstance(one.targets[0], ast.Name)}


def refusals(name, text):
    # The line and the text of each refusal of a tool. A text with no word of its own is one of its caller.
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and node.args and getattr(node.func, 'attr', getattr(node.func, 'id', '')) in STOPS:
            for one in formats(node.args[0], named(tree)):
                if re.search(r'[a-z]{2}', one):
                    yield '%s:%d' % (name, node.lineno), one


def claimed(value):
    # Each text in the claims of a case. A pattern gives its text with no sign of a pattern. The texts of one list can
    # be the parts of one text.
    if isinstance(value, dict):
        return [text for key, one in value.items() for text in claimed(one)]
    if isinstance(value, list):
        joined = [HOLE.join(value)] if all(isinstance(one, str) for one in value) else []
        return joined + [text for one in value for text in claimed(one)]
    if not isinstance(value, str):
        return []
    return [value, re.sub(r'\\(.)|\[(\W)\]', r'\1\2', re.sub(r'(?<!\\)\.[+*]\??', HOLE, value))]


def stated(root):
    # The texts of the tests: the claims, and each text of a rule program that is not in its cuts. The claims about this
    # program state the refusals that it adds.
    texts, tests = [], root / '.toolchain' / 'tests'
    for path in sorted(one for one in (tests / 'cases').glob('*.toml') if one.name != 'refusals.toml'):
        for case in tomllib.loads(path.read_text(encoding='utf-8')).get('case', []):
            texts += claimed([one.get('claims', {}) for one in [case, *case.get('rows', [])]])
    for path in sorted(one for one in (tests / 'data').rglob('*.py') if one != Path(__file__).resolve()):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        names = named(tree)
        for one in tree.body:
            if not (isinstance(one, ast.Assign) and 'CUTS' in ast.unparse(one.targets[0])):
                texts += [text for node in ast.walk(one) if isinstance(node, (ast.Constant, ast.BinOp))
                          for text in formats(node, names)]
    return sorted({text for text in texts if ' ' in text.strip()})


def has_test(refusal, texts):
    # A test can leave out a value at the start or at the end. A test can also state only the longest part, when that
    # part has 6 words or more.
    parts = refusal.strip(EDGE).split(HOLE)
    form, longest = re.compile('.*?'.join(map(re.escape, parts)), re.S), max(parts, key=len).strip(EDGE)
    return any(longest in text and (len(longest.split()) > 5 or form.search(text)) for text in texts)


def main():
    root = Path(sys.argv[1]).resolve()
    texts = stated(root)
    tools = {path.name: path.read_text(encoding='utf-8') for path in sorted((root / '.toolchain' / 'tools').glob('*.py'))}
    for number, line in enumerate(sys.stdin, 1):
        count, lost = 0, []
        for name, text in tools.items():
            for place, one in refusals(name, text + MODES[line.strip()] * (name == 'shared.py')):
                count += 1
                lost += [] if has_test(one, texts) else ['%s: no test has the refusal: %s' % (place, one)]
        lines = [one.replace(HOLE, '<value>').replace('\n', ' ') for one in lost]
        print('row %d:\n%s\nthe refusals: %d\n%d with no test\nrow %d done' % (
            number, '\n'.join(lines), count, len(lost), number), flush=True)


if __name__ == '__main__':
    main()
