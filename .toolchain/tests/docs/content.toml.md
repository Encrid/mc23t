# .toolchain/tests/cases/content.toml

The group `content` checks `.toolchain/tools/content.py`.
The first 2 cases run `content.py` as a command on `{case}`. The last 2 cases are rule cases and tables: `.toolchain/tests/data/content/rules.py <root> <seeds> <case>`.

## The commands

Each command case runs `content.py` on `{case}`. `files` writes the files of the case, and `folders` copies the other files.
The false variant of a case changes the file that has the fault.

| File | Content |
| --- | --- |
| `.toolchain/project.toml` in `.toolchain/tests/data/content` | An empty table `[project]`. |
| `.toolchain/project.toml` in `.toolchain/tests/data/content/refuse` | The source `gaps`, fetched into `{case}/build/third_party/gaps`, and a `[check] refuse` that names `{gaps}/gaps.txt`. |

The project `clean` has five files with no fault:

- `.toolchain/project.toml`,
- the `project.py` of this project, which starts with the legal notice,
- `a.toml`, and `ci.yml` in `.github/workflows`, which each have a `#` in a string,
- the document `a.md` in `docs`.

| Case | Claim | False variant |
| --- | --- | --- |
| files with no fault | `content.py` checks `clean`, writes `no fault in 5 files`, and ends with 0. | `a.toml` has a comment. |
| a call that [check] refuse names | `gaps.txt` names `wgpuInstanceWaitAny` and `wgpuBufferGetMapState`, with an empty line between them. `src/a.c` and `include/a.h` call them: `src/a.c:3: 'wgpuInstanceWaitAny' is refused by {gaps}/gaps.txt`, and the same for the header. The empty line names nothing. | The calls are `wgpuInstanceWaitAnyLater` and `my_wgpuBufferGetMapState`, which are different names. |

## The rules

```sh
python .toolchain/tests/data/content/rules.py <root> <seeds> <case>
```

Each line of the input is a class, then a space and a mode for the false input. Each row runs 1 class.
All rows of a table run in 1 process. `rules.py` loads the tools of `<root>` with the cut of the mode applied to 1 file in memory, and loads them again only when the cut changes.
If that file no longer holds the text of the cut, it writes `the cut <mode> finds no text of <file> to change`. Then the false row passes, and `test --break` names it.
`rules.py` makes the projects of a class 1 time in each process, and computes a class 1 time for each cut. Thus the rows with the input of 1 class share 1 run.
For each seed, a class makes its inputs with xorshift, and compares the result of `content.py` with a model of the rule.
It writes `seed <n>: <rule>: <fault>` for each fault of a generated input, and `the forced <class>: <fault>` for each fault of a forced input.
Then it writes `the reach of <kind>: <n>` for each kind (the count of the inputs that hold the kind), `the forced <class>: <n> faults` for a class with forced inputs, and `the <class>: <n> seeds, <n> fail`. It also writes the line `inputs:`.
A row claims 0 faults, and a reach of 1 or more for each kind of its class.

