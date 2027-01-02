# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""call_graph checks C4 on the calls of the whole project: no function calls
itself, and none leaves through a jump.

It reads the syntax trees of clang, since a call through 3 files shows in no
text.

JUMPS       A C library can give setjmp another name, for example _setjmpex.
Given       held has the functions whose address stands in each place, in all
            trees together. A parameter gets those of each call. Files can
            share a type and not its header, so a field has the functions of
            each type with its name, in near. But if no code fills the field
            of the type in its own file, then others can fill it, and nothing
            tells their functions. That is known at the end of the first turns.
graph_of    2 trees can take different branches of 1 function, so it has the
            calls of both. A library calls each function that it gets, so such
            a call counts for the function that gives the address. If it gives
            its own one, the call is OWN too. untold has the calls whose
            functions nothing tells.
name_untold No fault, since a program can get a function from a library. The
            line says that the graph does not follow the call.
"""
from pathlib import Path

from building.build_setup import ready
from building.c.code_trees import code_of
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, none_of, taken
from core.report import report
from syntax.c.called_names import OWN, UNKNOWN, key_of

READS = ((CODE,), ('c',))
JUMPS = ('setjmp', 'longjmp', '_setjmp', '_longjmp', 'sigsetjmp', 'siglongjmp', '__sigsetjmp', '__builtin_setjmp',
         '__builtin_longjmp', '_setjmp3', '_setjmpex', '__mingw_setjmp', '__mingw_longjmp', '__intrinsic_setjmp',
         '__intrinsic_setjmpex')
LENDS = "'%s' gives its own address to a call, which can call it at once"


class Given:
    def __init__(self, parts):
        self.nodes = {key_of(*row[:3]) for part in parts for row in part['functions']}
        self.rows = [row for part in parts for row in part['flows']]
        self.passes = [row for part in parts for row in part['passes']]
        self.held, self.near, self.whole = {}, {}, False
        self.spread()
        self.whole = True
        self.spread()

    def spread(self):
        more = True
        while more:
            more = any([self.into(place, values) for place, values in self.rows]
                       + [self.into('p:%s:%d' % (key, at), values) for called, at, values, _, _ in self.passes
                          for key in self.functions(called) & self.nodes])

    def into(self, place, values):
        held = self.held.setdefault(place, set())
        before = len(held)
        held |= self.functions(values)
        if place.startswith('s:'):
            self.near.setdefault(place.partition('|')[2], set()).update(held)
        return len(held) > before

    def functions(self, values):
        levels, keys = [values], {}
        for level in levels:
            levels += [one[1] for one in level if isinstance(one, list)]
        for level in reversed(levels):
            keys[id(level)] = self.functions_in(level, keys)
        return keys[id(values)]

    def functions_in(self, values, inner):
        found = set()
        for one in values:
            if isinstance(one, list):
                keys = inner[id(one[1])]
                found |= {UNKNOWN} if keys - self.nodes else set()
                for key in keys & self.nodes:
                    found |= self.held.get('r:' + key, set())
            elif one.startswith('s:'):
                found |= self.near.get(one.partition('|')[2], set())
                found |= {UNKNOWN} if self.whole and not self.held.get(one) else set()
            else:
                found |= {one[2:]} if one.startswith('f:') else {one} if one == UNKNOWN else self.held.get(one, set())
        return found


def graph_of(parts):
    given, nodes, untold = Given(parts), {}, set()
    for path, name, static, at, calls, through in (row for part in parts for row in part['functions']):
        key = key_of(path, name, static)
        known = nodes.setdefault(key, (path, name, at, {}))
        known[3].update(dict.fromkeys(map(tuple, calls)))
        for place, values in through:
            found = given.functions(values)
            untold |= {(path, place, name)} if not found or UNKNOWN in found else set()
            known[3].update(dict.fromkeys((one, one.rpartition(':')[2], place) for one in found - {UNKNOWN}))
    for called, _, values, caller, at in given.passes:
        if caller in nodes and given.functions(called) - given.nodes:
            nodes[caller][3].update(dict.fromkeys((one, OWN if one == caller else one.rpartition(':')[2], at)
                                                  for one in given.functions(values) - {UNKNOWN}))
    return nodes, {key: list(row[3]) for key, row in nodes.items()}, untold


def cycles(nodes, edges):
    index, low, stack, found = {}, {}, [], []
    for first in sorted(nodes):
        waiting = [] if first in index else [(first, None)]
        while waiting:
            key, left = waiting.pop()
            if left is None:
                index[key] = low[key] = len(index)
                stack.append(key)
                left = iter([callee for callee, _, _ in edges[key] if callee in nodes])
            callee = next((one for one in left if one not in index), None)
            if callee is not None:
                waiting += [(key, left), (callee, None)]
                continue
            held = set(stack)
            low[key] = min([low[key]] + [low[one] for one, _, _ in edges[key] if one in held])
            if low[key] == index[key]:
                group = stack[stack.index(key):]
                del stack[stack.index(key):]
                if len(group) > 1 or any(one == key for one, _, _ in edges[key]):
                    found.append(sorted(group))
    return found


def line_of(root, path, at, texts):
    if path not in texts:
        texts[path] = (root / path).read_bytes()
    return texts[path].count(b'\n', 0, at) + 1


def faults(root, nodes, edges):
    found, texts = [], {}
    for group in cycles(nodes, edges):
        for key in group:
            path, name, at, _ = nodes[key]
            others = sorted(nodes[one][1] for one in group if one != key)
            what = "'%s' calls itself" % name if not others else "'%s' calls itself through %s" % (name,
                                                                                                   ', '.join(others))
            if not others and all(called == OWN for one, called, _ in edges[key] if one == key):
                what = LENDS % name
            found.append((path, line_of(root, path, at, texts), 'C4', what, name))
    for key, (path, name, _, _) in nodes.items():
        found += [(path, line_of(root, path, at, texts), 'C4', "'%s' calls %s" % (name, called), name)
                  for _, called, at in edges[key] if called in JUMPS]
    return sorted(set(found))


def name_untold(root, untold):
    texts = {}
    for path, line, name in sorted((path, line_of(root, path, at, texts), name) for path, at, name in untold):
        print("%s:%d: '%s' calls a function that no code of the project gives. Look if it can call '%s' again"
              % (path, line, name, name))
    if untold:
        print('calls that the graph does not follow: %d' % len(untold))


def main():
    args = arguments(*OF_BUILD)
    if not taken(args.root, *READS):
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root = Path(values['root'])
    code = code_of(args, config, values, 'calls', ('c',))
    nodes, edges, untold = graph_of(code.found['c'])
    name_untold(root, untold)
    report(['%s:%d: %s %s' % fault[:4] for fault in faults(root, nodes, edges)] + code.said(), len(code.seen))
