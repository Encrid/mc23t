# .toolchain/tests/cases/repository.toml

The group `repository` checks `.toolchain/tools/repository.py`.
Each case runs it on the template with `--answers`, so no case asks GitHub.
`.toolchain/tests/data/repository` holds the answers: each file maps a path of `gh api` to its answer.

| File | Answers |
| --- | --- |
| `good.json` | The settings, the workflows and the 3 rulesets of the repository `mc23t`, with the private reports on. `ci.yml` and `warm.yml` are off. |
| `squash.json` | The same, with `allow_squash_merge` on. |
| `closed.json` | The same, with the private reports off. |
| `unread.json` | The same, with no `merge_commit_message` and no answer for the private reports. |
| `bare.json` | The same, with no ruleset for `cla-signatures`. |
| `extra.json` | The same, and the ruleset of `dev` also allows a squash, and asks for the check `check`. |

| Case | Claim | False variant |
| --- | --- | --- |
| a repository with the settings of the rules | `good.json` gives no fault: `no fault in 1 repositories`. | `squash.json`. |
| a repository that allows a squash | `the setting allow_squash_merge is true, and it must be false`. | `good.json`. |
| a repository with no private reports | `the private reports of vulnerabilities are off, and the section Security of readme.md needs them`. | `good.json`. |
| a setting that the token cannot read | The status is 0, and `repository.py` writes `not read with this token: <setting>` for the 2 settings. | `good.json`, which gives each setting. |
| a branch of signatures with no ruleset | `no active ruleset protects the branch cla-signatures`. | `good.json`. |
| a ruleset with a merge method and a check too many | The 2 faults of the ruleset of `dev`. `ci.yml` is off, so no active workflow gives `check`. | `good.json`. |
