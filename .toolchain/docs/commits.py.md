# .toolchain/tools/commits.py

`commits.py` checks the messages of the commits, as `docs/contributing/commits.md` tells.

```sh
python .toolchain/tools/commits.py [--root <folder>] [--commits <range>]
python .toolchain/tools/commits.py [--root <folder>] --event <file>
```

With `--commits <range>`, `commits.py` checks each commit that `git log <range>` gives, also each merge commit.
The workflow `ci` gives the range of the pull request.

With `--event <file>`, `commits.py` checks the pull request of the event of GitHub in `<file>`, as *The pull request* tells.

Without `--commits`, `commits.py` checks the commits of the branch, when `shared.repository` gives true and the repository has a commit.
These are the commits of `git log HEAD --not <work> <release>`: the commits that neither `[branches] work` nor `[branches] release` holds, `dev` and `main` by default: `.toolchain/docs/toolchain.toml.md`, *[branches]*.
`branch_refs` takes `origin/<branch>` first, else the local branch.
So a branch made from `main` checks only its own commits, and not the merges that only `main` holds.

If git knows neither branch, or each commit is on one of them, `commits.py` checks only the last commit, `HEAD`. Thus a commit on `dev` checks only itself.
With no repository, or a repository with no commit, it has no commit to check, and it passes. Thus a copy of the project without git passes.

## The checks

1. The message has 1 line. Thus it has no body, no trailer and no footer.
2. The line is `<type>(<scope>): <description>`. The scope has no space and no parenthesis.
3. The type is one of `[commits] types` of `.toolchain/toolchain.toml`.
4. The description has at most `[commits] words` words. Each group of characters between 2 spaces counts.
5. The first word of the description is in `[commits] verbs` of `.toolchain/toolchain.toml`, or in `[commits] added_verbs` of the project. Thus the description starts with a verb in its base form, as a command does.
6. The message is ASCII. The first character that is not ASCII gives `the message has a character that is not ASCII: U+<code>`.

The list holds the verbs of a change. A project adds its own verbs with `[commits] added_verbs`.
`commits.py` does not check the rest of the description. The reviewer of the pull request checks that it is a command of STE.

## The pull request

The workflow `pull_request` gives the event of the pull request with `--event "$GITHUB_EVENT_PATH"`. It runs when the pull request opens, and when its title, its description or its commits change.

1. The title obeys the checks of a commit. The fault starts with `the title: `.
2. The description has a line `## <heading>` for each heading of `[commits] headings`: `Change`, `Reason` and `Cases`.
3. These headings come in the order of `[commits] headings`.
4. Each line of the description is ASCII.
5. No line of the description holds a text of `[commits] attribution`, with no regard to case.
   A line of attribution names a tool that made the change. It is not part of the description, as a commit has no trailer.

The count of the report is 1 pull request.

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
| The first word is not a verb of the list. | `<commit>: the description starts with '<word>', which is not a verb of [commits] verbs` |
| A heading is not in the description. | `the description has no heading ## <heading>` |
| The headings are in a different order. | `the headings of the description are not in the order Change, Reason, Cases` |
| The message has a character that is not ASCII. | `<commit>: the message has a character that is not ASCII: U+<code>` |
| A line of the description has a character that is not ASCII. | `the description line <n> has a character that is not ASCII: U+<code>` |
| A line of the description is a line of attribution. | `the description line <n> is a line of attribution: <text>` |

If `git log` fails, `commits.py` stops: `git log <range>: <error>`.

## Functions

| Function | Result |
| --- | --- |
| `faults(message, rules)` | Gives the faults of one message. `rules` is `[commits]` of the configuration. |
| `not_ascii(text)` | Gives `U+<code>` for each character of `text` that is not ASCII. |
| `pull_request_faults(event, rules)` | Gives the faults of the title and the description of the pull request of `event`. |
| `branch_refs(root, branches)` | Gives the names of `[branches] work` and `[branches] release` that git knows: `origin/<branch>` first, else the local branch. |
| `own_span(root, branches)` | Gives the arguments of `git log` for the commits that neither branch holds, or `-1 HEAD` when there is none. |
| `main()` | Reads the options, reads the messages with `git log` or the event, and writes the faults. |
