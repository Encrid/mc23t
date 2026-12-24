# .toolchain/tests/cases/commits.toml

The group `commits` checks `.toolchain/tools/commits.py`.

The first case is a rule case and a table: `.toolchain/tests/data/commits/line_rule.py <root> <seeds>`. Each line of its input is a mode, and each row runs 1 mode.
For each seed, it makes 64 messages with xorshift: a type of `[commits] types`, `feature` or `Fix`; a scope `sum`, `a-b`, none, `a b` or `a(b`; a first word of `[commits] verbs`, `the` or `Correct`; up to `[commits] words` + 3 words; at times a character that is not ASCII, a line with no type, or a second line.
The rule: `faults` gives the faults of the stated form, in this order, and no other. A second line gives `the message has more than 1 line`. A first line that is not `type(scope): description`, with a scope of no spaces and no parentheses, gives `the line is not type(scope): description`; else a type that is not in `[commits] types` gives `the type <type> is not in the list`. A description of more words than `[commits] words` gives `the description has <n> words, and <words> is the most`. The first character that is not ASCII gives `the message has a character that is not ASCII: U+<hex>`. A first word that is not in `[commits] verbs` or `added_verbs` gives `the description starts with '<word>', which is not a verb of [commits] verbs`.
For each mode, it writes `seed <n>: the messages: <message> gives <faults>, not <faults>` for each fault. Then it checks 11 forced messages, 1 for each kind, and writes `the forced messages: <message> gives <faults>, not <faults>` for each fault.
Then it writes `the reach of <kind>: <n>`, the count of the generated messages of each kind, then `the forced messages: 11, <n> fail` and `the messages: <n> seeds, <n> fail`. A row claims 0 faults and a reach of 1 or more for each kind of its part. Thus a cut that the seeds do not reach fails its row too. It also writes the line `inputs:`.
The kinds: `valid`, `lines`, `form`, `type`, `words-limit` (the most words), `words-over-1` (1 word more), `ascii`, `verb`, `scope-space`, `scope-paren` and `scope-none`.
The input of each row is `kept`, and its false input is a mode that cuts 1 part of `commits.py`. The rule writes `the cut <mode> finds no text of commits.py to change` if `commits.py` no longer holds that part. Then the false row passes, and `test --break` names it.

| Mode of the false input | Cut |
| --- | --- |
| `no-lines` | No check of a second line. |
| `no-form` | The pattern of the line takes a line with no `type(scope): `. |
| `no-type` | No check of the type. |
| `scope-space` | The scope can hold spaces. |
| `no-scope` | The scope can be absent. |
| `no-words` | 1 more word than `[commits] words` passes. |
| `no-ascii` | No check of the characters. |
| `no-verb` | No check of the first word. |

## The pull requests

The second case is a rule case: `.toolchain/tests/data/commits/pull_rule.py <root> <seeds> <case>`. *The frame* of `.toolchain/tests/docs/citations.toml.md` gives what each run does.

A pull request has a title and a description. In 3 of 4, the program can break the title, the headings and the lines, and it notes each fault with its line. The title comes from the messages of the first case.
The headings can be complete, or 1 is absent, in a different order or there 2 times. A line is a plain line, a mark of attribution, or a text that is almost a mark.
A mark can have other capital letters, spaces and hyphens. It can come after a sign of markdown, a box, a number of a list or a tag.
The lines end with LF, with CR LF or with a lone CR.

The rule: `commits.py --event` writes exactly these faults, in the order title, headings and lines. It names a wrong order only if the title and the headings have no other fault.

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

The third case is a rule case too: `.toolchain/tests/data/commits/range_rule.py <root> <seeds> <case>`.

The program writes the objects and the references of a repository itself, so it knows the hash of each commit with no call of git. A repository has the 2 stated branches, with merges between them, and the branch that git has now.
Each stated branch has a reference on the server, a local one, both or none. The one of the server can be behind the local one.
The first 8 projects have a stated form: a project in the repository of another project, no commit, no git, no reference, 3 forms of the branches, and a stated range.

The rule: `commits.py` checks the commits that neither stated branch has, or the last commit if there is none. With `--commits`, it checks the stated range. It names each fault with the first 7 characters of the hash, the newest commit first.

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
| `not-in-check` | `check` does not run `commits.py`. |

## The refusals

