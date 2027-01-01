# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""python_answers: what the tools say of the functions of Python is true for the
Python that runs them.

Python tells in no form that a program can read if a function in C gives a
value. So the rule P9 has a list of them by hand, and this rule makes the calls.
A new version of Python that gives a value where the old one gave none breaks
it. The functions with a text in Python need no list, so some of them have a
call here too.

ROWS    python_answers.toml has the calls, for each module and each class.
TOLD    The tools must say the same as the call did.
COVERED The text of Python about a function in C can say that it gives something.
        If it does not, the function must be in the list, or in `values`. So a
        new function of a new version is found too. A call of curses needs a
        terminal, and nobody can call those of tkinter with no window.
SOME    The names that not each system or version of Python has.
METHODS 1 method can be of many classes, so each of them has its own call. The
        class of its object gives the name that the tools get.
ENDS    These calls never come back, so nobody can drop a value.
GIVES   Calls that give a value. The tools must never say that they give nothing.
givers  Reads the text of each class that Python has in Python itself. A method
        that gives a value with no call in it does so for the tools too.
LATER   The first version of Python that has the name.
SCRIPT  Prints each name and if its call gave a value.
"""
import ast
import json
import re
import subprocess
import sys
import sysconfig
import tomllib
from pathlib import Path

from projects.claims import claim

NOTHING, VALUE = 'a function of the lists gives nothing', 'a function that gives a value is not in the lists'
WHOLE, BACK = 'each name of the lists has a call here', 'a call of the lists that never comes back ends its program'
CLASSES = 'each method of a class of Python that gives a value does not give nothing for the tools'
PROVEN = 'a method that gives nothing gives no value for the tools'
TOLD = 'the tools know that a function gives nothing'
COVERED = 'each function of Python in C that states no answer is in a list'
CLAIMS = NOTHING, VALUE, WHOLE, BACK, CLASSES, PROVEN, TOLD, COVERED
ANSWERS = 'syntax/python/library_answers.py'
FAULTS = {
    'a function with a value is in the list': (ANSWERS, "'_exit abort chdir", "'_exit abort getcwd chdir", VALUE),
    'a class that gives a value is in the list with a method of it': (
        ANSWERS, "'_blake2.blake2b': 'update'", "'_bz2.BZ2Compressor': 'flush', '_blake2.blake2b': 'update'", VALUE),
    'a value of a method of Python is not read': (ANSWERS, 'if not others and ', 'if False and ', CLASSES),
    'a function in C whose text says None gives a value': (
        ANSWERS, "STATES.search(str(held_member(made, '__doc__')))", 'True', PROVEN),
    'a name of the list has no call': (ANSWERS, "'struct': 'pack_into'", "'struct': 'pack_into unpack'", WHOLE),
    'a call that ends its program is not in the list': (ANSWERS, "'_exit abort chdir", "'_exit chdir", BACK),
    'a function in C is not in the list': (ANSWERS, "'gc': 'disable enable freeze", "'gc': 'disable enable", COVERED),
    'the text of a function of Python is not read': (
        ANSWERS, '        elif node is None or is_unsure(node):\n', '        elif True:\n', TOLD),
    'a function that sends to a different one gives a value': (
        ANSWERS, 'other, own))] if other else []', 'other, own))] if False else []', TOLD),
    'a function in C hides its text in Python': (
        ANSWERS, 'None if made is None or isinstance(made, type) else twin_of(name)', 'None', TOLD)}
FUNCTIONS = ast.FunctionDef, ast.AsyncFunctionDef
WINDOWS = sys.platform == 'win32'
FILE = "open('{word}.txt', 'w').close(); "
ROWS = tomllib.loads(Path(__file__).with_suffix('.toml').read_text(encoding='utf-8'))
METHODS = {
    'append': ('[].append(1)', 'collections.deque().append(1)', 'bytearray().append(1)'), 'extend': ('[].extend([1])',),
    'insert': ('[].insert(0, 1)',), 'remove': ('[1].remove(1)', '{1}.remove(1)'), 'sort': ('[].sort()',),
    'clear': ('[].clear()', '{1: 1}.clear()', '{1}.clear()', 'threading.Event().clear()'),
    'reverse': ('[].reverse()',), 'add': ('set().add(1)',), 'discard': ('set().discard(1)',),
    'update': ('{}.update(a=1)', 'set().update([1])', 'hashlib.sha256().update(b"")', 'os.environ.update(A="1")'),
    'difference_update': ('{1}.difference_update([1])',), 'intersection_update': ('{1}.intersection_update([1])',),
    'appendleft': ('collections.deque().appendleft(1)',), 'extendleft': ('collections.deque().extendleft([1])',),
    'close': ('io.BytesIO().close()', 'socket.socket().close()', "open('{word}', 'w').close()",
              'begun().stdin.close()'),
    'flush': ('io.BytesIO().flush()', 'begun().stdin.flush()', 'sys.stdout.flush()'), 'kill': ('begun().kill()',),
    'terminate': ('begun().terminate()',), 'send_signal': ('begun().send_signal(signal.SIGTERM)',),
    'start': ('threading.Thread(target=int).start()', 'threading.Timer(0, int).start()'),
    'join': ('t = threading.Thread(target=int); t.start(); t.join()', 'queue.Queue().join()'),
    'set': ('threading.Event().set()',), 'put': ('queue.Queue().put(1)', 'queue.SimpleQueue().put(1)'),
    'release': ('s = threading.Lock(); s.acquire(); s.release()', 's = threading.RLock(); s.acquire(); s.release()',
                'threading.Semaphore().release()', 'memoryview(b"").release()'),
    'mkdir': ("pathlib.Path('{word}').mkdir()",), 'rmdir': ("os.mkdir('{word}'); pathlib.Path('{word}').rmdir()",),
    'touch': ("pathlib.Path('{word}').touch()",), 'unlink': (FILE + "pathlib.Path('{word}.txt').unlink()",),
    'chmod': (FILE + "pathlib.Path('{word}.txt').chmod(0o600)",), 'writelines': ("io.StringIO().writelines(['a'])",),
    'notify': ('c = threading.Condition(); c.acquire(); c.notify()',),
    'notify_all': ('c = threading.Condition(); c.acquire(); c.notify_all()',),
    'extractall': ("zipfile.ZipFile('{word}.zip', 'w').close(); zipfile.ZipFile('{word}.zip').extractall('.')",
                   "tarfile.open('{word}.tar', 'w').close(); "
                   "tarfile.open('{word}.tar').extractall('.', filter='data')"),
    'writestr': ("zipfile.ZipFile('{word}.zip', 'w').writestr('a', 'b')",),
    'set_result': ('futures.Future().set_result(1)',), 'set_exception': ('futures.Future().set_exception(OSError())',),
    'bind': ("socket.socket().bind(('127.0.0.1', 0))",), 'settimeout': ('socket.socket().settimeout(1)',),
    'listen': ("s = socket.socket(); s.bind(('127.0.0.1', 0)); s.listen()",),
    'setsockopt': ('socket.socket().setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)',),
    'sendall': ("s = socket.socketpair(); s[0].sendall(b'a')",), 'prepare': ('graphlib.TopologicalSorter().prepare()',),
    'serve_forever': ("s = http.server.HTTPServer(('127.0.0.1', 0), int); threading.Timer(0.1, s.shutdown).start(); "
                      's.serve_forever(0.01)',),
    'shutdown': ('futures.ThreadPoolExecutor().shutdown()', 's = socket.socketpair(); s[0].shutdown(socket.SHUT_RDWR)',
                 "s = http.server.HTTPServer(('127.0.0.1', 0), int); threading.Timer(0.1, s.serve_forever).start(); "
                 'time.sleep(0.3); s.shutdown()'),
    'server_close': ("http.server.HTTPServer(('127.0.0.1', 0), int).server_close()",),
    'addfile': ("tarfile.open('{word}.tar', 'w').addfile(tarfile.TarInfo('a'))",),
    'send_error': ('answer().send_error(404)',), 'send_response': ('answer().send_response(200)',),
    'send_header': ("a = answer(); a.send_response(200); a.send_header('b', 'c')",),
    'end_headers': ('a = answer(); a.send_response(200); a.end_headers()',),
    'reconfigure': ("sys.stdout.reconfigure(newline='')", "sys.stderr.reconfigure(errors='replace')")}
ENDS = {'sys.exit': 'sys.exit(3)', 'os._exit': 'os._exit(3)', 'os.abort': 'os.abort()',
        'os.execv': "os.execv(sys.executable, [sys.executable, '-c', ''])",
        'os.execve': "os.execve(sys.executable, [sys.executable, '-c', ''], os.environ)"}
GIVES = {
    'zlib.compressobj.flush': 'zlib.compressobj().flush()', 'zlib.decompressobj.flush': 'zlib.decompressobj().flush()',
    'bz2.BZ2Compressor.flush': 'bz2.BZ2Compressor().flush()',
    'lzma.LZMACompressor.flush': 'lzma.LZMACompressor().flush()',
    'compression.zstd.ZstdCompressor.flush': 'compression.zstd.ZstdCompressor().flush()',
    'os.popen.close': "os.popen('exit 3').close()", 'inspect.signature.bind': 'inspect.signature(lambda: 1).bind()',
    'contextvars.ContextVar.set': "contextvars.ContextVar('a').set(1)",
    'xml.etree.ElementTree.XMLParser.close': 'p = xml.etree.ElementTree.XMLParser(); p.feed("<a/>"); p.close()',
    'xml.etree.ElementTree.TreeBuilder.close': "t = xml.etree.ElementTree.TreeBuilder(); t.start('a', {}); t.end('a'); "
                                               't.close()',
    'os.getcwd': 'os.getcwd()', 'os.write': "os.write(os.open('{word}', os.O_CREAT | os.O_WRONLY), b'a')",
    'shutil.copy2': FILE + "shutil.copy2('{word}.txt', '{word}.two')", 'os.dup2': 'os.dup2(1, 9)',
    'setdefault': '{}.setdefault(1, 1)', 'pop': '[1].pop()', 'write': "io.StringIO().write('a')",
    'seek': 'io.BytesIO().seek(0)', 'acquire': 'threading.Lock().acquire()', 'wait': 'begun(0).wait()',
    'write_text': "pathlib.Path('{word}').write_text('a')", 'communicate': 'begun(0).communicate()',
    'rename': FILE + "pathlib.Path('{word}.txt').rename('{word}.new')",
    'submit': 'futures.ThreadPoolExecutor().submit(int)'}
LATER = {'compression.zstd.ZstdCompressor.flush': (3, 14)}
SCRIPT = '''import json, sys
sys.path.insert(0, sys.argv[1])
from syntax.python.library_answers import SILENT, python_gives, python_text
sys.path.pop(0)
import _random, argparse, array, ast, asyncio, atexit, builtins, bz2, cProfile, codecs, collections, contextvars
import csv, ctypes, datetime, decimal, faulthandler, gc, graphlib, hashlib, heapq, http.server, importlib, inspect
import io, logging, lzma, mmap, operator, os, pathlib, pickle, pyexpat, queue, random, re, select, shutil, signal
import socket, sqlite3, ssl, stat, struct, subprocess, tarfile, threading, time, traceback, tracemalloc, types
import warnings, xml.etree.ElementTree, zipfile, zlib, zoneinfo
from concurrent import futures
if sys.version_info >= (3, 14):
    import compression.zstd
if os.name == 'nt':
    import _winapi, msvcrt, winreg, winsound
else:
    import fcntl, readline, resource, syslog, termios
WITHOUT = {'antigravity', 'this', 'idlelib', 'test', 'turtledemo', 'turtle', 'tkinter', 'ensurepip', 'curses', 'nt',
           'posix'}
STATES = re.compile(r'\\b(?:returns?|returned|returning|yields?)\\b(?! None\\.?\\Z)|->(?! None)', re.I)
programs, kept = [], []
class Box:
    pass
class Answer(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
def answer():
    made = Answer.__new__(Answer)
    made.wfile, made.request_version, made.requestline, made.command = io.BytesIO(), 'HTTP/1.0', '', 'GET'
    return made
def begun(seconds=60):
    programs.append(subprocess.Popen(
        [sys.executable, '-c', 'import time; time.sleep(%d)' % seconds], stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True))
    return programs[-1]
def apart(text):
    return subprocess.run([sys.executable, '-c', 'import os, sys; sys.exit(%s is not None)' % text]).returncode or None
def made(name):
    open(name, 'w').close()
    return name
def handle(name):
    return os.open(name, os.O_CREAT | os.O_RDWR)
def waits():
    one = asyncio.new_event_loop().create_task(asyncio.sleep(0))
    one._log_destroy_pending = False
    return one
def heard():
    one = socket.socket()
    one.bind(('127.0.0.1', 0))
    one.listen()
    kept.append(one)
    return one
def table():
    one = sqlite3.connect(':memory:')
    one.execute('create table t(b)')
    one.execute('insert into t values (zeroblob(4))')
    one.commit()
    return one
def value_of(text):
    *before, last = text.split('; ')
    exec('; '.join(before), globals())
    return eval(last, globals())
def whole_name(kind, name, text):
    call = ast.parse(text.split('; ')[-1], mode='eval').body
    if kind == 'list' or not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)):
        return name
    owner = eval(ast.unparse(call.func.value), globals())
    if isinstance(owner, (type, types.ModuleType)):
        return name
    return '%s.%s.%s' % (type(owner).__module__, type(owner).__qualname__, call.func.attr)
def holds_name(owner, last, maker):
    if not maker:
        return hasattr(globals().get(owner), last)
    try:
        whole = value_of(maker)
    except (AttributeError, NameError):
        return False
    kind = whole if isinstance(whole, type) else type(whole)
    return hasattr(kind, last) and owner in ['%s.%s' % (one.__module__, one.__qualname__) for one in kind.__mro__]
def in_c():
    for name in sorted({*sys.stdlib_module_names, 'builtins'} - WITHOUT):
        try:
            module = importlib.import_module(name) if name[0] != '_' else None
        except ImportError:
            continue
        for word, one in vars(module).items() if module else ():
            if word[0] != '_' and isinstance(one, types.BuiltinFunctionType):
                yield one, name, word
            for kind in one.__mro__ if word[0] != '_' and isinstance(one, type) else ():
                yield from ((inner, '%s.%s' % (kind.__module__, kind.__qualname__), held) for held, inner in
                            vars(kind).items() if held[0] != '_' and isinstance(
                                inner, (types.MethodDescriptorType, types.ClassMethodDescriptorType)))
def unstated():
    named = collections.defaultdict(list)
    for one, owner, word in in_c():
        named[one].append((owner, word))
    return ['%s.%s' % names[0] for one, names in named.items() if not STATES.search(one.__doc__ or '') and not any(
        word in SILENT.get(owner, ()) for owner, word in names) and not python_text('%s.%s' % names[0])]
calls = json.load(open('calls.json'))
lacks = ['%s.%s' % (owner, last) for owner, last, maker, _ in calls['silent'] if not holds_name(owner, last, maker)]
rows = [(kind, name, value_of(text) is not None, python_gives(name, True) if kind == 'list' else python_gives(
    whole_name(kind, name, text), False)) for kind, name, text in calls['rows'] if name not in lacks]
for one in programs:
    one.kill()
    one.wait()
silent = ['%s.%s' % (owner, last) for owner, names in SILENT.items() for last in names]
wrong = [name for name in calls['givers'] if python_gives(name, False) is False]
print(json.dumps([rows, silent, wrong, lacks, unstated()]))
'''


def listed_rows():
    for owner, names in ROWS['functions'].items():
        for last, text in names.items():
            yield owner, last, '', text[1:] if text[:1] == '=' else joined(text, '%s.%s(%%s)' % (owner, last))
    for owner, (names, maker) in {owner: (names, names['made']) for owner, names in ROWS['classes'].items()}.items():
        for last, text in names.items():
            *before, whole = maker.split('; ')
            if last != 'made':
                yield owner, last, maker, '; '.join([*before, text[1:] if text[:1] == '=' else joined(
                    text, '%s.%s(%%s)' % (whole, last))])


def joined(text, call):
    *before, last = text.split('; ')
    return '; '.join([*before, call % last])


def rows_of(draw):
    rows = [('list', '%s.%s' % (owner, last), text) for owner, last, _, text in listed_rows()]
    rows += [('method', name, text) for name, texts in METHODS.items() for text in texts]
    rows += [('value', name, text) for name, text in GIVES.items() if LATER.get(name, (0,)) <= sys.version_info]
    return [(kind, name, text.replace('{word}', '%s_%d' % (draw.word(), at)))
            for at, (kind, name, text) in enumerate(draw.order(rows))]


def names_in(table):
    return {word if '.' in word else '%s.%s' % (owner, word) for owner, text in table.items() for word in text.split()}


def gives_value(function):
    left = [function]
    while left:
        node = left.pop()
        if isinstance(node, (ast.AsyncFunctionDef, ast.Yield, ast.YieldFrom)) or isinstance(
                node, ast.Return) and node.value is not None and ast.unparse(node.value) != 'None' and not any(
                    isinstance(one, ast.Call) for one in ast.walk(node)):
            return True
        left += [one for one in ast.iter_child_nodes(node)
                 if not isinstance(one, (*FUNCTIONS, ast.Lambda, ast.ClassDef))]
    return False


def givers():
    home = Path(sysconfig.get_path('stdlib'))
    begins = re.compile('^ +(?:async )?def (?:%s)[(]' % '|'.join(METHODS), re.M)
    for path in sorted(home.rglob('*.py'), key=Path.as_posix):
        parts = path.relative_to(home).with_suffix('').parts
        others = {'site-packages', 'test', 'idlelib'} & {*parts}
        text = '' if others else path.read_text(encoding='utf-8', errors='replace')
        for made in ast.walk(ast.parse(text)) if begins.search(text) else ():
            for one in made.body if isinstance(made, ast.ClassDef) else ():
                if isinstance(one, FUNCTIONS) and one.name in METHODS and gives_value(one):
                    yield '.'.join([*parts, made.name, one.name]).replace('.__init__', '')


def ended(world, place, words):
    return subprocess.run([sys.executable, *words], cwd=place, capture_output=True, encoding='utf-8', errors='replace',
                          stdin=subprocess.DEVNULL)


def told_faults(found, lacks, silent, unstated):
    called = {'%s.%s' % (owner, last) for owner, last, *_ in listed_rows()}
    idle = names_in(ROWS['uncalled']) | (names_in(ROWS['uncalled_on_windows']) if WINDOWS else set())
    values = {'%s.%s' % (owner, last) for owner, text in ROWS['values'].items() for last in text.split()}
    wrong = ['%s: %s' % (TOLD, name) for kind, name, _, told in found if kind == 'list' and told is not False]
    wrong += ['%s: %s' % (VALUE, name) for kind, name, _, told in found if kind == 'value' and told is False]
    wrong += ['%s: %s' % (VALUE, name) for name in sorted(values.intersection(silent))]
    wrong += ['%s: %s' % (WHOLE, name) for name in sorted({*silent} - {*lacks} - called - idle - {*ENDS})]
    wrong += ['%s: %s, and this Python lacks it' % (WHOLE, name) for name in sorted({*lacks} - names_in(ROWS['some']))]
    return wrong + ['%s: %s' % (COVERED, name) for name in sorted({*unstated} - values)]


def holds(draw, world):
    place, code, rows = world.place / 'calls', world.tools.home / 'src' / 'code', rows_of(draw)
    place.mkdir(parents=True)
    idle = names_in(ROWS['uncalled_on_windows']) if WINDOWS else ()
    with open(place / 'calls.json', 'w', encoding='utf-8') as out:
        json.dump({'rows': [row for row in rows if row[1] not in idle], 'givers': sorted({*givers()}),
                   'silent': [[*row] for row in listed_rows()]}, out)
    done = world.tools.stand(SCRIPT, code, cwd=place)
    claim(done.returncode == 0, '%s: %d: %s' % (NOTHING, done.returncode, done.stderr[-900:]))
    found, silent, mute, lacks, unstated = json.loads(done.stdout.splitlines()[-1])
    wrong = ['%s: %s, as a %s' % (NOTHING, name, kind) for kind, name, gave, _ in found if gave and kind != 'value']
    wrong += ['%s: %s' % (NOTHING, name) for kind, name, gave, _ in found if kind == 'value' and not gave]
    wrong += told_faults(found, lacks, silent, unstated)
    wrong += ['%s: %s' % (PROVEN, name) for kind, name, gave, told in found if kind != 'value' and told is True]
    wrong += ['%s: %s' % (CLASSES, name) for name in mute]
    for name, text in ENDS.items():
        done = ended(world, place, ['-c', "import os, sys; %s; print('back')" % text])
        wrong += ['%s: %s' % (BACK, name)] * ('back' in done.stdout or name not in silent)
    claim(not wrong, *wrong)
    return repr(rows)
