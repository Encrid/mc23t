# checks/project/commit_messages.py

`commit_messages.py` checks the messages of the commits, as `docs/contributing/commits.md` tells.

```sh
python project.py commit_messages [--root <folder>] [--commits <range>]
python project.py commit_messages [--root <folder>] --event <file>
python project.py commit_messages [--root <folder>] --message <file>
python project.py commit_messages [--root <folder>] --hook <file>
```

With `--commits <range>`, `commit_messages.py` checks each commit that `git log <range>` gives, also each merge commit.
The workflow `ci` gives the range of the pull request.

With `--event <file>`, `commit_messages.py` checks the pull request of the event of GitHub in `<file>`, as *The pull request* tells.

With `--message <file>` or `--hook <file>`, `commit_messages.py` checks the message in `<file>`, before git makes the commit.
The hook `commit-msg` of `fetch` gives `--hook`: `.toolchain/docs/fetch.py.md`, *The hook*.
`message_of` reads the text that git records, as *The message of the hook* tells. The faults have no name of a commit.

Without `--commits`, `commit_messages.py` checks the commits of the branch, when `shared.repository` gives true and the repository has a commit.
These are the commits of `git log HEAD --not <work> <release>`: the commits that neither `[branches] work` nor `[branches] release` holds, `dev` and `main` by default: `.toolchain/docs/toolchain.toml.md`, *[branches]*.
`branch_refs` takes `origin/<branch>` first, else the local branch.
So a branch made from `main` checks only its own commits, and not the merges that only `main` holds.

If git knows neither branch, or each commit is on one of them, `commit_messages.py` checks only the last commit, `HEAD`. Thus a commit on `dev` checks only itself.

With no repository, or a repository with no commit, it has no commit to check, and it passes. Thus a copy of the project without git passes.
On a machine with no program `git`, it has no repository, so it passes too. With `--commits`, it stops before it runs git: `no program git`. With `--event`, it needs no git.

## The checks

1. The message has 1 line. Thus it has no body, no trailer and no footer.
2. The line is `<type>(<scope>): <description>`. The scope has no space and no parenthesis.
3. The type is one of `[commit_messages] types` of `toolchain.toml`.
4. The description has at most `[commit_messages] words` words. Each group of characters between 2 spaces counts.
5. The first word of the description is in `[commit_messages] verbs` of `toolchain.toml`, or in `[commit_messages] added_verbs` of the project. Thus the description starts with a verb in its base form, as a command does.
6. The message is ASCII. The first character that is not ASCII gives `the message has a character that is not ASCII: U+<code>`.

The list holds the verbs of a change. A project adds its own verbs with `[commit_messages] added_verbs`.
`commit_messages.py` does not check the rest of the description. The reviewer of the pull request checks that it is a command of STE.

## The message of the hook

`message_of` reads the file as git records the message:

1. It decodes the bytes with `i18n.commitEncoding`, `utf-8` by default. A byte that does not decode becomes a replacement character, so the hook shows no traceback.
2. The comment character is `core.commentChar`, `#` by default.
   With `auto`, it is the first character of `#;@!$%^&|:` that the message uses as git does.
   Such a character starts the line of the scissors, or it is a line of its own.
3. It removes the line of the scissors, `<char> ------------------------ >8 ------------------------`, and each line after it, as `git commit -v` does.
4. It removes each line that starts with the comment character.

git removes these lines only when it cleans the message as `strip`. `commit.cleanup` sets the mode:

- `strip`: git removes them in each commit, so the hook takes them.
- `verbatim`, `whitespace` or `scissors`: git keeps them, so a comment line with a word is a fault: `a line that starts with # may be kept by git: remove it`.
  With `scissors`, git keeps only the lines before the line of the scissors.
- No value: git strips when it edits the message, and keeps the lines of `-m`, `-F` and `--no-edit`.

With no value, the hook reads `GIT_EDITOR`. The hook of `fetch` gives `--hook <file>`, so `commit_messages.py` knows that git runs it.
git gives the hook `GIT_EDITOR` with the value `:` when it does not edit the message, also when the user exported another `GIT_EDITOR`.
With another value, or with no `GIT_EDITOR`, git edits the message, and the hook takes the lines.
git leaves `GIT_EDITOR` unset when the editor comes from `core.editor`, `VISUAL`, `EDITOR` or its default.

With `:`, the hook takes the comment lines only when a cherry-pick or a revert waits for its commit: `--continue --no-edit` strips its lines `# Conflicts:`.
Else the comment line with a word is a fault, as with `-m`. `commit --no-edit` after a merge keeps the lines, so the hook refuses them.

In a run of `--message`, as by hand, a line that holds only the comment character shows the editor.
`--hook` takes no `--commits`, `--event` or `--message`: `commit_messages.py: --hook <file> is the run of the hook commit-msg, and takes no --commits, --event or --message`.
A `--hook` or `--message` that is empty or names no file stops: `commit_messages.py: --hook names no file of a commit message: '<path>'`.

The hook cannot see 2 things, so CI checks the message in these cases:

- a flag `--cleanup` of the command line, because the hook reads only the configuration of git;
- any commit that does not edit the message while `CHERRY_PICK_HEAD` or `REVERT_HEAD` exists, such as `-m`, `-F`, `-C` or `--no-edit`.
  git keeps its comment lines, but the hook cannot tell it from `--continue --no-edit`, and takes them.
CI checks the message that git records, so a case that the hook misses fails there.

