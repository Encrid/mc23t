# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import checks
import rules

TOOL, CHECK = '.toolchain/tools/public_names.py', '.toolchain/tools/check.py'
FUNCTION = r"re.findall(r'^(?!typedef\b)[A-Za-z_][^;{}()#=\n]*?\b(\w+)\s*\(', text, re.M)"
CUTS = {'part-of-word': (TOOL, r"r'(?<!\w)%s(?!\w)'", "r'%s'"),
        'no-pointer': (TOOL, r"\(\s*\*\s*(\w+)\s*\)|", '()'),
        'no-array': (TOOL, r"(\w+)\s*(?:\[[^\]]*\]\s*)*;',", r"(\w+)\s*;',"),
        'with-value': (TOOL, "item.split('=')[0].strip()", 'item.strip()'),
        'no-attribute': (TOOL, r"re.sub(r'\[\[.*?\]\]\s*', '', ", "re.sub('$^', '', "),
        'one-line': (TOOL, r"text.replace('\\\n', ' ')", 'text'),
        'no-macro': (TOOL, r"found = re.findall(r'^\s*#\s*define\s+(\w+)\(', text, re.M)", 'found = []'),
        'no-list': (TOOL, 'found += [name] + inside(body)\n    found += [name + makes', 'pass\n    found += [name + makes'),
        'list-name': (TOOL, 'found += [name] + inside(body)\n    found += [name + makes',
                      'found += [name]\n    found += [name + makes'),
        'no-makes': (TOOL, 'if macro in makes]', 'if False]'),
        'no-suffix': (TOOL, 'name + makes[macro]', 'name'),
        'no-function': (TOOL, FUNCTION, '[]'),
        'typedef-too': (TOOL, r'^(?!typedef\b)[A-Za-z_]', '^[A-Za-z_]'),
        'no-constexpr': (TOOL, r"r'\bconstexpr\b", r"r'\bconstexprs\b"),
        'no-enum': (TOOL, r"r'\benum\b", r"r'\benums\b"),
        'no-union': (TOOL, '(?:struct|union)', '(?:struct)'),
        'tag-first': (TOOL, 'name or tag', 'tag or name'),
        'next-line': (TOOL, r"\}[ \t]*(\w*)", r"\}\s*(\w*)"),
        'no-field': (TOOL, 'found += [name or tag] + inside(body)', 'found += [name or tag]'),
        'twice': (TOOL, 'return list(dict.fromkeys(found))', 'return found'),
        'whole-document': (TOOL, "re.findall(r'`([^`\\n]+)`',", "re.findall(r'(.+)',"),
        'no-document': (TOOL, 'if not has_word(name,', 'if text and not has_word(name,'),
        'each-file': (TOOL, " and path.endswith('.h')", ''),
        'each-folder': (TOOL, "path.startswith('include/') and ", ''),
        'turned': (TOOL, 'sorted(ours(root))', 'sorted(ours(root), reverse=True)'),
        'not-in-check': (CHECK, "'public_names', ", '')}
WORDS = ('add', 'size', 'kind', 'pair', 'run', 'x', 'y', 'data', 'next', 'ONE', 'TWO', 'MAX')
HEADERS = ('include/a.h', 'include/sub/b.h', 'include/c.h')
MAKES = {'MAKE_TYPE': '', 'MAKE_DESC': '_desc'}
PLAIN = ('typedef int (*%s)(int);', '#define %s 1', '#include "%s.h"', '#pragma %s', 'extern int %s;', 'MAKE_OTHER(%s, 1)')
SETTINGS = '[project]\nname = "p"\ntargets = ["x86_64-linux-gnu"]\n\n[check.makes]\n' + ''.join(
    '%s = "%s"\n' % one for one in MAKES.items())


def fields(draw, name, reached):
    text, found = '', []
    for _ in range(1 + next(draw) % 3):
        found.append(name())
        kind = rules.pick(draw, ('a field', 'a field with a bound', 'a pointer to a function'))
        reached.append(kind)
        text += {'a field': ' int %s;', 'a field with a bound': ' int %s [4][2] ;',
                 'a pointer to a function': ' int (* %s )(int a);'}[kind] % found[-1]
    return text + ' ', found


def constants(draw, name):
    found = [name() for _ in range(1 + next(draw) % 3)]
    return ', '.join(one + rules.pick(draw, ('', ' = 4', '=1')) for one in found) + rules.pick(draw, ('', ',')), found


