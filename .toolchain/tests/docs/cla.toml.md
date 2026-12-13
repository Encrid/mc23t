# .toolchain/tests/cases/cla.toml

The group `cla` checks `.toolchain/tools/cla.py`. The first cases check `decide` through `cla.py --decide`.
The authors are `ann` and `bob`.

The other cases run `main` with `.toolchain/tests/data/cla/api.py`:

```sh
python .toolchain/tests/data/cla/api.py <answers> <event> <cla.py>
```

`api.py` starts a local server, which gives the answer of `<answers>` to each request, and 404 to a request that it does not list.
It runs `cla.py` with `$GITHUB_API_URL` on that server, the event `<event>`, and the folder of `api.py`, which holds a `cla.md`.
Then it writes the output of `cla.py`, and a line `asked: <method> <path>` for each request. A status adds its state and its reason.
The key `signed` of `<answers>` gives the record, with the digest of that `cla.md`.
The pull request is number 7 of `ann`, and its head is the commit `abc`.

| Case | Claim | False variant |
| --- | --- | --- |
| a name of the record | The record holds `bob` and `ann`. `cla.py` writes `nothing, passes: ann has signed cla.md`. | The record holds `bob`. |
| the sentence of the author | `ann` writes the sentence. `cla.py` writes `record, passes: ann signs cla.md`. | `bob` writes the sentence. |
| each other author | `ann` writes `I sign, more or less.`. `cla.py` writes `ask, fails: ann has not signed cla.md`. | `ann` writes the sentence. |
| a pull request of an author who signed | `signed.json`: the status `success`, and no comment. | `unsigned.json`. |
| an author who has not signed gets the question | `unsigned.json`: a comment with the question, then the status `failure`. | `asked.json`, which has the question. |
| the question comes only once | `asked.json`: the status `failure`, and no new comment. | `unsigned.json`. |
| the sentence of the author records the signature | `comment_signs.json`: the branch `cla-signatures`, the record, then the status `success`. | `bob` writes the sentence. |
| a run with no open pull request | `run_none.json`: `no open pull request has this commit`, and no status. | `run_one.json`, with the pull request of the commit. |
| a decision with too few values | `cla.py --decide ann` stops: `usage: cla.py --decide <author> <signed> [<by> <said>]`. | The record is the second value. |

`.toolchain/docs/cla.py.md` gives the limits of these cases.
