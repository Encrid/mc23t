# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ast
import collections
import fnmatch
import itertools
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import blocks
import checks
import rules

TOOL, MORE, CHECK = '.toolchain/tools/style.py', '.toolchain/tools/advanced.py', '.toolchain/tools/check.py'
ENTRIES = '.toolchain/tools/exceptions.py'
CUTS = {
    'longer-line': (TOOL, 'if len(line.expandtabs(8)) > COLUMNS:', 'if len(line.expandtabs(8)) > COLUMNS + 1:'),
    'more-functions': (TOOL, 'if len(functions) > FUNCTIONS:', 'if len(functions) > FUNCTIONS + 1:'),
    'longer-body': (TOOL, 'if closes - opens - 1 > LINES:', 'if closes - opens - 1 > LINES + 1:'),
    'no-assertion': (TOOL, 'if lines > ASSERTED and not found:', 'if lines > ASSERTED + 1 and not found:'),
    'more-arguments': (TOOL, 'elif count > ARGUMENTS and not foreign:', 'elif count > ARGUMENTS + 1 and not foreign:'),
    'more-branches': (TOOL, 'if self.chain[own] == BRANCHES + 1:', 'if self.chain[own] == BRANCHES + 2:'),
    'deeper': (TOOL, 'self.nested() + 1 > DEPTH:', 'self.nested() > DEPTH:'),
    'plain-quotes': (TOOL, r"(?<![0-9A-Za-z])(?:u8|[LuU])?\'", r"(?<![0-9A-Za-z])\'"),
    'digit-quotes': (TOOL, r"(?<![0-9A-Za-z])(?:u8|[LuU])?\'", r"(?:u8|[LuU])?\'"),
    'no-exponent': (TOOL, r"re.sub(r'0[xX][0-9a-fA-F.]*[pP][+-]\d|\d[eE][+-]\d', 'x',", "re.sub('$^', 'x',"),
    'no-restrict': (TOOL, r"r'(?:[\s*]|(?:const|restrict|volatile)\b)*'", r"r'(?:[\s*]|(?:const|volatile)\b)*'"),
    'no-label': (TOOL, r"foreign = bool(labels and re.search(r'\b__asm', labels.group()))", 'foreign = False'),
    'each-label': (TOOL, r"foreign = bool(labels and re.search(r'\b__asm', labels.group()))", 'foreign = bool(labels)'),
    'main-width': (TOOL, ' and not MAIN.match(code):', ':'),
    'main-alone': (TOOL, " and f.name != 'main' and", ' and'),
    'no-export': (TOOL, 'and not exported and', 'and'),
    'no-header': (TOOL, ' and f.name not in declared:', ':'),
    'no-extern': (TOOL, r"names.update(re.findall(r'\bextern\b", r"names.update(re.findall(r'\bnever\b"),
    'typed-pointer': (TOOL, '            FUNCTION_TYPES.update(TYPED_POINTER.findall(src.code))\n', ''),
    'each-processor': (MORE, " and not block['other']:", ':'),
    'each-attribute': (MORE, 'if name not in ATTRIBUTES:', 'if name:'),
    'each-builtin': (MORE, 'if m.group() not in BUILTINS:', 'if m.group():'),
    'no-tag': (TOOL, r"elif re.match(r'(?:struct|enum|union)\s+\w+\Z', bare):", 'elif False:'),
    'no-object': (TOOL, '        if rest:\n', '        if False:\n'),
    'no-local-type': (TOOL, 'for m in [] if in_header else BLOCK_TYPE', 'for m in [] if True else BLOCK_TYPE'),
    'no-qualifier': (TOOL, r"(?:alignas|_Alignas)\s*\((?:[^()]|\([^()]*\))*\)')", "never')"),
    'only-constexpr': (TOOL, " and not re.search(r'\\bconstexpr\\b', prefix):", ':'),
    'no-advanced': (TOOL, '    advanced.advanced_faults(src, functions, statements)\n', ''),
    'each-file': (TOOL, " and not path.startswith('third_party/'))", ')'),
    'new-fault': (TOOL, "    code_lines = src.code.split('\\n')\n",
                  "    code_lines = src.code.split('\\n')\n    if '$' in src.code:\n        src.say('L9', 1, 'a dollar')\n"),
    'no-excuse': (TOOL, '            if not excused(listed, rule, path, function)]', '            if True]'),
    'any-rule': (TOOL, "if entry['rule'] == rule and fnmatch", 'if fnmatch'),
    'any-path': (TOOL, 'fnmatch.fnmatch(path, where) and ', ''),
    'any-function': (TOOL, " and name in ('', function or ''):", ':'),
    'each-check': (TOOL, "if entry.get('rule') not in ELSEWHERE and not CHECKED.match(str(entry.get('rule')))]", ']'),
    'each-tool': (ENTRIES, 'or path_found(root, entry)]', 'or True]'),
    'no-toolchain': (ENTRIES, 'or path_found(root, entry)]', 'or False]'),
    'no-wrong-entry': (TOOL, 'kept + faults + exceptions.stale(listed)', 'kept + exceptions.stale(listed)'),
    'no-stale': (TOOL, 'kept + faults + exceptions.stale(listed)', 'kept + faults'),
    'no-order': (TOOL, 'function in found\n', 'function in found[::-1]\n'),
    'no-equal': (TOOL, 'found.sort(key=lambda fault: fault[:4])', 'found.sort()'),
    'not-in-check': (CHECK, "'style', ", '')}
