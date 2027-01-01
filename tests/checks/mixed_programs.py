# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""mixed_programs puts parts of right programs in the place of other parts. A
reader that takes the kind of a part for granted ends by an error there.

It runs as a program of its own, so the reader is that of the copy.

STARTS  Each program begins with 1 of them. Their forms are those at which a
        reader ended before, or near to one.
WRAPS   The value stays the same, and its node is of a different kind.
mixed   Each kind of place has the same chance, and then each place of it. So a
        place that programs seldom have comes as often as a usual one.
given   The same for the part that goes there: first its kind, then its text.
CHANGES The parts of 1 program that change.
right_programs
        Nothing runs them. `compile` of this Python says if the text is right.
read    Everything that python_style asks the reader for, and its checks of 1
        file.
watch   Names the program that takes the reader too long, and ends.
"""
import ast
import contextlib
import hashlib
import itertools
import json
import os
import threading
import time
import tomllib
import traceback
import warnings
from pathlib import Path

from checks.drawn_gaps import NODES
from checks.python import python_style
from projects.draw import Draw
from syntax.python.dropped_results import lone_calls
from syntax.python.function_calls import Calls

STARTS = ('''import dataclasses


@dataclasses.dataclass
class Row:
    name: str
    size: int = 0


def made(one):
    return Row(one, size=2)
''', '''class Case:
    def told(self, one):
        call = '{} {}'.format
        return call(self, one) + '{}'.format(one) + '%s' % one
''', '''def held(one):
    with one.lock(), open('a') as file:
        raise ValueError(file)
''', '''def outer(one):
    def inner():
        nonlocal one
        one = 1
    return inner
''', '''import ast


class Look(ast.NodeVisitor):
    def visit_Name(self, node):
        return node.id


def looked(one):
    call = Look().visit
    call(one)
    Look().visit(one)
''')
WRAPS = '({0} if one else {0})', '(two := {0})', '(lambda: {0})()', '[{0}][0]'
KEPT = Path(__file__).with_name('true_circles.toml')
TARGETS = ast.Name, ast.Attribute, ast.Subscript
CHECKS = 'imports_of', 'names_of', 'shadows_of', 'again_of', 'calls_of', 'broken_types'
CHANGES, LARGE, SHOWN = 8, 300, 3


def kinds_of(node):
    return ['stmt'] if isinstance(node, ast.stmt) else ['expr', 'target'] if isinstance(node, TARGETS) else [
        'expr'] if isinstance(node, ast.expr) and not isinstance(node, (ast.Starred, ast.Slice)) else []


def parts_by_kind(texts):
    found = {}
    for text in texts:
        for node in ast.walk(ast.parse(text)):
            kinds = kinds_of(node)
            text = ast.unparse(node) if kinds else ''
            for kind in kinds if len(text) < LARGE else ():
                found.setdefault(kind, {}).setdefault(type(node).__name__, {})[text] = None
    return {kind: [[*texts] for _, texts in sorted(rows.items())] for kind, rows in found.items()}


def places_of(tree):
    rows = {}
    for above in [one for one in ast.walk(tree) if not isinstance(one, ast.JoinedStr)]:
        for field, value in ast.iter_fields(above):
            for at, node in enumerate(value) if isinstance(value, list) else [(None, value)]:
                if isinstance(node, (ast.stmt, ast.expr)):
                    rows.setdefault((type(above).__name__, field), []).append((above, field, at, node))
    return [places for _, places in sorted(rows.items())]


def given(draw, above, node, parts):
    if isinstance(node, ast.stmt):
        return ast.parse(draw.pick(draw.pick(parts['stmt']))).body[0]
    is_target = isinstance(above, ast.pattern) or not isinstance(getattr(node, 'ctx', None) or ast.Load(), ast.Load)
    whole = ast.unparse(node) if not is_target and draw.happens() else ''
    text = draw.pick(WRAPS).format(whole) if whole else draw.pick(draw.pick(parts['target' if is_target else 'expr']))
    return ast.parse(text, mode='eval').body


def mixed(draw, texts, parts):
    tree = ast.parse('%s\n%s' % (draw.pick(STARTS), draw.pick(texts)))
    places = places_of(tree)
    for _ in range(CHANGES):
        above, field, at, node = draw.pick(draw.pick(places))
        new = given(draw, above, node, parts)
        if at is None:
            setattr(above, field, new)
        else:
            getattr(above, field)[at] = new
    return ast.unparse(tree)


def right_programs(draw, count, texts):
    parts, found, turn = parts_by_kind(texts), 0, 0
    while found < count:
        turn += 1
        with contextlib.suppress(SyntaxError, ValueError):
            text = mixed(draw.inner(str(turn)), texts, parts)
            if compile(text, 'mixed.py', 'exec', dont_inherit=True):
                found += 1
                yield text


def read(text):
    tree = ast.parse(text)
    trees, found = {'mixed.py': tree}, python_style.undefined_of(text, tree)
    for name in CHECKS:
        found += getattr(python_style, name)(tree)
    calls = Calls(trees)
    found += python_style.circles_told(calls)
    told = *lone_calls(calls), *python_style.cased_names(calls, trees)
    return sorted(map(repr, [*found, *itertools.chain(*told), *calls.untold(), *calls.blind()]))


def watch(begun, longest):
    while time.process_time() - begun[1] < longest:
        time.sleep(0.05)
    print('a mixed program takes the reader %d s of the processor: %s' % (longest, begun[0]), flush=True)
    os._exit(3)


def read_all(seed, count, longest):
    rows = tomllib.loads(KEPT.read_text(encoding='utf-8'))['program']
    texts = [*STARTS, *filter(None, NODES.values()), *(row['text'] for row in rows)]
    warnings.simplefilter('ignore')
    begun, ends, digest = ['', time.process_time()], {}, hashlib.sha256()
    threading.Thread(target=watch, args=(begun, int(longest)), daemon=True).start()
    for text in right_programs(Draw(int(seed), 'mixed'), int(count), texts):
        begun[:] = text, time.process_time()
        try:
            digest.update(repr((text, read(text))).encode())
        except Exception as error:
            last = traceback.extract_tb(error.__traceback__)[-1]
            ends[last.filename, last.lineno] = traceback.format_exc(), text
    print(json.dumps([digest.hexdigest(), [*ends.values()][:SHOWN]]))
