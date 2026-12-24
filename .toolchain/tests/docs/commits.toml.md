# .toolchain/tests/cases/commits.toml

The group `commits` checks `.toolchain/tools/commits.py`.

The first case is a rule case and a table: `.toolchain/tests/data/commits/rules.py <root> <seeds>`. Each line of its input is a mode, and each row runs 1 mode.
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

The second case is a table too: `.toolchain/tests/data/commits/through.py <root> <case>`. It makes a repository with 1 commit, whose message is `fix(sum): correct the sum` with U+2019 and `s part`, then an empty line and `The body.`.
For each line of its input, it runs `commits.py` on that repository with the mode of the line, and writes its output and `status <n>`. Thus the message goes through `git log`, and not only through `faults`.

| Mode of the false input | Cut |
| --- | --- |
| `no-body` | `git log` gives `%s`, the subject, not `%B`, the whole message. |
| `no-utf8` | `commits.py` reads the output of `git log` as Latin-1, not UTF-8. A plain removal of `encoding` changes nothing on a machine whose locale is UTF-8, so the cut names a wrong encoding. |

The cases of a repository run `.toolchain/tests/data/commits/commit.py`, which makes a git repository with some commits, then runs `commits.py` on it.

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
| `title.json` | The title `Correct the sum`. |
| `missing.json` | No heading `Cases`. |
| `order.json` | The heading `Reason` before `Change`. |
| `wide.json` | The body of `good.json`, with the character U+2019 on line 3. The file holds it as the escape of JSON, so the file is ASCII. |
| `footer.json` | The body of `good.json`, then the lines of attribution `Generated with [Claude Code](...)` and `https://claude.ai/code/session_0`. |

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
| a range of commits | The messages are `Correct the sum`, then `fix(sum): correct the sum`. With `--commits HEAD`, `commits.py` writes `the line is not type(scope): description`. | No `--commits`. Thus `commits.py` checks the last commit only. |
| a range that git does not know | With `--commits nowhere`, `commits.py` stops: `git log nowhere:`. | `--commits HEAD`. |
| a folder with no repository | `commits.py` runs on `{case}/plain`, a folder with no repository of its own. It writes `no fault in 0 commits`. | `commits.py` runs on a repository with the commit `fix(sum): correct the sum`. |
| a repository with no commit | `commit.py` gets no message. `commits.py` writes `no fault in 0 commits`. | `commit.py` gets the message `fix(sum): correct the sum`. |
| a branch from dev, with a bad commit before its last one | `commit.py` makes `fix(sum): start the sum` on `dev`, then the branch `topic` with `Correct the sum` and `fix(sum): correct the sum`. `commits.py` checks the 2 commits of the branch, and writes `the line is not type(scope): description` and `faults: 1`. | All 3 commits are on `dev`. Thus `commits.py` checks only the last commit. |
| a pull request with the title and the headings of the guide | `good.json`: `no fault in 1 pull request`. | `title.json`. |
| a pull request with a title of a different form | `title.json`: `the title: the line is not type(scope): description`. | `good.json`. |
| a pull request with no heading Cases | `missing.json`: `the description has no heading ## Cases`. | `good.json`. |
| a pull request with the headings in a different order | `order.json`: the fault of the order. | `good.json`. |
| a branch from main checks only its own commits | `main` holds a merge from `dev` with the line `Merge branch dev into main`. A branch from `main` with 1 good commit: `no fault in 1 commits`. | `--commits dev..HEAD`, the range of v0.1.1, also reads the merge of `main`: a fault. |
| a branch from main faults its own bad commit | The same `main`. The branch has `Correct the sum`, then a good commit: `faults: 1`. | 2 good commits: no fault. |
| a branch from the work branch checks only its own commits | The same `main`. A branch from `dev` with 1 good commit: `no fault in 1 commits`. | Its commit is `Correct the sum`: a fault. |
| a pull request with a character that is not ASCII in its description | `wide.json`: `the description line 3 has a character that is not ASCII: U+2019`. | `good.json`. |
| a pull request with lines of attribution in its description | `footer.json`: line 13 for `Generated with [`, and line 15 for `claude.ai/code/`, 2 faults. | `good.json`. |
| a trailer Co-Authored-By in the description, with other spaces and hyphens | `Co-authored-by : A <a@example.com>`: line 12, `Co-Authored-By`. | `Co-authors were not asked.` |
| a line Claude-Session in the description | `Claude-Session: https://example.com/1`: line 12. | `The Claude session was short.`, in the middle of a sentence. |
| a line of attribution in another case, after the marks of markdown | `> generated WITH [the tool](...)`: line 12, `Generated with [`. | `> generated with zig`, with no `[`. |
| a line with 2 marks of attribution gives 1 fault | `Co-Authored-By: A <noreply@anthropic.com>`: 1 fault, for `Co-Authored-By`. | `Reviewed by A.` |
| an address of attribution anywhere in a line | `Thanks to A <noreply@anthropic.com>.`: line 12, `noreply@anthropic.com`. | `Thanks to A <a@example.com>.` |
| a text of attribution in the middle of a sentence passes | A sentence that names `Co-Authored-By` and `Generated with [`: `no fault in 1 pull request`. | `Co-Authored-By: A` at the start of the line. |
| a lone carriage return ends a line of the description | `x<CR>Generated with [...]`: the line of attribution is line 13. | `x<CR>y`: no fault. |
| a setting attribution as [commits] an empty list | `attribution = []`: `[commits] attribution is an empty list: name at least 1 text`. | `attribution = ["Generated with ["]`. |
| a setting attribution as [commits] a text | `attribution = "Co-Authored-By"`, a text that is not empty: `[commits] attribution is not a list of texts`. | `attribution = ["Generated with ["]`. |
| a setting attribution as [commits] a list with an empty text | `attribution = [""]`: `[commits] attribution has a value that is not a text, or a text that is empty`. | `attribution = ["Generated with ["]`. |
| a setting attribution as [commits] a number | `attribution = 5`: `[commits] attribution is not a list of texts`. | `attribution = ["Generated with ["]`. |
| a setting attribution_anywhere as [commits] a list with a text of only a hyphen | `attribution_anywhere = ["-"]`: the text has no character after `flat`, so `commits.py` stops. | `attribution_anywhere = ["noreply@anthropic.com"]`. |
| a word that goes on after a text of attribution passes | `Claude sessions end after 1 hour.`: the `s` after `Claude session` ends no match, so no fault. | `Claude-Session: 1`. |
| a longer word that starts with a text of attribution passes | `Co-Authored-Bytes are counted.`: no fault. | `Co-Authored-By: A`. |
| a line of attribution after the box of a task | `- [ ] Co-Authored-By: A`: line 12, `Co-Authored-By`. | `- [ ] Review the change.` |
| a line of attribution in a cell of a table | `\| Co-Authored-By \| A \|`: line 12, `Co-Authored-By`. | `\| Reviewed by \| A \|` |
| a line of attribution after a tag of HTML | `<sub>Generated with [the tool](...)</sub>`: line 12, `Generated with [`. | `<sub>Generated with zig</sub>`, with no `[`. |
| a line of attribution after a tag of HTML with < and > in values in quotes | `<span data-x="a<b" title='x>y'>Co-Authored-By: A`: line 12, `Co-Authored-By`. The tag ends at the `>` out of the quotes. | `<span data-x="a<b" title='x>y'>Reviewed by A` |
| a line of attribution after the checked box of a task | `- [x] Co-Authored-By: A`: line 12, `Co-Authored-By`. | `- [x] Review the change.` |
| a line Generated with Claude with no bracket | `Generated with Claude Code (...)`: line 12, `Generated with Claude`. | `Generated with zig`. |
| the link of the tool anywhere in a line | `See claude.com/claude-code for it.`: line 12. | `See example.com for it.` |
| a trailer after a mark + of a list | `+ Co-Authored-By: A`: line 12. | `+ Reviewed by A`. |
| a trailer after the mark of an ordered list | `2) Claude-Session: 1`: line 12. | `2) Reviewed in 1 session`. |
| commits.py --hook with --message is refused | `--hook {case}/none --message {case}/none`: `commits.py` stops before it reads a file: `commits.py: --hook <file> is the run of the hook commit-msg, and takes no --commits, --event or --message`. | `--hook` alone on `good.json`: `commits.py` reads it as a message, and finds faults of the message. |
| commits.py --hook with an empty file is refused | `--hook ""`: `commits.py: --hook names no file of a commit message: ''`, and no line `Traceback`. | `--hook` on `good.json`: faults of the message, not the refusal. |
| commits.py --hook with no file is refused | `--hook {case}/none`: the same refusal with the path. | `--hook` on `good.json`. |
| commits.py --message with no file is refused | `--message {case}/none`: the same refusal for `--message`. | `--message` on `good.json`. |
| commits.py --message with no file shows the path as given | `--message {case}\x'y`: the path in the line has 1 backslash and the quote, as given. | `--message` on `good.json`. |
| commits.py --commits on a machine with no git stops before it runs git | `gitless.py nogit --commits HEAD`: a repository of the case with 1 good commit, and `PATH` set to the folder of the case, which holds no `git`: `commits.py: no program git`, and no line `Traceback`. | `gitless.py git`: git is on the path, and `commits.py` checks `HEAD` of that repository. |
| commits.py on a machine with no git has no commit to check, and passes | `gitless.py nogit`, with no `--commits`: `no fault in 0 commits`, and no line `Traceback`. | `gitless.py git`: `commits.py` checks the 1 commit of that repository. |
