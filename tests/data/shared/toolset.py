# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ast
import contextlib
import functools
import importlib.abc
import importlib.machinery
import importlib.util
import re
import sys
import types
from pathlib import Path

# The tools of the toolchain for the rules. A rule asks for a tool by 1 name, reads its text, cuts it, and sets stand-ins.
# A tool can have more than 1 file, its parts. Its text is then the text of all of them, with a line before each.
# A stand-in goes to each module that holds the name, since `from a import b` gives a module its own name b.

FOLDERS = ('core', 'syntax', 'building', 'checks', 'testing')
PARTS = {'shared': ['core.report', 'core.places', 'core.memory', 'core.values', 'core.settings', 'core.git', 'core.files',
                    'core.arguments', 'core.programs', 'core.text'],
         'build': ['building.shape', 'building.make', 'building.pack', 'building.build'],
         'rewrite': ['syntax.c.dump', 'building.dumps', 'testing.rewrite'],
         'test': ['testing.placing', 'testing.process', 'testing.claims', 'testing.cases', 'testing.running', 'testing.test']}
MARK = '# == %s ==\n'
MARKED = re.compile(r'^# == ([\w.]+) ==\n', re.M)


@functools.cache
def compiled(text, name):
    return compile(text, name, 'exec')


@functools.cache
def imported(text):
    found = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.update([node.module], ('%s.%s' % (node.module, alias.name) for alias in node.names))
    return found


class Tools(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, root):
        self.root, self.texts = Path(root).resolve(), {}
        self.files = {'.'.join(path.relative_to(self.root).with_suffix('').parts): path
                      for folder in FOLDERS for path in sorted((self.root / folder).rglob('*.py'))}
        self.packages = {'.'.join(name.split('.')[:count]) for name in self.files for count in range(1, name.count('.') + 1)}
        sys.meta_path.insert(0, self)

    def find_spec(self, name, path, target=None):
        if name in self.files:
            return importlib.util.spec_from_loader(name, self, origin=str(self.files[name]))
        return importlib.machinery.ModuleSpec(name, self, is_package=True) if name in self.packages else None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        name = module.__name__
        if name in self.files:
            module.__file__ = str(self.files[name])
            exec(compiled(self.source(name), module.__file__), module.__dict__)

    def source(self, name):
        return self.texts.get(name) or read(self.files[name])

    def knows(self, name):
        return name in PARTS or any(one.rpartition('.')[2] == name for one in self.files)

    def parts(self, tool):
        found = PARTS.get(tool) or [name for name in self.files if name.rpartition('.')[2] == tool]
        if not found or (len(found) > 1 and tool not in PARTS):
            raise LookupError('the tools have %d files with the name %s' % (len(found), tool))
        return found

    def path(self, tool):
        return self.files[self.parts(tool)[-1]]

    def text(self, tool):
        # The text of the files on the disk, with no cut.
        names = self.parts(tool)
        return read(self.files[names[0]]) if len(names) == 1 else ''.join(
            MARK % name + read(self.files[name]) for name in names)

    def whole(self):
        return {name: self.text(name) for name in PARTS} | {
            name.rpartition('.')[2]: read(self.files[name]) for name in self.files if not any(name in part for part in PARTS.values())}

    def loaded(self, tool, text):
        # New modules for a tool with this text. Each module that imports one of them is new too.
        names, pieces = self.parts(tool), MARKED.split(text)
        self.texts.update({names[0]: text} if len(names) == 1 else dict(zip(pieces[1::2], pieces[2::2])))
        self.dropped(set(names))
        return self.view(tool)

    def replaced(self, view, old, new):
        # The tool again, from its text with a cut. The other modules keep the tool that they have.
        text = self.text(view._tool)
        if text.count(old) != 1:
            print('the cut text is not in %s: %s' % (view._tool, old), flush=True)
            return view
        kept, texts = {name: sys.modules[name] for name in self.files if name in sys.modules}, dict(self.texts)
        fresh = self.loaded(view._tool, text.replace(old, new))
        self.dropped(set(self.files))
        for name, module in kept.items():
            self.known_as(name, module)
        self.texts = texts
        return fresh

    def taken(self, name, tool):
        # The names that a module takes from the parts of a tool.
        parts = self.parts(tool)
        return [alias.asname or alias.name for node in ast.walk(ast.parse(self.source(name)))
                if isinstance(node, ast.ImportFrom) and node.module in parts for alias in node.names]

    def dropped(self, names):
        while True:
            more = {name for name in self.files if name in sys.modules and name not in names
                    and imported(self.source(name)) & names}
            if not more:
                break
            names = names | more
        for name in names:
            self.known_as(name)

    @staticmethod
    def known_as(name, module=None):
        # A package holds its modules too, and `from <package> import <module>` takes that one first.
        folder, _, last = name.rpartition('.')
        for held, key in ((sys.modules, name), (vars(sys.modules.get(folder, types.SimpleNamespace())), last)):
            if module:
                held[key] = module
            else:
                held.pop(key, None)

    def fresh(self):
        self.texts = {}
        self.dropped(set(self.files))

    def cut(self, mode, cuts):
        # New modules for each tool, with the cut of the mode. A cut names a tool, or the path of another file. The answer
        # is the changed text of that other file.
        self.fresh()
        if mode not in cuts:
            return {}
        where, old, new = cuts[mode]
        named = '/' not in where and '.' not in where
        text = self.text(where) if named else read(self.root / where)
        if text.count(old) != 1:
            print('the cut %s finds no text of %s to change' % (mode, where))
        if not named:
            return {where: text.replace(old, new)}
        self.loaded(where, text.replace(old, new))
        return {}

    def view(self, tool):
        # A tool sets the encoding of its output when it loads, and the output of a rule can be a text in memory.
        with contextlib.redirect_stdout(sys.__stdout__), contextlib.redirect_stderr(sys.__stderr__):
            for name in self.parts(tool):
                importlib.import_module(name)
        return View(self, tool, {name: sys.modules[name] for name in self.files if name in sys.modules})

    def line(self, tool):
        # The statements that import the files of a tool.
        return '\n'.join('from %s import %s' % one.rpartition('.')[::2] for one in self.parts(tool))

    def closure(self, *tools):
        # The files that these tools need, with their texts of now, at their places from the folder of the toolchain.
        found, waiting = {}, [name for tool in tools for name in self.parts(tool)]
        while waiting:
            name = waiting.pop()
            path = self.files[name].relative_to(self.root).as_posix()
            if path not in found:
                found[path] = self.source(name)
                waiting += imported(found[path]) & self.files.keys()
        return found

    def tool_of(self, module):
        name = getattr(module, '__name__', None)
        if not isinstance(module, types.ModuleType) or name not in self.files:
            return None
        return next((tool for tool, names in PARTS.items() if name in names), name.rpartition('.')[2])