As in CI, a merge commit, and a message of git such as `fixup! ...`, `squash! ...` or `Revert "..."`, is not `type(scope): description`, and the check refuses it.

## The pull request

The workflow `pull_request` gives the event of the pull request with `--event "$GITHUB_EVENT_PATH"`. It runs when the pull request opens, and when its title, its description or its commits change.

1. The title obeys the checks of a commit. The fault starts with `the title: `.
2. The description has a line `## <heading>` for each heading of `[commit_messages] headings`: `Change`, `Reason` and `Cases`.
3. These headings come in the order of `[commit_messages] headings`.
4. Each line of the description is ASCII.
5. No line of the description is a line of attribution: *Lines of attribution*.

The line ends of the description are CR LF, LF, or a lone CR. Thus the number of a line is the same with each end.

The count of the report is 1 pull request.

## Lines of attribution

A line of attribution names a tool that made the change. It is not part of the description, as a commit has no trailer.

1. `attributed` removes the whitespace and the marks of Markdown `>*-_#+|` at the start of the line.
   It also removes the box of a task, such as `[x]`, and a tag of HTML, such as `<sub>`.
   A value in quotes in a tag can hold `<` or `>`, as in `<a title="x>y">`.
   It also removes the mark of an ordered list: a number with a dot or a parenthesis, such as `2)`.
   Thus `- [ ] Co-Authored-By: A` and `| Co-Authored-By | A |` match.
2. It compares with no regard to case. Whitespace and hyphens can come between 2 characters of the text. Thus `Co-authored by` and `Co-authored-by :` match `Co-Authored-By`.
3. The text can end with a letter or a digit. Then the next character of the line is not a letter or a digit. Thus `Claude sessions end` and `Co-Authored-Bytes` do not match.
4. A text of `[commit_messages] attribution` matches only at the start of the line. Thus a sentence or a code span can name the text.
5. A text of `[commit_messages] attribution_anywhere`, such as a link or an address, matches anywhere in the line.
6. A line gives 1 fault, with the first text that matches.

A line that starts with a text of `[commit_messages] attribution` is refused too, by design.
This holds for a line of prose, a cell of a table, and an element of HTML such as `<code>`.
For example, `Claude-Session: the text of the rule` and `| Co-Authored-By | the trailer |` are refused.
Write such a sentence in another order, or put the text in a code span of backticks.

Each of the 2 settings is a list of at least 1 text. Each text holds a character that is not whitespace or a hyphen.
An empty list is refused too, so the check cannot be off by mistake. Else `commit_messages.py --event` stops with one of these messages:

- `[commit_messages] <key> is not a list of texts`;
- `[commit_messages] <key> is an empty list: name at least 1 text`;
- `[commit_messages] <key> has a value that is not a text, or a text that is empty`.

## Output

The faults come in the order that `git log` gives, and the count names commits.
The output follows `.toolchain/docs/shared.py.md`, *The report of a check*.
`<commit>` is the short name of the commit that `git` gives.

| Fault | Line |
| --- | --- |
| The message has a second line. | `<commit>: the message has more than 1 line` |
| The line has a different form. | `<commit>: the line is not type(scope): description` |
| The type is not in the list. | `<commit>: the type <type> is not in the list` |
| The description is too long. | `<commit>: the description has <count> words, and <most> is the most` |
| The first word is not a verb of the list. | `<commit>: the description starts with '<word>', which is not a verb of [commit_messages] verbs` |
| A heading is not in the description. | `the description has no heading ## <heading>` |
| The headings are in a different order. | `the headings of the description are not in the order Change, Reason, Cases` |
| The message has a character that is not ASCII. | `<commit>: the message has a character that is not ASCII: U+<code>` |
| A line of the description has a character that is not ASCII. | `the description line <n> has a character that is not ASCII: U+<code>` |
| A line of the description is a line of attribution. | `the description line <n> is a line of attribution: <text>` |

If `git log` fails, `commit_messages.py` stops: `git log <range>: <error>`.

## Functions

| Function | Result |
| --- | --- |
| `faults(message, rules)` | Gives the faults of one message. `rules` is `[commit_messages]` of the configuration. |
| `texts_of(rules, key)` | Gives the list of texts of `[commit_messages] <key>`, or stops: *Lines of attribution*. |
| `flat(text)` | Gives `text` with no whitespace and no hyphen, with no regard to case. |
| `mark_pattern(mark)` | Gives the pattern of a text of attribution: *Lines of attribution*. |
| `attributed(line, starts, anywhere)` | Gives the texts of attribution that `line` matches: *Lines of attribution*. |
| `not_ascii(text)` | Gives `U+<code>` for each character of `text` that is not ASCII. |
| `git_setting(root, name, default)` | Gives the value of a setting of git, or `default`. |
| `cleaned_by_git(root, lines, char, hooked)` | Tells if git removes the comment lines of the message: *The message of the hook*. |
| `message_of(path, root, hooked)` | Gives the message in the file of the hook `commit-msg`. It also gives a fault for a comment line that git can keep: *The message of the hook*. `hooked` is true in a run of `--hook`. |
| `pull_request_faults(event, rules)` | Gives the faults of the title and the description of the pull request of `event`. |
| `branch_refs(root, branches)` | Gives the names of `[branches] work` and `[branches] release` that git knows: `origin/<branch>` first, else the local branch. |
| `own_span(root, branches)` | Gives the arguments of `git log` for the commits that neither branch holds, or `-1 HEAD` when there is none. |
| `main()` | Reads the options, reads the messages with `git log`, the event or the file of `--message`, and writes the faults. |
