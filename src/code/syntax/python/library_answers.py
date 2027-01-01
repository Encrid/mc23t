# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""library_answers tells if a function of Python itself gives a value. Most of
them have a text in Python, and the text states it. So no list has them.

SILENT      The functions in C that give nothing, for each module and class.
            Python tells it in no form that a program can read. The rule
            python_answers calls them, and it finds the ones that lack here.
class_with  The class that has the method. So a name of a class below finds it.
python_text The lines of a function, as Python reads them.
is_unsure   A decorator can change the answer. A class below can give the one
            that this class only says it has not.
twin_of     Python has some functions 2 times, in C and in Python. The one in C
            takes the name, and the text of the other one stays in the file.
sent_to     A `return` of a call gives what the other function gives. The name
            can be that of an object of the module. Its class has the method.
owner_in    `Base.read(self)` keeps the class of the object.
is_opened   The object is a file that `open` gives, also through a function.
            OPENED has each class that it can have.
is_stated   The text of the function says what it gives. SAYS takes no sentence
            with a condition, and none that only names a result or a value:
            that can be what the function gets.
python_gives
            None: no text shows it.
in_c_gives  A function in C gives a value if its own text says so. The public
            ones that are not in SILENT give one too, as python_answers proves.
most_of     1 part that gives a value is enough. 1 part that nobody knows takes
            the proof away.
asks_below  The function gives what a method gives that `getattr` finds on its
            own object, as `visit` does. These are the names that it takes if
            there is none.
python_ends The function only raises an error, so no line gets its answer.
is_async    A call of an `async` function only makes an object. The `await`
            gives the answer.
