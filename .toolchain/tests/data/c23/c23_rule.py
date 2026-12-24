# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import fnmatch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import checks
import rules

TOOL, STYLE, CHECK = '.toolchain/tools/c23.py', '.toolchain/tools/style.py', '.toolchain/tools/check.py'
ENTRIES = '.toolchain/tools/exceptions.py'
# For each rule, the text that takes the place, and then the older spellings: as code, and as the fault names them.
OLDER = {
    'N1': ('nullptr', ('void *p = NULL;', 'NULL')),
    'N2': ('nothing: bool, true and false are keywords', ('#include <stdbool.h>',) * 2, ('#  include<stdbool.h>', '# include<stdbool.h>')),
    'N3': ('bool', ('_Bool b;', '_Bool')),
    'N4': ('alignof', ('int a = _Alignof(int);', '_Alignof')),
    'N5': ('alignas', ('_Alignas(8) char c;', '_Alignas')),
    'N6': ('static_assert', ('_Static_assert(1);', '_Static_assert')),
    'N7': ('thread_local', ('_Thread_local int t;', '_Thread_local'), ('THREAD_LOCAL int t;', 'THREAD_LOCAL')),
    'N8': ('[[noreturn]]', ('_Noreturn void stop(void);', '_Noreturn')),
    'N9': ('an attribute in brackets: [[gnu::...]], [[clang::...]]', ('int y __attribute__((packed));', '__attribute__'),
           ('__declspec(noinline) int f(void);', '__declspec')),
    'N10': ('a named enum with its width: enum name : uint32_t {', ('enum { A };', 'enum {'), ('enum{ A };', 'enum{'),
            ('enum : uint8_t { A };', 'enum : uint8_t {')),
    'N11': ('the enum with its width stated: enum name : uint32_t {', ('enum kind { A };', 'enum kind {'),
            ('enum kind\n{ A };', 'enum kind {')),
    'N12': ('[[maybe_unused]] where the parameter is declared', ('(void)x;', '(void)x;'), ('(void) x ;', '(void) x ;')),
    'N13': ('= {}', ('int a[2] = {0};', '= {0};'), ('int a[2] = { 0 }, b;', '= { 0 },'))}
CUTS = {
    'no-n1': (TOOL, "    'N1': (r'", "    'N1': (r'(?!)(?:)"),
    'no-n2': (TOOL, "    'N2': (r'", "    'N2': (r'(?!)(?:)"),
    'no-n3': (TOOL, "    'N3': (r'", "    'N3': (r'(?!)(?:)"),
    'no-n4': (TOOL, "    'N4': (r'", "    'N4': (r'(?!)(?:)"),
    'no-n5': (TOOL, "    'N5': (r'", "    'N5': (r'(?!)(?:)"),
    'no-n6': (TOOL, "    'N6': (r'", "    'N6': (r'(?!)(?:)"),
    'no-n8': (TOOL, "    'N8': (r'", "    'N8': (r'(?!)(?:)"),
    'no-n10': (TOOL, "    'N10': (r'", "    'N10': (r'(?!)(?:)"),
    'no-n11': (TOOL, "    'N11': (r'", "    'N11': (r'(?!)(?:)"),
    'no-n12': (TOOL, "    'N12': (r'", "    'N12': (r'(?!)(?:)"),
    'no-n13': (TOOL, "    'N13': (r'", "    'N13': (r'(?!)(?:)"),
    'one-thread': (TOOL, r'|\bTHREAD_LOCAL\b', ''),
    'one-attribute': (TOOL, r'|\b__declspec\b', ''),
    'other-thread': (TOOL, r'\b_Thread_local\b|', ''),
    'other-attribute': (TOOL, r'\b__attribute__\b|', ''),
    'spaced-enum': (TOOL, r'\benum\s*(?::', r'\benum\s+(?::'),
    'no-width': (TOOL, r'\benum\s*(?::[^{;]*)?\{', r'\benum\s*\{'),
    'each-call': (TOOL, r"[A-Za-z_]\w*\s*;', '[[maybe", r"[A-Za-z_]\w*', '[[maybe"),
    'part-of-name': (TOOL, r"(r'\bNULL\b'", "(r'NULL'"),
    'text': (TOOL, 'code = Source(path, text).plain', 'code = text'),
    'no-directive': (TOOL, 'Source(path, text).plain', 'Source(path, text).code'),
    'on-2-lines': (TOOL, "' '.join(m.group(0).split())", 'm.group(0)'),
    'from-0': (TOOL, "code.count('\\n', 0, m.start()) + 1", "code.count('\\n', 0, m.start())"),
    'only-c': (STYLE, "path.endswith(('.c', '.h')) and not path.startswith('third", "path.endswith('.c') and not path.startswith('third"),
    'each-file': (STYLE, " and not path.startswith('third_party/'))", ')'),
    'no-excuse': (TOOL, 'if not excused(listed, fault[0], fault[2])]', ']'),
    'any-rule': (TOOL, "entry['rule'] == rule and ", ''),
    'any-path': (TOOL, ' and exceptions.is_path(entry, path)', ''),
    'first-entry': (TOOL, 'found = exceptions.used(entry)', 'return exceptions.used(entry)'),
    'no-stale': (TOOL, ' + exceptions.stale(listed)', ''),
    'no-why': (ENTRIES, "NEEDED = ('rule', 'path', 'why')", "NEEDED = ('rule', 'path')"),
    'any-key': (ENTRIES, '    if unknown:', '    if False:'),
    'other-rule': (ENTRIES, "    if entry['rule'] not in rules:", '    if False:'),
    'one-place': (ENTRIES, "return shared.ORIGIN.get(id(entry), '.toolchain/project.toml:1')", "return '.toolchain/project.toml:1'"),
    'not-in-check': (CHECK, "'c23', ", '')}