2 of the cases of a refusal run `.toolchain/tests/data/commits/commit.py`, which makes a git repository with some commits, then runs `commits.py` on it.

```sh
python .toolchain/tests/data/commits/commit.py <folder> <message> ... -- <command> ...
```

`commit.py` makes a git repository in `<folder>`, with one empty commit for each message, in the order of the messages.
With no message, the repository has no commit.
Then it runs the command, and ends with its exit status.

The cases of a pull request run `commits.py --event` on a file of `.toolchain/tests/data/commits`:

| File | Pull request |
| --- | --- |
| `good.json` | The title `fix(sum): correct the sum`, and the 3 headings in order, with the line ends of Windows. |

The cases of the lines of attribution run `.toolchain/tests/data/commits/bodied.py <root> <case> <more> [<setting>]`.
It writes an event with the body of `good.json` and the text `<more>` from line 12, where `<CR>` is a lone CR. Then it runs `commits.py --event` on it.
With `<setting>`, it copies the tools and `toolchain.toml` into `<case>/tools`, and the setting replaces the line of its key. Then the copy runs.

The cases of a machine with no git run `.toolchain/tests/data/commits/gitless.py <root> <case> <mode> [<argument> ...]`.
It makes a repository with 1 good commit in the folder of the case, and runs `commits.py` on it with the arguments.
With the mode `nogit`, `PATH` is the folder of the case, which holds no `git`. With the mode `git`, `PATH` stays.
If the folder `repo` of the case exists, it stops: `gitless.py: <case>/repo exists: give an empty folder`.

The commits do not use the configuration of git of the machine: `GIT_CONFIG_GLOBAL` names a file that is not there, and `GIT_CONFIG_NOSYSTEM` is set.
The cases of `--hook` and `--message` set the same 2 variables in `env`. Their true runs stop before any call of git.
Their false variants read a message, so `commits.py` reads `core.commentChar` and `commit.cleanup` there.
The author of the commits is `c23`, with the address `c23@example.com`.

| Case | Claim | False variant |
| --- | --- | --- |
| a range that git does not know | With `--commits nowhere`, `commits.py` stops: `git log nowhere:`. | `--commits HEAD`. |
| a setting attribution as [commits] an empty list | `attribution = []`: `[commits] attribution is an empty list: name at least 1 text`. | `attribution = ["Generated with ["]`. |
| a setting attribution as [commits] a text | `attribution = "Co-Authored-By"`, a text that is not empty: `[commits] attribution is not a list of texts`. | `attribution = ["Generated with ["]`. |
| a setting attribution as [commits] a list with an empty text | `attribution = [""]`: `[commits] attribution has a value that is not a text, or a text that is empty`. | `attribution = ["Generated with ["]`. |
| a setting attribution as [commits] a number | `attribution = 5`: `[commits] attribution is not a list of texts`. | `attribution = ["Generated with ["]`. |
| a setting attribution_anywhere as [commits] a list with a text of only a hyphen | `attribution_anywhere = ["-"]`: the text has no character after `flat`, so `commits.py` stops. | `attribution_anywhere = ["noreply@anthropic.com"]`. |
| commits.py --hook with --message is refused | `--hook {case}/none --message {case}/none`: `commits.py` stops before it reads a file: `commits.py: --hook <file> is the run of the hook commit-msg, and takes no --commits, --event or --message`. | `--hook` alone on `good.json`: `commits.py` reads it as a message, and finds faults of the message. |
| commits.py --hook with an empty file is refused | `--hook ""`: `commits.py: --hook names no file of a commit message: ''`, and no line `Traceback`. | `--hook` on `good.json`: faults of the message, not the refusal. |
| commits.py --hook with no file is refused | `--hook {case}/none`: the same refusal with the path. | `--hook` on `good.json`. |
| commits.py --message with no file is refused | `--message {case}/none`: the same refusal for `--message`. | `--message` on `good.json`. |
| commits.py --message with no file shows the path as given | `--message {case}\x'y`: the path in the line has 1 backslash and the quote, as given. | `--message` on `good.json`. |
| commits.py --commits on a machine with no git stops before it runs git | `gitless.py nogit --commits HEAD`: a repository of the case with 1 good commit, and `PATH` set to the folder of the case, which holds no `git`: `commits.py: no program git`, and no line `Traceback`. | `gitless.py git`: git is on the path, and `commits.py` checks `HEAD` of that repository. |
