# Pull requests

A pull request asks to add a change to the project.
This document tells how to write a pull request that is easy to review.
The workflows check the rules that a program can check. A person checks the other rules in the review.

## The branches

Make a branch from `dev` for each change, and open the pull request into `dev`.
GitHub deletes the branch after the merge.
When `dev` is ready for a release, a pull request from `dev` into `main` adds it to `main`.
`docs/contributing/commits.md` tells how each pull request merges.
The rulesets of the repository protect `main` and `dev`: a change comes only through a pull request, after its required checks pass.

The required checks are `check` of the workflow `ci`, `description` of the workflow `pull_request`, and `cla`. In `mc23t`, each job of the workflow `toolchain` is required too.
`checks/project/github_settings.py` checks that the rulesets ask for these checks.

## The release

A release is a tag `v<major>.<minor>.<patch>` on a merge commit of `main`, for example `v0.1.1`.
The Project Owner of `cla.md` decides each release.
A release comes when the package changes: a header, a library or another file of the zip.
A change of only the toolchain, the documents or the cases makes no release.

The number follows Semantic Versioning 2.0.0: https://semver.org.
A fix that keeps the interface increments the patch. The Project Owner checks the number.
The tag is annotated. Its message is its name, an empty line, then the release notes: one line for each change that the package gets.
The release shows these notes.

```sh
git tag -a v0.1.1 -F notes.txt <commit>
git push origin v0.1.1
```

`notes.txt` holds, for example:

```text
v0.1.1

- fix(greet): the greeting ends with a new line.
```

In a project with parts, each part has its own releases and its own numbers: `.toolchain/docs/project.toml.md`, *[parts]*.
The tag of a release of a part is `<part>-v<major>.<minor>.<patch>`, for example `video-v0.1.1`.
Such a project makes no tag `v<major>.<minor>.<patch>`. A release of a part comes when the package of the part changes.

```sh
git tag -a video-v0.1.1 -F notes.txt <commit>
git push origin video-v0.1.1
```

The workflow `release` then checks the tag, and makes the release. `.toolchain/docs/github_workflows.py.md`, *The release*, tells its steps.

## Before you open a pull request

1. Make sure that `python project.py check` passes.
2. Make sure that `python project.py test` passes for the case groups that test the change. `python project.py affected_tests --changed <file> --into dev` reads the list of the changed paths in `<file>`, and writes `--group <group>` for each such group. Give these options to the command.
3. If the change has no file of code, run no case. Each file of code has a group: `docs/contributing/tests.md`.
4. In a project, run `python project.py fetch --target <target>` and `python project.py test --target <target> --build` for each target of `[project] targets` that does not run here.
   It builds each artifact and its trees, so a fault of a different target shows before CI.
5. Read the full change, and remove each part that the change does not need.
6. Make sure that the documents describe the change, and that a case checks each new behavior.
7. Make sure that each new behavior has a rule case, unless it is an exact contract: `docs/contributing/tests.md`, *The method*.
8. Make sure that the false variant of each new rule case is a mutant. It breaks the rule, and fails by its claim.
9. Run `python project.py test --seeds 1000` for the groups of the change. Write each seed that fails in the `seeds` of its case.
10. If the change removes an outcome, name the rule that fails on the same mutants: `docs/contributing/tests.md`, *Remove an outcome*.

A test belongs to the code that it tests. A change does not run the cases of the code that it uses, or of the code that uses it.
The workflow `ci` runs `check` and `test` again on a machine of each target of the project: `[project] targets` of `.toolchain/project.toml`.
It runs `test` and `test --debug` only for the groups that `affected_tests.py` gives: `.toolchain/docs/affected_tests.py.md`.

When `dev` goes into `main`, it runs the 5 test commands. They run for the groups of each path that changed since `main`, and for the groups of the whole:

- `python project.py test`;
- `python project.py test --debug`: each case passes on the build of `[debug]`, with the checks of undefined behavior;
- `python project.py test --break --masks all`: each case fails by its claim, and no false input of a row changes the answer of another row;
- `python project.py test --branches`: each branch of the code runs in a case;
- `python project.py test --leaks`: each case gives back what the code takes.

Then it runs `python project.py pack`, which refuses a package that holds a path of the machine that built it.
The full gate holds these commands and each other command of CI: `docs/contributing/tests.md`, *The full gate*. Run it on the whole project before `dev` goes into `main`.

## One purpose

A pull request has one purpose. A small pull request is easier to review and safer to merge.
If a change becomes large, divide it into smaller pull requests, each with one purpose.

## The title

The title tells the change in one line, in the form of a commit: `type(scope): description`.
`docs/contributing/commits.md` gives the types, and the rules of the description.
The workflow `pull_request` checks the title and the headings of the description: `.toolchain/docs/commit_messages.py.md`, *The pull request*.

## The description

The description has these three headings. Write the text of each part below its heading.

```text
## Change

## Reason

## Cases
```

- Change: what the change gives to the users or to the developers.
- Reason: why the project needs the change. If the change closes an issue, write `Closes #<number>`.
- Cases: the cases that check the change.

If the change touches many files, tell the reviewers which file to read first.
