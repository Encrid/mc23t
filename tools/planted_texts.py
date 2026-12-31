# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""planted_texts checks that each planted fault of a rule still finds its text.
It also checks that 2 rules with a store of 1 name state the same store.

A fault is a file of the tools, the text there and the text in its place.
After a repair of the tools, that text can be gone. The fault then proves
nothing, and only a run of the rule tells it. So each text must be in its file
1 time.

loaded   The faults of each system, as the rule makes them.
standing Each fault that stands in the source of the rule, also one of another
         system. A part that has no value before the rule runs is left out.
shared   All rules of a run have their stores in 1 place. So a name with 2
         contents gives a rule the folders of the other one.
named    Also stops if a fault names no claim of its rule.
"""
import ast
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PLAIN = (ast.Constant, ast.Name, ast.BinOp, ast.operator, ast.Tuple, ast.expr_context)
TOOLS, TESTS = HERE / 'src' / 'code', HERE / 'tests'
USED = 'projects.rule', 'core.report'


def value_of(node, rule):
    if not all(isinstance(one, PLAIN) for one in ast.walk(node)):
        return None
    try:
        return eval(compile(ast.Expression(node), rule.__file__, 'eval'), dict(vars(rule)))
    except (NameError, TypeError):
        return None


def loaded(rule):
    tables = [rule.FAULTS, *getattr(rule, 'FAULTS_OF', {}).values()]
    return {tuple(fault[:2]) for faults in tables for fault in faults.values()}


def standing(rule, tree):
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Tuple) and len(node.elts) > 2 and isinstance(node.ctx, ast.Load):
            file, old = (value_of(one, rule) for one in node.elts[:2])
            if isinstance(file, str) and isinstance(old, str) and file and (TOOLS / file).is_file():
                found.add((file, old))
    return found


def lost(rule, path, tree):
    for file, old in sorted(loaded(rule) | standing(rule, tree)):
        place = TOOLS / file
        times = place.read_text(encoding='utf-8').count(old) if place.is_file() else 0
        if times != 1:
            yield '%s: a planted fault finds its text %d times in src/code/%s: %s' % (path, times, file, old)


def shared(rule, path, known):
    for name, without in getattr(rule, 'STORES', {}).items():
        first, there = known.setdefault(name, (path, sorted(without)))
        if there != sorted(without):
            yield '%s: the store %s lacks %s, and in %s it lacks %s' % (
                path, name, ' '.join(sorted(without)), first, ' '.join(there))


def main():
    sys.path[:0] = [str(TESTS), str(TESTS / 'projects'), str(TOOLS)]
    rules, core_report = (importlib.import_module(name) for name in USED)
    faults, count, known = [], 0, {}
    for path in sorted(TESTS.glob('*/*.py'), key=Path.as_posix):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        if any(isinstance(one, ast.Assign) and getattr(one.targets[0], 'id', '') == 'FAULTS' for one in tree.body):
            name, count = path.relative_to(TESTS).with_suffix('').as_posix(), count + 1
            rule = importlib.import_module(name.replace('/', '.'))
            core_report.need_nothing(rules.named(rule), 'named')
            faults += lost(rule, path.relative_to(HERE).as_posix(), tree)
            faults += shared(rule, path.relative_to(HERE).as_posix(), known)
    core_report.report(faults, count, 'rules')


if __name__ == '__main__':
    main()
