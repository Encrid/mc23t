# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import fnmatch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import frame
import rules

TOOL, CHECK = 'python_style', 'check'
CUTS = {'longer': (TOOL, "if len(line) > limits['columns']]", "if len(line) > limits['columns'] + 1]"),
        'more-lines': (TOOL, "+ 1 > limits['lines']]", "> limits['lines']]"),
        'after-code': (TOOL, "[(node.lineno, 'P4', 'an import after the code')] if code else []", '[]'),
        'inner-import': (TOOL, "'P4', 'an import that is not at the top of the file'))", "'P4', 'an import'))"),
        'system-code': (TOOL, 'top.update(node.body + node.orelse)', 'code = True'),
        'no-else': (TOOL, 'top.update(node.body + node.orelse)', 'top.update(node.body)'),
        'one-system': (TOOL, "isinstance(node, ast.If) and 'sys.platform' in ast.unparse(node.test)", 'False'),
        'each-if': (TOOL, 'elif is_system_test(node) and all(', 'elif isinstance(node, ast.If) and all('),
        'star': (TOOL, "any(alias.name == '*' for alias in node.names)", 'False'),
        'any-order': (TOOL, 'zip(names[1:], keys[1:], keys) if key < last]', 'zip(names[1:], keys[1:], keys) if False]'),
        'one-library': (TOOL, "0 if name.split('.')[0] in sys.stdlib_module_names else 1", '0'),
        'function-name': (TOOL, "found.append((node.lineno, 'P5', \"the function '%s' is not in lowercase words\" % node.name))", 'pass'),
        'special-name': (TOOL, '\n                                                                            or SPECIAL.match(node.name)):', '):'),
        'class-name': (TOOL, 'if isinstance(node, ast.ClassDef) and not', 'if False and not'),
        'argument-name': (TOOL, 'if isinstance(node, ast.arg) and not LOWER', 'if False and not LOWER'),
        'module-name': (TOOL, 'for target in node.targets if isinstance(node, ast.Assign) else []:', 'for target in []:'),
        'no-shadow': (TOOL, 'if name in names]\n', 'if False]\n'),
        'import-shadow': (TOOL, "            names.update((alias.asname or alias.name).split('.')[0] for alias in node.names)", '            pass'),
        'argument-shadow': (TOOL, 'for node in ast.walk(function.args) if isinstance(node, ast.arg)}', 'for node in ()}'),
        'bare-except': (TOOL, 'isinstance(node, ast.ExceptHandler) and node.type is None', 'False'),
        'shell': (TOOL, "if 'shell' in words:", 'if False:'),
        'encoding': (TOOL, "if name in TEXT and builtin and 'encoding' not in words and not binary:", 'if False:'),
        'binary': (TOOL, " and not binary:", ':'),
        'own-open': (TOOL, "isinstance(node.func, ast.Name) or name != 'open'", 'True'),
        'no-twin': (TOOL, 'found += unique_of(trees)', 'pass'),
        'each-role': (TOOL, ' and node.name not in ROLES:', ':'),
        'no-row': (TOOL, 'and node.name not in rows]', 'and False]'),
        'no-document': (TOOL, "    if not doc.is_file():\n        return []\n    rows = set(ROW.findall(doc.read_text(encoding='utf-8')))",
                        "    rows = set(ROW.findall(doc.read_text(encoding='utf-8'))) if doc.is_file() else set()"),
        'no-excuse': (TOOL, 'if not excused(listed, fault[2], fault[0])]', ']'),
        'any-rule': (TOOL, "entry['rule'] == rule and ", ''),
        'no-stale': (TOOL, ' + exceptions.stale(listed)', ''),
        'one-place': (TOOL, "limits.get('places', PLACES)", 'PLACES'),
        'each-place': (TOOL, "PLACES = ('tools/*.py',)", "PLACES = ('*.py',)"),
        'lost-place': (TOOL, "            if not fnmatch.filter(files, place)]", '            if False]'),
        'turned': (TOOL, 'in sorted(found) if', 'in sorted(found, reverse=True) if'),
        'not-in-check': (CHECK, "'python_style', ", '')}
OWN, OTHER = ('ast', 'io', 'json', 're', 'zlib'), ('build', 'shared', 'zoo')
PLACES = ('tools/*.py', 'checks/c/*.py')
PATHS = ('tools/one.py', 'tools/two.py', 'checks/c/three.py', 'src/four.py')
CALLS = (('open(path)', 'open'), ("open(path, 'w')", 'open'), ("open(path, mode='r')", 'open'), ('path.read_text()', 'read_text'),
         ("path.write_text('x', newline='')", 'write_text'), ("open(path, 'rb')", None), ("open(path, mode='wb')", None),
         ("open(path, encoding='utf-8')", None), ("path.read_text(encoding='utf-8')", None), ('path.open()', None))


