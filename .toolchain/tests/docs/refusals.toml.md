# .toolchain/tests/cases/refusals.toml

A refusal is a text with which a tool stops: the text of a `die` or of a `sys.exit`.
The group `refusals` checks that each one has a test. Then a new refusal with no test fails.

## The tables of the refusals

`.toolchain/tests/data/refusals/refusals.py <root> <folder of the case> <tool> [<zig>]` runs 1 tool in 1 process.
Each line of its input names an entry of `<tool>.toml` in the same folder. With ` right` after the name, the run is the false variant.
Each run has a new folder, new modules and the variables of the environment that the entry states.
After what the tool writes, the last line is `stops: <text>`, `gives: <value>` or `crashes: <error>`.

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
| `right` | The keys that are different in the false variant, which the tool takes. |

The table `[all]` gives a key to each entry that does not state it.
A stand-in keeps a build, a network and a machine of a different type out of the run. Thus a table does not prove the function that it replaces.

## The search

`.toolchain/tests/data/refusals/each.py <root>` reads the code of each tool, and takes the texts of each `die` and `sys.exit`.
It gives a value that the code writes into a text a hole. Then it compares each text with the claims of all cases, and with the texts of each rule program.
It leaves out `CUTS`, since these hold the code of the tools, and the cases of this group.

A test states a refusal in 1 of 2 ways:

- A text of the test has all the parts of the refusal, in their order. A value at the start or at the end can be missing.
- A text of the test has the longest part, and this part has 6 words or more.

The search has 2 limits. It does not run the tests, so it does not see whether a test reaches the refusal.
Two tools that refuse with the same text need 1 test for the 2.

| Case | Claim | False variant |
| --- | --- | --- |
| the tools as they are | `0 with no test`. | `new` |
| a new die with no test is found | `new` adds a function to `shared.py` that stops with a new text: `1 with no test`, and the line names the text. | `kept` |
| a new sys.exit with no test is found | `new exit` does the same with `sys.exit`. | `kept` |
| a new text in 2 parts with no test is found | `joined` adds the 2 parts of the text with `+`. | `kept` |
| a new text that has a name and no test is found | `named` takes the text from a table of the module. | `kept` |
