# checks/project/environment.py

`environment.py` checks that no test takes an input from a variable of the environment.

```sh
python project.py environment [--root <folder>]
```

## The rule

A row states each input in its own text, and a setting states each other input. A variable of the environment is an input that no case shows.
Thus a case that reads one gives a verdict that depends on the machine.
Some code still reads one, for example a tool that needs the cache folder of the user. A case still sets some, for example to keep the settings of git from its run.
An exempt list names each of them, with its reason.

`[check] env_exempt` of `.toolchain/project.toml` names the list. The default is `tests/shared/env_exempt.toml`. With no file, the list is empty.

## The files

`environment.py` reads only the files that git tracks. In a folder that is not a repository, it reads the files of the patterns.
It skips each file whose name ends with `.local.toml`, and each file in a folder of `[check] ignore`.

| Files | Patterns | The check |
| --- | --- | --- |
| The sources of the tests | `tests/**/*.c`, `tests/**/*.h` | No read of a variable. |
| The files that can read | `[check] env_readers`, or `tests/**/*.py` | Only a read that a `[[read]]` of the list names. A file that is no Python file is read as C. |
| The cases and the settings | `[test] cases`, `.toolchain/project.toml`, `.toolchain/config/**/*.toml` | Only a set that a `[[set]]` of the list names. |

A pattern of `[check] env_readers` that names no file is a fault. Else the check would read nothing after a move of the files, and pass.

A command of a case that reads a variable is out of scope for the same reason. The case sets that variable itself.
An example is the command `python -c` with `os.environ.get('MARK')` in `tests/cases/test.toml`.

## The reads

A read in C is a call of 1 of these functions: `getenv`, `secure_getenv`, `_wgetenv`, `getenv_s`, `_wgetenv_s`, `_dupenv_s` and `_wdupenv_s`.
The calls of Windows `GetEnvironmentVariable`, `GetEnvironmentStrings` and `ExpandEnvironmentStrings` are reads too.
A use of `environ`, `_environ`, `__environ` or `_wenviron` is a read too. So is a `main` or a `wmain` with 3 arguments: its third argument is the environment.
A tool that holds the text of a C program reads the variables of its calls too, when the name is in double quotes.

A read in Python is a call of `os.getenv`, of `getenv`, or of `get`, `setdefault` or `pop` of `os.environ`.
An index of `os.environ` is a read, but not when it is the left side of `=`. A test `'X' in os.environ` or `'X' not in os.environ` is a read too.
Each form counts also with `os.environb`, and with a bare `environ` after `from os import environ`.
A copy of the whole environment for a child, for example `dict(os.environ)`, is no read. The child reads, and the check of its code is its own.

A comment counts as code: a read in a comment is a read.

A read names its variable when its first argument is only a written text, also a wide text `L"..."` or a bytes text `b'...'`. Else the code computes the name.
A `[[read]]` with `name` allows the reads of that name. A `[[read]]` with `file` allows the reads of that file whose name the code computes.

## The sets

A case sets a variable with its `env`, or with the `env` of its `false`. A file sets one with `[test] env`.
A row sets one with the word `+env` at its start, after other marks. `rows.h` has no such mark now, and the check still refuses the word.

`environment.py` reads the words of each `in` and `false` of a row. It also reads each `stdin`: of the case, of its `false`, of its helper and of the helper of its `false`.
It reads the `type` of each step of the case and of its `false` too.

## The exempt lists

```toml
[[read]]
name = "LOCALAPPDATA"
why = "shared.py refuses a zig_global_cache in the cache folder of the user on Windows; the machine sets it"

[[set]]
name = "MC23T_TOOLS"
why = "a case of the locks tells its probe where the tools are"
```

Each entry has `why`, a text that is not only spaces. A `[[read]]` names 1 variable with `name` or 1 file with `file`, not both. A `[[set]]` names 1 variable with `name`.

An entry that is 2 times fails. An entry that nothing uses fails. Thus the list shrinks when a read or a set goes.

A list that is no TOML stops the check with the name of the list.

## The faults

| Fault | Example |
| --- | --- |
| A source of the tests reads a variable. | `tests/a.c:3: a test source reads the environment: HOME` |
| A file reads a variable that the list does not name. | `tests/a.py:5: a read of HOME, and tests/shared/env_exempt.toml does not exempt it` |
| A case sets a variable that the list does not name. | `tests/cases/a.toml: the case one, env: a case sets HOME, and tests/shared/env_exempt.toml does not exempt it` |
| An entry that nothing uses. | `tests/shared/env_exempt.toml: nothing uses the exempt HOME` |
| An entry with no reason. | `tests/shared/env_exempt.toml: the exempt HOME gives no why` |
| An entry that is 2 times in its list. | `tests/shared/env_exempt.toml: the exempt HOME is there 2 times` |
| An entry that names nothing, or a `[[read]]` with both a name and a file. | `tests/shared/env_exempt.toml: an entry of [[read]] must name 1 variable or file` |
| A pattern that names no file. | `[check] env_readers names no file: tools/gone/*.py` |

## Functions

| Function | Result |
| --- | --- |
| `tracked_names(root)` | The set of the files that git tracks. `None` when the root is not the top of a repository. |
| `tracked_texts(root, patterns, listed)` | The name and the text of each file of the patterns that is in `listed`. With `listed` of `None`, of each file of the patterns. |
| `numbered_lines(texts)` | Each line of the texts, with its place `<file>:<line>`. |
| `c_reads(texts)` | The place and the name of each read of C in the texts, 1 time for each line and name. The name is `None` when the code computes it. |
| `py_reads(texts)` | The place and the name of each read of Python, and of each read of C in a text of Python. Each line gives each name 1 time. |
| `row_marks(text)` | The name of each variable that a word `+env` sets in the marks at the start of a line of the text. |
| `case_sets(texts)` | The place and the name of each variable that a file of cases or settings sets. |
| `list_entries(exempt, where)` | The faults of the entries of the list, and the names and files that its valid entries keep. |
| `read_faults(reads, where, kept)` | The fault of each read that the list does not exempt, and of each `[[read]]` that nothing uses. |
| `faults(groups, where, exempt)` | The faults of the groups of files against the list `exempt` of the file `where`. |
| `list_of(root, where)` | The table of the list at `where`. An empty table when the file is not there. |
| `main()` | Reads the files and the list, and writes the faults. |
