# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""forms holds the keys of each table of the settings and of the cases, and the
form of each value.

A tool uses a value with no question, so each value has its form before a tool
sees it. A value with another form would end the tool with an error of Python,
and that error does not name the file.

TABLES  A key with a wrong name stops the run too, since a key that nobody
        reads tests nothing. A key with ! must be there.
PLAIN   The forms with no parts. The name of a form is also its text.
fault   A form is a name of TABLES or PLAIN, or it is made of others. A pair is
        a list or a table whose parts have 1 form. A table of types selects
        the form by the type of the value.
known   Gives the table, or stops the tool at its first fault.
"""
import re

from core.report import die

TEXT, WORDS, COUNT, SIZE = 'a text', 'a text or nothing', 'a count of 1 or more', 'a number above 0'
NUMBER, YES, PATTERN, TABLE = 'a whole number', 'true or false', 'a regular expression', 'a table'
VALUE, LARGEST = 'a text, a number or a list of texts', 1e300
OR = ' or '
TEXTS, LINES, NAMED = ('list', TEXT), ('list', WORDS), ('each', WORDS)
CLAIMS = {'line': LINES, 'has': LINES, 'lacks': LINES, 'matches': ('list', PATTERN), 'matches_not': ('list', PATTERN),
          'order': LINES, 'refused': TEXTS, 'near': ('list', 'near claim'), 'output': TEXT}
ENDS = {**CLAIMS, 'status': NUMBER, 'status_not': NUMBER, 'files': NAMED}
RUN = {'stdin': WORDS, 'script': ('list', 'step of a script'), 'files': NAMED, 'folders': ('each', TEXTS),
       'fail': ('list', 'refused call'), 'fail_parts': TEXTS, 'hold': 'hold', 'ignore': TEXTS, 'helper': 'helper'}
FALSE = {**RUN, '!breaks': TEXT, 'run': TEXTS, 'refused': TEXTS, 'crash': YES}
PLACES = ('each', {str: TEXT, int: COUNT, list: TEXTS})
MODULE = {**dict.fromkeys(('sources', 'link', 'archives', 'include', 'inputs', 'flags', 'defines', 'manifest',
                           'beside'), TEXTS),
          **dict.fromkeys(('name', 'kind', 'part', 'target', 'commands', 'folder'), TEXT),
          **dict.fromkeys(('test', 'demand', 'path', 'unstamped'), YES), 'variants': ('list', 'module')}
SETTINGS = {
    'toolchain': {'repository': TEXT, 'commit': TEXT},
    'project': {'name': TEXT, 'license': TEXT, 'notice': LINES, 'targets': TEXTS},
    'check': {'layers': ('list', TEXTS), 'refuse': TEXTS, 'retired': NAMED, 'tags': TEXTS, 'more': TEXTS},
    'test': {'cases': TEXT, 'timeout': COUNT, 'workers': COUNT, 'memory_floor': NUMBER,
             'thread_start': SIZE, 'uses': ('each', {list: TEXTS, dict: 'use'}), 'refusal': PATTERN},
    'fail': {'calls': ('each', {str: WORDS, dict: ('each', TEXT)}), 'with': TEXTS},
    'leaks': {'memory': TEXTS, 'pairs': NAMED, 'kinds': ('each', 'kind of a resource'), 'with': TEXTS,
              'disposables': TEXTS},
    'branch_coverage': {'cuts': TEXTS},
    'package': {'include': TEXTS, 'link': TEXTS, 'proof': TEXT, 'run': ('list', 'start of a program')},
    'ci': {'packages': ('each', TEXTS)},
    'build': {'staged': YES, 'job_memory': NUMBER}}
WHOLE = {'variables': ('each', VALUE), 'debug': ('each', VALUE), 'targets': ('each', ('each', VALUE)),
         'kinds': ('each', TABLE), 'tools': ('each', TEXT), 'parts': ('each', 'part'), 'module': 'module',
         'compose': ('each', 'files of the deliverable'), 'own': ('each', TABLE), 'artifact': ('list', 'module'),
         'modules': ('list', 'module'), 'source': ('list', 'source')}
TABLES = {
    'file of cases': {'code': TEXTS, 'whole': YES, 'case': ('list', 'case')},
    'case': {**RUN, '!name': TEXT, '!run': TEXTS, 'claims': 'claims',
             'false': {dict: 'false', list: ('list', 'fault')},
             'slots': TEXT, 'apart': YES, 'rows': ('list', 'row'), 'sweep': TEXTS, 'process': TEXT, 'systems': TEXTS,
             'needs': TEXTS, 'reads': TEXT, 'seeds': ('list', NUMBER), 'cost': ('list', NUMBER), 'kind': TEXT,
             'catches': TEXT},
    'false': FALSE,
    'fault': {**FALSE, '!name': TEXT, 'systems': TEXTS},
    'row': {'!name': TEXT, '!in': WORDS, '!claims': 'claim of a row',
            '!false': {dict: 'false row', list: ('list', 'false row')},
            'refused': TEXTS, 'kind': TEXT, 'catches': TEXT},
    'false row': {'!in': WORDS, '!breaks': TEXT},
    'claims': {**ENDS, 'inputs': YES},
    'claim of a row': {**CLAIMS, 'inputs': YES},
    'claim of a helper': ENDS,
    'near claim': {'!line': TEXT, 'absolute': SIZE, 'relative': SIZE},
    'helper': {'run': TEXTS, 'wait': TEXT, 'stdin': WORDS, 'claims': 'claim of a helper'},
    'refused call': {'at': TEXT, 'trap': TEXT, 'after': TEXT},
    'hold': {'!at': TEXT, '!until': TEXT, '!times': COUNT},
    'step of a script': {'wait': TEXT, 'put': ('each', TEXT), 'remove': TEXTS, 'type': WORDS, 'close': TEXT,
                         'signal': TEXT, 'pause': SIZE},
    'step': {'run': LINES, 'cwd': TEXT, 'section': TEXT, 'text': WORDS, 'contains': TEXT, 'copy': TEXTS,
             'rename': TEXTS},
    'form of a kind': {'!output': TEXT, 'each': 'step', 'steps': ('list', 'step'), 'flags': LINES, 'probed': LINES,
                       'tested': LINES, 'always': YES, 'starts': ('list', LINES)},
    'source': {'!name': TEXT, '!url': TEXT, '!sha256': TEXT, '!into': TEXT, '!license': {str: TEXT, list: TEXTS},
               'top': TEXT, 'patches': TEXTS},
    'start of a program': {'!run': TEXTS, '!claims': 'claim of a program'},
    'claim of a program': {**CLAIMS, '!status': NUMBER, 'files': NAMED},
    'part': {'!name': TEXT, '!folder': TEXT, '!uses': TEXTS, '!third_party': TEXTS, 'package': 'package'},
    'module': MODULE,
    'artifact': {**MODULE, '!name': TEXT, '!kind': TEXT, '!sources': LINES},
    'files of the deliverable': {'from': TEXT, 'headers': TEXTS, 'into': TEXT, 'part': TEXT},
    'kind of a resource': {'takes': PLACES, 'gives': PLACES},
    'use': {'!files': TEXTS, '!slots': COUNT},
    **SETTINGS}


def is_pattern(value):
    try:
        return isinstance(value, str) and bool(re.compile(value))
    except re.error:
        return False


def is_amount(value, kinds=int):
    return isinstance(value, kinds) and not isinstance(value, bool)


PLAIN = {TEXT: lambda value: isinstance(value, str) and bool(value.strip()),
         WORDS: lambda value: isinstance(value, str),
         COUNT: lambda value: is_amount(value) and value > 0, NUMBER: is_amount, PATTERN: is_pattern,
         SIZE: lambda value: is_amount(value, (int, float)) and 0 < value < LARGEST,
         YES: lambda value: isinstance(value, bool), TABLE: lambda value: isinstance(value, dict),
         VALUE: lambda value: isinstance(value, (str, int, float)) or isinstance(value, list) and all(
             isinstance(one, str) for one in value)}


def spoken(form):
    left, words = [form], []
    while left:
        one = left.pop()
        if isinstance(one, dict):
            left += [part for each in reversed(one.values()) for part in (each, OR)][:-1]
        elif isinstance(one, tuple):
            words.append('%s, each part ' % {'list': 'a list', 'each': TABLE}[one[0]])
            left.append(one[1])
        else:
            words.append(one if one in PLAIN or one == OR else TABLE)
    return ''.join(words)


def fault(value, form, where):
    left, found = [(value, form, where)], None
    while left and not found:
        found, inner = fault_and_parts(*left.pop())
        left += reversed(inner)
    return found


def fault_and_parts(value, form, where):
    if isinstance(form, dict) and type(value) in form:
        return None, [(value, form[type(value)], where)]
    if isinstance(form, tuple) and isinstance(value, {'list': list, 'each': dict}[form[0]]):
        items = value.items() if form[0] == 'each' else enumerate(value, 1)
        return None, [(item, form[1], '%s.%s' % (where, at)) for at, item in items]
    if isinstance(form, str) and form in PLAIN and PLAIN[form](value):
        return None, []
    if isinstance(form, str) and form not in PLAIN and isinstance(value, dict):
        forms = {key.lstrip('!'): one for key, one in TABLES[form].items()}
        return table_fault(value, form, where), [(value[key], forms[key], '%s: %s' % (table_name(value, where), key))
                                                 for key in value if key in forms]
    return '%s must be %s, and not %s' % (where, spoken(form), repr(value)[:60]), []


def table_name(table, where):
    return '%s %s' % (where, table['name']) if isinstance(table.get('name'), str) else where


def table_fault(table, what, where):
    named, unknown = table_name(table, where), sorted(set(table) - {key.lstrip('!') for key in TABLES[what]})
    if 'env' in unknown:
        return '%s: a %s sets the environment with env: give the value as an argument, so that the case shows it' \
            % (named, what)
    if unknown:
        return '%s: a %s has no key %s' % (named, what, ' '.join(unknown))
    missing = [key[1:] for key in TABLES[what] if key.startswith('!') and key[1:] not in table]
    return '%s: the %s states no %s' % (named, what, missing[0]) if missing else None


def need_known(table, what, where):
    found = fault(table, what, where)
    if found:
        die(found)


def known(table, what, where):
    need_known(table, what, where)
    return table
