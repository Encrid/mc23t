# .toolchain/tests/cases/reasons.toml

The group `reasons` checks `.toolchain/tools/reasons.py`, the keys `kind` and `catches` of `.toolchain/tools/shared.py`, and the place of `reasons.py` in `.toolchain/tools/check.py`.

The case is a rule case and a table: `.toolchain/tests/data/reasons/reasons_rule.py <root> <seeds> <case>`. Each line of its input is a mode, and each row runs 1 mode.
For each seed, it makes 10 projects in the folder of the case. Each one has `[test] no_reason` of 1 form: none, the count, fewer, more, 0, -1, a text or `true`.
The cases of a project draw each form of a rule, of a near miss and of a `kind`. A row of the kind `whole` gets a `catches` of 1 form: none, empty, spaces, a number or a text.
The generator knows the reason of each row, since it chose it. From these, it makes the lines of `.toolchain/docs/reasons.py.md`, *The output*. The rule: `reasons.py` writes these lines, in this order, and no other line. `known` of `shared.py` takes each case and each row.

For each seed, it also makes a repository with 9 commits. Each one can change the number, its file, and a comment with a number. `reasons.py` comes into the project with the second commit.
The numbers of the first 5 commits are fixed: 2, 9, 10, none and 1. Thus each seed holds each form of a raised number.
The rule: with `--commits`, `reasons.py` names each commit that raises the number after it came, the newest first, and no other commit. With no program `git`, it names none.
For each seed, it runs `check.py` with stand-ins of the tools: only `commits.py` and `reasons.py` get the range.

It writes `the reach of <kind>: <n>` for each kind of input, then `the reasons: <n> seeds, <n> fail`. A row claims 0 faults and a reach of its kind. Thus a cut that the seeds do not reach fails its row too.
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
| `no-table-kind` | The `kind` of the table is not read. |
| `no-row-kind` | The `kind` of the row is not read. |
| `no-wrong` | Each `kind` passes. |
| `rule-text` | The `kind` `rule` makes a row a rule. |
| `no-catches` | A row of the kind `whole` needs no `catches`. |
| `blank` | A `catches` of spaces is a text. |
| `no-text` | A `catches` that is a number is a text. |
| `no-table-catches` | The `catches` of the table is not read. |
| `no-reason` | With no number, a row with no reason passes. |
| `no-more` | 1 row more than the number passes. |
| `no-fewer` | 1 row fewer than the number passes. |
| `no-zero` | The number 0 is a number of rows. |
| `no-type` | `true` is a number of rows. |
| `no-largest` | The files are in the order of their paths. |
| `no-key` | `shared.py` does not know the key `kind` of a case. |
| `no-row-key` | `shared.py` does not know the key `catches` of a row. |
| `no-raise` | A commit can raise the number by 1. |
| `no-start` | The commit that brings `reasons.py` cannot state a number. |
| `no-absent` | A commit with no key has no number. |
| `no-config` | Only `.toolchain/project.toml` is read. |
| `comments` | A comment can state the number. |
| `no-git` | `reasons.py` runs git on a machine with no git. |
| `no-span` | `check.py` gives the range only to `commits.py`. |
| `no-tool` | `check.py` does not run `reasons.py`. |
