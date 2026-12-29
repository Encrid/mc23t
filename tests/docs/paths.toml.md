# tests/cases/paths.toml

The group `paths` checks `checks/project/machine_paths.py`.

The case is a rule case and a table: `tests/data/paths/paths_rule.py <root> <seeds> <case>`. Each line of its input is a mode, and each row runs 1 mode.
For each seed, it makes 24 projects in the folder of the case. A project has up to 5 files of `docs`, in 2 folders, and some have a file with the byte 0, a file of `tests` or the file of an exception of the toolchain.
A file of words mixes paths of a machine of each kind with texts that look like one. A TOML file holds such paths in the values of its keys, in a list and in a table, beside brackets in texts and in comments.
A project has up to 6 exceptions with drawn patterns, texts and keys. In each second project, the last exception has 1 wrong shape, and the 24 projects hold each shape.

The generator knows the line and the text of each path, so it needs no expression of `machine_paths.py`. The rule has 3 parts:

1. `machine_paths.py` writes exactly the paths that no exception excuses, in the order of the files and the lines, and then each text or key that excuses nothing.
2. `machine_paths.py` stops with its text for an exception of a wrong shape.
3. `check` runs `machine_paths.py` 1 time.

It writes 1 digest of the projects of each seed, then `the reach of <kind>: <n>`, then `the paths of a machine: <n> seeds, <n> fail`.
The input of each row is `kept`, and its false input is a mode that cuts 1 part:

| Mode of the false input | Cut |
| --- | --- |
| `no-lower` | A drive is a capital letter. |
| `no-flag` | A drive after a flag is no path. |
| `short-flags` | A drive after `-isystem`, `-iquote` or `-idirafter` is no path. |
| `any-before` | A percent sign before the drive counts for nothing. |
| `no-name` | A drive and a slash are a path with no name. |
| `one-escape` | A drive takes 1 backslash. |
| `no-var` | `/var/folders` is no root. |
| `any-home` | A root counts after each character. |
| `any-variable` | A root counts after a variable in braces. |
| `no-bash` | A drive of Git Bash is no path. |
| `no-wsl` | A share of WSL is no path. |
| `no-share` | A share is no path. |
| `reads-bytes` | A file with the byte 0 is read. |
| `no-tests` | The folder `tests` is not read. |
| `within` | A text excuses each path of a file that holds it. |
| `any-depth` | `*` crosses a `/`. |
| `any-case` | A pattern does not count capitals. |
| `any-file` | A key excuses in each file. |
| `any-line` | A key excuses each line of its file. |
| `one-line` | The value of a key is 1 line. |
| `text-counts` | A bracket in a quoted text counts. |
| `comment-counts` | A bracket in a comment counts. |
| `no-idle` | An idle exception is no fault. |
| `no-list` | The paths are not checked. |
| `both-kinds` | An exception can state both. |
| `no-why` | The reason is optional. |
| `empty-list` | A list can be empty. |
| `any-text` | Each text is taken. |
| `short-text` | A text needs no name after the root. |
| `no-wsl-text` | No backslash can come before the name. |
| `any-key` | Each key is taken. |
| `toolchain-idle` | Each exception of the toolchain must excuse a path. |
| `no-toolchain` | No exception of the toolchain counts. |
| `not-in-check` | `check` does not run `machine_paths.py`. |
