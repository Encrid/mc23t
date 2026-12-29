# checks/python/python_style.py

`python_style.py` checks the rules P2 to P8 of `docs/contributing/coding_style_python.md` on the Python files of the project.

```sh
python project.py python_style [--root <folder>]
```

`check` runs it after `call_graph.py`: `.toolchain/docs/check.py.md`.
It checks each file that a pattern of `[style.python] places` names. The default is `["tools/*.py"]`. A pattern that names no file is a fault: `[style.python] places names no file: <pattern>`. `forbidden_text.py` checks the rule P1.

## The checks

| Rule | Fault |
| --- | --- |
| P2 | `the line is <n> columns, and <most> is the most`. |
| P3 | `'<name>' is <n> lines, and <most> is the most`. |
| P4 | An import after the code, an import in a function, an import of `*`, or an import out of order. |
| P5 | A function, an argument or a class whose name has a wrong form. A name at the top level of a module that is not in uppercase words. |
| P6 | A function at the top level with the name of a function of another file, except `main`, `faults` and `excused`. A variable or an argument with the name of a function or an import of its module. A function or a class that 1 body defines 2 times: *2 definitions*. |
| P7 | `except:` with no error, a call with `shell`, and a call of `open`, `read_text` or `write_text` for a text with no `encoding`. |
| P8 | A function at the top level of a tool with no row in the table of its document, and no heading. A tool with no document gets no fault of P8. |

`[style.python]` of `toolchain.toml` gives the limits, `columns` and `lines`, and `.toolchain/project.toml` can give `places`: `.toolchain/docs/toolchain.toml.md`.
An import in an `if` at the top of the file is at the top, if the test of the `if` reads `os.name` or `sys.platform`.
The order of the imports is: the modules of the standard library first, then the others. In each group, `import` comes before `from`, in the order of the names.

## Exceptions

`[[style.exception]]` excuses a fault, with the rule and the path of the file: `.toolchain/docs/project.toml.md`, *Exceptions*.
`python_style.py` reads only the exceptions of the rules P2 to P8. An exception that excuses no fault is a fault.

## 2 definitions

A body of a Python file defines each function and each class at most 1 time.
A body is the module, or the body of a class or of a function. Each branch of a statement is a body too, for example the `else` of an `if`.
Thus a file can define a function in each branch of an `if`, for example 1 for each system.
A second definition hides the first, so a call can run code that its author did not read.

The message is `<path>:<line>: P6 the function <name> is defined again, first at line <first>`, or the same with `the class`.

## Functions

| Function | Result |
| --- | --- |
| `lines_of(text, limits)` | Gives the faults of P2. |
| `sizes_of(tree, limits)` | Gives the faults of P3. |
| `is_system_test(node)` | Tells if a node is an `if` on the system. |
| `imports_of(tree)` | Gives the faults of P4. |
| `order_of(nodes)` | Gives each import that is out of order. |
| `names_of(tree)` | Gives the faults of P5. |
| `own_names(tree)` | Gives the names of the functions, the classes and the imports of a module. |
| `shadows_of(tree)` | Gives each variable or argument that takes a name of `own_names`. |
| `calls_of(tree)` | Gives the faults of P7. |
| `again_of(tree)` | Gives a fault for each function or class that a body of `tree` defines again. |
| `unique_of(trees)` | Gives each function whose name is also the name of a function of another file. |
| `documented(root, path, tree)` | Gives the faults of P8. |
| `main()` | Runs the checks. |
