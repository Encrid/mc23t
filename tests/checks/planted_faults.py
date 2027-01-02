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
counted Where a check counts what it cannot prove: a pattern for each number
        that it prints. `counts` of each row has the numbers that are right.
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
COUNTED = 'the check counts each place of %s that it cannot prove'
BEHIND = ROW % ('variables with an attribute behind the name, and with brackets in the brackets of a parameter',
                'tree_code')
RIGHT = ROW % ('directives that a search finds', 'c')
SIDES = ROW % ('arrays whose size has an array of its own', 'tree_code')
SOLE = 'each check of %s tells only the faults that its table gives it'
FAULTS = {
    'no page states the last rule of Python': (
        'checks/python/python_style.py', '\nP8  No function', '\nNo function', STATED),
    'each call with a text is a program': (
        'checks/python/python_style.py', '(owner, name) in starts and ', '', GOOD % 'python'),
    'Python: only a function that reaches no other one can reach itself': (
        'syntax/python/function_calls.py', '            left += uses.get(one, ())\n', '', FOUND % ('P8', 'python')),
    'Python: an object with no class known is of this class': (
        'syntax/python/function_calls.py', 'all(one != UNKNOWN and one[0] != GIVEN', 'all(one[0] != GIVEN',
        COUNTED % 'python_counts'),
    'Python: a call on an object with no class known is left out': (
        'syntax/python/function_calls.py', 'values = {UNKNOWN} if self.meant(values) or any(',
        'values = {NONE} if self.meant(values) or any(',
        COUNTED % 'python_counts'),
    'Python: an import does not start from its own folder': (
        'syntax/python/scopes.py', "path.split('/')[:-node.level] if node.level else []", '[]',
        FOUND % ("P8 'plant_deep' can reach itself use a loop, through plant_step", 'python_imports')),
    'Python: a name of a folder has no function': (
        'syntax/python/held_values.py', 'else self.got(self.places, place))', 'else NOTHING)',
        FOUND % ("P8 'plant_deep' can reach itself use a loop, through plant_step", 'python_imports')),
    'Python: a function gives nothing if it gives the answer of another one': (
        'syntax/python/dropped_results.py', 'while before != givers:', 'while before is None:',
        FOUND % ('P9', 'python')),
    'Python: a call that nothing explains gives nothing': (
        'syntax/python/dropped_results.py', 'most_of(told or {None})', 'most_of(told or {False})',
        COUNTED % 'python_counts'),
    'Python: a function that no line shows takes no proof away': (
        'syntax/python/dropped_results.py', 'for one in values if OPEN.isdisjoint(values) else ():',
        'for one in values:',
        ROW % ('a call reaches a function of ours or one that no line shows', 'python_counts')),
    'Python: a call whose answer no line shows is a fault': (
        'syntax/python/dropped_results.py', '(call[0].func) if given else what',
        '(call[0].func) if given is not False else what',
        ROW % ('a call stands alone, and no line shows what it gives', 'python_counts')),
    'Python: a line can take the answer of a call that gives nothing': (
        'syntax/python/dropped_results.py', ' is False and not ends_tool(', ' is None and not ends_tool(',
        FOUND % ('P9', 'python')),
    'Python: a function that stops the tool comes back': (
        'syntax/python/dropped_results.py', 'while before != stops:', 'while before is None:',
        ROW % ('a function that stops the tool gives no answer to a line', 'python_counts')),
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
        'syntax/python/dropped_results.py', 'is not None else python_gives(name, late))', 'is not None else False)',
        FOUND % ('P9', 'python')),
    'Python: an object that a class of Python makes has no class': (
        'syntax/python/held_values.py', '        self.asked_by(name, node)\n',
        '        self.asked_by(name, node)\n        return {UNKNOWN}\n', FOUND % (
            "P8 'plant_f' can reach itself use a loop", 'python_values')),
    'Python: 2 functions with 1 name in an if are 1 function': (
        'syntax/python/value_flow.py', '                    turns[name] += 1\n', '',
        FOUND % ("P8 'plant_f' can reach itself use a loop", 'python_values')),
    'Python: a name that a line says is global stays in its function': (
        'syntax/python/value_members.py', 'if scope.outer.get(name) is ast.Global:', 'if False:',
        FOUND % ("P8 'plant_f' can reach itself use a loop", 'python_values')),
    'Python: a text that is a value is read as a type': (
        'checks/python/python_style.py', "for one in parts if name != 'Literal' and", 'for one in parts if',
        GOOD % 'python_calls'),
    'Python: a type that cannot be read is no fault': (
        'checks/python/python_style.py',
        "ast.parse(node.value, mode='eval').body, line", 'ast.Constant(None), line', FOUND % ('P6', 'python')),
    'Python: a line that does no work is no fault': (
        'syntax/python/dropped_results.py',
        "text = isinstance(value, ast.Constant) and isinstance(value.value, (str, type(...)))",
        'text = True', FOUND % ('P9', 'python')),
    'Python: only a function of the module has a wrong name': (
        'checks/python/python_style.py', 'for node in ast.walk(tree)]\n    for path, node in every:',
        'for node in tree.body]\n    for path, node in every:', FOUND % ('P5', 'python')),
    'Python: a name that a class of Python has is wrong': (
        'checks/python/python_style.py', 'or owners_of(above, name)', '', GOOD % 'python_classes'),
    'Python: a name that Python makes from a text is wrong': (
        'checks/python/python_style.py', 'tuple(itertools.chain(*starts))', '()', GOOD % 'python_classes'),
    'Python: a name of 2 words that Python states is wrong': (
        'checks/python/python_style.py', 'and name in stated_names()', 'and False', GOOD % 'python_classes'),
    'Python: a free name of 2 words is right': (
        'checks/python/python_style.py', 'and name in stated_names()', 'and True', FOUND % ('P5', 'python_classes')),
    'Python: an argument that Python names is wrong': (
        'checks/python/python_style.py', 'not any((name, one.arg) in each for each in words)', 'True',
        GOOD % 'python_classes'),
    'Python: a body of 3 points is a value': (
        'syntax/python/dropped_results.py', '(str, type(...))', 'str', GOOD % 'python_classes'),
    'Python: each name in the code of Python is a call of ours': (
        'syntax/python/library_calls.py', "found['names' if own else 'above' if up else 'others']", "found['names']",
        GOOD % 'python_classes'),
    'Python: a call of super() comes to ours': (
        'syntax/python/library_calls.py', "'above' if up", "'names' if up", GOOD % 'python_classes'),
    'Python: nobody knows what a method of Python gives on an object of ours': (
        'syntax/python/function_calls.py', 'if known else set()', 'if False else set()',
        FOUND % ('P9', 'python_classes')),
    'Python: a method of Python gives nothing if the line does not show the object': (
        'syntax/python/function_calls.py', '{False if owners else None}', '{False}', COUNTED % 'python_counts'),
    'Python: a method of ours does not stand in place of that of Python': (
        'syntax/python/function_calls.py', 'if values and not ours else', 'if values else',
        ROW % ('a line with no object, or with 2, calls a method of Python that gives the answer of ours',
               'python_counts')),
    'Python: each function of a class has lines for decorators': (
        'syntax/python/function_calls.py', "getattr(self.graph.inner[one[1]].node, 'decorator_list', ())",
        'self.graph.inner[one[1]].node.decorator_list', "AttributeError: 'Lambda' object has no attribute",
        ENDS % 'python_counts'),
    'Python: only a function with a name makes what a stack of Python enters': (
        'syntax/python/dropped_results.py', 'own_nodes(calls.graph.inner[key].node) if isinstance(node, WAITS',
        'own_nodes(calls.nodes[key]) if isinstance(node, WAITS', 'KeyError: ', ENDS % 'python_counts'),
    'Python: a text asks for no field in the form of a field': (
        'syntax/python/asked_methods.py', "(one, *string.Formatter().parse(one[2] or ''))", '(one,)',
        FOUND % ("P8 'PlantOne.__str__' can reach itself use a loop, through PlantOne.__format__", 'python_values')),
    'Python: a function with no yield gives nothing to a with': (
        'syntax/python/dropped_results.py', '(None if not yields or any(', '(None if any(', COUNTED % 'python_counts'),
    'Python: a yield from gives nothing to a with': (
        'syntax/python/dropped_results.py', 'not yields or any(isinstance(node, ast.YieldFrom) for node in yields)',
        'not yields', COUNTED % 'python_counts'),
    'Python: no module asks a file of ours for a name': (
        'checks/python/python_style.py', 'for one in modules_of(path, trees)', 'for one in ()',
        ROW % ('unittest asks a file for the functions around its tests', 'python_names')),
    'Python: 2 files have no right to the same name for unittest': (
        'checks/python/python_style.py', 'for path, line in places if not is_asked(path, name, trees)]',
        'for path, line in places]',
        ROW % ('unittest asks 2 files for the same name in lowercase words', 'python_names')),
    'Python: only sys.modules itself gives a file of ours': (
        'syntax/python/library_calls.py', "ast.unparse(node.func).rpartition('.')[2] in givers", 'node in givers',
        ROW % ('unittest asks 2 files for the same name in lowercase words', 'python_names')),
    'Python: a file asks for the names of unittest without it': (
        'checks/python/python_style.py', 'for one in modules_of(path, trees)', "for one in ('unittest',)",
        ROW % ('nobody asks a file without unittest for such a function', 'python_names')),
    'Python: only the imports of the file itself count': (
        'syntax/python/scopes.py', 'left += [file] if file and file not in left else []', 'left += []',
        ROW % ('a file of ours imports unittest for the other one', 'python_names')),
    'Python: a name below a class from outside is a fault': (
        'checks/python/python_style.py', 'told = counted if calls.is_open(node) else found', 'told = found',
        ROW % ('a class from outside can ask for each name of a method and of its arguments', 'python_names')),
    'Python: nobody counts a name below a class from outside': (
        'checks/python/python_style.py', 'told = counted if calls.is_open(node) else found',
        'told = [] if calls.is_open(node) else found', COUNTED % 'python_names'),
    'Python: each class of Python asks for more names than it shows': (
        'syntax/python/value_members.py', 'any(not is_shown(one[1]) if one[0] == PYTHON else',
        'any(one[0] == PYTHON or', ROW % ('each class above is shown, and none asks for the name', 'python_names')),
    'Python: each text is right for format': (
        'syntax/python/asked_methods.py', 'suppress(ValueError)', 'suppress(KeyError)', 'ValueError: ',
        ENDS % 'python_counts'),
    'Python: each name has a line that makes it': (
        'syntax/python/value_members.py', 'self.place_of(name, scope) or (scope.key, name)',
        'self.place_of(name, scope)', "TypeError: 'NoneType' object", ENDS % 'python_counts'),
    'Python: a method of Python gives what it finds below': (
        'syntax/python/function_calls.py', 'every |= {givers[key] for key in keys}', 'every |= {True for key in keys}',
        GOOD % 'python_classes'),
    'Python: a method of ours that gives a value is not asked': (
        'syntax/python/function_calls.py', 'every |= {givers[key] for key in keys}',
        'every |= {False for key in keys}',
        FOUND % ('P9', 'python_classes')),
    'Python: a method that only raises an error gives an answer': (
        'syntax/python/dropped_results.py', 'name in ENDS or python_ends(name)', 'name in ENDS',
        ROW % ('a function that stops the tool gives no answer to a line', 'python_counts')),
    'Python: an await takes the answer of its call': (
        'syntax/python/dropped_results.py', 'call = node.value if late else node\n', 'call = node\n',
        FOUND % ('P9', 'python_calls')),
    'Python: only a name alone can drop a result': (
        'syntax/python/dropped_results.py',
        "'targets', [getattr(node, 'target', getattr(node, 'optional_vars', None))])",
        "'targets', [None])", FOUND % ('P9', 'python')),
    'Python: a call of an async function runs it': (
        'syntax/python/library_answers.py', '        if is_async and not waits:\n', '        if False:\n',
        FOUND % ('P9', 'python_calls')),
    'Python: a method that only a class below has gives nothing': (
        'syntax/python/library_answers.py', "'NotImplementedError' in", "'never' in",
        COUNTED % 'python_counts'),
    'Python: no line shows the class of a logger or of a parser': (
        'syntax/python/held_values.py', "        if '%s.%s' % (kind, name) in RESULTS:\n", '        if False:\n',
        COUNTED % 'python_counts'),
    'Python: a field that an object can lack is not counted': (
        'syntax/python/possible_calls.py', "self.methods(bare, '__getattr__') if", 'NOTHING if',
        COUNTED % 'python_asks'),
    'Python: a class that a line only names runs its __init__': (
        'syntax/python/function_calls.py', 'self.graph.read(node.exc) if isinstance(node, ast.Raise) and node.exc else',
        'self.graph.read(node) if node else',
        ROW % ('a line names a class and makes no object', 'python_counts')),
    'Python: a return takes the answer of its call': (
        'syntax/python/dropped_results.py', '(ast.Expr, ast.Lambda, ast.Return)) and', '(ast.Expr, ast.Lambda)) and',
        ROW % ('a return hands on a call that gives nothing', 'python_counts')),
    'Python: a value that can be of ours proves a call': (
        'syntax/python/function_calls.py', '        if OPEN.isdisjoint(values):\n            return found\n',
        '        if values:\n            return found\n',
        ROW % ('a value is of ours or of a class that no line shows', 'python_counts')),
    'Python: the other side of an operator is asked in the same class too': (
        'syntax/python/asked_methods.py', 'if left and others[0] not in COMPARING:', 'if False:',
        ROW % ('an operator between 2 objects of 1 class asks the first one', 'python_counts')),
    'Python: an object can lack its class': (
        'syntax/python/value_members.py',
        'if lacks and not hasattr(\n                    object, name) and not tabled else set()',
        'if lacks and not tabled else set()',
        ROW % ('each object has its class and its fields', 'python_asks')),
    'Python: a field that comes in through the table of its object is not there': (
        'syntax/python/value_members.py', ') and not tabled else set()', ') else set()',
        ROW % ('an object gets a field through its own table', 'python_asks')),
    'Python: a text asks for the text of each object that it reads from': (
        'syntax/python/asked_methods.py', 'found |= told if first == name else NOTHING', 'found |= told',
        ROW % ('a text asks for a field of its object', 'python_asks')),
    'Python: a name has each function that it ever gets': (
        'syntax/python/value_flow.py', 'in values and all(map(self.is_later, every))}', 'in values and not every}',
        ROW % ('a name has the function that stood there before', 'python_counts')),
    'Python: what 1 run shows is so in each run': (
        'syntax/python/function_calls.py', 'for one in sure if one in later]', 'for one in sure]',
        ROW % ('the function that a line calls is a different one in the next run', 'python_counts')),
    'Python: nobody counts what only the next run shows': (
        'syntax/python/function_calls.py', '*(one for one in {*sure} ^ {*later} if one[:2] not in lines)', '',
        COUNTED % 'python_counts'),
    'Python: a fault takes the count of a different call on its line': (
        'syntax/python/function_calls.py', 'for one in unproven}', 'for one in (*unproven, *sure)}',
        COUNTED % 'python_counts'),
    'Python: a call of Python gives only what stood there before it': (
        'syntax/python/value_flow.py', 'if self.here in (None, at):', 'if self.here is None:',
        FOUND % ("P8 'PlantTree.__iter__' can reach itself use a loop", 'python_values')),
    'Python: a call hands on a function, and nobody asks who calls it': (
        'syntax/python/possible_calls.py', '        self.note(self.runs if sure else self.can_run, node, keys)\n',
        '        self.note(self.can_run, node, keys)\n',
        FOUND % ("P8 'plant_f' can reach itself use a loop", 'python_values')),
    'Python: each function that a call hands on is called': (
        'syntax/python/possible_calls.py', '        sure = runs and every.',
        '        runs = True\n        sure = runs and every.',
        ROW % ('no line shows if Python calls what it gets', 'python_counts')),
    'Python: no line counts a function that a call can run': (
        'syntax/python/function_calls.py', 'if self.graph.can_run.get(node) or', 'if',
        COUNTED % 'python_counts'),
    'Python: a function of Python calls each function that it gets': (
        'syntax/python/handed_functions.py', '    return most_of(told)\n', '    return True\n',
        ROW % ('a handler takes itself away from what Python keeps', 'python_counts')),
    'Python: a function of Python calls no function that it gets': (
        'syntax/python/handed_functions.py', '    return most_of(told)\n', '    return False\n',
        FOUND % ("P8 'plant_f' can reach itself use a loop", 'python_values')),
    'Python: each object of a class has the functions of all': (
        'syntax/python/value_members.py', 'return {ONE_OF} if len(every) > 1 else set()', 'return set()',
        ROW % ('each object of a class has its own function, and 1 of them uses the other', 'python_counts')),
    'Python: a table that each call makes has the functions of all calls': (
        'syntax/python/value_members.py',
        'return super().held(site) | (self.one_of(self.seen(tokens, None)) if is_other else NOTHING)',
        'return super().held(site)',
        ROW % ('the list of each object has its own function, and 1 of them uses the other object', 'python_counts')),
    'Python: only __init__ gives an object its function': (
        'syntax/python/value_members.py', 'for one in self.read(target.value) if tokens else ():',
        "for one in self.read(target.value) if tokens and self.steps[self.at][0].key[1].endswith('_') else ():",
        ROW % ('a method gives each object its function, and 1 of them uses the other object', 'python_counts')),
    'Python: an argument with the type of a call is an object of Python': (
        'syntax/python/value_members.py',
        'elif whole is None and not CALLABLE.isdisjoint(self.named(one, scope)):\n                return set()\n',
        'elif False:\n                return set()\n',
        FOUND % ("P8 'plant_f' can reach itself use a loop", 'python_values')),
    'Python: a class with no __init__ of its own keeps no function for each object': (
        'syntax/python/held_values.py', 'self.note(self.begun_with, (names[name], name), values)', 'pass',
        ROW % ('each row of a table has its own function, and 1 of them uses a row', 'python_counts')),
    'Python: no line shows the function behind a field': (
        'syntax/python/function_calls.py',
        'if not sure.isdisjoint(self.runs_own) else NOTHING)',
        'if False else NOTHING)',
        FOUND % ("P8 'PlantTree.plant_f' can reach itself use a loop", 'python_values')),
    'Python: an index that a line adds to is not read': (
        'syntax/python/held_values.py',
        'isinstance(node.ctx, ast.Load) or isinstance(self.parents.get(node), ast.AugAssign)',
        'isinstance(node.ctx, ast.Load)',
        FOUND % ("P8 'PlantTree.__getitem__' can reach itself use a loop", 'python_values')),
    'Python: a field that a line adds to is not read': (
        'syntax/python/held_values.py',
        '            if isinstance(self.parents.get(node), ast.AugAssign):',
        '            if False:',
        FOUND % ("P8 'PlantTree.plant_f' can reach itself use a loop", 'python_values')),
    'Python: a function of Python that keeps a function only reads it': (
        'syntax/python/handed_functions.py',
        '        return False if is_read(one, call) else None',
        '        return False',
        COUNTED % 'python_counts'),
    'Python: a table with a name is that name': (
        'syntax/python/handed_functions.py', 'return not isinstance(one, TABLES) and all(', 'return all(',
        COUNTED % 'python_counts'),
    'Python: a lambda of Python runs at once': (
        'syntax/python/handed_functions.py',
        'if isinstance(each, INNER) and each is not node for',
        'if False for',
        ROW % ('a function of Python makes a lambda that calls what it gets', 'python_counts')),
    'Python: a module of Python keeps a function, and nobody counts it': (
        'syntax/python/value_members.py', '                self.goes_out(target, values)\n', '',
        COUNTED % 'python_counts'),
    'Python: the function that gets a function calls that of each call': (
        'syntax/python/value_flow.py', 'scope if scope and scope.key == self.reader else None)', 'None)',
        ROW % ('a function puts what it gets into a table of its own, and calls it from there', 'python_counts')),
    'Python: an inner function that calls an argument runs at once': (
        'syntax/python/value_members.py', "late = '__call__' in names and value[1] !=", 'late = False and value[1] !=',
        ROW % ('an inner function can run later', 'python_counts')),
    'Python: a value of ** is that of each argument': (
        'syntax/python/held_values.py', 'if wanted and name in loose else wanted:', 'if False else wanted:',
        ROW % ('no line shows which argument gets a value of a table', 'python_counts')),
    'Python: a field with property runs nothing': (
        'syntax/python/value_members.py', "            asked |= self.run_through(one, 'fget')\n", '',
        FOUND % ("P8 'PlantTree.plant_f' can reach itself use a loop", 'python_values')),
    'Python: a function of Python that sends to a module gives no value': (
        'syntax/python/library_answers.py', 'if len(words) > 1 and python_object(whole) is None else',
        'if len(words) > 1 else',
        FOUND % ('P9', 'python')),
    'Python: a file that Python opens has no class': (
        'syntax/python/library_answers.py', 'if other and python_object(other) is open:', 'if False:',
        FOUND % ('P9', 'python')),
    'Python: the text of a function of Python states no answer': (
        'syntax/python/library_answers.py', 'or is_stated(node)) else None)', ') else None)',
        FOUND % ('P9', 'python')),
    'Python: a text that names only a result states an answer': (
        'syntax/python/library_answers.py', "(?:results?|values?|None|what)\\b)', re.I)", "(?:None)\\b)', re.I)",
        ROW % ('a call of Python gives nothing, or what it gets gives', 'python_counts')),
    'Python: a type says nothing of the object': (
        'syntax/python/value_members.py', 'return held[None] if held[None] - {NONE} else set()', 'return set()',
        FOUND % (
            "P8 'PlantTree.plant_f' can reach itself use a loop", 'python_values')),
    'Python: a type does not show what a list holds': (
        'syntax/python/value_members.py', 'left += [(part, whole if same else one, None) for part in inner]', 'pass',
        FOUND % ("P8 'PlantTree.plant_f' can reach itself use a loop", 'python_values')),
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
    'C: a comment or a backslash can hide a directive': (
        'checks/c/directives.py', 'not BEGUN.match(line) or ', '', FOUND % ('G3', 'c')),
    'C: each name before a backslash is cut': (
        'checks/c/directives.py', "\\\\\\s*\\n\\w|", "\\\\\\s*\\n|", RIGHT),
    'C: the next line never goes on with a name': (
        'checks/c/directives.py', " or CUT.match(line + '\\n' + src.directives.get(n + 1, ''))", '',
        FOUND % ('G3', 'c')),
    'C: a # with nothing behind it is cut': (
        'checks/c/directives.py', '#(?:\\s*\\Z|\\s*(?:', '#(?:(?!)|\\s*(?:', RIGHT),
    'C: a sign straight behind the name cuts a directive': (
        'checks/c/directives.py', "|(?=[^\\w\\s\\\\/])", '', RIGHT),
    'Slang: a bracket in the number of a place ends a chain': (
        'checks/c/declarations.py', 'CHAIN.finditer(without_inner(src.code))', 'CHAIN.finditer(src.code)',
        FOUND % ('V4', 'slang')),
    'C: a size with an array gives a parameter another name': (
        'checks/c/declarations.py', "'', without_inner(piece)).strip()", "'', piece).strip()",
        ROW % ('a parameter whose size has an array of its own', 'c')),
    'C: an attribute behind the name hides a variable': (
        'syntax/c/c_source.py', "without_inner(without_attributes(text), '(', '~')",
        "without_inner(re.sub(r'^(?:\\[\\[[^\\]]*\\]\\]\\s*)*', '', without_inner(text)), '(', '~')", BEHIND),
    'C: the first bracket that closes ends the parameters of a variable': (
        'syntax/c/c_source.py', "without_inner(without_attributes(text), '(', '~')", 'without_attributes(text)',
        BEHIND),
    'C: the first bracket that closes ends the size of a variable': (
        'syntax/c/c_source.py', 'without_attributes(text), \'(\'', "re.sub(r'\\[\\[[^\\]]*\\]\\]', '', text), '('",
        SIDES),
    'C: the first bracket that closes ends the size of a field': (
        'syntax/c/c_source.py', 'same_length(m.group()), without_inner(text))', 'same_length(m.group()), text)', SIDES),
    'C++: a size with an array hides values with no names': (
        'checks/cxx/uses_in_code.py', 'VALUED.finditer(without_inner(src.names))', 'VALUED.finditer(src.names)',
        FOUND % ('V2', 'cxx')),
    'C++: a size with an array hides values with no =': (
        'checks/cxx/uses_in_code.py', 'LISTED.finditer(without_inner(src.names))', 'LISTED.finditer(src.names)',
        FOUND % ('V2', 'cxx')),
    'C++: a marked field with an array in its size is none': (
        'checks/cxx/adapter_classes.py', 'PLAIN.match(without_inner(head))', 'PLAIN.match(head)',
        ROW % ('a marked field whose size has an array of its own', 'cxx')),
    'C++: a marked field with a call in its size is a function': (
        'checks/cxx/adapter_classes.py', "SIZE.sub('[]', without_inner(head.partition('=')[0]))",
        "head.partition('=')[0]", FOUND % ('V2', 'cxx')),
    'C++: a size with an array makes a second function': (
        'checks/cxx/project_facts.py', "'', without_inner(piece), flags", "'', piece, flags",
        ROW % ('a parameter whose size has an array of its own', 'cxx')),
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
    'C#: a part of a left side takes no row': (
        'syntax/csharp/check/RowRules.cs', ' || IsPart( node, report ) )', ' )', FOUND % ('D7', 'csharp')),
    'C#: a loop with parts copies no row': (
        'syntax/csharp/check/RowRules.cs', 'is ForEachVariableStatementSyntax parts && TakesRow( node, report )',
        'is ForEachStatementSyntax parts && TakesRow( node, report )', FOUND % ('D7', 'csharp')),
    'C#: a loop gets each part from a tuple': (
        'syntax/csharp/check/RowRules.cs',
        '\n\t\t\t\t&& IsWhole( report.Model.GetForEachStatementInfo( parts ).ElementType )', '',
        ROW % ('parts that a function of the value gives', 'csharp')),
    'C#: a loop gets no part from a tuple': (
        'syntax/csharp/check/RowRules.cs', '(type.IsTupleType || DataRules', '(!type.IsTupleType && DataRules',
        FOUND % ('D7', 'csharp')),
    'C#: each part of a left side takes each value': (
        'syntax/csharp/check/Sides.cs', 'IndexOf( value ) == GetNumber( target, depth )',
        'IndexOf( value ) >= 0', ROW % ('parts of a left side that are no copy of a row', 'csharp')),
    'C#: a block in a tuple goes before the function ends': (
        'syntax/csharp/check/Ways.cs', 'is AssignmentExpressionSyntax set ? Set( target, set ) : Pass( tuple )',
        'is AssignmentExpressionSyntax set ? BlockEnd.Brief : Pass( tuple )',
        ROW % ('a constructor that sets 2 fields at once', 'csharp')),
    'C#: a call gives no block to a part of a left side': (
        'syntax/csharp/check/Ways.cs', '(one == node.Left || HasReference( one ))', 'one == node.Left',
        ROW % ('a constructor that gets a block in a tuple', 'csharp')),
    'C#: a part of a left side changes nothing': (
        'syntax/csharp/check/Kinds.cs', 'when Sides.FindOwner( one ) is not null => one.Expression',
        'when Sides.FindOwner( one ) == one => one.Expression', FOUND % ('D8', 'csharp')),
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
                          ENDS % name, SOLE % name, *([COUNTED % name] if 'counted' in table else []),
                          'a check of %s finds something' % name])


def rows_of(draw, name, table, aimed):
    every = aimed in ('', ENDS % name, SOLE % name, COUNTED % name)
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


def miscounted(name, table, copies, said):
    forms = table.get('counted', ())
    shown = [sum(map(int, re.findall(form, '\n'.join(said)))) for form in forms]
    right = [sum(numbers) for numbers in zip(*(copy.row['counts'] for copy in copies if copy.row))] if forms else []
    return ['%s: %s, and not %s' % (COUNTED % name, shown, right)] if shown != right else []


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
        answers += miscounted(name, table, copies, said)
        if any(copy.faults for copy in copies) and not found:
            answers.append('a check of %s finds something: %s' % (name, '\n'.join(said)[-2000:]))
        every += sorted(found)
    claim(not answers, *answers)
    return repr(every)
