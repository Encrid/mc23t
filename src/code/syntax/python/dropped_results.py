# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""dropped_results finds each call that stands alone although it gives a value.

givers_of   A function of ours gives a value if a `return` has one. The answer
            of a function that gives nothing is no value. Where no line shows
            that answer, nobody knows what the function gives.
value_gives The same for 1 `return`. Each side of an `if` in it counts.
call_gives  Each function that the call can reach tells it. If the line can
            reach one that no line shows, the answer is None.
gives_inside
            A `with` gets what the `yield` of the function gives. A function
            with no `yield` can give any object. So can one with `yield from`.
python_gives
            library_answers tells it for each function of Python, and for each
            method of a known class.
call_of     The `await` gives the answer of an `async` function. Without it,
            the call gives an object that never runs, and the line drops that.
never_back  The last line of such a function stops the tool, so nothing waits
            for its answer. A handler of the stop that goes on takes that away.
taken_calls A lambda, a `return` and the end of a line take no answer.
read_places A name of `_` that the code reads drops nothing.
lone_calls  The faults, and the calls whose answer no line shows. Those are
            only counted. A line with a different expression does no work. A
            name of `_` alone drops a value in each form that gives it. Only a
            loop needs 1.
"""
import ast

from syntax.python.function_calls import OPEN
from syntax.python.library_answers import asks_below, most_of, python_ends, python_gives
from syntax.python.scopes import FUNCTIONS, own_nodes
from syntax.python.value_flow import BOUND, FUNCTION, LIBRARY, NONE, OBJECT, OURS, SELF

WAITS = ast.Await, ast.Yield, ast.YieldFrom
GIVES_NAMES = ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr, ast.withitem
ENDS = 'sys.exit', 'os._exit', 'os.abort', 'os.execv'
KEEPS = 'contextlib.suppress',


def call_of(node):
    late = isinstance(node, ast.Await)
    call = node.value if late else node
    return (call, late) if isinstance(call, ast.Call) else None


def value_gives(node, calls, givers):
    told, left = set(), [node]
    for one in left:
        call = call_of(one) if isinstance(one, (ast.Call, ast.Await)) else None
        if isinstance(one, ast.IfExp):
            left += [one.body, one.orelse]
        elif isinstance(one, ast.Constant):
            told.add(one.value is not None)
        elif call:
            told.add(call_gives(*call, calls, givers))
        else:
            told.add(not isinstance(one, ast.Await) and (not isinstance(one, ast.Name) or calls.is_known(one)) or None)
    return most_of(told)


def givers_of(calls):
    ends = {key: [ast.Return(scope.node.body)] if isinstance(scope.node, ast.Lambda) else [
        one for one in own_nodes(scope.node) if isinstance(one, (ast.Return, ast.Yield, ast.YieldFrom))]
        for key, scope in calls.graph.inner.items() if isinstance(scope.node, (*FUNCTIONS, ast.Lambda))}
    givers, before = dict.fromkeys(ends, False), None
    while before != givers:
        before = givers
        givers = {key: most_of({False, *(not isinstance(one, ast.Return) or bool(one.value) and value_gives(
            one.value, calls, before) for one in nodes)}) for key, nodes in ends.items()}
    return givers


def gives_inside(call, calls):
    keys = calls.targets_of(call.func) if isinstance(call, ast.Call) else ()
    told = set()
    for key in keys:
        yields = [node for node in own_nodes(calls.graph.inner[key].node) if isinstance(node, WAITS[1:])]
        gives = any(isinstance(node, ast.Yield) and node.value for node in yields)
        told.add(gives or (None if not yields or any(isinstance(node, ast.YieldFrom) for node in yields) else False))
    return most_of(told)


def names_of_python(node, calls):
    name = calls.library_name(node)
    if name or not isinstance(node, ast.Attribute):
        return {name} if name else set()
    kind = calls.kind_of(node.value)
    return {'%s.%s' % (owner, node.attr) for owner in ([kind] if isinstance(kind, str) else calls.python_owners(node))}


def function_gives(key, late, calls, givers):
    if isinstance(calls.graph.inner[key].node, ast.AsyncFunctionDef):
        return givers[key] if late else True
    return None if late and givers[key] else givers[key]


def call_gives(call, late, calls, givers):
    if isinstance(call.func, ast.Attribute) and call.func.attr == '__init__':
        return False
    if isinstance(call.func, ast.Attribute) and call.func.attr == 'enter_context' and call.args:
        return gives_inside(call.args[0], calls)
    told, values = set(), calls.graph.read(call.func) - {NONE}
    for one in values if OPEN.isdisjoint(values) else ():
        if one[0] == FUNCTION:
            told.add(function_gives(one[1], late, calls, givers))
        elif one[0] in (OBJECT, SELF):
            keys = calls.functions_at(one[1], '__call__')
            told |= {function_gives(key, late, calls, givers) for key in keys} or {None}
        elif one[0] in (LIBRARY, BOUND):
            name = one[1] if one[0] == LIBRARY else '%s.%s' % one[1:3]
            told.add(calls.below_gives(call.func, givers) if asks_below(name) is not None else python_gives(name, late))
        else:
            told.add(None if late or one[0] != OURS else True)
    return most_of(told or {None})


def keeps_errors(item, calls):
    call = item.context_expr
    if not isinstance(call, ast.Call):
        return False
    kind = calls.made_by(call)
    leave = calls.functions_at(kind, '__exit__') if kind and not isinstance(kind, str) else ()
    keys = leave or calls.targets_of(call.func)
    inner = [node for key in keys for node in own_nodes(calls.graph.inner[key].node)]
    if leave:
        return any(isinstance(node, ast.Return) and getattr(node.value, 'value', node.value) for node in inner)
    return calls.library_name(call.func) in KEEPS or any(getattr(node, 'handlers', ()) for node in inner)


def last_lines(node, calls):
    left, found = [node], []
    for one in left:
        if isinstance(one, (ast.Try, ast.TryStar)):
            left += [(one.finalbody or one.orelse or one.body)[-1]]
            left += [handler.body[-1] for handler in one.handlers if not one.finalbody]
        elif isinstance(one, (ast.With, ast.AsyncWith)) and not any(
                keeps_errors(item, calls) for item in one.items):
            left.append(one.body[-1])
        else:
            found.append(one)
    return found


def ends_tool(node, calls, stops):
    if isinstance(node, (ast.Expr, ast.Return)) and isinstance(node.value, ast.Call):
        keys = calls.targets_of(node.value.func)
        names = names_of_python(node.value.func, calls) if not keys else ()
        return all(key in stops for key in keys) if keys else bool(names) and all(
            name in ENDS or python_ends(name) for name in names)
    return isinstance(node, ast.Raise)


def ends_all(node, calls, stops):
    return all(ends_tool(one, calls, stops) for one in last_lines(node, calls))


def never_back(calls):
    stops, before = set(), None
    while before != stops:
        before = stops
        stops = {key for key, node in calls.nodes.items() if isinstance(node, FUNCTIONS)
                 and ends_all(node.body[-1], calls, before) and all(
                     ends_tool(one, calls, before) for one in own_nodes(node)
                     if isinstance(one, ast.Return))}
    return stops


def takes(node, parents):
    above = parents.get(node)
    while isinstance(above, (ast.IfExp, ast.BoolOp)) and node is not getattr(above, 'test', None) and (
            isinstance(above, ast.IfExp) or node is above.values[-1]):
        node, above = above, parents.get(above)
    return above


def taken_calls(calls, givers, stops):
    for scope in calls.scopes.values():
        nodes = [scope.node, *own_nodes(scope.node)]
        parents = {inner: node for node in nodes for inner in ast.iter_child_nodes(node)}
        for node in nodes:
            late = isinstance(parents.get(node), ast.Await)
            above = takes(parents[node] if late else node, parents) if isinstance(node, ast.Call) else None
            if above and not isinstance(above, (ast.Expr, ast.Lambda, ast.Return)) and call_gives(
                    node, late, calls, givers) is False and not ends_tool(ast.Expr(node), calls, stops):
                yield scope.key[0], node.lineno, '%s gives nothing, and the line takes its answer' % ast.unparse(
                    node.func)


def dropped_names(node):
    given = getattr(node, 'targets', [getattr(node, 'target', getattr(node, 'optional_vars', None))])
    return given[:1] if isinstance(node, GIVES_NAMES) and given[0] and getattr(node, 'value', node) and all(
        map(is_unnamed, given)) else []


def is_unnamed(target):
    names = [one for one in ast.walk(target) if isinstance(one, (ast.Name, ast.Attribute, ast.Subscript))]
    return bool(names) and all(isinstance(one, ast.Name) and not one.id.strip('_') for one in names)


def read_places(calls):
    return {calls.graph.place_of(node.id, scope) for scope in calls.scopes.values() for node in own_nodes(scope.node)
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and not node.id.strip('_')}


def lone_value(value):
    text = isinstance(value, ast.Constant) and isinstance(value.value, (str, type(...)))
    return None if text or isinstance(value, WAITS) else \
        'the line gives a value that nothing uses: write an `if`, a loop or a call'


def lone_calls(calls):
    givers, stops = givers_of(calls), never_back(calls)
    found, unshown, kept = [*taken_calls(calls, givers, stops)], [], read_places(calls)
    for scope in calls.scopes.values():
        for node in own_nodes(scope.node):
            call = call_of(node.value) if isinstance(node, ast.Expr) else None
            what = lone_value(node.value) if isinstance(node, ast.Expr) and not call else None
            given = call_gives(*call, calls, givers) if call and not ends_tool(node, calls, stops) else False
            if given is None:
                unshown.append((scope.key[0], node.lineno, ast.unparse(call[0].func)))
            what = 'the result of %s is dropped' % ast.unparse(call[0].func) if given else what
            found += [(scope.key[0], node.lineno, what)] if what else []
            found += [(scope.key[0], one.lineno, 'a result is dropped with _') for one in dropped_names(node)
                      if not any(calls.graph.place_of(name.id, scope) in kept for name in ast.walk(one)
                                 if isinstance(name, ast.Name))]
    return found, unshown
