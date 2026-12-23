# Coding style of Python

This document gives the style of the Python code of the project: the tools of `.toolchain/tools`, and each Python file of `tools`.
The tools run on each machine of a target, with the Python of that machine. Thus they use only the standard library.

`python project.py check` checks each rule of this guide with `python_style.py`, except the rules that tell a person to check them.
`[style.python]` of `.toolchain/toolchain.toml` gives the limits of the rules P2 and P3.
`[[style.exception]]` excuses a fault with the rule and the path of the file, as for the C code: `docs/contributing/coding_style.md`.

## P1 - The legal notice and the comments

Each file starts with the legal notice of `.toolchain/header.txt`, with `#` before each line.
A file has no other comment, no docstring and no other string statement. The documents of `.toolchain/docs` tell what the code does.
A function or a class is defined only one time in a block.
`content.py` checks this rule: `.toolchain/docs/content.py.md`.

## P2 - The size of a line

A line has at most 120 columns.

## P3 - The size of a function

A function has at most 40 lines, from its `def` to its last line.
A longer function holds more than one job. Divide it into functions that each do one job.

## P4 - The imports

The imports are at the top of the file, after the legal notice.
First come the modules of the standard library, then the modules of the tools. In each group, the order is the order of the names.
An import of a module that only one system has can be in an `if` of the system, at the top of the file. For example:

```text
if os.name == 'nt':
    import msvcrt
else:
    import fcntl
```

An import never names `*`.

## P5 - The names

| Item | Form | Example |
| --- | --- | --- |
| A function, an argument and a variable | Lowercase words, with `_` between two words. | `fetch_zig`, `values` |
| A constant of a module | Uppercase words, with `_` between two words. | `WAIT`, `SANITIZERS` |
| A class | Words that each start with an uppercase letter. | `Room` |

A name at the top level of a module is a constant. A module keeps no state in a variable of its own.
A special method of a class, such as `__init__`, keeps its name.

The name of a function tells its result, or its job if it gives no result. Examples: `zig_found` gives the zig that it found, and `fetch_zig` downloads zig.
A person checks that the name tells the result in a review.

The name of the file of a tool tells its job, for example `repeats.py`.
A table of one tool takes the name of that tool, such as `[repeats]`, `[prose]` and `[commits]`.
A table of exceptions takes the name of its tool, and its rule is that name: `[[repeats.exception]]` and `repeats`.
`branches.py` and `leaks.py` follow this form. `test.py` also reads `[branches]` and `[leaks]`, since it runs these two tools.

The tools that check the rules of a coding guide keep their exceptions in `[[style.exception]]`. Each exception names a rule of the guide.
`style.py` and `calls.py` check `docs/contributing/coding_style.md`, and an exception names a rule such as A4. `style.py` reads `[style]`.
`python_style.py` checks this guide. It reads `[style.python]`, and its exceptions name the rules P2 to P8.

`analyze.py` reads `[[style.exception]]` too, and its exceptions name a check of `clang-tidy`.
`c23.py` checks the rules N1 to N13 of `docs/contributing/coding_style.md`, *C23*, but keeps its exceptions in `[[c23.exception]]`.

Some tables do not take the name of a tool: `[[dependency]]` and `[[agree]]` of `dependencies.py`, and `[ci]` of `ci_setup.py`.
Many tools read the other tables of the build, such as `[zig]` and `[targets]`.
A person checks these names in a review.

## P6 - The names of the tools are unique

A function at the top level of a tool has a name that no other tool uses. Thus a name tells one job in each module.
These names are the exception, because each tool has the same job for them:

| Name | Job |
| --- | --- |
| `main` | Runs the tool. |
| `faults` | Gives the faults of the check of the tool. |
| `excused` | Tells if an exception excuses a fault. |

A variable or an argument does not take the name of a function of its module, or of an imported name.

## P7 - The calls to the system

An `except` names the errors that it catches. `except:` with no error is refused.
A call of `subprocess` gives the command as a list. It never uses `shell=True`.
Each `open`, `read_text` and `write_text` of a text states its `encoding`. Thus a file reads the same on each machine.

## P8 - The document of a tool

Each function at the top level of a tool of `.toolchain/tools` has a row in the table of the functions of its document, `.toolchain/docs/<tool>.py.md`. A heading with its name is also a row.
Thus the document tells each job of the tool.
