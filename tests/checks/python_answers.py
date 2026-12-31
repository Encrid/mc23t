# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""python_answers: the lists of the functions of Python that give nothing are
true for the Python that runs the tools.

Python tells in no form that a program can read if a function gives a value. So
the rule P9 has lists by hand, and this rule makes the calls. A new version of
Python that gives a value where the old one gave none breaks it.

CALLS   A name and 1 call of it. The words before the last `; ` prepare it.
METHODS 1 method can be of many classes, so each of them has its own call.
ENDS    These calls never come back, so nobody can drop a value.
GIVES   Calls that give a value. The lists must not have them. For a method of
        METHODS, VALUED must name what makes the object.
MADE    The object of a class whose name has a `_` comes from a function.
givers  Reads the text of each class that Python has in Python itself.
NEEDS   What only 1 system has. On the other one nobody can call it.
LATER   The first version of Python that has the name.
SCRIPT  Prints each name and if its call gave a value.
"""
import ast
import json
import re
import subprocess
import sys
import sysconfig
from pathlib import Path

from projects.claims import claim

NOTHING, VALUE = 'a function of the lists gives nothing', 'a function that gives a value is not in the lists'
WHOLE, BACK = 'each name of the lists has a call here', 'a call of the lists that never comes back ends its program'
CLASSES = 'each class of Python that gives a value with a name of METHODS is in VALUED'
CLAIMS = NOTHING, VALUE, WHOLE, BACK, CLASSES
LIST = 'syntax/python/dropped_results.py'
FAULTS = {
    'a function with a value is in the list': (LIST, "'print', 'setattr',", "'print', 'os.getcwd', 'setattr',", VALUE),
    'a class with a value is not in its list': (LIST, "'flush': ('bz2.BZ2Compressor', ", "'flush': (", VALUE),
    'a class of a later version is not in its list': (LIST, "'sort': ('imaplib',),", '', CLASSES),
    'a name of the list has no call': (LIST, "'print', 'setattr',", "'print', 'os.sync', 'setattr',", WHOLE),
    'a call that ends its program is not in the list': (
        LIST, "'os.abort', 'os.execv', 'os.rename'", "'os.execv', 'os.rename'", BACK)}
FUNCTIONS = ast.FunctionDef, ast.AsyncFunctionDef
WINDOWS = sys.platform == 'win32'
FILE = "open('{word}.txt', 'w').close(); "
CALLS = {
    'print': "print('', end='', file=io.StringIO())", 'setattr': "setattr(Box, '{word}', 1)",
    'delattr': "setattr(Box, 'gone', 1); delattr(Box, 'gone')", 'sys.addaudithook': 'sys.addaudithook(lambda *_: None)',
    'os.rename': FILE + "os.rename('{word}.txt', '{word}.old')", 'os.close': 'os.close(os.dup(1))',
    'os.replace': FILE + "os.replace('{word}.txt', '{word}.new')", 'os.mkdir': "os.mkdir('{word}')",
    'os.link': FILE + "os.link('{word}.txt', '{word}.two')", 'os.symlink': "os.symlink('{word}', '{word}.link')",
    'os.kill': 'os.kill(begun().pid, signal.SIGTERM)', 'os.killpg': 'os.killpg(begun().pid, signal.SIGTERM)',
    'os.makedirs': "os.makedirs('{word}/one/two')", 'os.rmdir': "os.mkdir('{word}'); os.rmdir('{word}')",
    'os.unlink': FILE + "os.unlink('{word}.txt')", 'os.remove': FILE + "os.remove('{word}.txt')",
    'os.chmod': FILE + "os.chmod('{word}.txt', 0o600)", 'os.utime': FILE + "os.utime('{word}.txt')",
    'os.sched_setaffinity': 'os.sched_setaffinity(0, os.sched_getaffinity(0))',
    'fcntl.flock': "f = open('{word}', 'w'); fcntl.flock(f, fcntl.LOCK_EX)",
    'msvcrt.locking': "f = open('{word}', 'w'); msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)",
    '_winapi.CreateJunction': "os.mkdir('{word}'); _winapi.CreateJunction(os.path.abspath('{word}'), "
                              "os.path.abspath('{word}.link'))",
    'shutil.rmtree': "os.mkdir('{word}'); shutil.rmtree('{word}')", 'time.sleep': 'time.sleep(0)',
    'shutil.copyfileobj': "shutil.copyfileobj(io.StringIO('{word}'), io.StringIO())",
    'traceback.print_exc': 'traceback.print_exc(file=io.StringIO())', 'json.dump': 'json.dump(1, io.StringIO())',
    'socket.setdefaulttimeout': 'socket.setdefaulttimeout(None)',
    'struct.pack_into': "struct.pack_into('<I', bytearray(4), 0, 1)", 'heapq.heappush': 'heapq.heappush([], 1)'}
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
        'os.execv': "os.execv(sys.executable, [sys.executable, '-c', ''])"}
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
NEEDS = {'os.killpg': False, 'os.sched_setaffinity': False, 'fcntl.flock': False, 'os.symlink': False,
         'msvcrt.locking': True, '_winapi.CreateJunction': True}
MADE = {'os._wrap_close': 'os.popen', 'types._GeneratorWrapper': 'types.coroutine', '_pydecimal.Context': 'decimal',
        'threading.serialize_iterator': 'threading.serialize_iterator', 'pickle._Pickler': 'pickle',
        '_pyio.BufferedRWPair': '', 'unittest.mock._patch': 'unittest', 'unittest.mock._patch_dict': 'unittest',
        'mailbox._ProxyFile': 'mailbox', 'mailbox._singlefileMailbox': 'mailbox'}
SCRIPT = '''import json, sys
sys.path.insert(0, sys.argv[1])
from syntax.python.dropped_results import METHODS, SILENT, VALUED
sys.path.pop(0)
import bz2, collections, contextvars, graphlib, hashlib, heapq, http.server, inspect, io, lzma, os, pathlib
import queue, shutil, signal, socket, struct, subprocess, tarfile, threading, time, traceback, xml.etree.ElementTree
import zipfile, zlib
from concurrent import futures
if sys.version_info >= (3, 14):
    import compression.zstd
if os.name == 'nt':
    import _winapi, msvcrt
else:
    import fcntl
programs = []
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
def gave(text):
    *before, last = text.split('; ')
    exec('; '.join(before), globals())
    return eval(last, globals()) is not None
rows = [(at, name, gave(text)) for at, name, text in json.load(open('calls.json'))]
for one in programs:
    one.kill()
    one.wait()
print(json.dumps([rows, sorted(SILENT), sorted(METHODS), VALUED]))
'''


def rows_of(draw):
    rows = [('list', name, text) for name, text in CALLS.items() if NEEDS.get(name, WINDOWS) == WINDOWS]
    rows += [('method', name, text) for name, texts in METHODS.items() for text in texts]
    rows += [('value', name, text) for name, text in GIVES.items() if LATER.get(name, (0,)) <= sys.version_info]
    return [(kind, name, text.replace('{word}', '%s_%d' % (draw.word(), at)))
            for at, (kind, name, text) in enumerate(draw.order(rows))]


def gives_value(function):
    left = [function]
    while left:
        node = left.pop()
        if isinstance(node, (ast.AsyncFunctionDef, ast.Yield, ast.YieldFrom)) or isinstance(
                node, ast.Return) and node.value is not None and ast.unparse(node.value) != 'None':
            return True
        left += [one for one in ast.iter_child_nodes(node)
                 if not isinstance(one, (*FUNCTIONS, ast.Lambda, ast.ClassDef))]
    return False


def givers(methods):
    home = Path(sysconfig.get_path('stdlib'))
    begins = re.compile('^ +(?:async )?def (?:%s)[(]' % '|'.join(methods), re.M)
    for path in sorted(home.rglob('*.py'), key=Path.as_posix):
        parts = path.relative_to(home).with_suffix('').parts
        others = {'site-packages', 'test', 'idlelib'} & {*parts}
        text = '' if others else path.read_text(encoding='utf-8', errors='replace')
        for made in ast.walk(ast.parse(text)) if begins.search(text) else ():
            for one in made.body if isinstance(made, ast.ClassDef) else ():
                if isinstance(one, FUNCTIONS) and one.name in methods and gives_value(one):
                    yield one.name, '.'.join([*parts, made.name]).replace('.__init__', '')


def covered(name, maker, valued):
    return any(('%s.' % maker).startswith('%s.' % one) for one in valued.get(name, ()) if one)


def ended(world, place, words):
    return subprocess.run([sys.executable, *words], cwd=place, capture_output=True, encoding='utf-8', errors='replace',
                          stdin=subprocess.DEVNULL)


def holds(draw, world):
    place, code, rows = world.place / 'calls', world.tools.home / 'src' / 'code', rows_of(draw)
    place.mkdir(parents=True)
    with open(place / 'calls.json', 'w', encoding='utf-8') as out:
        json.dump(rows, out)
    done = ended(world, place, ['-c', SCRIPT, str(code)])
    claim(done.returncode == 0, '%s: %d: %s' % (NOTHING, done.returncode, done.stderr[-900:]))
    found, silent, methods, valued = json.loads(done.stdout.splitlines()[-1])
    listed = {*silent, *methods}
    wrong = ['%s: %s, as a %s' % (NOTHING, name, kind) for kind, name, gave in found if gave and kind != 'value']
    wrong += ['%s: %s' % (NOTHING, name) for kind, name, gave in found if kind == 'value' and not gave]
    wrong += ['%s: %s' % (VALUE, name) for name in GIVES if name in listed]
    wrong += ['%s: %s is not in the list of the classes with a value' % (VALUE, name) for name in GIVES
              if name.rpartition('.')[2] in methods and not covered(name.rpartition('.')[2], name, valued)]
    wrong += ['%s: %s of %s' % (CLASSES, name, made) for name, made in givers(methods)
              if MADE.get(made, made) and not covered(name, MADE.get(made, made), valued)]
    wrong += ['%s: %s' % (WHOLE, name) for name in sorted(listed - {*CALLS, *METHODS, *ENDS, *GIVES})]
    for name, text in ENDS.items():
        done = ended(world, place, ['-c', "import os, sys; %s; print('back')" % text])
        wrong += ['%s: %s' % (BACK, name)] * ('back' in done.stdout or name not in listed)
    claim(not wrong, *wrong)
    return repr(rows)
