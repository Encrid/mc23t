# .toolchain/tests/cases/commits.toml

The group `commits` checks `.toolchain/tools/commits.py`.
Each case runs `.toolchain/tests/data/commits/commit.py`, which makes a git repository with some commits, then runs `commits.py` on it.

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

The commits do not use the configuration of git of the machine: `GIT_CONFIG_GLOBAL` names a file that is not there, and `GIT_CONFIG_NOSYSTEM` is set.
The cases of `--hook` and `--message` set the same 2 variables in `env`. Their true runs stop before any call of git.
Their false variants read a message, so `commits.py` reads `core.commentChar` and `commit.cleanup` there.
The author of the commits is `c23`, with the address `c23@example.com`.

| Case | Claim | False variant |
| --- | --- | --- |
| a message with a body | The message is `fix(sum): correct the sum`, an empty line and `The sum was wrong.`. `commits.py` writes `the message has more than 1 line`. | The message is `fix(sum): correct the sum`. |
| a line of a different form | The message is `Correct the sum`. `commits.py` writes `the line is not type(scope): description`. | The message is `fix(sum): correct the sum`. |
| a type that is not in the list | The message is `feature(sum): add the sum`. `commits.py` writes `the type feature is not in the list`. | The message is `feat(sum): add the sum`. |
| a scope | The message is `fix(sum): correct the sum`. `commits.py` ends with 0. | The scope is `the sum`, with a space. |
| a description with too many words | The description has 21 words. `commits.py` writes `the description has 21 words, and 20 is the most`. | The description has 20 words. |
| a range of commits | The messages are `Correct the sum`, then `fix(sum): correct the sum`. With `--commits HEAD`, `commits.py` writes `the line is not type(scope): description`. | No `--commits`. Thus `commits.py` checks the last commit only. |
| a range that git does not know | With `--commits nowhere`, `commits.py` stops: `git log nowhere:`. | `--commits HEAD`. |
| a folder with no repository | `commits.py` runs on `{case}/plain`, a folder with no repository of its own. It writes `no fault in 0 commits`. | `commits.py` runs on a repository with the commit `fix(sum): correct the sum`. |
| a repository with no commit | `commit.py` gets no message. `commits.py` writes `no fault in 0 commits`. | `commit.py` gets the message `fix(sum): correct the sum`. |
| a branch from dev, with a bad commit before its last one | `commit.py` makes `fix(sum): start the sum` on `dev`, then the branch `topic` with `Correct the sum` and `fix(sum): correct the sum`. `commits.py` checks the 2 commits of the branch, and writes `the line is not type(scope): description` and `faults: 1`. | All 3 commits are on `dev`. Thus `commits.py` checks only the last commit. |
| a line with no scope | The message is `fix: correct the sum`. `commits.py` writes `the line is not type(scope): description`. | The message is `fix(sum): correct the sum`. |
| a description that does not start with a verb | `fix(sum): the sum is right`: the fault of the first word `the`. | `fix(sum): correct the sum`. |
| a pull request with the title and the headings of the guide | `good.json`: `no fault in 1 pull request`. | `title.json`. |
| a pull request with a title of a different form | `title.json`: `the title: the line is not type(scope): description`. | `good.json`. |
| a pull request with no heading Cases | `missing.json`: `the description has no heading ## Cases`. | `good.json`. |
| a pull request with the headings in a different order | `order.json`: the fault of the order. | `good.json`. |
| a branch from main checks only its own commits | `main` holds a merge from `dev` with the line `Merge branch dev into main`. A branch from `main` with 1 good commit: `no fault in 1 commits`. | `--commits dev..HEAD`, the range of v0.1.1, also reads the merge of `main`: a fault. |
| a branch from main faults its own bad commit | The same `main`. The branch has `Correct the sum`, then a good commit: `faults: 1`. | 2 good commits: no fault. |
| a branch from the work branch checks only its own commits | The same `main`. A branch from `dev` with 1 good commit: `no fault in 1 commits`. | Its commit is `Correct the sum`: a fault. |
| commits.py --hook with --message is refused | `--hook {case}/none --message {case}/none`: `commits.py` stops before it reads a file: `commits.py: --hook <file> is the run of the hook commit-msg, and takes no --commits, --event or --message`. | `--hook` alone on `good.json`: `commits.py` reads it as a message, and finds faults of the message. |
| commits.py --hook with an empty file is refused | `--hook ""`: `commits.py: --hook names no file of a commit message: ''`, and no line `Traceback`. | `--hook` on `good.json`: faults of the message, not the refusal. |
| commits.py --hook with no file is refused | `--hook {case}/none`: the same refusal with the path. | `--hook` on `good.json`. |
| commits.py --message with no file is refused | `--message {case}/none`: the same refusal for `--message`. | `--message` on `good.json`. |
| commits.py --message with no file shows the path as given | `--message {case}\x'y`: the path in the line has 1 backslash and the quote, as given. | `--message` on `good.json`. |
