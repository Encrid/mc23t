# .toolchain/tests/cases/scope.toml

The group `scope` checks `.toolchain/tools/scope.py`.

## The rule

The first case is a rule case and a table: `.toolchain/tests/data/scope/scope_rule.py <root> <seeds> <case>`. *The frame* of `.toolchain/tests/docs/citations.toml.md` gives what each run does.

A project has up to 4 parts. 1 of them has its folder in the folder of another one. A part is in the project file or in a file of its own, and 1 file can state 2 parts.
The groups are in the folders of the parts and out of them. A group is a plain one, has a list of patterns or is of the whole.
The list holds up to 4 changed paths: sources, files of the configuration, case files, files of the toolchain, documents and the project file.

A project for each kind of path has this path as its only change. It has each part, and 1 group is of the whole, so a lost kind changes the answer.

4 more projects have only a changed case file. The code of a part is only a header there, or only a source.

Each third project is a repository, which the program writes with no call of git. Its last commit is the state before the change.
There, the project file changes in a table of the checks or in a different one, the file of the failed calls changes, and 1 file is removed.

The program knows the part and the kind of each group, so it knows which group tests which path.
The rule: `scope.py` gives exactly the groups that test 1 of the paths, or it stops at a source that no group tests.

| Mode of the false input | Cut |
| --- | --- |
| `each-part` | A source names the groups of each part. |
| `short-folder` | The shortest folder wins. |
| `no-config` | A file of the configuration has no part. |
| `first-part` | The first part of a file wins. |
| `case-as-code` | A case file is a file of the code. |
| `whole-code` | A group of the whole tests each source. |
| `no-code` | The patterns are not read. |
| `no-toolchain` | A file of the toolchain names no group. |
| `only-folders` | Only the folders of the toolchain count. |
| `no-whole` | A project with no group of the whole has none. |
| `no-toolchain-file` | `.toolchain/toolchain.toml` is a file as each other. |
| `no-runtime` | The folder of the runtime is a folder as each other. |
| `no-include` | A file in `include` has no part. |
| `no-prose` | A change of the table `prose` counts. |
| `no-style` | A change of the table `style` counts. |
| `no-release` | The branch changes nothing. |
| `no-beside` | A changed case file names only its own group into `main`. |
| `beside-dev` | It names the groups of the same code into `dev` too. |
| `beside-each` | It names the groups of all code. |
| `beside-source` | Only the code of `src` counts. |
| `untested` | Such a source names no group. |
| `no-deleted` | A removed source stops the tool too. |
| `each-project` | Each change of the project file counts. |
| `any-table` | No change of the project file counts. |
| `each-call` | A change of a failed call counts as each other change. |
| `any-call` | Only the table of the calls is read. |
| `part-of-name` | A part of a name is a call. |
| `empty-group` | Each file of the folder is a group. |
| `slashes` | A backslash is a character of the name. |
| `no-order` | The groups are in the opposite order. |

## The refusals

Each case writes the list of the changed paths into `{case}/changed.txt` with `files`, and gives it to `scope.py` with `--changed`.
The paths of the lists need not be there, since `scope.py` reads only their text.

| Data | Content |
| --- | --- |
| `parted` | The parts `a`, `b`, which uses `a`, and `deep`, with the folder `a/deep`. The file `.toolchain/config/c.toml` states the part `c`, and `checks.toml` states no part. Each part has one group in its folder, and the part `b` has also the group `b/more`. The group `all` is in no part, and states `whole = true`. |
| `mono` | A project with no part. Its groups `one` and `two` state no key. |
| `owned` | A project with no part. Its one group `x` states `code = ["src/x/**"]`. It holds `src/y/a.c`, which no group tests. |
| `miscoded` | A project whose group states `code = "src/x"`. |
| `miswhole` | A project whose group states `whole = "yes"`. |

| Case | Claim | False variant |
| --- | --- | --- |
| a code that is no list of patterns | In `miscoded`, the tool stops: `tests/cases/x.toml: code is a list of patterns`. | The project `owned`. |
| a whole that is not true or false | In `miswhole`, the tool stops: `tests/cases/x.toml: whole is true or false`. | The project `mono`. |
| a list that is not there stops the tool | `cannot read the list <path>`. | The list is there. |
| a folder in which git grep fails | `git grep fails in <folder>:` and the text of git. | A repository that git reads. |
| scope.py with no list of the changed paths | `name the list of the changed paths with --changed`. | The list is empty. |