def declared(draw, kind, name):
    # 1 declaration: the text of its line or lines, and its public names in the order that the tool gives them.
    one, joint = name(), rules.pick(draw, (' ', ' \\\n    '))
    if kind == 'a macro with arguments':
        return '#%sdefine %s(a)%s((a) + 1)\n' % (rules.pick(draw, ('', ' ')), one, joint), [one]
    if kind in ('a list of fields', 'a list of constants'):
        body, more = fields(draw, name, []) if kind == 'a list of fields' else constants(draw, name)
        return '#define %s%s{%s}\n' % (one, joint, body), [one] + more
    if kind == 'a macro that makes a name':
        macro = rules.pick(draw, sorted(MAKES))
        return '%s(%s, 1)\n' % (macro, one), [one + MAKES[macro]]
    if kind == 'a function':
        head = rules.pick(draw, ('', '[[nodiscard]] ', 'static inline ', '[[a]] const '))
        return '%sint *%s (int a, int b);\n' % (head, one), [one]
    if kind == 'a constexpr':
        return 'constexpr int %s%s = %s;\n' % (one, rules.pick(draw, ('', '[2]')), rules.pick(draw, ('4', '{1}'))), [one]
    if kind == 'an enum':
        body, found = constants(draw, name)
        return 'enum%s {\n%s\n};\n' % (rules.pick(draw, ('', ' tag_%s : int' % one)), body), found
    word = 'union' if kind == 'a union' else 'struct'
    body, found = fields(draw, name, [])
    form = rules.pick(draw, ('typedef', 'both', 'tag', 'next'))
    if form in ('typedef', 'both'):
        return 'typedef %s %s{%s} %s;\n' % (word, 'tag_%s ' % one if form == 'both' else '', body, one), [one] + found
    return '%s %s {%s}%s;\n' % (word, one, body, '\nmade' if form == 'next' else ''), [one] + found


KINDS = ('a macro with arguments', 'a list of fields', 'a list of constants', 'a macro that makes a name', 'a function',
         'a constexpr', 'an enum', 'a struct', 'a union')
ORDER = {'a macro with arguments': 0, 'a list of fields': 1, 'a list of constants': 1, 'a macro that makes a name': 2,
         'a function': 3, 'a constexpr': 4, 'an enum': 5, 'a struct': 6, 'a union': 6}


def header(draw, number, reached):
    used, text, found = [], '#pragma once\n', []

    def name():
        used.append('%s_%s%d' % (rules.pick(draw, ('s', 'S')), rules.pick(draw, WORDS), len(used)))
        return used[-1]
    for _ in range(next(draw) % 7):
        kind = rules.pick(draw, KINDS)
        piece, names = declared(draw, kind, name)
        reached.append(kind)
        text, found = text + piece, found + [(ORDER[kind], names)]
        if next(draw) % 4 == 0 and kind == 'a function':
            text, found = text + 'int %s(void);\n' % names[0], found + [(ORDER[kind], names)]
            reached.append('a name that is 2 times in a header')
        if next(draw) % 2:
            reached.append('a line with no public name')
            text += rules.pick(draw, PLAIN) % name() + '\n' if next(draw) % 5 else '\n'
    return text, list(dict.fromkeys(one for _, names in sorted(found, key=lambda item: item[0]) for one in names))


def named(draw, one, reached, good):
    kind = 'named' if good else rules.pick(draw, ('named', 'named', 'named', 'gone', 'a part', 'no code span'))
    reached.append('a name that is ' + {'named': 'in its document', 'gone': 'gone', 'a part': 'only a part of a word',
                                       'no code span': 'in no code span'}[kind])
    return kind == 'named', {'named': rules.pick(draw, ('`%s`', '`%s(a, b)` gives', 'See `*%s = 1`')), 'gone': 'Nothing%.0s',
                             'a part': rules.pick(draw, ('`more_%s`', '`%s_more`')), 'no code span': 'The %s'}[kind] % one


def project(draw, number):
    files, faults, reached, count = {'.toolchain/project.toml': SETTINGS}, [], [], 0
    whole = next(draw) % 4 == 0
    for path in HEADERS:
        if next(draw) % 4 == 0:
            continue
        files[path], names = header(draw, number, reached)
        count += 1
        doc = 'docs/extern/%s.md' % path.partition('/')[2]
        there = next(draw) % 5 or whole
        reached += ['a header with no document'] * (not there)
        lines = ['# %s\n' % path]
        for one in names:
            good, line = named(draw, one, reached, whole)
            lines.append(line + '.\n')
            faults += [(path, one, doc)] * (not (good and there))
        if there:
            files[doc] = '\n'.join(lines)
    for path in ('include/notes.txt', 'src/d.h', 'tests/include/e.h'):
        if next(draw) % 2:
            files[path] = 'int lost(void);\n'
            reached.append('a file that is no public header')
    faults = ['%s: %s is not in %s' % one for path in sorted(HEADERS) for one in faults if one[0] == path]
    reached.append('a project with %s' % ('faults' if faults else 'no fault'))
    return files, checks.reported(faults, count), reached


if __name__ == '__main__':
    checks.main('public_names', project, CUTS)
