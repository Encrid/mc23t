# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""planted_faults: a fault against a rule of the guides is found, at its line, in
each language that has the rule.

Each file of `planted` has some good files of 1 language or more, and a row for
each fault. The rule makes a copy of the good files for each row, plants the
fault, and gives new names to the copy. A last copy has no fault. The checks
must then name each fault, and nothing in the last copy. A new fault needs only
a row.

names   The words of the good files that get a drawn word in each copy.
project Files that the whole project has 1 time.
row     Its fault comes exactly 1 time at its line. If the text breaks 2 parts of 1
        rule, the row states how often: `P4 2`. Else 1 of them can go, and the
        other one hides that.
words   A check with no short names for its rules: a row then states words of the
        text of its fault.
{no}    Goes away in the copy. Else a planted path of a machine would be a fault
        of this repository.
places  Where a row puts its text: a text of a good file, and what comes in its
        place. A row can also name the text itself.
changes Where a row is a table: each change with its file, its old text and its
        new one. An empty old text makes a file. `faults` of such a row are all
        that the checks tell of its copy, each 1 time, and none for good code.
artifact
        The settings that each copy has for itself. {folder} is its folder in
        `src`, and a file of `tests` stands in the same folder there.
checks  The checks of the table. A table can also say what each one tells: a
        pattern that finds its place in `file: fault`. A run for 1 claim then
        starts only the checks that can tell the fault. SOLE makes sure of the
        patterns. Else a fault would look noticed because no check looked.
ENDS    A check that stops says nothing of the rows that it did not reach, and
        the other checks of its table hide that. So each one must end first.
IN_PARTS
        The good form is long, so 4 cases divide the tables. The compiler makes
        a syntax tree of each copy that has artifacts, and that takes the most
        time. So these tables come first, each time by the number of rows, and
        each part gets some of them.
rows_of A fault of a tool breaks 1 claim. So a run with that fault needs only the
        rows of this claim. If no row has it, it is about the good copy.
MARK    Starts the line where the check must show the fault. The last one counts,
        since a place can have one too. With no mark, it is the first line that
        differs. A row about a whole file states its line.
NAMED   A short name of a rule. A person looks for it in a page, and the rules
        of Python stand in the header of their check. The tools with a fault
        are a copy with no guides, so those come from the repository.