def read(path):
    return path.read_text(encoding='utf-8')


class View:
    # The names of a tool, in the modules that were there when the rule took the view. A name of the tool itself comes
    # before a name that it imports.
    def __init__(self, tools, tool, loaded):
        self.__dict__.update(_tools=tools, _tool=tool, _loaded=loaded, _gone={},
                             _modules=[loaded[name] for name in tools.parts(tool) if name in loaded])

    def _of(self, tool):
        return View(self._tools, tool, self._loaded)

    def _here(self, name, value):
        # The stand-in of a name in the tool itself only. A module that imports the name keeps the real one.
        self._put(self._held(name, self._modules), name, value)

    def _held(self, name, modules):
        return [one for one in modules if name in vars(one)]

    def __getattr__(self, name):
        held = self._held(name, self._modules)
        if not held and name in PARTS:
            return self._of(name)
        if not held:
            raise AttributeError('the tool %s has no name %s' % (self._tool, name))
        own = [one for one in held if getattr(vars(one)[name], '__module__', None) == one.__name__]
        value = vars((own or held)[0])[name]
        tool = self._tools.tool_of(value)
        # The module can be a stand-in, made from a text with a cut.
        return View(self._tools, tool, {**self._loaded, value.__name__: value}) if tool else value

    def __setattr__(self, name, value):
        held = self._gone.pop(name, None) or self._held(name, self._modules)
        if not held and name in PARTS:
            # The tool took the names of the other tool, and not a module. A stand-in gives a new value to each one it has.
            for one in self._modules:
                for key in self._tools.taken(one.__name__, name):
                    if hasattr(value, key):
                        self._put([one], key, getattr(value, key))
            return
        if isinstance(value, View):
            value = value._modules[-1]
        old = vars(held[0]).get(name) if held else None
        if held and not isinstance(old, types.ModuleType):
            held += [one for one in self._loaded.values() if one not in held and vars(one).get(name, self) is old]
        self._put(held or self._modules, name, value)

    def __delattr__(self, name):
        # mock deletes a name before it gives the old value back.
        old = getattr(self, name)
        self._gone[name] = [one for one in self._loaded.values() if vars(one).get(name, self) is old]
        for one in self._gone[name]:
            del vars(one)[name]

    @staticmethod
    def _put(modules, name, value):
        for one in modules:
            vars(one)[name] = value

    def __contains__(self, name):
        return bool(self._held(name, self._modules))

    def __getitem__(self, name):
        try:
            return getattr(self, name)
        except AttributeError:
            raise KeyError(name) from None

    __setitem__ = __setattr__

    def _names(self):
        return {name: getattr(self, name) for one in self._modules for name in vars(one)}

    def _saved(self):
        return [(one, dict(vars(one))) for one in self._loaded.values()]

    @staticmethod
    def _back(saved):
        # A thread of the module can run now, so the module is never without its names.
        for one, names in saved:
            vars(one).update(names)
            for name in vars(one).keys() - names.keys():
                del vars(one)[name]
