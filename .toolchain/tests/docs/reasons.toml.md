# .toolchain/tests/cases/reasons.toml

The group `reasons` checks `.toolchain/tools/reasons.py`, the keys of `.toolchain/tools/shared.py` that it reads, and its place in `.toolchain/tools/check.py`.
It also checks the claim `inputs` in `.toolchain/tools/test.py`.

The case is a rule case and a table: `.toolchain/tests/data/reasons/reasons_rule.py <root> <seeds> <case>`. Each line of its input is a mode, and each row runs 1 mode.
For each seed, it makes 10 projects in the folder of the case. Each one has `[test] no_reason` and `no_inputs` of 1 form each: none, the count, fewer, more, 0, -1, a text or `true`.
Each second project also has the cases of a toolchain, with numbers of their own in `.toolchain/tests/settings.toml`. One of them has no such file.
The cases of a project draw each form of a rule, of a near miss and of a `kind`. A case or a row can claim `inputs`, and a case can state `sweep`. A row of the kind `whole` gets a `catches` of 1 form: none, empty, spaces, a number or a text.
The generator knows the reason of each row, since it chose it. From these, it makes the lines of `.toolchain/docs/reasons.py.md`, *The output*. The rule: `reasons.py` writes these lines, in this order, and no other line. `known` of `shared.py` takes each case, each row and their claims.

For each seed, it also makes a repository with a line of 9 commits. Each one can change the 4 numbers and their file. `reasons.py` comes into the project with the second commit, and reads the first number only. The third commit brings the other 3.
A number has 1 of the forms of TOML: `+9`, `0x9`, `1_0`, a quoted key, a dotted key or an inline table. Some files also hold a number in a comment, or in a text of a different table.
The files of `.toolchain/config` have a name that is not ASCII. The texts of 2 commits are no TOML, and these commits keep the numbers of the commit before.
Then come 3 merges. A side branch raises the numbers, and the line lowers them. A merge takes the text of its first parent, that of its second, or numbers of its own. The parents come in a drawn order.
Each number of the first 5 commits is fixed: 2, 9, 10, none and 1. Thus each seed holds each form of a raised number.
The rule: with `--commits`, `reasons.py` names each commit that raises a number above 1 of its parents that checks it, the newest first, and no other commit. With no program `git`, it names none.
For each seed, it runs `check.py` with stand-ins of the tools: only `commits.py` and `reasons.py` get the range.

For each seed, it also makes 24 tables of 4 answers and gives them to `answered` and `judged` of `test.py`. An answer has 0 to 2 lines of digests, and a claim can state `inputs`.
A line can hold equal digests, words, digests of 2 digits, a word in place of 1 digest, or 1 digest fewer than the seeds. Its first digest can be 0, or the digest of no bytes. Half of the tables have the file of their seeds.
The rule: an answer that must hold and claims `inputs` fails, unless it has such a line. Each line must hold only digests, 2 that differ, and 1 for each seed of the file.
It also gives `case_checked` cases with a helper. The rule: a helper that claims `inputs` stops the run.

It writes 1 digest of the projects and the history of each seed, as `docs/contributing/tests.md`, *The inputs of a rule* tells. Then it writes `the reach of <kind>: <n>` for each kind of input, then `the reasons: <n> seeds, <n> fail`. A row claims 0 faults and a reach of its kind. Thus a cut that the seeds do not reach fails its row too.
The input of each row is `kept`, and its false input is a mode that cuts 1 part:

| Mode of the false input | Cut |
| --- | --- |
| `no-seeds` | `seeds` makes no rule. |
| `no-flag` | `--seeds <count>` makes no rule. |
| `no-claim` | `--seeds <count>` makes a rule with no claim. |
| `no-count` | The claim does not need the count. |
| `part-count` | The count can be a part of a longer number. |
| `no-word` | The claim does not need the word `seeds`. |
| `zero-count` | The count can be 0. |
| `no-twin` | Only the claims of the row itself count. |
| `no-run` | `run` is not read. |
| `no-inputs` | A rule needs no claim `inputs`. |
| `no-case-inputs` | The claim `inputs` of the table is not read. |
| `false-inputs` | `inputs = false` is a claim of the inputs. |
| `no-sweep` | `sweep` makes no rule. |
| `bare-sweep` | `sweep` makes a rule with no claim `inputs`. |
| `step-sweep` | A sweep with `order` or `output` is a rule. |
| `step-table` | A sweep is a rule, also if its table claims `order` or `output`. |
| `no-table-kind` | The `kind` of the table is not read. |
| `no-row-kind` | The `kind` of the row is not read. |
| `no-wrong` | Each `kind` passes. |
| `rule-text` | The `kind` `rule` makes a row a rule. |
| `no-catches` | A row of the kind `whole` needs no `catches`. |
| `blank` | A `catches` of spaces is a text. |
| `no-text` | A `catches` that is a number is a text. |
| `no-table-catches` | The `catches` of the table is not read. |
| `no-reason` | With no number, a row with no reason passes. |
| `any-count` | A row written by hand cannot name a number of seeds. |
| `zero-seeds` | `0 seeds` is a number of the seeds. |
| `no-row-count` | A row of a rule can claim the number of its seeds. |
| `no-table-count` | A table of rules can claim the number of its seeds. |
| `no-line-count`, `no-has-count`, `no-matches-count`, `no-order-count` | A number of seeds in this claim is no fault. |
| `no-more` | 1 row more than the number passes. |
| `no-fewer` | 1 row fewer than the number passes. |
| `no-zero` | The number 0 is a number of rows. |
| `no-type` | `true` is a number of rows. |
| `no-largest` | The files are in the order of their paths. |
| `no-own` | The cases of the toolchain are not read. |
| `no-own-file` | The cases of the toolchain are read only with their settings. |
| `no-key` | `shared.py` does not know the key `kind` of a case. |
| `no-row-key` | `shared.py` does not know the key `catches` of a row. |
| `no-inputs-key` | `shared.py` does not know the claim `inputs` of a row. |
| `no-raise` | A commit can raise a number by 1. |
| `no-start` | The commit that brings `reasons.py` cannot state a number. |
| `no-own-start` | The commit that brings the settings of the toolchain cannot state a number. |
| `no-absent` | A commit with no key has no number. |
| `no-config` | Only `.toolchain/project.toml` is read. |
| `no-git` | `reasons.py` runs git on a machine with no git. |
| `no-span` | `check.py` gives the range only to `commits.py`. |
| `no-tool` | `check.py` does not run `reasons.py`. |
| `same-inputs` | 2 digests pass, also if they are equal. |
| `one-line` | 1 good line of digests is sufficient. |
| `no-line` | An answer with no line of digests passes. |
| `false-row` | A false input needs the digests too. |
| `no-table-claim` | The claim `inputs` of a table binds no answer. |
| `no-row-claim` | The claim `inputs` of a row binds no answer. |
| `no-alone` | The claim `inputs` of a case with no rows binds nothing. |
| `no-merge` | A merge that changes no file of the numbers by itself is not read. |
| `no-full` | `git log` leaves out the commits of a side that the merge does not keep. |
| `first-parent` | Only the first parent counts. |
| `last-parent` | The largest number of the parents counts. |
| `no-quote` | git writes a path that is not ASCII in quotes. |
| `no-table-text` | A text that is no TOML states no number. |
| `every-table` | A number anywhere in the file counts. |
| `every-word` | Each word is a digest. |
| `zero-digest` | A digest of 0 is a digest. |
| `nothing-sha256` | The SHA-256 of no bytes is a digest. |
| `nothing-md5` | The MD5 of no bytes is a digest. |
| `nothing-fnv64` | The start value of FNV-1a of 64 bits is a digest. |
| `nothing-fnv32` | The start value of FNV-1a of 32 bits is a digest. |
| `short-digest` | A digest can have 1 digit. |
| `no-seeds-count` | A line can hold fewer digests than the seeds. |
| `no-helper` | No key of the claims of a helper is checked. |
| `no-false-helper` | Only the helper of the true run is checked. |
| `late-kind` | A wrong `kind` on a case with `seeds` passes. |
