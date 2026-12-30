# Commits

- The message of a commit has 1 line: `type(scope): description`.
- The type is `feat`, `fix`, `refactor`, `chore`, `docs`, `test`, `build`, `perf`, `style`, `ci` or `revert`.
- The description is a command, with at most 20 words. Its first word is a verb in its base form, for example `add`, `fix` or `remove`.
- The message has no body, no trailer and no footer.

The toolchain checks these rules, and has the list of the verbs. A hook of git refuses a bad message when git makes the commit.
A person checks in the review that the description is a command.

A pull request merges by rebase. Thus each of its commits obeys these rules.
In a project with releases, a pull request from `dev` into `main` merges with a merge commit. The line of that commit is the title of the pull request.