| Class | Inputs | Rule | Kinds |
| --- | --- | --- | --- |
| `ascii` | 8 texts of 1 to 6 lines for each seed, with lines of ASCII and of UTF-8 or other bytes, given to `faults` with `unicode` true or false. | With `unicode` false, each line with a byte from 0x80 gives `a character that is not ASCII`. With `unicode` true, no line does. | `wide`, `clean`, `unicode` |
| `notice` | 10 Python or Zig files for each seed: a good notice, 2 holders, a range of years, the line ends of Windows, another holder, no notice, a year of 2 digits, a first empty line, no space after the mark, and a notice with no last line end. 5 forced files. | A file that does not start with 1 or more lines `<mark> SPDX-FileCopyrightText: <year> <holder>`, where the year is 4 digits or 2 such years with `-`, then `<mark>` and `<mark> SPDX-License-Identifier: AGPL-3.0-only`, each with its line end, gives `1: the file does not start with the legal notice`. The mark is `#` for Python and `//` for Zig. The line ends of Windows count as line ends. | `good`, `two`, `range`, `crlf`, `other`, `none`, `year`, `blank`, `space`, `end`, `python`, `zig` |
| `python` | 8 files for each seed, of the notice and 2 to 7 blocks: code, a comment, a `#` in a string, string statements, functions and classes, the same function in each branch of an `if`, and the same function 2 times in an `else` or a `finally`. | `python` gives `a comment` for each comment after the notice, `a string statement` for each, and `the <function or class> <name> is defined again, first at line <n>` for a name defined 2 times in 1 block. | `clean`, `comment`, `hash`, `string`, `doc`, `function`, `class`, `again`, `branches`, `orelse`, `finally` |
| `markup` | 12 files for each seed: TOML, YAML, documents and text, of 1 to 5 lines. The lines of TOML and YAML have comments, `#` in strings of 1 and 3 quotes, and escaped quotes. The lines of a document have `<!--` or not. | Each `#` of a TOML or YAML file outside a string gives `a comment` on its line. Each line of a document with `<!--` gives `a comment`. A text file gives none. | `toml-comment`, `toml-clean`, `yml-comment`, `yml-clean`, `md-comment`, `txt-clean`, `escaped`, `triple` |
| `retired` | 8 texts for each seed, of the words `utilise` and `whilst` in many cases, in longer words, and next to `.`, `(` and `_`. The retired words are `utilise`, with the new word `use`, and `whilst`, with none. | Each whole word that is a retired word in any case gives `'<word>' is retired: write '<new>'`, or `'<word>' is retired` with no new word. | `retired`, `clean`, `new`, `bare`, `inside`, `case` |
| `calls` | 8 texts for each seed of calls of `wgpuA` and `b`, with spaces before the bracket, in longer names, after `.`, and with no bracket. | Each refused name that no letter, digit or `_` comes before, with 0 or more spaces and then `(`, gives `'<name>' is refused by <list>`. | `refused`, `clean`, `spaced`, `prefixed` |
| `project` | 4 projects for each seed, and 6 forced projects. Each has `docs/a.md` with or without `utilise` and a character that is not ASCII, at times `[check] unicode = ["docs/*.md"]`, at times `[check] ignore = ["vendor"]`, a case file of `tests/cases` or `checks` that is TOML or not, or `[test] cases = "../elsewhere"`, and the source `gaps` of `[check] refuse`, fetched with its list, not fetched, or with no list, or no `[check] refuse`. Each also has `.toolchain/docs/b.md` with `utilise`, `tests/c.md` and `vendor/d.md` with `utilise` and a character that is not ASCII, and `src/a.c` with 2 calls. | A source that is not fetched stops with `gaps is not fetched as project.toml states: run fetch`. A list that is not there stops with `[check] refuse: <path> is not there`. A folder of cases outside the project stops with `[test] cases names ../elsewhere, which is outside the project`. Else `content.py` gives the retired word of `docs/a.md` and not of the toolchain, the faults of `vendor/d.md` unless `[check] ignore` names `vendor`, no fault of `tests`, the character that is not ASCII unless `[check] unicode` names the file, each call of a name of the list, and `<case file>:3: the case file is not TOML: <error>`. It counts each file that it reads, and the case files 1 more time. | `retired`, `wide`, `unicode`, `bad-case`, `cases-tests`, `cases-checks`, `outside`, `refuse-ok`, `refuse-none`, `refuse-unfetched`, `refuse-nolist`, `more` (the list names the second call), `ignore` |

`project` runs `main` of `content.py` with stand-ins of `repository` of `shared.py`, so `ours` walks the folder as with no git, of `macos_sdk`, so it runs no `xcrun` or `ver`, and of `report`, which keeps the lines and the count.

| Mode of the false input | Cut |
| --- | --- |
| `no-ascii` | No fault for a character that is not ASCII. |
| `no-unicode-flag` | `unicode` does not stop the check of ASCII. |
| `no-notice` | No fault for a Python file with no notice. |
| `no-zig` | No fault for a Zig file with no notice. |
| `no-crlf` | The line ends of Windows stay. |
| `one-holder` | The notice has 1 holder only. |
| `fixed-holder` | The holder of the notice is `Enkrid` only. |
| `no-comment` | No fault for a comment in a Python file. |
| `no-string` | No fault for a string statement. |
| `no-again` | No fault for a name defined again. |
| `no-orelse` | No check of the blocks `else`. |
| `no-finally` | No check of the blocks `finally`. |
| `shared-first` | The blocks of 1 statement share their names, so a function in each branch of an `if` is a fault. |
| `no-markup` | No fault for a comment in TOML or YAML. |
| `loose-quotes` | A string of TOML ends at the first quote, also an escaped quote. |
| `no-triple` | No strings of 3 double quotes. |
| `no-md` | No fault for a comment in a document. |
| `no-yml` | No check of YAML. |
| `no-bound` | A retired word in a longer word is a fault. |
| `case-only` | Only the case of the table is a retired word. |
| `no-new-text` | A retired word with no new word gives the text of a new word. |
| `no-lookbehind` | A refused name in a longer name is a call. |
| `no-space` | A refused name with spaces before its bracket is no call. |
| `no-worded` | The files of the toolchain are checked for retired words. |
| `no-unicode` | `[check] unicode` names no file. |
| `no-cases` | No check of the case files. |
| `no-outside` | No check of a folder of cases outside the project. |
| `no-list-check` | No check that the list of `[check] refuse` is there. |
| `no-blank` | An empty line of the list names a call. |
| `no-ignore` | `[check] ignore` names no folder. |
| `no-tests` | The files in `tests` are read for each rule. |
| `unworded-tests` | The files in `tests` are not read for the retired words. |
| `no-fetched` | `sources` of `fetch.py` does not stop for a source that is not fetched. |

## The refusals

`refusals.toml.md` describes the program of this table.

| Case | Claim | False variant |
| --- | --- | --- |
| a list of refused names on a machine of no target | `[check] refuse` names a file, and its path can hold the target. The tool asks for `--target`. | The machine runs a target. |
