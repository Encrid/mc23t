# tests/cases/commits.toml

The group `commits` checks `checks/project/commit_messages.py`.

The first case is a rule case and a table: `tests/data/commits/line_rule.py <root> <seeds>`. Each line of its input is a mode, and each row runs 1 mode.
For each seed, it makes 64 messages with xorshift: a type of `[commit_messages] types`, `feature` or `Fix`; a scope `sum`, `a-b`, none, `a b` or `a(b`; a first word of `[commit_messages] verbs`, `the` or `Correct`; up to `[commit_messages] words` + 3 words; at times a character that is not ASCII, a line with no type, or a second line.
The rule: `faults` gives the faults of the stated form, in this order, and no other. A second line gives `the message has more than 1 line`. A first line that is not `type(scope): description`, with a scope of no spaces and no parentheses, gives `the line is not type(scope): description`; else a type that is not in `[commit_messages] types` gives `the type <type> is not in the list`. A description of more words than `[commit_messages] words` gives `the description has <n> words, and <words> is the most`. The first character that is not ASCII gives `the message has a character that is not ASCII: U+<hex>`. A first word that is not in `[commit_messages] verbs` or `added_verbs` gives `the description starts with '<word>', which is not a verb of [commit_messages] verbs`.
For each mode, it writes `seed <n>: the messages: <message> gives <faults>, not <faults>` for each fault. Then it checks 11 forced messages, 1 for each kind, and writes `the forced messages: <message> gives <faults>, not <faults>` for each fault.
Then it writes `the reach of <kind>: <n>`, the count of the generated messages of each kind, then `the forced messages: 11, <n> fail` and `the messages: <n> seeds, <n> fail`. A row claims 0 faults and a reach of 1 or more for each kind of its part. Thus a cut that the seeds do not reach fails its row too. It also writes the line `inputs:`.
The kinds: `valid`, `lines`, `form`, `type`, `words-limit` (the most words), `words-over-1` (1 word more), `ascii`, `verb`, `scope-space`, `scope-paren` and `scope-none`.
The input of each row is `kept`, and its false input is a mode that cuts 1 part of `commit_messages.py`. The rule writes `the cut <mode> finds no text of commit_messages.py to change` if `commit_messages.py` no longer holds that part. Then the false row passes, and `test --break` names it.

| Mode of the false input | Cut |
| --- | --- |
| `no-lines` | No check of a second line. |
| `no-form` | The pattern of the line takes a line with no `type(scope): `. |
| `no-type` | No check of the type. |
| `scope-space` | The scope can hold spaces. |
| `no-scope` | The scope can be absent. |
| `no-words` | 1 more word than `[commit_messages] words` passes. |
| `no-ascii` | No check of the characters. |
| `no-verb` | No check of the first word. |

## The pull requests

The second case is a rule case: `tests/data/commits/pull_rule.py <root> <seeds> <case>`. *The frame* of `tests/docs/citations.toml.md` gives what each run does.

A pull request has a title and a description. In 3 of 4, the program can break the title, the headings and the lines, and it notes each fault with its line. The title comes from the messages of the first case.
The headings can be complete, or 1 is absent, in a different order or there 2 times. A line is a plain line, a mark of attribution, or a text that is almost a mark.
A mark can have other capital letters, spaces and hyphens. It can come after a sign of markdown, a box, a number of a list or a tag.
The lines end with LF, with CR LF or with a lone CR.

The rule: `commit_messages.py --event` writes exactly these faults, in the order title, headings and lines. It names a wrong order only if the title and the headings have no other fault.

| Mode of the false input | Cut |
| --- | --- |
| `any-title` | No check of the title. |
| `any-heading` | A heading can be absent. |
| `any-order` | Each order is accepted. |
| `own-headings` | Only the 3 headings can be there. |
| `any-sign` | No check of the characters. |
| `each-sign` | Each of these characters gives a fault. |
| `any-line` | No check of the lines of attribution. |
| `each-mark` | Each mark gives a fault. |
| `from-0` | The first line is line 0. |
| `lone-return` | A lone CR is a character of its line. |
| `one-case` | Only the case of the setting counts. |
| `one-spelling` | The spaces and hyphens of the setting count. |
| `longer-word` | A word can go on after the mark. |
| `each-place` | A mark counts anywhere. |
| `only-start` | An address counts only at the start. |
| `no-bar` | The sign of a table is a character of the line. |
| `no-hash` | The sign of a heading is a character of the line. |
| `no-signs` | Only spaces can come before a mark. |
| `no-box` | No box can come before a mark. |
| `no-tag` | No tag can come before a mark. |
| `plain-tag` | A tag ends at the first `>`. |
| `no-number` | No number can come before a mark. |

