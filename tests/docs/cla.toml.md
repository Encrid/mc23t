# tests/cases/cla.toml

The group `cla` checks `checks/project/contributor_agreement.py`. The first case is a rule case and a table of `contributor_agreement.py --decide`, with `tests/data/cla/rules.py`:

```sh
python tests/data/cla/rules.py <root> <seeds>
```

Each line of its input is a mode, and each row runs 1 mode. For each seed, `rules.py` makes 16 inputs of each rule with xorshift. It runs the code of `contributor_agreement.py --decide` on each input in the process of `rules.py`, so a rule takes no new process for each input.
The authors are `ann`, `bob`, `cy` and `dee`. Half of the comments come from the author by choice. Each other comment comes from a drawn name, which is the author 1 time in 4. Thus 5 in 8 of the comments come from the author. A comment is the sentence, the sentence with spaces, tabs or new lines around it or after it, a changed sentence, or empty.
It writes `seed <n>: <rule>: <fault>` for each input that breaks a rule. Then it checks 11 forced inputs, 1 for each kind, and writes `the forced inputs: <fault>` for each fault.
Then it writes `the reach of <kind>: <n>` for each kind, `the forced inputs: 11, <n> fail`, and `<rule>: <n> seeds, <n> fail` for each rule. It also writes the line `inputs:`.
The kinds: `nothing`, `record`, `record-spaced`, `ask-other-author`, `ask-other-text`, `ask-no-comment`, and `usage-<count>` for 0, 1, 3, 5 and 6 values.

| Rule | The rule |
| --- | --- |
| the decisions | An author in the record gives `nothing, passes: <author> has signed cla.md`. Else a comment of the author that is the sentence, with or without spaces around it, gives `record, passes: <author> signs cla.md`. Else `ask, fails: <author> has not signed cla.md`. |
| the refusals | 0, 1, 3, 5 or 6 values stop with `contributor_agreement.py: usage: contributor_agreement.py --decide <author> <signed> [<by> <said>]`, and write no decision. |

The input of each row is `kept`. Each row claims 0 faults and a reach of 1 or more for the kinds of its part. Its false input is a mode that cuts 1 part of `contributor_agreement.py`.
`rules.py` writes `the cut <mode> finds no text of contributor_agreement.py to change` if `contributor_agreement.py` no longer holds that part. Then the false row passes, and `test --break` names it.

| Mode of the false input | Cut |
| --- | --- |
| `no-signed` | `decide` does not read the record. |
| `no-by` | `decide` does not check the author of the comment. |
| `no-strip` | `decide` does not remove the spaces around the sentence. |
| `no-usage` | `contributor_agreement.py` does not count the values. |

The other cases run `main` with `tests/data/cla/api.py`:

```sh
python tests/data/cla/api.py <answers> <event> <contributor_agreement.py>
```

`api.py` starts a local server, which gives the answer of `<answers>` to each request, and 404 to a request that it does not list.
The server does not look up the name of its address, as `http.server` does: on macOS, that look-up waited about 35 s in each case.
It runs `contributor_agreement.py` with `$GITHUB_API_URL` on that server, the event `<event>`, and the folder of `api.py`, which holds a `cla.md`.
Then it writes the output of `contributor_agreement.py`, and a line `asked: <method> <path>` for each request. A status adds its state and its reason.
The key `signed` of `<answers>` gives the record, with the digest of that `cla.md`.
The pull request is number 7 of `ann`, and its head is the commit `abc`.

| Case | Claim | False variant |
| --- | --- | --- |
| a pull request of an author who signed | `signed.json`: the status `success`, and no comment. | `unsigned.json`. |
| an author who has not signed gets the question | `unsigned.json`: a comment with the question, then the status `failure`. | `asked.json`, which has the question. |
| the question comes only once | `asked.json`: the status `failure`, and no new comment. | `unsigned.json`. |
| the sentence of the author records the signature | `comment_signs.json`: the branch `cla-signatures`, the record, then the status `success`. | `bob` writes the sentence. |
| a run with no open pull request | `run_none.json`: `no open pull request has this commit`, and no status. | `run_one.json`, with the pull request of the commit. |

`.toolchain/docs/contributor_agreement.py.md` gives the limits of these cases.

## The refusals

`refusals.toml.md` describes the program of this table.

| Case | Claim | False variant |
| --- | --- | --- |
| a server that refuses a request | The server answers 500: `GET /a answered 500: broken`. | It answers 404, which means that nothing is there. |
| a record that changes at each try | The server answers 409 to each write: `signatures.json changed <n> times during the record: run the workflow cla again`. | The first write is good. |
