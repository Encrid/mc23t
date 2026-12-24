# .toolchain/tests/cases/scope.toml

The group `scope` checks `.toolchain/tools/scope.py`.

## The rule

The first case is a rule case and a table: `.toolchain/tests/data/scope/scope_rule.py <root> <seeds> <case>`. *The frame* of `.toolchain/tests/docs/citations.toml.md` gives what each run does.

A project has up to 4 parts. 1 of them has its folder in the folder of another one. A part is in the project file or in a file of its own, and 1 file can state 2 parts.
The groups are in the folders of the parts and out of them. A group is a plain one, has a list of patterns or is of the whole.
The list holds up to 4 changed paths: sources, files of the configuration, case files, files of the toolchain, documents and the project file.

A project for each kind of path has this path as its only change. It has each part, and 1 group is of the whole, so a lost kind changes the answer.

7 more projects have 1 changed path each. In 3 of them it is a case file of a part, whose code is only a header or only a source.
In the others, the group of the whole has patterns too. There, the path is its case file, a source or a case file of a part.
The last 2 of these projects are repositories. There, the case file is removed, or it had a different pattern before.

The last 10 projects go into `main`. 6 of them have files of 1 kind: documents, the toolchain, settings, a source, a case file or a test source.
3 have documents and 1 or 2 more kinds, and 1 removes a tool that no group tests.

Each third project is a repository, which the program writes with no call of git. Its last commit is the state before the change.
There, the project file changes in a table of the checks or in a different one, the file of the failed calls changes, and 1 file is removed.

The program knows the part and the kind of each group, so it knows which group tests which path.
The rule: `scope.py` gives exactly the groups that test 1 of the paths, or it stops at a source that no group tests.
Into `main`, it also gives the groups that share code with those of a path that is no source. For the toolchain and the settings it gives all groups.
Only documents alone give `--unmeasured`. The program also claims that the groups of each other list are all groups of 1 source or more.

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
| `no-beside` | A changed path names only its own groups into `main`. |
| `beside-dev` | It names the groups of the same code into `dev` too. |
| `beside-each` | It names the groups of all code. |
| `beside-source` | Only the code of `src` counts. |
| `beside-whole` | The groups of the whole do so in each pull request. |
| `beside-code` | The groups of a changed source do so too. |
| `no-old` | The code that a case file tested before does not count. |
| `old-there` | It does not count if the file is removed. |
| `old-gone` | It counts only if the file is removed. |
| `no-unmeasured` | `--unmeasured` never comes. |
| `each-unmeasured` | It comes for each pull request into `main`. |
| `toolchain-document` | A file of the toolchain counts as a document. |
| `settings-part` | A changed setting names only its own groups. |
| `no-floor` | A list that measures no file stays as it is. |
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
| `owned` | A project with no part. Its one group `x` states `code = ["src/x/**"]`. It holds `src/x/b.c`, and `src/y/a.c`, which no group tests. |
| `miscoded` | A project whose group states `code = "src/x"`. |
| `miswhole` | A project whose group states `whole = "yes"`. |

| Case | Claim | False variant |
| --- | --- | --- |
| a code that is no list of patterns | In `miscoded`, the tool stops: `tests/cases/x.toml: code is a list of patterns`. | The project `owned`. |
| a pattern of code that names no file | A group states `src/new/**` and `src/old/**`, and only the first folder is there: `tests/cases/x.toml: code names no file: src/old/**`. | Each folder is there. |
| a whole that is not true or false | In `miswhole`, the tool stops: `tests/cases/x.toml: whole is true or false`. | The project `mono`. |
| a list that is not there stops the tool | `cannot read the list <path>`. | The list is there. |
| a folder in which git grep fails | `git grep fails in <folder>:` and the text of git. | A repository that git reads. |
| scope.py with no list of the changed paths | `name the list of the changed paths with --changed`. | The list is empty. |
