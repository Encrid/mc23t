# checks/project/forbidden_text.py

`forbidden_text.py` checks the characters and the comments of the project.
It also checks the words and the calls that the project refuses.
It reads the files that `ours` gives.
It reads the line ends of Windows and of Linux.

## Functions

| Function | Result |
| --- | --- |
| `again(tree)` | Gives a fault for each function or class that a body of `tree` defines again. |
| `python(text)` | Gives the faults of a Python file: its comments, its string statements, and the faults of `again`. |
| `faults(path, data, unicode)` | Gives the faults of one file. `unicode` is true if the file can hold characters that are not ASCII. |
| `retired(text, words)` | Gives a fault for each retired word of `words` in `text`. |
| `refused_names(args, settings)` | Gives each name of the files of `[check] refuse`, with the file as the configuration writes it. |
| `refused_calls(text, names)` | Gives a fault for each call of a refused name in `text`. |
| `case_files(root, settings)` | Gives each file `.toml` of `ours` in the folder of `[test] cases`: *The case files*. |
| `unparsed(text)` | Gives the fault of a text that `tomllib` does not read, with its line. |
| `main()` | Runs the check. |

## The characters

Each character of a file is a character of ASCII.
`[check] unicode` in `.toolchain/project.toml` can name some files. These files can also hold other characters.
A path of `[check] unicode` can contain `*`, as a pattern of `glob` in Python.
The default of `[check] unicode` is an empty list.

The message is `<path>:<line>: a character that is not ASCII`.
`forbidden_text.py` writes it one time for each line that has such a character.

## The Python files

The comment at the start of a file `.py` is the legal notice: `.toolchain/docs/license.py.md`.
A Python file has no other comment, and no string statement.
A string statement is a statement that is only a string, for example a docstring.
`forbidden_text.py` finds the comments with the module `tokenize`, and the string statements with the module `ast`.
Thus a `#` in a string is not a comment.

The messages are:

- `<path>:<line>: a comment`
- `<path>:<line>: a string statement`

A body of a Python file defines each function and each class at most 1 time.
A body is the module, or the body of a class or of a function.
Each branch of a statement is a body too, for example the `else` of an `if`.
Thus a file can define a function in each branch of an `if`, for example 1 for each system.
A second definition hides the first, so a call can run code that its author did not read.
`<line>` is the line of the second definition, and `<first>` is the line of the first:

- `<path>:<line>: the function <name> is defined again, first at line <first>`
- `<path>:<line>: the class <name> is defined again, first at line <first>`

## The TOML and YAML files

A file `.toml` or `.yml` has no comment.
A comment starts with a `#` that is not in a string.
A string starts and ends with `"`, `'`, `"""` or `'''`.
In a string between two `"`, a `\` escapes the next character.
The message is `<path>:<line>: a comment`.

## The case files

`forbidden_text.py` also reads each file `.toml` of the folder of `[test] cases`, `tests/cases` by default, with `tomllib`.
It takes the files of `ours` with no folder left out, so it skips a file that git ignores.
`forbidden_text.py` only parses these files. Only this rule and the rule of the retired words read a file of `tests`.
If `[test] cases` names a folder outside the project, `forbidden_text.py` stops: `[test] cases names <folder>, which is outside the project`.

A case file that `tomllib` does not read, for example with a key 2 times in one table, makes `test` stop. Thus `check` finds it first.
The message is `<path>:<line>: the case file is not TOML: <error>`. The error is the text of `tomllib`, and it can change with the version of Python.
The line is `lineno` of the error. A Python before 3.14 has no `lineno`, so `forbidden_text.py` takes the line from the text of the error.

## The Markdown files

A file `.md` has no HTML comment.
An HTML comment starts with the four characters `<`, `!`, `-` and `-`.
The message is `<path>:<line>: a comment`.

## Retired words

`[check.retired]` of `.toolchain/project.toml` holds the retired words of the project.
`forbidden_text.py` refuses each retired word as a whole word, in upper or lower case.
It reads the files of `ours` and the files of `tests`, and no file of `.toolchain`.
Thus the table itself is no fault, and a project never gets a fault that only the toolchain can fix.

The messages are:

- `<path>:<line>: '<word>' is retired: write '<new>'`
- `<path>:<line>: '<word>' is retired`, when the table gives no new word

## Refused calls

`[check] refuse` of the configuration names the files that list the calls that the project refuses.
Each line of such a file is the name of a function. A line with no text names nothing.
For example, a project names the list of the functions that a library which it links does not implement.

`forbidden_text.py` reads each file `.c` and `.h` of `src` and of `include`.
A call is the name, then `(`, with only spaces between them. A letter, a digit or `_` just before the name makes a different name.

A path of `[check] refuse` can hold variables.
`forbidden_text.py` gets the variables from `shared.variables`, for `--target` or for the target that runs here. It needs no zig, and only the sources that the paths name.
Then it adds the variable of each source with `sources` of `fetch.py`, which stops if a source is not fetched.
The variable of a dependency or of a tool is not there.

The messages are:

- `<path>:<line>: '<name>' is refused by <file>`. `<file>` is the path as the configuration writes it.
- `[check] refuse: <path> is not there`, when a file of `[check] refuse` is not there. `<path>` is the path with the values of its variables. Then `forbidden_text.py` stops.

When a source of a path is not fetched, `forbidden_text.py` stops with the message of `sources`. Run `fetch`, then `check`.

## Output

The output follows `.toolchain/docs/shared.py.md`, *The report of a check*.
