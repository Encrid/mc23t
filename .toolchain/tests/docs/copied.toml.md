# .toolchain/tests/cases/copied.toml

The group `copied` checks `.toolchain/tools/copied.py`.

The case is a rule case and a table: `.toolchain/tests/data/copied/copied_rule.py <root> <seeds> <case>`. Each line of its input is a mode, and each row runs 1 mode.
For each seed, it makes 48 projects in the folder of the case. A project has 1 to 4 tools, and `project.py` of the root can be the first one. A tool has 2 to 8 parts of 10 kinds. A part can read the parts before it.

The list of a project names the whole file or up to 3 of its parts, with the hashes of the first text. The generator then makes 1 change to each tool:
nothing, the header, a comment between 2 parts, the order of the parts, the ends of the lines, a listed part, its first line, a different part, or a part or a file that goes away.
It can also add a statement at the end of the file. The statement changes a listed part in 1 of 14 ways, such as `+=`, `del`, an import or a call on it, or does not change it.
Some lists also have an entry of a wrong shape.

The rule has 3 parts. The generator knows each text, so it computes each hash itself:

1. `copied.py` writes exactly the faults that the changes make, in the order of the names of the files.
2. `copied.py --of` writes the hash of each file and part that it names, and of each part that those read. It stops on a name that is not there.
3. `check` runs `copied.py` 1 time.

It writes 1 digest of the projects of each seed, then `the reach of <kind>: <n>`, then `the copied parts: <n> seeds, <n> fail`.
The input of each row is `kept`, and its false input is a mode that cuts 1 part:

| Mode of the false input | Cut |
| --- | --- |
| `no-changed` | A different text is no fault. |
| `no-gone` | A part that is not there is no fault. |
| `gone-is-changed` | A part that is not there counts as a changed part. |
| `no-file` | A file that is not there is no fault. |
| `no-shape` | An entry of a wrong shape is no fault. |
| `empty-table` | An empty table is a list of no parts. |
| `with-head` | The hash of a file holds the header. |
| `every-comment` | The hash of a file holds no line of a comment. |
| `no-wrapper` | The text of a part starts at the word `def` or `class`. |
| `first-line` | The text of a part is its first line. |
| `last-part` | A name has only the text of its last statement. |
| `no-class` | A class is no part. |
| `no-async` | An async function is no part. |
| `no-typed` | A constant with a type is no part. |
| `no-pair` | An assignment to 2 names has no part. |
| `no-assign` | An assignment with no type has no part. |
| `no-touch` | Only a definition or an assignment counts for a part. |
| `no-import` | An import changes no part. |
| `no-base` | An attribute or an item of a part is no change of it. |
| `no-bound` | A name that only a block binds is no part. |
| `no-handler` | The name of an `except` or of a `match` is not read. |
| `no-global` | A function that sets a part by `global` changes no part. |
| `no-walrus` | A `:=` in a value makes no part. |
| `every-scope` | The names of the inside of a function count. |
| `every-read` | A statement that reads a part counts for it. |
| `no-closure` | `--of` lists only the named parts. |
| `one-step` | `--of` lists only the parts that the named parts read. |
| `no-lost` | `--of` does not check the names of parts. |
| `no-asked-file` | `--of` reads a file that is not there as an empty text. |
| `no-start` | `project.py` is a file of the folder of the tools. |
| `not-in-check` | `check` does not run `copied.py`. |