PATHS = ('src/a.c', 'src/b.c', 'tests/e.c', 'third_party/f.c', 'include/c.h', 'src/d.h')
NOTICE = '/*\n** SPDX-FileCopyrightText: 2026 %s\n**\n** SPDX-License-Identifier: %s\n*/'
RUNTIME, SETTINGS = '.toolchain/runtime/sweep.h', '.toolchain/project.toml'
# The checks that find a fault in a body, and give no name of the function.
NAMELESS = ('L3', 'A3', 'A4', 'A5')
THREADS = '<threads.h>: a thread, a mutex or an event comes from the OS layer'
WRONG = [('body', text, rule, what, '' if rule in NAMELESS else 'oneNN') for rule, what, text in blocks.BODY]
WRONG += [(kind, text, rule, what, function) for kind, rule, what, text, function in blocks.WHOLE if kind != 'top']
CLEAN, DECKS = [(*one, '', '', '') for one in blocks.CLEAN], {}
FUNCTION = re.compile(r'^@?[^\s@#].*\)(?:\n@?| )\{$', re.M)


class Deck:
    # Each block comes 1 time before a block comes 2 times, so the projects of a seed have each fault.
    def __init__(self, draw, items):
        self.draw, self.items, self.left, self.turns = draw, items, list(items), 0

    def next(self, fits):
        fitting = [one for one in self.left if fits(one)]
        if not fitting:
            return None
        one = rules.pick(self.draw, fitting)
        self.left.remove(one)
        if not self.left:
            self.left, self.turns = list(self.items), self.turns + 1
        return one


