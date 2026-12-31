# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""dropped_results finds each call that stands alone although it gives a value.

givers_of   A function of ours gives a value if a `return` has one. The answer
            of a function that gives nothing is no value.
SILENT      The functions of Python that give nothing. Python tells it in no
            form that a program can read. So a function that is not here gives
            a value, and the rule python_answers calls each one of the list.
METHODS     The names of the methods of Python that give nothing, for an object
            whose class no line shows. A method of ours with such a name gives
            nothing too, else the name would say nothing.
VALUED      Some classes of Python give a value with a name of METHODS. Here is
            what makes an object of such a class. If the code uses that and no
            line shows the class of the object, the call is a fault. ANY is a
            text, since each file can make 1.
ours_give   An object is ours, or a module of ours, if no class of Python has
            the name of the method. A field with this name that can hold a
            function takes that proof away. Then all our functions with the
            name must agree.
never_back  The last line of such a function stops the tool, so nothing waits
            for its answer. A handler of the stop that goes on takes that away.
taken_calls A lambda and the end of a line take no answer. The `return` of a
            function that gives nothing takes none too.
lone_calls  A call that nothing explains is a fault too, so no gap is green.
"""
import ast
import builtins
import collections
import contextlib
import functools
import importlib
import sys
import types

from syntax.python.scopes import FUNCTIONS, is_plain, own_nodes, python_object, set_values

ANY = ''
ENDS = 'sys.exit', 'os._exit', 'os.abort', 'os.execv'
SILENT = frozenset((
    'print', 'setattr', 'delattr', 'sys.exit', 'sys.addaudithook', 'os._exit', 'os.abort', 'os.execv', 'os.rename',
    'os.replace', 'os.link', 'os.symlink', 'os.kill', 'os.killpg', 'os.close', 'os.mkdir', 'os.makedirs', 'os.rmdir',
    'os.unlink', 'os.remove', 'os.chmod', 'os.utime', 'os.sched_setaffinity', 'fcntl.flock', 'msvcrt.locking',
    '_winapi.CreateJunction', 'shutil.rmtree', 'shutil.copyfileobj', 'time.sleep', 'traceback.print_exc', 'json.dump',
    'socket.setdefaulttimeout', 'struct.pack_into', 'heapq.heappush'))
METHODS = frozenset((
    'append', 'extend', 'insert', 'remove', 'clear', 'sort', 'reverse', 'add', 'update', 'discard', 'difference_update',
    'intersection_update', 'appendleft', 'extendleft', 'close', 'flush', 'kill', 'terminate', 'start', 'join', 'set',
    'release', 'put', 'mkdir', 'rmdir', 'touch', 'unlink', 'chmod', 'writelines', 'notify', 'notify_all', 'extractall',
    'writestr', 'set_result', 'set_exception', 'bind', 'listen', 'settimeout', 'setsockopt', 'sendall', 'serve_forever',
    'shutdown', 'server_close', 'addfile',
    'send_error', 'send_response', 'send_header', 'end_headers', 'prepare', 'send_signal', 'reconfigure'))
SHARED = 'multiprocessing.managers', 'multiprocessing.Manager'
VALUED = {
    'add': ('decimal', 'mailbox', 'pstats'), 'append': ('imaplib',), 'bind': ('inspect', 'tkinter'), 'clear': SHARED,
    'close': (*SHARED, '_compression', 'asyncio', 'compression', 'concurrent.interpreters', 'email', 'imaplib',
              'os.popen', 'threading.serialize_iterator', 'types.coroutine', 'xml', 'xmlrpc'),
    'extend': ('zipfile._path',), 'insert': ('tkinter',),
    'flush': ('bz2.BZ2Compressor', 'compression', 'lzma.LZMACompressor', 'mailbox', 'zipfile.LZMACompressor',
              'zlib.compressobj', 'zlib.decompressobj'),
    'join': (ANY, 'str', 'bytes', 'bytearray', 'asyncio', 'collections.UserString'),
    'notify': SHARED, 'notify_all': SHARED,
    'prepare': ('concurrent.futures.interpreter', 'concurrent.futures.thread', 'logging.handlers'),
    'put': ('asyncio', 'concurrent.interpreters', 'pickle'), 'release': SHARED, 'sendall': ('ssl',),
    'serve_forever': ('asyncio',), 'set': (*SHARED, 'contextvars', 'tkinter'),
    'shutdown': SHARED[:1], 'sort': ('imaplib',),
    'start': ('re', 'unittest', 'xml'), 'update': ('profiling',),
    'writelines': ('bz2', 'codecs.EncodedFile', 'codecs.StreamReaderWriter', 'codecs.StreamRecoder', 'codecs.open',
                   'tempfile.SpooledTemporaryFile')}
INERT = (ast.Constant, ast.List, ast.Dict, ast.Set, ast.Tuple, ast.ListComp, ast.DictComp, ast.SetComp, ast.JoinedStr,
         ast.GeneratorExp, ast.BinOp, ast.UnaryOp, ast.Compare)
KEEPS = 'contextlib.suppress',
ALWAYS = '_io', '_thread', 'io', 'threading', 'subprocess', 'concurrent.futures', 'ctypes', 'socket'


def has_value(node, calls, givers):
    if isinstance(node, (ast.Yield, ast.YieldFrom)):
        return True
    if not isinstance(node, ast.Return) or node.value is None or ast.unparse(node.value) == 'None':
        return False
    left = [node.value]
    for value in left:
        left += [value.body, value.orelse] if isinstance(value, ast.IfExp) else []
    return any(not isinstance(value, (ast.Call, ast.IfExp)) or isinstance(value, ast.Call) and call_gives(
        value, calls, givers) is not False for value in left)


def givers_of(calls):
    ends = {key: [ast.Return(scope.node.body)] if isinstance(scope.node, ast.Lambda) else list(own_nodes(scope.node))
            for key, scope in calls.graph.inner.items() if isinstance(scope.node, (*FUNCTIONS, ast.Lambda))}
    givers, before = {*ends}, None
    while before != givers:
        before = givers
        givers = {key for key in before if any(has_value(node, calls, before) for node in ends[key])}
    return givers


def is_method(name):
    holder = python_object(name.rpartition('.')[0]) if '.' in name else None
    return holder is not None and not isinstance(holder, (types.ModuleType, type))


def can_be_called(value, calls):
    kind = calls.made_by(value)
    if isinstance(kind, str):
        return not is_plain(kind)
    return bool(calls.functions_at(kind, '__call__')) if kind else not isinstance(value, INERT)


@functools.cache
def called_fields(calls):
    found = set()
    for scope in calls.scopes.values():
        nodes = list(own_nodes(scope.node))
        inert = {id(target) for target, value in set_values(nodes) if not can_be_called(value, calls)}
        found.update(node.attr for node in nodes if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store)
                     and id(node) not in inert)
    return found


@functools.cache
def python_methods(modules):
    found = {name for one in vars(builtins).values() if isinstance(one, type) for name in dir(one)}
    for name in sys.stdlib_module_names.intersection(modules) | {*ALWAYS}:
        with contextlib.suppress(ImportError):
            found.update(inner for one in vars(importlib.import_module(name)).values() if isinstance(one, type)
                         for inner in dir(one))
    return found


@functools.cache
def functions_named(calls):
    found = collections.defaultdict(list)
    for key, scope in calls.scopes.items():
        above, _, name = key[1].rpartition('.')
        if isinstance(scope.node, FUNCTIONS) and above in ('', scope.owner and scope.owner[1]):
            found[name].append(key)
    return found


def ours_give(name, calls, givers):
    known = {key in givers for key in functions_named(calls)[name]}
    return known.pop() if len(known) == 1 and name not in called_fields(calls) and name not in python_methods(
        calls.modules) else None


@functools.cache
def makers_used(calls):
    found = {name for names in calls.libraries.values() for name in names.values()}
    for scope in calls.scopes.values():
        found.update(calls.library_name(node.func) or '' for node in own_nodes(scope.node)
                     if isinstance(node, ast.Call))
    return ['%s.' % name for name in found]


def valued(name, kind, calls):
    makers = tuple('%s.' % one if one else ANY for one in VALUED.get(name, ()))
    if kind:
        return isinstance(kind, str) and ('%s.' % kind).startswith(tuple(one for one in makers if one))
    return None if any(used.startswith(makers) for used in makers_used(calls)) else False


def gives_inside(call, calls):
    keys = calls.targets_of(call.func) if isinstance(call, ast.Call) else ()
    return any(isinstance(node, ast.Yield) and node.value for key in keys for node in own_nodes(calls.nodes[key])) \
        if keys else None


def call_gives(call, calls, givers):
    if isinstance(call.func, ast.Attribute) and call.func.attr == '__init__':
        return False
    if isinstance(call.func, ast.Attribute) and call.func.attr == 'enter_context' and call.args:
        return gives_inside(call.args[0], calls)
    keys = calls.targets_of(call.func)
    if keys:
        return any(key in givers or key[1].rpartition('.')[2] == '__init__' for key in keys)
    name = calls.library_name(call.func)
    if name:
        return name not in SILENT and not (name.rpartition('.')[2] in METHODS and is_method(name))
    if not isinstance(call.func, ast.Attribute):
        return None
    if call.func.attr in METHODS:
        return valued(call.func.attr, calls.kind_of(call.func.value), calls)
    return ours_give(call.func.attr, calls, givers)


def keeps_errors(item, calls):
    call = item.context_expr
    if not isinstance(call, ast.Call):
        return False
    kind = calls.made_by(call)
    leave = calls.functions_at(kind, '__exit__') if kind and not isinstance(kind, str) else ()
    keys = leave or calls.targets_of(call.func)
    inner = [node for key in keys for node in own_nodes(calls.nodes[key])]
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
        return all(key in stops for key in keys) if keys else calls.library_name(node.value.func) in ENDS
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


def taken_calls(calls, givers):
    stops = never_back(calls)
    for scope in calls.scopes.values():
        nodes = [scope.node, *own_nodes(scope.node)]
        parents = {inner: node for node in nodes for inner in ast.iter_child_nodes(node)}
        for node in nodes:
            above = takes(node, parents) if isinstance(node, ast.Call) else None
            if above and not isinstance(above, (ast.Expr, ast.Lambda)) and not (
                    isinstance(above, ast.Return) and scope.key not in givers) and call_gives(
                        node, calls, givers) is False and not ends_tool(ast.Expr(node), calls, stops):
                yield scope.key[0], node.lineno, '%s gives nothing, and the line takes its answer' % ast.unparse(
                    node.func)


def lone_calls(calls):
    givers = givers_of(calls)
    found = [(key[0], calls.line_of(key), "the method '%s' gives a value, and one of Python with this name gives "
              'none' % key[1]) for key in givers if key[1].rpartition('.')[2] in METHODS
             and calls.graph.inner[key].owner]
    found += taken_calls(calls, givers)
    for scope in calls.scopes.values():
        for node in own_nodes(scope.node):
            alone = node.value if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) else None
            given = call_gives(alone, calls, givers) if alone else False
            if given is not False:
                found.append((scope.key[0], node.lineno, ('the result of %s is dropped' if given else
                                                          'nothing shows what %s gives, and it stands alone')
                              % ast.unparse(alone.func)))
            if isinstance(node, ast.Assign) and all(ast.unparse(one) == '_' for one in node.targets):
                found.append((scope.key[0], node.lineno, 'a result is dropped with _'))
    return found