class File:
    # A Python file as its lines, with the faults that its writer knows. wrong tells if it can break a rule.
    def __init__(self, draw, reached, path, wrong):
        self.draw, self.reached, self.path, self.wrong = draw, reached, path, wrong
        self.lines, self.faults, self.names, self.own, self.count = [], [], [], [], 0

    def pick(self, items):
        return rules.pick(self.draw, items)

    def bad(self, one_in):
        return self.wrong and next(self.draw) % one_in == 0

    def name(self, form):
        self.count += 1
        return form % ('%s%d' % (Path(self.path).stem, self.count))

    def fault(self, rule, what, kind, line=None):
        self.faults.append((line or len(self.lines), rule, what))
        self.reached.append(kind)

    def imports(self):
        # Each import has a place in the order: the library of Python, then the other modules, each with import first.
        items = [(library, form, name) for library, names in enumerate((OWN, OTHER)) for form in (0, 1) for name in names
                 if next(self.draw) % 3 == 0]
        if self.bad(2) and len(items) > 1:
            at = next(self.draw) % (len(items) - 1)
            items[at], items[at + 1] = items[at + 1], items[at]
        for item in items:
            self.imported(item)
        if next(self.draw) % 3 == 0:
            self.lines += [self.pick(("if os.name == 'nt':", "if sys.platform == 'win32':")), '    import winreg']
            if next(self.draw) % 2:
                self.lines += ['else:', '    import fcntl']
                self.reached.append('an import in the else of a test of the system')
            self.reached.append('an import in a test of the system')
        elif self.bad(3):
            self.lines += ['if READY:', '    import later']
            self.fault('P4', 'an import that is not at the top of the file', 'an import in a different test')
            self.last_code = True
        if self.bad(3):
            self.lines.append('LIMIT = 1')
            self.imported((1, 1, 'zz'))
            self.fault('P4', 'an import after the code', 'an import after the code')
        elif next(self.draw) % 3 == 0 and not getattr(self, 'last_code', False):
            self.imported((1, 1, 'zz'))

    def imported(self, item):
        library, form, name = item
        star = form and self.bad(6)
        given = '%s_part' % name
        self.lines.append('from %s import %s' % (name, '*' if star else given) if form else 'import ' + name)
        if star:
            self.fault('P4', 'an import of *', 'an import of *')
        self.own.append('*' if star else given if form else name)
        if self.last and item < self.last:
            self.fault('P4', 'the import of %s is out of order' % name, 'an import out of order')
        self.last = item

    last = ()

    def constant(self):
        bad = self.bad(3)
        name = self.name('low_%s' if bad else 'HIGH_%s')
        name = name if bad else name.upper()
        self.lines.append(self.pick(('%s = 1', '%s, _REST = 1, 2')) % name)
        if bad:
            self.fault('P5', "the name '%s' of the module is not in uppercase words" % name, 'a name of the module')

    def kind(self):
        bad = self.bad(3)
        name = self.name('low_%s' if bad else 'Kind%s')
        self.lines += ['class %s:' % name]
        if bad:
            self.fault('P5', "the class '%s' is not in capitalized words" % name, 'the name of a class')
        self.lines += ['    def __init__(self):', '        self.at = 1']
        self.reached.append('a method with a name of Python')

    def function(self, name=None):
        bad = name is None and self.bad(4)
        name = name or self.name('Big%s' if bad else 'low_%s')
        argument = 'Path' if self.bad(5) else 'path'
        taken = self.pick(self.own) if self.bad(4) and self.own and '*' not in self.own else None
        self.lines.append('def %s(%s%s):' % (name, argument, ', %s=1' % taken if taken else ''))
        start = len(self.lines)
        if bad:
            self.fault('P5', "the function '%s' is not in lowercase words" % name, 'the name of a function')
        if argument == 'Path':
            self.fault('P5', "the argument 'Path' is not in lowercase words", 'the name of an argument')
        if taken:
            self.fault('P6', "'%s' takes the name of a function or an import of the module" % taken, 'an argument that takes a name')
            if taken != taken.lower():
                self.fault('P5', "the argument '%s' is not in lowercase words" % taken, 'the name of an argument')
        for _ in range(next(self.draw) % 4):
            self.statement()
        size = self.pick((40, 41, 42)) if next(self.draw) % 6 == 0 and self.wrong else 0
        self.lines += ['    at = 1'] * max(1, size - 1 - (len(self.lines) - start))
        length = len(self.lines) - start + 1
        if length > 40:
            self.fault('P3', "'%s' is %d lines, and 40 is the most" % (name, length), 'a long function', start)
        self.lines.append('')
        self.names.append((name, start))

    def statement(self):
        kind = next(self.draw) % 6
        if kind == 0:
            call, name = self.pick(CALLS) if self.wrong else self.pick(CALLS[5:])
            self.lines.append('    at = ' + call)
            self.reached.append('a call in bytes') if 'b' in call[-4:] else None
            self.reached += ['a method with the name open'] * (call == 'path.open()')
            if name:
                self.fault('P7', 'a call of %s that states no encoding' % name, 'a call with no encoding')
        elif kind == 1:
            bare = self.bad(2)
            self.lines += ['    try:', '        at = 1', '    except%s:' % ('' if bare else ' OSError')]
            if bare:
                self.fault('P7', 'an except that names no error', 'an except with no error')
            self.lines.append('        at = 2')
        elif kind == 2 and self.wrong:
            self.lines.append("    run('x', shell=False)")
            self.fault('P7', 'a call with shell', 'a call with shell')
        elif kind == 3 and self.wrong:
            self.lines.append('    import json')
            self.fault('P4', 'an import that is not at the top of the file', 'an import in a function')
        elif kind == 4 and self.wrong and self.own and '*' not in self.own:
            taken = self.pick(self.own)
            self.lines.append('    %s = 2' % taken)
            self.fault('P6', "'%s' takes the name of a function or an import of the module" % taken, 'a variable that takes a name')
        else:
            size = self.pick((119, 120, 121, 130)) if self.wrong else 120
            self.lines.append("    at = '" + 'x' * (size - 11) + "'")
            if size > 120:
                self.fault('P2', 'the line is %d columns, and 120 is the most' % size, 'a long line')


