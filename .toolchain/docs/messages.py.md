# .toolchain/tools/messages.py

`messages.py` checks the messages of the code.
A message is the format of a call of a writer, in a file `.c` or `.h` of `src` or `include`.
`[test] writers` of `.toolchain/project.toml` names the writers, for example `fprintf` or a function of the project.

```sh
python .toolchain/tools/messages.py [--root <folder>] [--target <target>] [--debug] [--out <folder>]
```

At the end of a run with no `--break`, `--toolchain` or `-k`, `test.py` calls `check_messages` of `messages.py`, if each case passed.
In a run with `--part` or `--group`, `check_messages` reads only the files that the groups of the run test. Thus the workflow `ci` checks the messages of each change.

## The checks

1. A case wrote the message: the output of the cases has a line that matches the message.
2. A document quotes the message: `readme.md`, or a document of `docs/extern` or `docs/usage`, has a matching line.

`messages.py` reads the output of the cases in `<out>/said.txt`. `test.py` writes this file in each run that is not a run with `--break`.
`<out>` is the output folder of the target, as `.toolchain/docs/project.py.md`, *Output* tells.

## The format

The format is the first string of the arguments of the call. If more strings follow it directly, the format is all the strings together.
`messages.py` changes the escapes `\"`, `\n` and `\\` to their characters, and removes the white space at the start and at the end.

It reads the escapes from left to right, in 1 pass. Thus `\\n` gives a backslash and `n`. It keeps a different escape, such as `\t`, as it is.
A call with no string gives no message, for example the definition of the writer.

A conversion of the format, for example `%s` or `%d`, matches any text on the line.
Thus a document can write `<name>` in place of a conversion. `%%` matches the character `%`.
A format can write a format for a later call. Thus `%%` directly before the letter of a conversion, for example `%%s`, matches any text too.
For example, this line of a document matches the format `"no file %s\n"`:

```text
`no file <path>`
```

A macro `PRI<letter><bits>` of `inttypes.h` between or after the strings, for example `PRIu32`, is the letter of its conversion.

The own characters of a format are the characters that are not in a conversion.
`messages.py` does not check a format with fewer own characters than `[messages] own` of `.toolchain/toolchain.toml`, for example `"%s\n"`. Such a format has no words to find.

## Output

The count names messages.
The output follows `.toolchain/docs/shared.py.md`, *The report of a check*.

| Fault | Line |
| --- | --- |
| No case wrote the message. | `<file>:<line>: no case wrote: <message>` |
| No document quotes the message. | `<file>:<line>: no document quotes: <message>` |

If `<out>/said.txt` is not there, `messages.py` stops: `<out>/said.txt is not there: run test first`.

## Functions

| Function | Result |
| --- | --- |
| `call_arguments(text, at)` | Gives the arguments of a call: the text between the parenthesis at `at` and the parenthesis that closes it. |
| `messages(text, writers)` | Gives the line and the format of each call of a writer in the text. |
| `pattern(message)` | Gives the pattern that matches the message, and the number of its own characters. |
| `check_messages(root, out, mine)` | Checks each message of the project in `root`, with the output of the cases in `out`, and writes the faults. With `mine`, it checks only the files for which `mine` gives true. |
| `main()` | Reads the options, finds the output folder of the target, and calls `check_messages`. |