GOOD = ('void *p = nullptr;', 'bool b = true;', 'int a = alignof(int);', 'enum kind : uint8_t { A };', 'int a[2] = {};',
        'int a[2] = {0, 1};', '(void)call(x);', 'int NULLS;', 'int my_Bool;', '[[noreturn]] void stop(void);')
HIDDEN = ('// %s', '/* %s */', '/* a\n   %s */ int x;', 'const char *s = "%s";')
PATHS = ('src/a.c', 'src/b/c.h', 'include/d.h', 'tests/e.c', 'src/f.txt', 'third_party/g/h.c')
PATTERNS = ('src/*', 'src/a.c', 'include/*')


def source(draw, wrong, reached):
    # The lines of a file and its faults. The tool names the faults of a file in the order of the rules.
    lines, faults = [], []
    for _ in range(next(draw) % 6):
        rule = rules.pick(draw, (*OLDER, 'N1', 'N1', 'N1'))
        text, named = rules.pick(draw, OLDER[rule][1:])
        kind = next(draw) % 4
        if kind == 0 or not wrong and kind > 1:
            lines.append(rules.pick(draw, GOOD))
            reached.append('a line of C23')
        elif kind == 1:
            lines += (rules.pick(draw, HIDDEN) % text.replace('\n', ' ')).split('\n')
            reached.append('a text that is no code')
        else:
            faults.append((list(OLDER).index(rule), len(lines) + 1, rule, named))
            lines += text.split('\n')
            reached += ['the text ' + named] + ['a text on 2 lines'] * ('\n' in text)
    return '\n'.join(lines) + '\n', [one[1:] for one in sorted(faults)]


def entry(draw, reached):
    # An exception, and its fault if it has a wrong form.
    rule, path = rules.pick(draw, ('N1', 'N1', 'N3', 'N10')), rules.pick(draw, PATTERNS)
    kind = rules.pick(draw, ('good', 'good', 'good', 'good', 'no reason', 'a key', 'a rule'))
    text = "\n[[c23.exception]]\nrule = '%s'\npath = '%s'\n" % ('F1' if kind == 'a rule' else rule, path)
    text += '' if kind == 'no reason' else "why = 'A reason.'\n"
    text += "function = 'one'\n" if kind == 'a key' else ''
    fault = {'no reason': "the exception for '%s' states no why" % path, 'a key': 'the exception has no key function',
             'a rule': "the exception for '%s' names the rule F1, and [[c23.exception]] takes %s" % (path, ', '.join(OLDER))}
    reached += ['an exception with %s that it must not have' % kind] * (kind in ('a key', 'a rule'))
    reached += ['an exception with no reason'] * (kind == 'no reason')
    return text, rule, path, fault.get(kind)


def project(draw, number):
    wrong, reached, found, listed = number % 4 != 0, [], [], []
    files = {'.toolchain/project.toml': '[project]\ntargets = ["x86_64-linux-gnu"]\n', '.toolchain/config/a.toml': '# A file.\n'}
    for name in ('.toolchain/project.toml', '.toolchain/config/a.toml'):
        for _ in range(next(draw) % 3 if wrong else 0):
            place = '%s:%d' % (name, files[name].count('\n') + 2)
            text, rule, path, fault = entry(draw, reached)
            files[name] += text
            listed.append({'place': place, 'rule': rule, 'path': path, 'fault': fault, 'used': False})
    read = 0
    for path in sorted(PATHS):
        if next(draw) % 4 == 0:
            continue
        files[path], faults = source(draw, wrong, reached)
        if not path.endswith(('.c', '.h')) or path.startswith(('third_party/', 'tests/')):
            reached += ['a file that the tool does not read'] * bool(faults)
            continue
        read += 1
        for line, rule, named in faults:
            mine = [one for one in listed if not one['fault'] and one['rule'] == rule and fnmatch.fnmatch(path, one['path'])]
            for one in mine:
                one['used'] = True
            reached += ['a fault that an exception excuses'] * bool(mine) + ['2 exceptions for 1 fault'] * (len(mine) > 1)
            found += [] if mine else ['%s:%d: %s %s  ->  %s' % (path, line, rule, named, OLDER[rule][0])]
    found += ['%s: %s' % (one['place'], one['fault']) for one in listed if one['fault']]
    stale = [one for one in listed if not one['fault'] and not one['used']]
    found += ["%s: %s the exception for '%s' excuses nothing" % (one['place'], one['rule'], one['path']) for one in stale]
    reached += ['an exception that excuses nothing'] * bool(stale)
    reached += ['an exception of a file of the configuration'] * any('config' in one['place'] for one in stale)
    reached.append('a project with %s' % ('faults' if found else 'no fault'))
    return files, checks.reported(found, read), reached


if __name__ == '__main__':
    checks.main('c23', project, CUTS, 40)
