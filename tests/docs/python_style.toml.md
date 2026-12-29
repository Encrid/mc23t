# tests/cases/python_style.toml

The group `python_style` checks `checks/python/python_style.py`.

The case is a rule case and a table: `tests/data/python_style/python_rule.py <root> <seeds> <case>`. *The frame* of `tests/docs/citations.toml.md` gives what each run does.

## The files

A project has up to 4 Python files: 2 in `tools`, 1 in `checks/c` and 1 in `src`. The program does not claim a fault for the one in `src`.
It writes each file line by line: imports, names of the module, classes and functions. In 3 of 4 projects, it breaks rules, and it notes the line and the text of each fault while it writes.
It knows the place of each import in the order, the count of the lines of each function and the names that the module has.

The document of the tool can leave out some of its functions, or it is not there. 2 files can have the function `reader`, and each can have `main`.
The settings have up to 2 exceptions, each with a rule and a pattern.

The rule: `python_style.py` writes exactly the faults that no exception excuses, in the order of the files and lines. Then it writes the exceptions that excuse nothing.
The step `check` of the gate reads the Python files of this project itself.

## The cuts

| Mode of the false input | Cut |
| --- | --- |
| `longer` | 121 columns are accepted. |
| `more-lines` | 41 lines are accepted. |
| `after-code` | An import can come after the code. |
| `inner-import` | The fault has a different text. |
| `system-code` | A test of the system is code. |
| `no-else` | Only the first arm of a test of the system can hold imports. |
| `one-system` | Only `os.name` is a test of the system. |
| `each-if` | Each `if` can hold imports. |
| `star` | An import of `*` is accepted. |
| `any-order` | Each order is accepted. |
| `one-library` | All modules are 1 group. |
| `function-name` | Each name of a function is accepted. |
| `special-name` | `__init__` is a fault. |
| `class-name` | Each name of a class is accepted. |
| `argument-name` | Each name of an argument is accepted. |
| `module-name` | Each name of a module is accepted. |
| `no-shadow` | A variable can take each name. |
| `import-shadow` | Only the names of functions and classes count. |
| `argument-shadow` | An argument can take each name. |
| `bare-except` | `except:` is accepted. |
| `shell` | `shell` is accepted. |
| `encoding` | A call needs no encoding. |
| `binary` | A mode with `b` needs an encoding. |
| `own-open` | `path.open()` is read as `open`. |
| `no-twin` | 2 files can have the same function. |
| `each-role` | `main` of 2 files is a fault. |
| `no-row` | A function needs no row. |
| `no-document` | A tool with no document has a fault for each function. |
| `no-excuse` | No exception is read. |
| `any-rule` | An exception excuses each rule. |
| `no-stale` | An exception can excuse nothing. |
| `one-place` | `[style.python] places` is not read. |
| `each-place` | With no `places`, each Python file is read. |
| `lost-place` | A place that names no file passes. |
| `turned` | The faults are in the opposite order. |
| `not-in-check` | `check` does not run `python_style.py`. |
