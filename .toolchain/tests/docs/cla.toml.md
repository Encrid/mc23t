# .toolchain/tests/cases/cla.toml

The group `cla` checks `.toolchain/tools/cla.py`. The first 2 cases are rule cases of `cla.py --decide`, with `.toolchain/tests/data/cla/rules.py`:

```sh
python .toolchain/tests/data/cla/rules.py <root> <mode> <seeds>
```

For each seed, `rules.py` makes 16 inputs of each rule with xorshift, and runs the code of `cla.py --decide` on each input in the process of `rules.py`. Thus a rule takes no new process for each input.
The authors are `ann`, `bob`, `cy` and `dee`. A comment is the sentence, the sentence with spaces, tabs or new lines around it, a changed sentence, or empty.
It writes `seed <n>: <rule>: <fault>` for each input that breaks a rule, then `<rule>: <n> seeds, <n> fail`.

| Rule | The rule | The mode of the false variant |
| --- | --- | --- |
| the decisions | An author in the record gives `nothing, passes: <author> has signed cla.md`. Else a comment of the author that is the sentence, with no spaces around it, gives `record, passes: <author> signs cla.md`. Else `ask, fails: <author> has not signed cla.md`. | `no-signed`: `decide` does not read the record. |
| the refusals | 0, 1, 3, 5 or 6 values stop with `cla.py: usage: cla.py --decide <author> <signed> [<by> <said>]`, and write no decision. | `no-usage`: `cla.py` does not count the values. |

The modes `no-by` and `no-strip` cut 2 other parts of `decide`: the check of the author of the comment, and the removal of the spaces around the sentence.

The other cases are the authors `ann` and `bob`.

The other cases run `main` with `.toolchain/tests/data/cla/api.py`:

```sh
python .toolchain/tests/data/cla/api.py <answers> <event> <cla.py>
```

`api.py` starts a local server, which gives the answer of `<answers>` to each request, and 404 to a request that it does not list.
The server does not look up the name of its address, as `http.server` does: on macOS, that look-up waited about 35 s in each case.
It runs `cla.py` with `$GITHUB_API_URL` on that server, the event `<event>`, and the folder of `api.py`, which holds a `cla.md`.
Then it writes the output of `cla.py`, and a line `asked: <method> <path>` for each request. A status adds its state and its reason.
The key `signed` of `<answers>` gives the record, with the digest of that `cla.md`.
The pull request is number 7 of `ann`, and its head is the commit `abc`.

| Case | Claim | False variant |
| --- | --- | --- |
| a pull request of an author who signed | `signed.json`: the status `success`, and no comment. | `unsigned.json`. |
| an author who has not signed gets the question | `unsigned.json`: a comment with the question, then the status `failure`. | `asked.json`, which has the question. |
| the question comes only once | `asked.json`: the status `failure`, and no new comment. | `unsigned.json`. |
| the sentence of the author records the signature | `comment_signs.json`: the branch `cla-signatures`, the record, then the status `success`. | `bob` writes the sentence. |
| a run with no open pull request | `run_none.json`: `no open pull request has this commit`, and no status. | `run_one.json`, with the pull request of the commit. |

`.toolchain/docs/cla.py.md` gives the limits of these cases.
