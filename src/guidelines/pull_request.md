# Pull requests

A pull request asks to add a change to a project.
This page tells how to write a pull request that is easy to review.
The toolchain checks the rules that a program can check. A person checks the other rules in the review.

## The branches

A project with releases has the branches `dev` and `main`:

- Make a branch from `dev` for each change, and open the pull request into `dev`.
- When `dev` is ready for a release, a pull request from `dev` into `main` adds it to `main`.

A project with no releases has only `main`. Each branch comes from it, and each pull request goes into it.

A change comes into these branches only through a pull request. GitHub deletes the branch after the merge.
`commits.md` tells how each pull request merges.

## The release

A release is a tag `v<major>.<minor>.<patch>` on a merge commit of `main`, for example `v0.1.1`.
The owner of the project decides each release.
A release comes when the thing that the users get changes. A change of only the tools, the documents or the tests makes no release.

The number follows Semantic Versioning 2.0.0: https://semver.org.
A fix that keeps the interface increments the patch.
The tag is annotated. Its message is its name, an empty line, then the notes: 1 line for each change that the users get.

```text
v0.1.1

- fix(greet): the greeting ends with a new line.
```

## Before you open a pull request

1. Read the full change, and remove each part that the change does not need.
2. Make sure that the documents describe the change.
3. Make sure that a rule checks each new behavior: `tests.md`.
4. Run the checks, and the tests of the groups that the change touches.
5. Build the project for each other target of it, so a fault of that target shows before the push.
6. Before the change goes into `main`, run the full gate on the whole project: `tests.md`, *The full gate*.
7. Push 1 time, when all of this passes. The machines of GitHub prove the result, and do not search for faults.

## One purpose

A pull request has one purpose. A small pull request is easier to review and safer to merge.
If a change becomes large, divide it into smaller pull requests, each with one purpose.
No pull request waits on top of another one.

## The title

The title tells the change in 1 line, in the form of a commit: `type(scope): description`.

## The description

The description has these 3 headings. Write the text of each part below its heading.

```text
## Change

## Reason

## Cases
```

- Change: what the change gives to the users or to the developers.
- Reason: why the project needs the change. If the change closes an issue, write `Closes #<number>`.
- Cases: the tests that check the change, the commands that passed, and the target of each one.

If the change touches many files, tell the reviewers which file to read first.
