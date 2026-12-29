# checks/project/environment_variables.py

`environment_variables.py` checks that no test takes an input from a variable of the environment.

```sh
python project.py environment_variables [--root <folder>]
```

## The rule

A row states each input in its own text, and a setting states each other input. A variable of the environment is an input that no case shows.
Thus a case that reads one gives a verdict that depends on the machine.

| Files | A fault |
| --- | --- |
| Each `.c`, `.h` and `.py` of `tests` | Each read: *The reads*. |
| The files of `[test] cases`, `.toolchain/project.toml` and `.toolchain/config` | Each variable that they set: *The sets*. |

The check leaves out the folders of `[check] ignore`.

## The reads

In C, a read is the name of a function that reads the environment, whatever its argument is. Thus a name that the code computes is a read too.
These are the functions: `getenv`, `_dupenv_s`, their forms with `secure_`, `_w` and `_s`, and `GetEnvironmentVariable`, `GetEnvironmentStrings` and `ExpandEnvironmentStrings`.
Each use of `environ` is a read too.

In Python, a read is `getenv`, `get`, `setdefault` or `pop` of `os.environ`, an index of `os.environ`, or a test with `in`.
An index at the left side of `=` is no read. A copy of the whole environment for a child, for example `dict(os.environ)`, is no read.

A comment counts as code.

## The sets

A case sets a variable with its `env`, or with the `env` of its `false`. The word `+env` at the start of a row or of a text for its input sets one too. A file sets one with `[test] env`.
The code of the project or a library can read such a variable, so no read of a test shows it. An example is a variable of the loader of Vulkan.

## Exceptions

`[[environment_variables.exception]]` gives the exceptions: `.toolchain/docs/project.toml.md`, *Exceptions*.
An exception with no `sets` excuses each read of its files. An exception with `sets` excuses only the sets of the named variables in its files.

## The faults

- `<file>:<line>: a test reads the environment: <read>`
- `<file>: the case <case> sets <variable> of the environment`
- `<file>: [test] env sets <variable> of the environment`
- `<place>: no case of '<path>' sets <variable>`: an exception names a variable that its files do not set.

## Functions

| Function | Result |
| --- | --- |
| `reads_of(path, text)` | Gives the line and the text of each read of a file. |
| `row_marks(text)` | Gives the name of each variable that a word `+env` sets in the marks at the start of a line of the text. |
| `case_sets(path, text)` | Gives the place and the name of each variable that a file of cases or settings sets, 1 time for each case. |
| `excused(listed, path, name)` | Tells if an exception excuses the set of `name` in the file, or with no `name` its reads. |
| `unset(listed)` | Gives a fault for each name of `sets` that no case sets. |
| `main()` | Reads the files and the exceptions, and writes the faults. |
