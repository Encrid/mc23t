# checks/project/github_settings.py

`github_settings.py` checks the settings of the repository on GitHub against the rules of `docs/contributing`.
It reads them with `gh api`, so `gh` must be logged in.

```sh
python project.py github_settings [--root <folder>] [--answers <file>]
python project.py check --remote
```

`check --remote` runs it after the other checks: `.toolchain/docs/check.py.md`.
The job `check` of `ci.yml`, and the workflow `toolchain` on `x86_64-linux-gnu`, run it with the token of the run.

## The checks

1. The default branch is `[branches] release`.
2. The repository allows a merge by rebase and a merge commit, and refuses a squash. It deletes the branch after the merge.
3. A merge commit gets the title of its pull request, and no other line: `docs/contributing/commits.md`.
4. An active ruleset protects `[branches] work`. It refuses a deletion and a force push. It asks for a linear history, and for a pull request that merges by rebase.
5. An active ruleset protects `[branches] release`, or the default branch. It refuses a deletion and a force push. It asks for a pull request that merges with a merge commit.
6. The rulesets of the 2 branches ask only for the checks of the active workflows: *The checks of the workflows*.
7. An active ruleset protects the branch `cla-signatures` from a deletion and a force push. `contributor_agreement.py` keeps the signatures there. `[check] without = ["contributor_agreement"]` skips this check.
8. The private reports of vulnerabilities are on, because the section Security of `readme.md` sends the reports there.

## The checks of the workflows

`checks_of` gives the names of the checks from the workflows that GitHub runs:

| Workflow | Checks |
| --- | --- |
| `.github/workflows/ci.yml` | `check` |
| `.github/workflows/toolchain.yml` | `toolchain (<target>, <runner>, <architecture>)` for each row of its matrix |
| `.github/workflows/pull_request.yml` | `description` |
| `.github/workflows/cla.yml` | `cla`, unless `[check] without` names `contributor_agreement` |

A workflow that is off gives no check. For example, the repository `mc23t` turns off `ci.yml`, because the template has no project of its own.

## The token

A token that cannot read a setting gives no answer for it. `github_settings.py` then writes `not read with this token: <setting>`, and does not count it as a fault.
The token of a run can read the rulesets and the workflows, but not each setting of the repository. `check --remote` with the token of an owner reads them all.

## The answers

With `--answers <file>`, `github_settings.py` reads the answers of GitHub from a JSON file, and runs no `gh`.
The file maps each path of `gh api`, for example `repos/{owner}/{repo}/rulesets`, to its answer. A path that the file does not have gives no answer.
The cases of the group `repository` use it.

## Output

The output follows `.toolchain/docs/shared.py.md`, *The report of a check*.

| Fault | Line |
| --- | --- |
| `gh` cannot read the repository. | `gh api cannot read the repository: log in with gh auth login` |
| The default branch is not `[branches] release`. | `the default branch is <branch>, and it must be <release>` |
| A setting has a different value. | `the setting <key> is <value>, and it must be <value>` |
| No active ruleset protects a branch. | `no active ruleset protects the branch <branch>` |
| A ruleset lacks a rule. | `the ruleset of <branch> has no rule <rule>` |
| A ruleset allows a different merge. | `the ruleset of <branch> allows the merge methods <methods>, and only <method> is allowed` |
| A ruleset does not ask for a check. | `the ruleset of <branch> does not ask for the check <check>` |
| A ruleset asks for a check that no workflow gives. | `the ruleset of <branch> asks for the check <check>, which no active workflow gives` |
| The private reports are off. | `the private reports of vulnerabilities are off, and the section Security of readme.md needs them` |

## Functions

| Function | Result |
| --- | --- |
| `ask(root, path, answers)` | Gives the answer of `gh api <path>` in the root, or the answer of `answers`. It gives nothing if `gh` fails. |
| `checks_of(root, active, cla)` | Gives the names of the checks of the active workflows `active`: *The checks of the workflows*. |
| `ruleset_of(rulesets, refs)` | Gives the first ruleset that includes one of the refs `refs`, or nothing. |
| `rule_faults(branch, ruleset, kinds, merge, checks)` | Gives the faults of the ruleset of a branch: the rules `kinds`, the merge method `merge`, and the checks `checks`. |
| `faults(root, settings, answers)` | Gives the faults, and the settings that the token cannot read. |
| `main()` | Runs the check. |