"""
import dataclasses
import re
import tomllib
from pathlib import Path

from core.shares import share_of
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import Project

FOUND, OFTEN = '%s of %s is found', '%s of %s is found as often as it is there'
ENDS = 'each check of %s ends by itself'
STATED = 'a page states each rule that a fault names'
ROW = 'the row %s of %s gives its faults'
GOOD = 'good code of %s gives no fault'
SOLE = 'each check of %s tells only the faults that its table gives it'
FAULTS = {
    'no page states the last rule of Python': (
        'checks/python/python_style.py', '\nP8  No function', '\nNo function', STATED),
    'each call with a text is a program': (
        'checks/python/python_style.py', '(owner, name) in starts and ', '', GOOD % 'python'),
    'Python: only a function that reaches no other one can reach itself': (
        'syntax/python/function_calls.py', '            left += uses.get(one, ())\n', '', FOUND % ('P8', 'python')),
    'Python: an object with no class known is of this class': (
        'syntax/python/function_calls.py', 'all(one != UNKNOWN and one[0] != GIVEN', 'all(one[0] != GIVEN', FOUND % (
            "P8 'Plant.plant_walk' may reach itself no line shows the class of the object in self.file.plant_walk. "
            'Use a method name that no other class has, or a loop', 'python_circles')),
    'Python: a call on an object with no class known is left out': (
        'syntax/python/function_calls.py', 'for key in self.meant(self.having.get(node.attr, ()))}',
        'for key in ()}', FOUND % (
            "P8 'Plant.plant_walk' may reach itself no line shows the class of the object in lower.plant_walk. "
            'Use a method name that no other class has, or a loop', 'python_circles')),
    'Python: an import does not start from its own folder': (
        'syntax/python/scopes.py', "path.split('/')[:-node.level] if node.level else []", '[]',
        FOUND % ("P8 'plant_deep' can reach itself use a loop, through plant_step", 'python_imports')),
    'Python: a name of a folder has no function': (
        'syntax/python/held_values.py', 'else self.got(self.places, place))', 'else NOTHING)',
        FOUND % ("P8 'plant_deep' can reach itself use a loop, through plant_step", 'python_imports')),
    'Python: a function that gives nothing gives a value': (
        'syntax/python/dropped_results.py', 'while before != givers:', 'while before is None:', GOOD % 'python'),
    'Python: a call that nothing explains gives nothing': (
        'syntax/python/dropped_results.py', '    if not isinstance(call.func, ast.Attribute):\n        return None\n',
        '    if not isinstance(call.func, ast.Attribute):\n        return False\n', FOUND % ('P9', 'python')),
    'Python: a field that can hold no function hides a function': (
        'syntax/python/dropped_results.py', '                     and id(node) not in inert)', '                     )',
        GOOD % 'python'),
    'Python: a class of Python with a value hides behind a name': (
        'syntax/python/dropped_results.py', 'return None if any(used.startswith(makers)',
        'return False if any(used.startswith(makers)', FOUND % ('P9', 'python')),
    'Python: a line can take the answer of a call that gives nothing': (
        'syntax/python/dropped_results.py', ' is False and not ends_tool(', ' is None and not ends_tool(',
        FOUND % ('P9', 'python')),
    'Python: a function that stops the tool comes back': (
        'syntax/python/dropped_results.py', 'while before != stops:', 'while before is None:', GOOD % 'python'),
    'Python: a handler that goes on after a stop is not read': (
        'syntax/python/dropped_results.py', 'one.handlers if not one.finalbody', '()',
        FOUND % ('P9', 'python')),
    'Python: a block that keeps the stop back is not read': (
        'syntax/python/dropped_results.py',
        ' and not any(\n                keeps_errors(item, calls) for item in one.items):', ':',
        FOUND % ('P9', 'python')),
    'Python: a module that several tests import is a program of its own': (
        'checks/python/python_style.py', 'if count > 1]', 'if count > 9]',
        ROW % ('2 modules that several tests import have a function with 1 name', 'python_tests')),
    'Python: nothing uses an import that only a comprehension names': (
        'checks/python/python_style.py', 'return used | alone', 'return used or alone', GOOD % 'python'),
    'Python: a call of Python gives nothing': (
        'syntax/python/dropped_results.py', '        return name not in SILENT and', '        return False and',
        FOUND % ('P9', 'python')),
    'Python: an object that a class of Python makes has no class': (
        'syntax/python/held_values.py', '        self.asked_by(name, node)\n',
        '        self.asked_by(name, node)\n        return {UNKNOWN}\n', GOOD % 'python_circles'),
    'Python: 2 functions with 1 name in an if are 1 function': (
        'syntax/python/value_flow.py', '                    turns[name] += 1\n', '',
        FOUND % ("P8 'plant_f' can reach itself use a loop", 'python_values')),
    'Python: a name that a line says is global stays in its function': (
        'syntax/python/value_members.py', 'if scope.outer.get(name) is ast.Global:', 'if False:',
        FOUND % ("P8 'plant_f' can reach itself use a loop", 'python_values')),
    'Python: a type says nothing of the object': (
        'syntax/python/value_members.py', 'return held[None] if held[None] - {NONE} else set()', 'return set()',
        FOUND % (
            "P8 'PlantTree.plant_f' can reach itself use a loop", 'python_values')),
    'Python: a type does not show what a list holds': (
        'syntax/python/value_members.py', 'left += [(part, whole if same else one, None) for part in inner]', 'pass',
        GOOD % 'python_values'),
    'C: a line that is 1 column too long is no fault': (
        'checks/c/line_layout.py', "> src.limits['columns']:", "> src.limits['columns'] + 1:", FOUND % ('F3', 'c')),
    'C: each fault is shown 1 line too late': (
        'checks/c/style.py', "'%s:%d: %s %s' % fault[:4] for",
        "'%s:1%d: %s %s' % fault[:4] for", FOUND % ('F3', 'c')),
    'C: the text of a macro is not read': (
        'syntax/c/c_source.py', "begins = self.word_at(n) == 'define'", "begins = False", FOUND % ('A4', 'c')),
    'C: a function whose name stands in brackets is lost': (
        'syntax/c/c_source.py', "return found and (found.group(1), found.end()",
        "return None and (found.group(1), found.end()",
        FOUND % ('C3', 'c')),
    'C: each branch of a #if stays, also with 2 heads': (
        'syntax/c/c_source.py', "        return self.one_branch(code)", "        return code", FOUND % ('G3', 'c')),
    'C++: an assignment with an operator is none': (
        'syntax/c/c_source.py', "ASSIGNS = re.compile(r'(?:<<|>>|", "ASSIGNS = re.compile(r'(?:",
        FOUND % ('F8', 'cxx')),
    'Slang: a pointer beside the type is no fault': (
        'checks/slang/slang_style.py', "self.say_at('V3', n, 'the pointer symbol belongs on the name')", 'pass',
        FOUND % ('V3', 'slang')),
    'C#: a list that gives a new list takes no memory': (
        'syntax/csharp/check/Blocks.cs', '|| HasItems( one.ReturnType )', '', FOUND % ('data', 'csharp')),
    'C#: a second name of a row is no place': (
        'syntax/csharp/check/RowRules.cs', 'or ILocalSymbol { RefKind: not RefKind.None } or', 'or',
        FOUND % ('D7', 'csharp')),
    'C#: a field with a row is no place': (
        'syntax/csharp/check/RowRules.cs', 'is IFieldSymbol { IsConst: false } or IMethodSymbol', 'is IMethodSymbol',
        FOUND % ('D7', 'csharp')),
    'C#: a with that changes nothing makes a new row': (
        'syntax/csharp/check/RowRules.cs', '{ Initializer.Expressions.Count: 0 }',
        '{ Initializer.Expressions.Count: < 0 }', FOUND % ('D7', 'csharp')),
    'C#: a function of each class keeps what it gets': (
        'syntax/csharp/check/StateRules.cs', '\n\t\t\t&& IsKeeping( owner ) )', ' )',
        ROW % ('a function with the name of one that keeps a value', 'csharp')),
    'C++: a cast in the form of C is no fault': (
        'checks/cxx/uses_in_code.py', 'if m.group(1) not in facts.demanded:', 'if False:', FOUND % ('A6', 'cxx')),
    'Python: an import that nothing uses is no fault': (
        'checks/python/python_style.py', 'found += [] if name in used else', 'found += [] if name else',
        FOUND % ('P4', 'python')),
    'C++: a struct with the word final is a list of values': (
        'checks/cxx/uses_in_code.py', "('final', 'override', 'const')", '()', OFTEN % ('V2', 'cxx')),
    'C: a loop can ask for each place if it is in use': (
        'checks/c/data_loops.py', '            if first:', '            if False:',
        FOUND % ('asks if a place is in use', 'c_trees')),
    'a header can name what the code does not have': (
        'checks/documents/file_headers.py', "' % one) for n, names in named_rows(lines)", "' % one) for n, names in ()",
        FOUND % ('the header names plant_none, and the code does not have it', 'headers')),
    'C: the third argument of main reads nothing': (
        'syntax/c/text_rules.py', "|' + MAIN, re.M)", "|' + '(?!)', re.M)",
        FOUND % ('a test reads the environment int main(int count, char **words, char **envp', 'headers')),
    'a check stops with an error of Python after it told its faults': (
        'core/report.py', "        print('faults: %d' % len(faults))", '        raise ValueError(faults)',
        'ValueError: [', ENDS % 'headers'),
    'a check stops in its own words after it told its faults': (
        'core/report.py', "        print('faults: %d' % len(faults))", "        die('it cannot go on')",
        ENDS % 'headers'),
    'a check tells its faults with the words of no check': (
        'checks/project/environment_variables.py', "'%s:%d: a test reads", "'%s:%d: the test reads", SOLE % 'headers'),
    'a dot before the backslashes of a share does not count': (
        'checks/project/machine_paths.py', "SHARE = r'(?<![\\\\A-Za-z0-9.])", "SHARE = r'(?<![\\\\A-Za-z0-9])",
        GOOD % 'documents'),
    'calls: what a call gives to a parameter is lost': (
        'syntax/c/called_names.py', '            if given:', '            if False:',
        FOUND % ("C4 'plant_run' calls itself through plant_twice", 'calls')),
    'calls: nobody names a call that the graph cannot follow': (
        'checks/c/call_graph.py', '    for path, line, name in sorted((', '    for path, line, name in () and sorted((',
        FOUND % ("'plant_run' calls a function that no code of the project gives", 'calls')),
    'calls: a construct of C++ that the guide does not list is no fault': (
        'syntax/cxx/constructs.py', 'kind not in ALLOWED and', 'False and',
        FOUND % ('X1 the construct CXXNewExpr is not in the list of the guide', 'calls')),
    'calls: 2 operators with 1 name are 1 function': (
        'syntax/c/called_names.py', "IS_OPERATOR = re.compile(r'operator\\b')", "IS_OPERATOR = re.compile('(?!)')",
        ROW % ('an operator that uses the operator of another type', 'calls')),
    'calls: an operator that uses itself gives its own address': (
        'syntax/c/called_names.py', "'CXXMemberCallExpr', OPERATOR)", "'CXXMemberCallExpr')",
        ROW % ('an operator that uses itself', 'calls')),
    'bits: a list that is shorter than its array has no values': (
        'syntax/c/syntax_tree.py', "if 'array_filler' in item:", "if False:",
        FOUND % ("a number with a sign stands before '<<'", 'bit_operators')),
    'bits: a constant of others has no value': (
        'syntax/c/syntax_tree.py', "        return enums_in(node, scope)", "        return []", GOOD % 'bit_operators'),
    'bits: the number after an operator is not read': (
        'syntax/c/bit_operators.py', "return [first] + [self.signed[id(part)] for part in parts[1:]]",
        "return [first] + [False for part in parts[1:]]",
        FOUND % ("a number with a sign stands after '<<='", 'bit_operators')),
    'bits: a small number can grow': (
        'syntax/c/bit_operators.py', "GROWS = ('<<', '<<=', '~')", "GROWS = ()",
        FOUND % ("a number with a sign stands before '<<'", 'bit_operators')),
    'bits: a cast does not cut its number': (
        'syntax/c/bit_operators.py', "cut = (value - low) % (1 << bits) + low", "cut = value",
        FOUND % ("a number with a sign stands after '|'", 'bit_operators')),
    'bits: a number that does not fit has a value': (
        'syntax/c/bit_operators.py', "cut if wraps or low == 0 or cut == value else None", "cut",
        ROW % ('a header that the build of others forces', 'bit_operators')),
    'bits: a long has too many bits': (
        'syntax/c/bit_operators.py', "long=64 if WIDE_LONG.match(tree['triple']) else 32", "long=128",
        FOUND % ("a number with a sign stands before '<<'", 'bit_operators')),
    'bits: a division rounds down': (
        'syntax/c/bit_operators.py', "abs(left) // abs(right) * (1 if (left < 0) == (right < 0) else -1)",
        "left // right", GOOD % 'bit_operators'),
    'bits: a header that a build forces has no enumerations': (
        'syntax/c/syntax_tree.py', "hidden_enums(command, root, folder) + whole['inner']", "whole['inner']",
        ROW % ('a header that the build of others forces', 'bit_operators')),
    'bits: a macro of others that names our number is our code': (
        'syntax/c/bit_operators.py', "(len(parts) == 1 or len(set(uses)) == len(uses))", "uses",
        GOOD % 'bit_operators'),
    'bits: a number is an int, as the language makes it': (
        'syntax/c/bit_operators.py', "        while node['kind'] in SAME and children(node):", "        while False:",
        GOOD % 'bit_operators'),
    'C++: each cast is a fault': (
        'checks/cxx/uses_in_code.py', 'OF_TYPE.match(src.names, m.end())', 'False', GOOD % 'cxx'),
    'C++: a name in brackets makes a cast': (
        'checks/cxx/uses_in_code.py', 'QUALIFIED.match(before) and ', 'False and ',
        ROW % ('a variable in brackets, in a source of C++', 'declarations'))}
TABLES = {path.stem: tomllib.loads(path.read_text(encoding='utf-8'))
          for path in sorted((Path(__file__).parent / 'planted').glob('*.toml'), key=Path.as_posix)}
IN_PARTS = sorted(TABLES, key=lambda name: ('artifact' not in TABLES[name], -len(TABLES[name]['plants']), name))
MARK = re.compile(r'^@', re.M)
FAULT = re.compile(r'((?:src|tests)/\S+?):(\d+): (\w+) ', re.M)
ARTIFACTS = '.toolchain/config/artifacts.toml'
SAID = re.compile(r'((?:src|tests|docs)/\S+?):(\d+): (.+)')
TIMES = re.compile(r'(\w+) (\d+)')
NAMED, PAGED = re.compile(r'[A-Z]\d{1,2}\b'), re.compile(r'^(?:### |- |\| )?([A-Z]\d{1,2})(?: - |  |, from| \|)', re.M)
HERE = Path(__file__).resolve().parents[2]
PAGES = 'src/guidelines/*.md', 'docs/toolchain.md', 'src/code/checks/python/python_style.py'
LETTERS = 'bdfgklmnprstvz', 'aeiou'


@dataclasses.dataclass(frozen=True)
class Copy:
    folder: str
    row: object
    texts: dict
    settings: str
    faults: list


def short_word(draw):
    while True:
        word = ''.join(draw.pick(LETTERS[at % 2]) for at in range(5))
        if word not in draw.words:
            draw.words.add(word)
            return word


def renamed(text, words):
    for old, new in words.items():
        for form in (str.lower, str.upper, str.title):
            text = re.sub(r'(?<![A-Za-z])%s(?![a-z])' % form(old), form(new), text)
    return text


def planted(table, row):
    _, place, text, *line = row
    old, form = table.get('places', {}).get(place, (place, '{}'))
    name = next((name for name, good in table['files'].items() if old in good), None)
    claim(name, 'a good file has the text of each row: none has the text of the row %s' % row)
    good = table['files'][name]
    new = good.replace(old, form.replace('{}', text), 1)
    marks = [new.count('\n', 0, mark.start()) + 1 for mark in MARK.finditer(new)]
    new = MARK.sub('', new)
    same = next((at for at, pair in enumerate(zip(good.splitlines(), new.splitlines()), 1) if pair[0] != pair[1]), 0)
    return name, new, (line or marks[-1:] or [same])[0]


def changed(table, row):
    texts = dict(table['files'])
    for name, old, new in row['changes']:
        claim(texts.get(name, '').count(old) == 1 if old else name not in texts,
              'each change of a row fits: the row %s has a change that does not fit: %s %s' % (row['name'], name, old))
        texts[name] = texts[name].replace(old, new) if old else new
    return texts, [tuple(fault) for fault in row['faults']]


def rule_of(row):
    often = TIMES.fullmatch(row[0])
    return (often.group(1), int(often.group(2))) if often else (row[0].replace(': ', ' '), 1)


def claims_of_row(name, row):
    return [ROW % (row['name'], name)] if isinstance(row, dict) else [
        form % (rule_of(row)[0], name) for form in (FOUND, OFTEN)]


def claims_of(name, table):
    return dict.fromkeys([*(one for row in table['plants'] for one in claims_of_row(name, row)), GOOD % name,
                          ENDS % name, SOLE % name, 'a check of %s finds something' % name])


def rows_of(draw, name, table, aimed):
    every = aimed in ('', ENDS % name, SOLE % name)
    rows = [row for row in table['plants'] if every or aimed in claims_of_row(name, row)]
    return draw.order(rows) + ([None] if every or not rows else [])


def tells(form, fault):
    path, _, rule = fault
    return re.search(form, '%s: %s' % (path, rule))


def checks_of(table, copies):
    checks = table['checks'] if isinstance(table['checks'], dict) else dict.fromkeys(table['checks'], '')
    if not all(copy.faults for copy in copies):
        return checks
    return {check: form for check, form in checks.items() if any(
        tells(form, fault) for copy in copies for fault in copy.faults)}


CLAIMS = (*(one for name, table in TABLES.items() for one in claims_of(name, table)),
          'each language has its table', 'a good file has the text of each row', 'each change of a row fits', STATED)


def texts_of(table, row):
    if isinstance(row, dict):
        return changed(table, row)
    if not row:
        return table['files'], []
    (name, new, line), often = planted(table, row), TIMES.fullmatch(row[0])
    return {**table['files'], name: new}, [(often.group(1) if often else row[0], name, line)]


def path_of(name, folder, words):
    top = next((top for top in ('tests', 'docs') if name.startswith(top + '/')), 'src')
    return '%s/%s/%s' % (top, folder, renamed(name.removeprefix(top + '/'), words))


def copy_of(draw, table, at, row):
    texts, faults = texts_of(table, row)
    words, folder = {name: short_word(draw) for name in table['names']}, short_word(draw)

    def filled(text):
        return renamed(text.replace('NN', str(at)), words).replace('{folder}', folder).replace('{no}', '')
    settings = row.get('artifact') if isinstance(row, dict) else None
    return Copy(folder, row, {path_of(name, folder, words): filled(text) for name, text in texts.items()},
                filled(settings or table.get('artifact', '')),
                sorted((path_of(name, folder, words), line, filled(rule)) for rule, name, line in faults))


def texts_of_all(table, copies):
    texts = {**table.get('project', {}), **{path: text for copy in copies for path, text in copy.texts.items()}}
    settings = ''.join(copy.settings for copy in copies)
    return {**texts, ARTIFACTS: texts.get(ARTIFACTS, '') + settings} if settings else texts


def found_in(table, copies, said):
    if not table.get('words'):
        return [(path, int(line), rule) for path, line, rule in FAULT.findall(said)]
    words = {(path, line): rule for copy in copies for path, line, rule in copy.faults}
    found = [(path, int(line), text) for path, line, text in SAID.findall(said)]
    return [(path, line, words[path, line] if words.get((path, line), '\n') in text else text)
            for path, line, text in found]


def wrong(name, copy, found):
    mine = sorted(one for one in found if one[0].split('/')[1] == copy.folder)
    if isinstance(copy.row, dict):
        return [] if mine == copy.faults else ['%s: %s, and not %s' % (
            ROW % (copy.row['name'], name), mine, copy.faults)]
    if not copy.row:
        return ['%s: %s:%d %s' % (GOOD % name, *one) for one in mine]
    count, (rule, often) = mine.count(copy.faults[0]), rule_of(copy.row)
    if count == often:
        return []
    return ['%s: %d times: %s' % ((OFTEN if count else FOUND) % (rule, name), count, (
        copy.row, copy.faults[0], [one[1:] for one in mine if one[0] == copy.faults[0][0]]))]


def unstated(home):
    named = {rule for table in TABLES.values() for row in table['plants'] for rule, *_ in (
        row['faults'] if isinstance(row, dict) else [row]) if NAMED.match(rule)}
    pages = [next(filter(None, (list(top.glob(page)) for top in (home, HERE)))) for page in PAGES]
    stated = {name for paths in pages for path in paths for name in PAGED.findall(path.read_text(encoding='utf-8'))}
    return sorted({NAMED.match(rule).group() for rule in named} - stated)


def holds(draw, world):
    answers = ['each language has its table: not %s' % language for language in sorted({*LANGUAGES} - {*TABLES})]
    answers += ['%s: not %s' % (STATED, rule) for rule in unstated(world.tools.home)]
    every = []
    for name in share_of(IN_PARTS, world.part):
        table = TABLES[name]
        if world.aimed and world.aimed not in claims_of(name, table):
            continue
        inner = draw.inner(name)
        copies = [copy_of(inner, table, at, row) for at, row in enumerate(
            rows_of(inner, name, table, world.aimed))]
        root = world.folder(name, Project('planted', (), tuple(texts_of_all(table, copies).items())))
        checks = checks_of(table, copies)
        said = [world.checked(root, check, ends=ENDS % name).text for check in checks]
        told = [found_in(table, copies, text) for text in said]
        answers += ['%s: %s told %s' % (SOLE % name, check, one) for (check, form), mine in zip(checks.items(), told)
                    for one in mine if not tells(form, one)]
        found = [one for mine in told for one in mine]
        answers += [fault for copy in copies for fault in wrong(name, copy, found)]
        if any(copy.faults for copy in copies) and not found:
            answers.append('a check of %s finds something: %s' % (name, '\n'.join(said)[-2000:]))
        every += sorted(found)
    claim(not answers, *answers)
    return repr(every)
