# checks/project/handwritten_tests.py

`handwritten_tests.py` finds the rows that a person wrote with no reason: `docs/contributing/tests.md`, *The reason of a row*. `check.py` runs it.

```sh
python project.py handwritten_tests [--root <folder>] [--commits <range>]
```

## The rows

`handwritten_tests.py` reads each file `.toml` in the folder `[test] cases`, `tests/cases` by default. These are the cases that `test` runs.
A case with no `rows` counts as 1 row. A table counts as its rows.

A row holds seeds if its case states `seeds`, or if it holds `--seeds <count>` and a claim names the seeds. With the claim `inputs = true`, it is a rule. With no such claim, it counts for `no_inputs`.
A row of a case with `sweep` is a rule if it claims `inputs = true`, and does not claim `order` or `output`.

Each other row has the `kind` that it states, or the `kind` of its case. A `kind` cannot make a row a rule: `rule` is not a kind.
The `catches` of a row is its own text, or the text of its case. `handwritten_tests.py` cannot tell if the text is true: the review does.

`handwritten_tests.py` does not run a program. A claim is proof only because `test` checks it.

## The output

The output follows `.toolchain/docs/shared.py.md`, *The report of a check*. In the lines:

- `<key>` is `no_reason` or `no_inputs`.
- `<rows>` is `<n> rows are written by hand with no reason` for `no_reason`, and `<n> rows are rules that do not claim their inputs` for `no_inputs`.
- `<more>` is `make the new rows rules` for `no_reason`, and `claim the inputs of the new rows` for `no_inputs`.
- `<files>` is the 5 files with the most of these rows, each with its count, the largest first.

| Fault | Line |
| --- | --- |
| A kind that is not in the list. | `<file>: the row <name> states the kind <kind>, and a kind is message, format, wire, code, whole` |
| A row of the kind `whole` with no `catches`, or with one that is no text. | `<file>: the row <name> has the kind whole and no catches: state the fault that it catches and no rule of a part can see` |
| A row with no reason, with no `[test] no_reason`. | `<file>: the row <name> is written by hand with no reason: make it a rule, or state its kind: message, format, wire, code, whole` |
| A rule with no claim of its inputs, with no `[test] no_inputs`. | `<file>: the row <name> is a rule that does not claim its inputs: write inputs = true in its claims` |
| A number that is no whole number of 1 or more. | `[test] <key> is <value>, and it is a whole number of 1 or more: at 0, remove the key` |
| A row of a case with `seeds` whose `line`, `has`, `matches` or `order` holds a number of seeds, as in `2 seeds, 0 fail`. `0 seeds` is no such number. | `<file>: the row <name> claims the number of its seeds, so --seeds cannot add seeds: write the number as [0-9]+ in matches` |
| More rows than the number. | `<rows>, and [test] <key> states <m>: <more>. The largest files: <files>` |
| Fewer rows than the number. | `<rows>, and [test] <key> states <m>: write <n>. The largest files: <files>` |
| No such row, and the number is still there. | `<rows>, and [test] <key> states <m>: remove the key` |
| A commit that raises a number. | `<commit>: [test] <key> goes from <n> to <m>, and it may only fall` |

## The range

With `--commits <range>`, `handwritten_tests.py` reads each merge, and each other commit that changes a file of these numbers.
These files are `.toolchain/project.toml` and the files of `.toolchain/config`. The file `settings.toml` of `.toolchain/tests`, the old place of the numbers of the toolchain, counts too.
A commit that has no `checks/project/handwritten_tests.py` has the tool at its old place, in `.toolchain/tools`.

It reads each text as TOML, so each form of a number counts, and a comment or a text does not.
A commit with a file that is no TOML counts with the numbers of its parents, because `check` cannot read such a file.
If the range starts directly after such a commit, a number that the first commit of the range raises can give no fault.
It compares each number in the commit with the smallest number in the parents of that commit. No key counts as 0. Thus a merge cannot bring a larger number back.

A commit can state any number that the `handwritten_tests.py` of each of its parents does not know. Thus the commit that brings `handwritten_tests.py` into a project also states the first numbers.
`commit_messages.py` stops on a range that git does not know, and on a machine with no git. `handwritten_tests.py` then reads no commit.

## Functions

| Function | Result |
| --- | --- |
| `names_seeds(given, claims)` | Tells if the text `given` holds `--seeds <count>`, and a claim names the seeds and this count. |
| `reason_of(case, row, rows)` | Gives the reason of a row: `RULE`, `SEEDED`, a kind, `BARE` or `None`. `SEEDED` is a rule with no claim of its inputs. `BARE` is `whole` with no `catches`. |
| `fixed_count(case, row)` | Tells if the row, or its case, claims a number of seeds in `line`, `has`, `matches` or `order`. `test --seeds` adds seeds, so such a row cannot hold then. |
| `largest(rows)` | Gives the `<files>` of the rows. |
| `number_faults(rows, key, stated)` | Gives the faults of the rows of 1 key, with its number or `None`. |
| `row_faults(found, stated)` | Gives the faults of all rows, with the table `[test]` of its settings. |
| `run_git(root, *words, given)` | Starts git with the arguments `words` in the project, and gives the bytes that it writes. `given` is its input. |
| `stated_in(text)` | Gives the numbers in `[test]` of a TOML text, or `None` for a text that is no TOML. |
| `texts_at(root, commits)` | Gives the text of each file that names a number, for each commit. It starts git 2 times for all commits. |
| `numbers_in(texts)` | Gives each number that the `handwritten_tests.py` in the texts of a commit knows: 0 with no key. It gives `None` if a text is no TOML. |
| `smallest(starts)` | Gives the smallest number of each key in the numbers of some commits. |
| `numbers_of(texts, parents, commit)` | Gives the numbers of a commit, or the smallest ones of its parents if a text of it is no TOML. |
| `raised(root, span)` | Gives the faults of the commits of a range. |
| `main()` | Writes the report. |