class Source:
    # The text of a file and its faults: the path, the line, the rule, the text and the function.
    def __init__(self, draw, path, wrong, names):
        self.draw, self.path, self.wrong, self.names = draw, path, wrong, names
        self.lines, self.faults, self.functions, self.last, self.sixth = [], [], 0, '', 0
        self.head, self.guarded = path.endswith('.h'), False
        # The tool does not read each file, so these files take their blocks from another deck.
        self.read = not path.startswith(('tests/', 'third_party/'))

    def fault(self, line, rule, what, function=''):
        self.faults.append((self.path, line, rule, what, function))

    def start(self):
        state = rules.pick(self.draw, ('good', 'good', 'good', 'none', 'other')) if self.wrong else 'good'
        if state != 'none':
            holder = rules.pick(self.draw, ('A holder', 'Someone', 'The holders of a file'))
            self.lines += (NOTICE % (holder, 'MIT' if state == 'other' else 'AGPL-3.0-only')).split('\n')
        if state != 'good':
            self.fault(1, *blocks.FILES[0])
        if state == 'other':
            self.fault(1, 'F6', 'a comment that is not the legal notice')
        self.guarded = self.head and not (self.wrong and next(self.draw) % 6 == 0)
        if self.guarded:
            self.lines += ['#ifndef A_H', '    #define A_H', '']
        elif self.head:
            self.fault(1, *blocks.FILES[1])

    def gap(self):
        # The number of the empty lines after a function.
        if self.last and self.wrong and next(self.draw) % 6 == 0:
            size = 2 * (next(self.draw) % 2)
            self.fault(len(self.lines), 'G2', '%d empty lines after a function, and it is one' % size, self.last)
            self.lines[-1:] = [''] * size
        self.last = ''

    def fits(self, text):
        # A right file has 5 functions at most, and a header with no guard has no place for a directive.
        return not (FUNCTION.search(text) and self.functions >= (7 if self.wrong else 5)) \
            and not (self.head and not self.guarded and '#' in text)

    def put(self, text, rule='', what='', function=''):
        # The mark @ is at the start of the line of the fault.
        self.gap()
        number = next(self.names)
        text, what, function = (one.replace('NN', number) for one in (text, what, function))
        made = FUNCTION.search(text)
        if made:
            self.functions += 1
            if self.functions == 6:
                self.sixth = len(self.lines) + 1 + text.count('\n', 0, made.start())
        for line in text[:-1].split('\n'):
            self.lines.append(line.removeprefix('@'))
            if line.startswith('@'):
                self.fault(len(self.lines), rule, what, function)
        self.lines.append('')
        if made:
            self.last = re.search(r'(\w+)\([^()]*\)', made.group()).group(1)
        return number

    def long_line(self):
        # The most columns, and 1 more.
        size = 81 if self.wrong and next(self.draw) % 2 else 80
        start = '%s int32_t LONG_NN = ' % ('constexpr' if self.head else 'static const')
        digits = '1' * (size - len(start) - 2)
        self.put('@' * (size > 80) + start + digits + ';\n', *blocks.FILES[4])

    def close(self):
        if self.guarded:
            self.gap()
            self.lines += ['#endif', '']
        if self.functions > 5:
            self.fault(self.sixth, 'O3', 'the file has %d functions, and 5 is the most' % self.functions)
        return '\n'.join(self.lines).rstrip('\n') + '\n'


def said_by(tool):
    # The rule and the text of each fault that a tool can say.
    for node in ast.walk(ast.parse(tool)):
        if isinstance(node, ast.Call) and getattr(node.func, 'attr', getattr(node.func, 'id', '')) == 'say':
            if isinstance(node.args[0], ast.Constant):
                text = node.args[2].left if isinstance(node.args[2], ast.BinOp) else node.args[2]
                yield node.args[0].value, text.value


def unproved(text_of):
    # Each place of the code that says a fault needs a block of its own, so a new fault with no block fails.
    texts = [one[:2] for one in blocks.BODY] + [one[1:3] for one in blocks.WHOLE] + list(blocks.FILES)
    left = collections.Counter(texts)
    lost = []
    for tool in ('style.py', 'advanced.py'):
        for rule, text in said_by(text_of(tool)):
            form = re.compile(re.sub('%[sd]', '.+', re.escape(text)))
            mine = next((one for one in left if left[one] and one[0] == rule and form.fullmatch(one[1])), None)
            left[mine] -= 1
            lost += [] if mine else ['no block has the fault %s: %s' % (rule, text)]
    return lost