"""
import ast
import functools
import re
import sys
import types
from pathlib import Path

from syntax.python.scopes import FUNCTIONS, code_object, held_member, own_nodes, python_object

PLAIN = 'staticmethod', 'classmethod'
SLOTS = '__init__', '__del__', '__setitem__', '__delitem__', '__setattr__', '__delattr__', '__set__', '__delete__'
IN_C = types.BuiltinFunctionType, types.MethodDescriptorType, types.WrapperDescriptorType, types.MethodWrapperType
STATES = re.compile(r'\b(?:returns?|returned|returning|yields?)\b(?! None\.?\Z)|->(?! None)', re.I)
OPENED = '_io.TextIOWrapper', '_io.BufferedReader', '_io.BufferedWriter', '_io.BufferedRandom', '_io.FileIO'
MOST = 8
OWN_CLASS = re.compile(r'(?:type\(self\)|self\.__class__)\Z')
SAYS = re.compile(
    r'(?:\A|\. )(?:(?!\b(?:if|when|unless|may|can|returns?)\b)[^.])*\breturns? '
    r'(?!(?:(?:the|its|their|what|whatever|that) )?(?:same |return )?(?:results?|values?|None|what)\b)', re.I)
OPEN = ast.Call, ast.Await, ast.Attribute, ast.Subscript, ast.BoolOp, ast.NamedExpr
SILENT = {owner: frozenset(names.split()) for owner, names in {
    'builtins': 'breakpoint delattr exec print setattr',
    'asyncio': 'future_add_to_awaited_by future_discard_from_awaited_by sleep', 'atexit': 'unregister',
    'codecs': 'register register_error unregister', 'csv': 'register_dialect unregister_dialect', 'ctypes': 'resize',
    'decimal': 'setcontext',
    'faulthandler': 'cancel_dump_traceback_later dump_c_stack dump_traceback dump_traceback_later enable register',
    'fcntl': 'flock lockf', 'gc': 'disable enable freeze set_debug set_threshold unfreeze',
    'msvcrt': 'heapmin locking putch putwch ungetch ungetwch',
    'os': '_exit abort chdir chmod chown chroot close closerange eventfd_write execv execve fchdir fchmod fchown '
          'fdatasync fsync ftruncate grantpt initgroups kill killpg lchmod lchown link lockf login_tty mkdir mkfifo '
          'mknod posix_fadvise posix_fallocate putenv register_at_fork remove removexattr rename replace rmdir '
          'sched_setaffinity sched_setparam sched_setscheduler sched_yield set_blocking set_handle_inheritable '
          'set_inheritable setegid seteuid setgid setgroups setns setpgid setpgrp setpriority setregid setresgid '
          'setresuid setreuid setsid setuid setxattr startfile symlink sync tcsetpgrp truncate unlink unlockpt '
          'unsetenv unshare utime',
    'pickle': 'dump',
    'readline': 'add_history append_history_file clear_history insert_text parse_and_bind read_history_file '
                'read_init_file redisplay remove_history_item replace_history_item set_auto_history set_completer '
                'set_completer_delims set_completion_display_matches_hook set_history_length set_pre_input_hook '
                'set_startup_hook write_history_file',
    'resource': 'setrlimit', 'shutil': 'rmtree',
    'signal': 'pause pidfd_send_signal pthread_kill raise_signal siginterrupt',
    'socket': 'close setdefaulttimeout sethostname',
    'sqlite3': 'enable_callback_tracebacks register_adapter register_converter', 'ssl': 'RAND_add',
    'struct': 'pack_into',
    'sys': 'activate_stack_trampoline addaudithook audit deactivate_stack_trampoline displayhook excepthook exit '
           'remote_exec set_asyncgen_hooks set_coroutine_origin_tracking_depth set_int_max_str_digits '
           'set_lazy_imports set_lazy_imports_filter setdlopenflags setprofile setrecursionlimit setswitchinterval '
           'settrace unraisablehook',
    'syslog': 'closelog openlog syslog', 'termios': 'tcdrain tcflow tcflush tcsendbreak tcsetattr',
    'threading': 'excepthook', 'time': 'clock_settime clock_settime_ns sleep tzset',
    'tracemalloc': 'clear_traces reset_peak start stop', 'warnings': 'warn warn_explicit', '_winapi': 'CreateJunction',
    'winreg': 'CloseKey DeleteKey DeleteKeyEx DeleteTree DeleteValue DisableReflectionKey EnableReflectionKey '
              'FlushKey LoadKey SaveKey SetValue SetValueEx',
    'winsound': 'Beep MessageBeep PlaySound',
    'array.array': 'append byteswap clear extend frombytes fromfile fromlist fromunicode insert remove reverse tofile',
    '_asyncio.Future': 'add_done_callback set_exception set_result',
    '_asyncio.Task': 'add_done_callback print_stack set_name', '_blake2.blake2b': 'update',
    '_blake2.blake2s': 'update', 'builtins.BaseException': 'add_note',
    'builtins.bytearray': 'append clear extend insert remove resize reverse', 'builtins.dict': 'clear update',
    'builtins.frame': 'clear', 'builtins.FrameLocalsProxy': 'update',
    'builtins.list': 'append clear extend insert remove reverse sort', 'builtins.memoryview': 'release',
    'builtins.set': 'add clear difference_update discard intersection_update remove symmetric_difference_update '
                    'update',
    'collections.deque': 'append appendleft clear extend extendleft insert remove reverse rotate',
    'collections.OrderedDict': 'clear move_to_end update', '_contextvars.ContextVar': 'reset',
    'datetime.timezone': 'dst', 'decimal.Context': 'clear_flags clear_traps', '_io._IOBase': 'close flush writelines',
    '_io.BufferedRandom': 'close flush', '_io.BufferedReader': 'close flush', '_io.BufferedRWPair': 'close flush',
    '_io.BufferedWriter': 'close flush', '_io.BytesIO': 'close flush writelines', '_io.FileIO': 'close',
    '_io.IncrementalNewlineDecoder': 'reset setstate', '_io.StringIO': 'close',
    '_io.TextIOWrapper': 'close flush reconfigure', '_lsprof.Profiler': 'clear disable enable',
    'mmap.mmap': 'close flush madvise move resize set_name write_byte', 'pickle.PickleBuffer': 'release',
    '_pickle.Pickler': 'clear_memo dump',
    'pyexpat.xmlparser': 'SetAllocTrackerActivationThreshold SetAllocTrackerMaximumAmplification SetBase '
                         'SetBillionLaughsAttackProtectionActivationThreshold '
                         'SetBillionLaughsAttackProtectionMaximumAmplification SetReparseDeferralEnabled '
                         'UseForeignDTD',
    '_queue.SimpleQueue': 'put put_nowait', '_random.Random': 'seed setstate',
    'select.epoll': 'close modify register unregister',
    '_socket.socket': 'bind close connect listen sendall setblocking setsockopt settimeout shutdown',
    'sqlite3.Blob': 'close write',
    'sqlite3.Connection': 'backup close commit create_aggregate create_collation create_function '
                          'create_window_function deserialize enable_load_extension interrupt load_extension '
                          'rollback set_authorizer set_progress_handler set_trace_callback setconfig',
    'sqlite3.Cursor': 'close setinputsizes setoutputsize',
    '_ssl._SSLContext': 'load_cert_chain load_dh_params load_verify_locations set_ciphers set_ciphersuites '
                        'set_client_sigalgs set_default_verify_paths set_ecdh_curve set_groups '
                        'set_psk_client_callback set_psk_server_callback set_server_sigalgs',
    '_ssl.MemoryBIO': 'write_eof', '_struct.Struct': 'pack_into', '_thread.lock': 'release release_lock',
    '_thread.RLock': 'release', 'winreg.PyHKEY': 'Close', 'zoneinfo.ZoneInfo': 'clear_cache'}.items()}


@functools.cache
def text_of_module(name):
    path = getattr(sys.modules.get(name), '__file__', None) or ''
    return Path(path).read_text(encoding='utf-8') if path.endswith('.py') else ''


@functools.cache
def tree_of(name):
    return ast.parse(text_of_module(name))


@functools.cache
def by_line(name):
    return {min([node.lineno, *(one.lineno for one in node.decorator_list)]): node for node in ast.walk(tree_of(name))
            if isinstance(node, FUNCTIONS)}


@functools.cache
def defined_in(name):
    found = {}
    for node in tree_of(name).body:
        inner = node.body if isinstance(node, ast.ClassDef) else []
        found.update(('%s.%s' % (node.name, one.name), one) for one in inner if isinstance(one, FUNCTIONS))
        found.update({node.name: node} if isinstance(node, FUNCTIONS) else {})
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Name):
            found.update((ast.unparse(one), found[node.value.id]) for one in node.targets if node.value.id in found)
    return found


def class_with(name):
    above, _, last = name.rpartition('.')
    made = python_object(above) if above else None
    if made is None or isinstance(made, types.ModuleType):
        return above or 'builtins', last
    made = made if isinstance(made, type) else type(made)
    kind = next((one for one in made.__mro__ if last in vars(one)), made)
    return '%s.%s' % (kind.__module__, kind.__qualname__), last


def twin_of(name):
    words = name.split('.')
    at = next((at for at in range(len(words) - 1, 0, -1) if isinstance(
        python_object('.'.join(words[:at])), types.ModuleType)), 0)
    module, inner = '.'.join(words[:at]), '.'.join(words[at:])
    lines = text_of_module(module).splitlines() if at else []
    return defined_in(module).get(inner) if any(
        line.lstrip().startswith(('def %s(' % words[-1], words[-1] + ' = ')) for line in lines) else None


@functools.cache
def python_text(name):
    made = python_object(name)
    made = held_member(made, '__func__', made)
    code = code_object(made)
    if code is None:
        return None if made is None or isinstance(made, type) else twin_of(name)
    node = by_line(held_member(made, '__module__')).get(code.co_firstlineno)
    return node if node and node.name == code.co_name else None


def is_unsure(node):
    return any(ast.unparse(one) not in PLAIN for one in node.decorator_list) or any(
        isinstance(one, ast.Raise) and 'NotImplementedError' in ast.unparse(one) for one in own_nodes(node))


def names_bound(node):
    args = node.args
    return {one.arg for one in ast.walk(args) if isinstance(one, ast.arg)} | {
        one.id for one in own_nodes(node) if isinstance(one, ast.Name) and isinstance(one.ctx, ast.Store)}


def sent_to(name, node, call, own=None):
    above, words = own or name.rpartition('.')[0], OWN_CLASS.sub('cls', ast.unparse(call.func)).split('.')
    if words[0] in ('self', 'cls') and isinstance(python_object(above), type):
        return '.'.join([above, *words[1:]]) if len(words) < 3 else None
    if words[0] in names_bound(node) or not all(map(str.isidentifier, words)):
        return None
    module = held_member(python_object(name), '__module__')
    whole = '.'.join(words if python_object('%s.%s' % (module, words[0])) is None else [module, *words])
    return None if len(words) > 1 and python_object(whole) is None else whole


def owner_in(call, other, own):
    return own if call.args and ast.unparse(call.args[0]) == 'self' else other.rpartition('.')[0]


def is_opened(name, node, value, owner):
    with_it = [item.context_expr for one in own_nodes(node) if isinstance(one, ast.With) for item in one.items
               if item.optional_vars and ast.unparse(item.optional_vars) == ast.unparse(value)]
    left = [(name, node, one, owner) for one in with_it]
    for one, top, call, own in left:
        other = sent_to(one, top, call, own) if isinstance(call, ast.Call) else None
        if other and python_object(other) is open:
            return True
        inner = python_text(other) if other else None
        left += [(other, inner, each, owner_in(call, other, own)) for each in returned(inner)
                 if len(left) < MOST] if inner else []
    return False


def names_sent(name, node, value, own):
    if not isinstance(value, ast.Call):
        return []
    other = sent_to(name, node, value, own)
    if other is None and isinstance(value.func, ast.Attribute) and is_opened(name, node, value.func.value, own):
        return [('%s.%s' % (kind, value.func.attr), kind) for kind in OPENED]
    return [(other, owner_in(value, other, own))] if other else []


def is_shown_value(node, value):
    every, left = [*node.args.posonlyargs, *node.args.args], [value]
    wanted = {one.arg for one in every[:len(every) - len(node.args.defaults)]}
    for one in left:
        if isinstance(one, ast.IfExp):
            left += [one.body, one.orelse]
        elif isinstance(one, ast.Name) and one.id not in wanted:
            left += [made.value for made in own_nodes(node) if isinstance(made, ast.Assign) and not isinstance(
                made.value, ast.Name) and one.id in map(ast.unparse, made.targets) and made.value not in left]
        elif isinstance(one, ast.Name) or not isinstance(one, OPEN) and ast.unparse(one) != 'None':
            return True
    return False


def most_of(told):
    return True if True in told else None if None in told or not told else False


def returned(node):
    for one in own_nodes(node):
        if isinstance(one, (ast.Yield, ast.YieldFrom)):
            yield one
        if isinstance(one, ast.Return) and one.value is not None:
            yield one.value


def is_stated(node):
    return bool(SAYS.search(' '.join((ast.get_docstring(node) or '').split())))


def is_public(owner):
    module, _, kind = owner.rpartition('.')
    return owner in sys.stdlib_module_names and owner[0] != '_' or isinstance(python_object(owner), type) and (
        module[:1] != '_' or python_object('%s.%s' % (module[1:], kind)) is python_object(owner))


def in_c_gives(name, late):
    made, last = python_object(name), name.rpartition('.')[2]
    if isinstance(made, types.WrapperDescriptorType) and last in SLOTS:
        return False
    if isinstance(made, types.WrapperDescriptorType):
        return None if late else True
    is_told = STATES.search(str(held_member(made, '__doc__'))) or is_public(class_with(name)[0]) and last[0] != '_'
    return True if not late and (isinstance(made, type) or isinstance(made, IN_C) and is_told) else None


@functools.cache
def python_gives(name, is_waited):
    left, told = [(name, is_waited, name.rpartition('.')[0])], set()
    for one, waits, own in left:
        node, (owner, last) = python_text(one), class_with(one)
        is_async = isinstance(node, ast.AsyncFunctionDef)
        if is_async and not waits:
            told.add(True)
        elif last in SILENT.get(owner, ()):
            told.add(False)
        elif node is None or is_unsure(node):
            told.add(None if node else in_c_gives(one, waits))
        else:
            told.add(False)
            for value in returned(node):
                inner = value.value if isinstance(value, ast.Await) else value
                others, late = names_sent(one, node, inner, own), inner is not value or waits and not is_async
                left += [(other, late, kind) for other, kind in others if (other, late, kind) not in left]
                if not others and ast.unparse(inner) != 'None':
                    told.add(True if not late and (is_shown_value(node, value) or is_stated(node)) else None)
    return most_of(told)


@functools.cache
def asks_below(name):
    node = python_text(name)
    found = {one.targets[0].id: one.value.args[2:] for one in own_nodes(node) if isinstance(one, ast.Assign)
             and isinstance(one.targets[0], ast.Name) and isinstance(one.value, ast.Call)
             and ast.unparse(one.value.func) == 'getattr' and ast.unparse(one.value.args[0]) == 'self'} if node else {}
    asked = [found.get(value.func.id) if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) else None
             for value in returned(node)] if found else []
    return tuple(part.attr for one in asked for part in one if isinstance(part, ast.Attribute)) \
        if asked and None not in asked else None


@functools.cache
def python_ends(name):
    node = python_text(name)
    return node is not None and isinstance(node.body[-1], ast.Raise) and not any(
        isinstance(one, ast.Return) for one in own_nodes(node))
