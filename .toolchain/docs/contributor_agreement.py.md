# checks/project/contributor_agreement.py

`contributor_agreement.py` decides if the author of a pull request signed the agreement `cla.md`.
It keeps the record of the authors who signed.

```sh
python project.py cla
python project.py cla --decide <author> <signed> [<by> <said>]
```

The workflow `cla` runs `python project.py cla` on 2 events:

- the start of the workflow `ci` or `toolchain` for a pull request,
- a new comment of a pull request.

The repository `mc23t` turns off `ci`, so there `toolchain` starts it.

GitHub blocks the event `pull_request_target` on a public repository. So the workflow runs on `workflow_run` of `ci` and of `toolchain`, and on `issue_comment`.
Both events run the workflow of the default branch. It has the rights to write a status and a comment, also for a pull request from a fork.
The workflow uses `contributor_agreement.py` of the default branch. `contributor_agreement.py` reads the pull request as data, and runs no code of it.

## The pull request

`pulls` finds the pull request of the event:

- For a comment, it is the pull request of the comment.
- For a run of `ci`, it is each open pull request of the branch of the run, at the commit of the run.
  An event of `workflow_run` names no pull request of a fork. So `pulls` asks GitHub for the pull requests of that branch, and keeps those of that commit.

If no open pull request has the commit, `contributor_agreement.py` writes `no open pull request has this commit`, and sets no status.

## The decision

| Author | Action | The pull request |
| --- | --- | --- |
| An account of the record, with the digest of the current `cla.md` | Nothing | passes |
| An author whose comment is only the sentence | Record | passes |
| Each other author | Ask | fails |

The sentence is `I have read cla.md and I sign it.`, with no other text in the comment.
Only a comment of the author counts. A comment of a different person does not sign for the author.
Each author of a pull request signs, with no exception.

`main` finds the author in the record by the account ID and by the digest of `cla.md`. Only then does `decide` get the author as signed.
Thus an author signs again after each change of `cla.md`.

## The record

The record is `signatures.json` on the branch `cla-signatures` of the repository. Thus the record stays with the project.
A ruleset of the repository refuses a deletion and a force push of `cla-signatures`, so no one can remove a signature. `.toolchain/docs/github_settings.py.md` checks it.
The workflow `cla` writes to the branch with the token of its run, and adds one commit for each signature.

It is a list. Each item has these keys:

| Key | Value |
| --- | --- |
| `name` | The login of the author when they signed. It is for the persons who read the record. |
| `id` | The account ID of the author. GitHub never gives an ID to a second account. |
| `cla` | The SHA-256 digest of `cla.md` that the author accepted, from `agreement`. |
| `day` | The day of the signature. |
| `pull_request` | The number of the pull request of the signature. |

A login can change, and a different person can then take the old login. So the decision compares the ID, and never the login.
An item with no `id` or no `cla` comes from an earlier version of `contributor_agreement.py`. It does not count, so that author signs again.
The first record makes the branch from the last commit of the default branch.

Before each write, `record` reads the record again. If a different run wrote it in between, GitHub answers 409, and `record` tries again, 3 times at most.
After 3 conflicts it stops: `signatures.json changed 3 times during the record: run the workflow cla again`.

## The question

`contributor_agreement.py` asks the author one time in each pull request, in a comment:

```text
Thank you for this pull request.
Before we can merge it, @<author> must sign the agreement cla.md at the root of this repository.
The agreement is a licence. You keep the copyright of your work.
The holder can also sell the project under different terms, and these terms can include your contribution.
Read cla.md before you sign it.
To sign it, write a comment that contains only this sentence:

    I have read cla.md and I sign it.
```

`contributor_agreement.py` does not ask again if a comment of the pull request already holds the question.
`asked` reads each page of the comments, 100 comments on a page, until a page with fewer comments.

## The status

`contributor_agreement.py` sets the status `cla` of the last commit of the pull request: `success` if it passes, else `failure`.
The description of the status is the reason of the decision.

| Decision | Reason |
| --- | --- |
| A name of the record | `<author> has signed cla.md` |
| The sentence | `<author> signs cla.md` |
| Each other author | `<author> has not signed cla.md` |

## --decide

`--decide` writes the decision and changes nothing. The cases use it.
`<signed>` is the names of the record, with commas between them.
`<by>` is the author of a comment, and `<said>` is its text.

The output is `<action>, <passes or fails>: <reason>`, for example `nothing, passes: ann has signed cla.md`.
With a different number of values, `contributor_agreement.py` stops: `usage: contributor_agreement.py --decide <author> <signed> [<by> <said>]`.

## Functions

| Function | Result |
| --- | --- |
| `decided(words)` | Writes the action of `--decide` for the words of the command. |
| `decide(author, signed, by, said)` | Gives the action, if the pull request passes, and the reason. |
| `call(method, path, body, empty)` | Sends one request to the API of GitHub for the repository. It gives nothing for an error of `empty`, by default 404: the thing is not there. |
| `agreement()` | Gives the SHA-256 digest of `cla.md` of the checkout, which is the default branch. |
| `signatures()` | Gives the record, and the version of its file. |
| `record(user, digest, number)` | Adds the account of the author to the record, with the digest. The first time, it makes the branch. |
| `asked(number, question)` | Tells if a comment of the pull request holds the question. |
| `pulls(event)` | Gives the open pull requests of the event: *The pull request*. |
| `settle_pull(pull, comment, digest, signed)` | Decides for one pull request, asks or records, and sets the status. It writes `#<number>: <reason>`. |
| `main()` | Reads the event of GitHub, and checks each of its pull requests. |

`call` stops if GitHub answers with an error that is not in `empty`: `<method> <path> answered <code>: <text>`.

## The address of GitHub

`call` sends each request to `$GITHUB_API_URL`, which each run of a workflow of GitHub gives. Without it, the address is `https://api.github.com`.
Thus the cases give `contributor_agreement.py` the address of a local server, which answers as GitHub does.

## Limits

The cases run `main` with a local server: `tests/docs/cla.toml.md`. No case reaches the real GitHub.
No case runs a record that changes 3 times, or a list of comments with more than 1 page.