def shaped(kind, text):
    return 'static void oneNN(int32_t a)\n{\n%s}\n' % text if kind == 'body' else text


def filled(source, decks, shared, reached):
    # A block with a fault, a block that is almost a fault, or a line of 80 or 81 columns.
    draw, kinds = source.draw, ('h',) if source.head else ('c', 'body')
    for _ in range(4 + next(draw) % 6):
        kind = next(draw) % 8
        if kind == 0:
            source.long_line()
            continue
        deck = decks['clean' if kind < 3 or not source.wrong else 'wrong' if source.read else 'spare']
        one = deck.next(lambda one: one[0] in kinds and source.fits(shaped(one[0], one[1])))
        if one:
            place, text, rule, what, function = one
            # A header declares the name, so other files can use it.
            told = rule == 'G5' and next(draw) % 2
            number = source.put(shaped(place, text.replace('@', '') if told else text), rule, what, function)
            if told:
                form = 'void %s(void);\n' if function else 'extern const int32_t %s;\n'
                shared.append(form % what.split("'")[1].replace('NN', number))
                reached.append('a name of a header')


def source_of(path, draw, number, decks, shared, reached):
    # The text of 1 file. The last file is a header, which declares the names that the others share.
    wrong = number % 4 != 0
    source = Source(draw, path, wrong, decks['names'])
    source.start()
    if not source.head:
        if wrong and next(draw) % 4 == 0:
            source.put('@#include <threads.h>\n', 'A3', THREADS)
        source.put('#include <stdint.h>\n')
        if wrong and next(draw) % 4 == 0:
            what, form = "the parameter 'run' is a pointer to a function", 'typedef void (*thenNN_t)(int32_t);\n'
            given = source.put('@static void usesNN(thenNN_t run)\n{\n    take(run);\n}\n', 'V4', what, 'usesNN')
            shared.append(form.replace('NN', given))
            reached.append('a type of a header')
        if next(draw) % 3 == 0:
            given = source.put('void knownNN(void)\n{\n    take(1);\n}\n')
            shared.append('void knownNN(void);\n'.replace('NN', given))
            given = source.put('const int32_t WELL_NN = 4;\n')
            shared.append('extern const int32_t WELL_NN;\n'.replace('NN', given))
            reached.append('a function of a header')
    elif path == PATHS[-1]:
        for one in shared:
            source.put(one)
        if wrong and next(draw) % 3 == 0:
            # The last 2 faults differ only in their function, and 1 of them has none.
            given = source.put('@void sameNN(int32_t (*pick)(int32_t Count), int32_t Count);\n', 'V4',
                               "the parameter 'pick' is a pointer to a function", 'sameNN')
            for function in ('', 'same' + given):
                source.fault(len(source.lines) - 1, 'V1', "the parameter 'Count' is not in snake_case", function)
            reached.append('2 equal faults of 1 line')
    if path == 'src/b.c' and number % 3 == 0:
        source.put(blocks.MAIN)
        reached.append('a main')
    filled(source, decks, shared, reached)
    return source.close(), source.faults


def entry(draw, faults, reached):
    # An exception: the rule, the path with its function, and the kind.
    path, _, rule, _, function = rules.pick(draw, faults)
    kind = rules.pick(draw, ('right', 'right', 'a folder', 'a function', 'another function', 'another rule',
                             'another path', 'no reason', 'another tool', 'clang-tidy'))
    rule = {'another rule': 'O4', 'another tool': rules.pick(draw, ('C4', 'A6', 'P3')),
            'clang-tidy': 'bugprone-branch-clone'}.get(kind, rule)
    path = {'a folder': path.rpartition('/')[0] + '/*', 'another function': path + ':never', 'another path': 'src/gone.c',
            'a function': path + (':' + function if function else '')}.get(kind, path)
    reached.append('an exception: ' + kind)
    return rule, path, kind


