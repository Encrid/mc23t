# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""stated_claims judges the end and the output of a program against what the
settings state. A case and the proof of a package claim in the same words.

each_claim     Each part of the claims, with its name.
claims_checked A claim that holds nothing would be true for each program.
TESTS          What each claim asks. untrue gives the name of each one that is
               false.
"""
import re

from core.near_numbers import near_checked, near_lines
from core.report import die
from core.variables import expand, located


def claim_word(key, item):
    return str({'near': lambda: item['line'], 'files': lambda: item[0], 'order': lambda: 'of its lines'}.get(
        key, lambda: item)())


def each_claim(claims):
    found = []
    for key, value in claims.items():
        many = [value] if key == 'order' or not isinstance(value, (dict, list)) else value
        found += [(key, claim_word(key, item), item) for item in (many.items() if isinstance(many, dict) else many)]
    return [one for one in found if one[0] != 'inputs']


def claims_checked(claims, where):
    for key, value in claims.items():
        if value is False or value == [] or value == {}:
            die('%s states the claim %s, and it claims nothing' % (where, key))
    near_checked(claims, where)


def ordered(wanted, lines):
    rest = iter(lines)
    return all(any(line == one.strip() for one in rest) for line in wanted)


def holding(path, text):
    return path.is_file() and text in path.read_text(encoding='utf-8')


def same(path, said):
    return path.is_file() and path.read_text(encoding='utf-8') == said


TESTS = {
    'status': lambda value, code, said, values: code == value,
    'status_not': lambda value, code, said, values: code != value,
    'line': lambda line, code, said, values: expand(line, values) in said.split('\n'),
    'near': lambda claim, code, said, values: near_lines(claim, said.split('\n'), values),
    'has': lambda text, code, said, values: expand(text, values) in said,
    'refused': lambda text, code, said, values: expand(text, values) in said,
    'lacks': lambda text, code, said, values: expand(text, values) not in said,
    'matches': lambda text, code, said, values: re.search(expand(text, values), said, re.S),
    'matches_not': lambda text, code, said, values: not re.search(expand(text, values), said, re.S),
    'order': lambda lines, code, said, values: ordered([expand(line, values) for line in lines], said.split('\n')),
    'output': lambda path, code, said, values: same(located(path, values), said),
    'files': lambda pair, code, said, values: holding(located(pair[0], values), expand(pair[1], values))}


def untrue(claims, code, said, values):
    return ['%s %s' % (key, name) for key, name, item in each_claim(claims)
            if key in TESTS and not TESTS[key](item, code, said, values)]


def holds(claims, code, said, values):
    return not untrue(claims, code, said, values)
