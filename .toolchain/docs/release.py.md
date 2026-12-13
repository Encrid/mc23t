# .toolchain/tools/release.py

`release.py` tells the workflow `release` what it releases. It writes 1 line for `$GITHUB_OUTPUT`:

| Line | When | The release |
| --- | --- | --- |
| `mode=project` | `[project] name` of `.toolchain/project.toml` has a name. | The zips of the targets, as `.toolchain/docs/workflows.py.md`, *The release* tells. |
| `mode=template` | `[project] name` is empty or not there. This is the template `mc23t` itself. | 1 zip of the files of the tag, made with `git archive`. |

The template has no name, so `check`, `test` and `pack` stop on it. Thus in the mode `template`, the job `verify` runs `test --toolchain` in place of `check` and `test`, and the job `pack` does not run.

## Functions

| Function | Result |
| --- | --- |
| `release_mode(root)` | Gives `project` or `template`. |
| `main()` | Writes the line of the mode. |
