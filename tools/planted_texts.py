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
         The first text of another row can be a whole program, and Linux gives
         an error for a name that is too long. So only a text in the form of
         PLACE is asked as a path: 1 line of few and short names.
shared   All rules of a run have their stores in 1 place. So a name with 2
         contents gives a rule the folders of the other one.
named    Also stops if a fault names no claim of its rule.
in_parts A case file can run the faults of a rule in parts. Together they must
         have each fault 1 time on each system. Else a fault never runs, and no
         case tells it. A rule with no case never runs either.
good_parts
         The same for the good form and the things of IN_PARTS. A rule with no
         such table always runs whole.
"""
import ast
import importlib
import re
import sys
import tomllib
from pathlib import Path

PLAIN = (ast.Constant, ast.Name, ast.BinOp, ast.operator, ast.Tuple, ast.expr_context)
TOOLS = Path(__file__).resolve().parents[1] / 'src' / 'code'
PLACE = re.compile(r'(?:[\w.-]{1,99}/){0,20}[\w.-]{1,99}', re.A)
USED = 'core.report', 'core.arguments'
RUNNER, ALL, PART = 'tests/projects/rule.py', 'faults', 'part'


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


def standing(rule, tree, tools):
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Tuple) and len(node.elts) > 2 and isinstance(node.ctx, ast.Load):
            file, old = (value_of(one, rule) for one in node.elts[:2])
            if isinstance(file, str) and isinstance(old, str) and PLACE.fullmatch(file) and (tools / file).is_file():
                found.add((file, old))
    return found


def lost(rule, path, tree, tools):
    for file, old in sorted(loaded(rule) | standing(rule, tree, tools)):
        place = tools / file
        times = place.read_text(encoding='utf-8').count(old) if place.is_file() else 0
        if times != 1:
            yield '%s: a planted fault finds its text %d times in src/code/%s: %s' % (path, times, file, old)


def shared(rule, path, known):
    for name, without in getattr(rule, 'STORES', {}).items():
        first, there = known.setdefault(name, (path, sorted(without)))
        if there != sorted(without):
            yield '%s: the store %s lacks %s, and in %s it lacks %s' % (
                path, name, ' '.join(sorted(without)), first, ' '.join(there))


def variants_of(case):
    false = case.get('false', {})
    return [(one.get('run', []), 'systems' in one) for one in (false if isinstance(false, list) else [false])]


def runs_of_all(tests):
    good, false = {}, {}
    for path in sorted((tests / 'cases').glob('*/*.toml'), key=Path.as_posix):
        for case in tomllib.loads(path.read_text(encoding='utf-8')).get('case', []):
            if RUNNER in case.get('run', []):
                good.setdefault(case['run'][2], []).append((case['run'], 'systems' in case))
                false.setdefault(case['run'][2], []).extend(variants_of(case))
    return good, false


def part_named(words, name, whole):
    if words[1:3] != [RUNNER, name] or words[6:7] != [ALL] or len(words) > 8:
        return None
    return words[7] if words[7:] else whole


def in_parts(rule, name, runs, rules):
    parts = [None if limited else part_named(words, name, rules.WHOLE_RULE) for words, limited in runs]
    if not parts:
        yield 'no case runs this rule'
    if None in parts:
        return (yield 'a false variant of its case does not run its faults on each system: %s' % (
            runs[parts.index(None)][0]))
    more = getattr(rule, 'FAULTS_OF', {})
    for system in more or ['each system']:
        faults = {**rule.FAULTS, **more.get(system, {})}
        taken = [rules.share_of(faults, part) for part in parts]
        for part in [part for part, mine in zip(parts, taken) if not mine]:
            yield 'its case runs the part %s, and that part has no fault on %s' % (part, system)
        for fault in faults:
            times = sum(mine.count(fault) for mine in taken)
            if times != 1 and parts:
                yield 'the parts %s of its case run a fault %d times on %s: %s' % (
                    ' '.join(parts), times, system, fault)


def good_parts(rule, runs, rules):
    things, parts = list(getattr(rule, 'IN_PARTS', [])), []
    for words, limited in runs:
        whole = not words[6:]
        if not things and not whole:
            yield 'its case runs a part of the good form, and the rule has no IN_PARTS: %s' % words
        elif things and (limited or not whole and (words[6] != PART or len(words) != 8)):
            yield 'a case does not run its part of the good form on each system: %s' % words
        else:
            parts.append(rules.WHOLE_RULE if whole else words[7])
    taken = [rules.share_of(things, part) for part in parts]
    if things and [] in taken:
        yield 'its case runs the part %s, and that part has nothing' % parts[taken.index([])]
    for thing in things if runs else []:
        times = sum(mine.count(thing) for mine in taken)
        if times != 1:
            yield 'the parts %s of its cases run a thing of IN_PARTS %d times: %s' % (' '.join(parts), times, thing)


def main():
    sys.path.insert(0, str(TOOLS))
    core_report, options = (importlib.import_module(name) for name in USED)
    root = options.arguments(*options.FOR_CHECKS).root
    tests = root / 'tests'
    sys.path[:0] = [str(tests), str(tests / 'projects')]
    rules = importlib.import_module('projects.rule')
    faults, count, known, (good, false) = [], 0, {}, runs_of_all(tests)
    for path in sorted(tests.glob('*/*.py'), key=Path.as_posix):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        if any(isinstance(one, ast.Assign) and getattr(one.targets[0], 'id', '') == 'FAULTS' for one in tree.body):
            name, count = path.relative_to(tests).with_suffix('').as_posix(), count + 1
            rule = importlib.import_module(name.replace('/', '.'))
            core_report.need_nothing(rules.named(rule), 'named')
            place = path.relative_to(root).as_posix()
            faults += lost(rule, place, tree, root / 'src' / 'code')
            faults += shared(rule, place, known)
            faults += ['%s: %s' % (place, one)
                       for one in (*in_parts(rule, name, false.get(name, []), rules),
                                   *good_parts(rule, good.get(name, []), rules))]
    core_report.report(faults, count, 'rules')


if __name__ == '__main__':
    main()
