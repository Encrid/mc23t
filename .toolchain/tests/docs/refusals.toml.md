# .toolchain/tests/cases/refusals.toml

A refusal is a text with which a tool stops: the text of a `die`, a `sys.exit` or a `SystemExit`.
The group `refusals` checks that each one has a test. Then a new refusal with no test fails.

## The tables of the refusals

`.toolchain/tests/data/refusals/refusals.py <root> <folder of the case> <tool> [<zig>]` runs 1 tool in 1 process.
Each line of its input names an entry of `<tool>.toml` in the same folder. With ` right` after the name, the run is the false variant.
Each run has a new folder, new modules and the variables of the environment that the entry states.
After what the tool writes, the last line is `stops: <text>`, `gives: <value>` or `crashes: <error>`.
Each row claims `stops: ` and the text in 1 line, so a tool that writes the text and goes on fails. The rows `no case` and `a project with no part` claim a text that is no refusal. A run that crashes ends the program with status 1.

| Key of an entry | Meaning |
| --- | --- |
| `args` | The arguments of the tool. |
| `call` | A function of the tool that gets `args`, in place of `main`. The refusal needs a server or a compiler, and `main` cannot reach it here. |
| `files` | The files that the run gets, each with its text. |
| `folders` | The folders that the run gets, each with the paths of the files that it holds. |
| `env` | The variables of the environment. |
| `stand` | The answer of a function that the run must not reach, or the value of a constant: `"<module>.<name>" = <answer>`. |
| `fails` | The error with which a function ends: `refused`, or the answer of a server. |
| `toolchain` | The lines of `toolchain.toml` that are different. The tool then reads that file from the folder of the run. |
| `right` | The keys that are different in the false variant. The tool takes that run, or it stops with a different text. |

The table `[all]` gives a key to each entry that does not state it.
A stand-in keeps a build, a network and a machine of a different type out of the run. Thus a table does not prove the function that it replaces.

## The search

`.toolchain/tests/data/refusals/each.py <root>` reads the code of each tool, and takes the text of each refusal.
It gives a value that the code writes into a text a hole. Then it compares each text with the claims of all cases, and with the texts of each rule program.
It leaves out `CUTS`, since these hold the code of the tools, and the cases of this group.

A test states a refusal in 1 of 2 ways:

- A text of the test has all the parts of the refusal, from its start to its end. A value at the start or at the end can be missing.
- A text of the test has the longest part, and this part has 6 words or more.

A text that states 2 refusals counts for the one with the most characters. Places with the same text need as many tests as there are places.
Some refusals take their text from a caller or from an error, and the search cannot read it. The table `UNREAD` gives the number of these places in each function, and any other fails.

The search has 2 limits. It does not run the tests, so it does not see whether a test reaches the refusal.
A new refusal with a text that many tests state, such as `<value> is not there`, can pass with no test of its own.

| Case | Claim | False variant |
| --- | --- | --- |
| the tools as they are | `0 faults`. | `new` |
| a new die with no test is found | `new` adds a function to `shared.py` that stops with a new text: `1 faults`, and the line names the text. | `kept` |
| a new sys.exit with no test is found | `new exit` does the same with `sys.exit`. | `kept` |
| a new SystemExit with no test is found | `raised` does the same with `raise SystemExit`. | `kept` |
| a new text in 2 parts with no test is found | `joined` adds the 2 parts of the text with `+`. | `kept` |
| a new f-string with no test is found | `f-string` writes the value into the text itself. | `kept` |
| a new text after a value with no test is found | `either` takes the text only when a value is empty. | `kept` |
| a new text that has a name and no test is found | `named` takes the text from a table of the module. | `kept` |
| a new short text with no test is found | `short` stops with `<value> is empty`, which is only the end of other texts. | `kept` |
| a new place with the text of others needs a test of its own | `again` stops with a text that 3 other places have: 3 tests for 4 places. | `kept` |
| a new die of a variable is found | `variable` stops with a text that the search cannot read. | `kept` |
| a new die of a formatted text is found | `formatted` makes the text with `format`. | `kept` |
| a new die with a named argument is found | `no text` gives the text by the name of the argument. | `kept` |
| a new name of die is found | `other name` gives `die` a second name, and calls that one. | `kept` |
| die with a new name in an import is found | `import` gives `die` a second name in an import. | `kept` |
| sys.exit with a new name is found | `other exit` gives `sys.exit` a second name. | `kept` |
| a second place in a function that refuses with a text of its caller is found | `second` adds a function `one` that stops with the text of its caller. `UNREAD` allows 1 such place. | `kept` |