def written(draw, reached, path, wrong):
    file = File(draw, reached, path, wrong)
    file.imports()
    for _ in range(next(draw) % 5):
        rules.pick(draw, (file.constant, file.kind, file.function, file.function))()
    file.own = [one for one in file.own if one != '*']
    for name in ('main', 'reader') if wrong else ('main',):
        if next(draw) % 2:
            file.function(name)
    return file


def twins(files, reached):
    held = [(path, line) for path, file in files.items() for name, line in file.names if name == 'reader']
    for path, line in held if len(held) > 1 else ():
        others = ', '.join(other for other, _ in held if other != path)
        files[path].fault('P6', "the function 'reader' is also a function of %s" % others, 'a function of 2 files', line)
    reached += ['a role of 2 files'] * (sum(name == 'main' for file in files.values() for name, _ in file.names) > 1)


def rows_of(draw, file, reached, wrong):
    lost = [one for one in file.names if wrong and next(draw) % 3 == 0]
    for name, line in lost:
        file.fault('P8', "'%s' has no row in .toolchain/docs/three.py.md" % name, 'a function with no row', line)
    return ''.join('| `%s(path)` | A row. |\n' % name for name, line in file.names if (name, line) not in lost)


def excused(draw, faults, reached, wrong):
    # The exceptions of the project, and the faults that they leave.
    text, entries = '[project]\ntargets = ["x86_64-linux-gnu"]\n', []
    for _ in range(next(draw) % 3 if wrong else 0):
        rule, path = rules.pick(draw, ('P2', 'P4', 'P6', 'P7')), rules.pick(draw, ('tools/*', 'tools/one.py', '.toolchain/*'))
        if (rule, path) not in [one[:2] for one in entries]:
            entries.append((rule, path, text.count('\n') + 2))
            text += "\n[[style.exception]]\nrule = '%s'\npath = '%s'\nwhy = 'A reason.'\n" % (rule, path)
    left, used = [], set()
    for fault in faults:
        mine = next((one for one in entries if one[0] == fault[2] and fnmatch.fnmatch(fault[0], one[1])), None)
        used |= {mine} - {None}
        left += [] if mine else ['%s:%d: %s %s' % fault]
    stale = [one for one in entries if one not in used]
    reached += ['an exception that excuses a fault'] * bool(used) + ['an exception that excuses nothing'] * bool(stale)
    return text, left + [".toolchain/project.toml:%d: %s the exception for '%s' excuses nothing" % (line, rule, path)
                         for rule, path, line in stale]


def project(draw, number):
    wrong, reached = number % 4 != 0, []
    files = {path: written(draw, reached, path, wrong) for path in PATHS if next(draw) % 4}
    stated = rules.pick(draw, (None, PLACES, PLACES, (PLACES[1], 'gone/*.py')))
    judged = {path: file for path, file in sorted(files.items()) if any(fnmatch.fnmatch(path, one) for one in stated or PLACES[:1])}
    lost = ['[style.python] places names no file: ' + one for one in stated or () if not fnmatch.filter(files, one)]
    twins(judged, reached)
    held = {path: '\n'.join(file.lines) + '\n' for path, file in files.items()}
    if 'checks/c/three.py' in files and next(draw) % 4 == 0:
        reached.append('a tool with no document')
    elif 'checks/c/three.py' in files:
        held['.toolchain/docs/three.py.md'] = rows_of(draw, files['checks/c/three.py'], reached, wrong)
    faults = sorted((path,) + one for path, file in judged.items() for one in file.faults)
    held['.toolchain/project.toml'], lines = excused(draw, faults, reached, wrong)
    held['.toolchain/project.toml'] += "\n[style.python]\nplaces = ['%s']\n" % "', '".join(stated) if stated else ''
    lines = lost + lines
    reached += ['a file out of the places'] * (len(judged) < len(files)) + ['a place with no file'] * bool(lost)
    reached.append('a project with %s' % ('places of its own' if stated else 'no places'))
    reached.append('a project with %s' % ('faults' if lines else 'no fault'))
    return held, frame.reported(lines, len(judged)), reached


if __name__ == '__main__':
    frame.main('python_style', project, CUTS)