## The repositories

The third case is a rule case too: `tests/data/commits/range_rule.py <root> <seeds> <case>`.

The program writes the objects and the references of a repository itself, so it knows the hash of each commit with no call of git. A repository has the 2 stated branches, with merges between them, and the branch that git has now.
Each stated branch has a reference on the server, a local one, both or none. The one of the server can be behind the local one.
The first 8 projects have a stated form: a project in the repository of another project, no commit, no git, no reference, 3 forms of the branches, and a stated range.

The rule: `commit_messages.py` checks the commits that neither stated branch has, or the last commit if there is none. With `--commits`, it checks the stated range. It names each fault with the first 7 characters of the hash, the newest commit first.

| Mode of the false input | Cut |
| --- | --- |
| `only-last` | Only the last commit is checked. |
| `no-last` | Such a branch checks no commit. |
| `each-commit` | With no reference, each commit is checked. |
| `no-release` | The release branch is not read. |
| `no-work` | The work branch is not read. |
| `local-first` | The local reference comes first. |
| `no-local` | Only the reference of the server is read. |
| `no-range` | `--commits` changes nothing. |
| `subject` | `git log` gives only the subject. |
| `latin` | The output of git is read as Latin-1. |
| `no-first-commit` | The first commit must be there. |
| `outer-repository` | The repository around the project is read. |
| `no-program` | git must be there. |
| `not-in-check` | `check` does not run `commit_messages.py`. |

## The refusals

`refusals.toml.md` describes the program of this table. The cases of git use an empty repository that the program writes, and `PATH` is empty for the machine with no git.
`tests/data/commits/good.json` is the event of a pull request with no fault. The cases of a setting write such an event themselves.

| Case | Claim | False variant |
| --- | --- | --- |
| a range that git does not know | With `--commits nowhere`, `commit_messages.py` stops: `git log nowhere:`. | No `--commits`. |
| a setting attribution as [commit_messages] an empty list | `attribution = []`: `[commit_messages] attribution is an empty list: name at least 1 text`. | `attribution = ["Generated with ["]`. |
| a setting attribution as [commit_messages] a text | `attribution = "Co-Authored-By"`, a text that is not empty: `[commit_messages] attribution is not a list of texts`. | `attribution = ["Generated with ["]`. |
| a setting attribution as [commit_messages] a list with an empty text | `attribution = [""]`: `[commit_messages] attribution has a value that is not a text, or a text that is empty`. | `attribution = ["Generated with ["]`. |
| a setting attribution as [commit_messages] a number | `attribution = 5`: `[commit_messages] attribution is not a list of texts`. | `attribution = ["Generated with ["]`. |
| a setting attribution_anywhere as [commit_messages] a list with a text of only a hyphen | `attribution_anywhere = ["-"]`: the text has no character after `flat`, so `commit_messages.py` stops. | `attribution_anywhere = ["Generated with ["]`. |
| commit_messages.py --hook with --message is refused | `--hook gone/none --message gone/none`: `commit_messages.py` stops before it reads a file: `commit_messages.py: --hook <file> is the run of the hook commit-msg, and takes no --commits, --event or --message`. | `--hook` alone on `good.json`: `commit_messages.py` reads it as a message, and finds faults of the message. |
| commit_messages.py --hook with an empty file is refused | `--hook ""`: `commit_messages.py: --hook names no file of a commit message: ''`. | `--hook` on `good.json`: faults of the message, not the refusal. |
| commit_messages.py --hook with no file is refused | `--hook gone/none`: the same refusal with the path. | `--hook` on `good.json`. |
| commit_messages.py --message with no file is refused | `--message gone/none`: the same refusal for `--message`. | `--message` on `good.json`. |
| commit_messages.py --message with no file shows the path as given | `--message gone\x'y`: the path in the line has 1 backslash and the quote, as given. | `--message` on `good.json`. |
| commit_messages.py --commits on a machine with no git stops before it runs git | `--commits HEAD`, and `PATH` is empty: `commit_messages.py: no program git`. | No `--commits`: git is not needed. |