def runtime(draw, files, found, listed, toolchain, reached):
    # The toolchain has exceptions of its own for this file, and each of them counts only when the file is there.
    source = Source(draw, RUNTIME, False, iter(['1', '2']))
    source.start()
    if next(draw) % 2:
        source.put('@int putenv(char *name);\n', 'A2', "'int' has no fixed width: use a type such as int32_t or size_t")
        source.fault(len(source.lines) - 1, 'F7', "'putenv' returns a value and is not [[nodiscard]]", 'putenv')
    files[RUNTIME], _ = source.close(), found.extend(source.faults)
    lines = [n for n, line in enumerate(toolchain.split('\n'), 1) if line == '[[style.exception]]']
    for line, one in zip(lines, tomllib.loads(toolchain)['style']['exception']):
        if fnmatch.fnmatch(RUNTIME, one['path'].partition(':')[0]) and re.fullmatch('[A-Z][0-9]', one['rule']):
            listed.append(['.toolchain/toolchain.toml:%d' % line, one['rule'], one['path'], '', 0])
            reached.append('an exception of the toolchain')


def judged(faults, listed):
    # The lines of the report: the faults with no exception, the wrong exceptions, and those that excuse nothing.
    lines = []
    for path, line, rule, what, function in sorted(faults):
        mine = [one for one in listed if one[3] != 'no reason' and one[1] == rule
                and fnmatch.fnmatch(path, one[2].partition(':')[0]) and one[2].partition(':')[2] in ('', function)]
        for one in mine:
            one[4] += 1
        lines += [] if mine else ['%s:%d: %s %s' % (path, line, rule, what)]
    lines += ["%s: the exception for '%s' states no why" % (one[0], one[2]) for one in listed if one[3] == 'no reason']
    return lines + ["%s: %s the exception for '%s' excuses nothing" % tuple(one[:3]) for one in listed
                    if one[3] not in ('no reason', 'another tool', 'clang-tidy') and not one[4]]


def project(draw, number):
    if number == 0:
        DECKS.update(clean=Deck(draw, CLEAN), wrong=Deck(draw, WRONG), spare=Deck(draw, WRONG))
    DECKS['names'] = ('%d' % (100 + 9 * number + one) for one in itertools.count())
    files, found, listed, shared, reached, text = {}, [], [], [], [], '[project]\ntargets = ["x86_64-linux-gnu"]\n'
    for path in PATHS:
        if path != PATHS[-1] and next(draw) % 4 == 0:
            continue
        files[path], faults = source_of(path, draw, number, DECKS, shared, reached)
        read = not path.startswith(('tests/', 'third_party/'))
        found += faults if read else []
        reached += ['a file that the tool does not read'] * bool(faults and not read)
    if number % 5 == 2:
        runtime(draw, files, found, listed, TOOLCHAIN, reached)
    for _ in range(next(draw) % 4 if found else 0):
        place = '%s:%d' % (SETTINGS, text.count('\n') + 2)
        rule, path, kind = entry(draw, found, reached)
        text += "\n[[style.exception]]\nrule = '%s'\npath = '%s'\n" % (rule, path)
        text += '' if kind == 'no reason' else "why = 'A reason.'\n"
        listed.append([place, rule, path, kind, 0])
    lines = judged(found, listed)
    read = sum(not path.startswith(('tests/', 'third_party/')) for path in files)
    reached += ['each block with a fault'] * (DECKS['wrong'].turns > 0)
    reached += ['each clean block'] * (DECKS['clean'].turns > 0)
    reached.append('a project with %s' % ('faults' if lines else 'no fault'))
    return {**files, SETTINGS: text}, checks.reported(lines, read), reached


TOOLCHAIN = (Path(sys.argv[1]) / '.toolchain' / 'toolchain.toml').read_text(encoding='utf-8')
if __name__ == '__main__':
    checks.main('style', project, CUTS, 30, unproved=unproved)
