# .toolchain/tools/check.py

`check.py` runs every check of the project, and tells which checks failed.
The command `check` of `project.py` runs it.

## main

`main` does these steps:

1. It reads the options `--root`, `--commits` and `--remote`, and the configuration.
2. It runs each tool of `TOOLS` in the order of `TOOLS`, with the Python that runs `check.py`. It skips a tool that `[check] without` removes: *Without*.
3. Before a tool runs, `main` writes the name of the file of the tool.
4. It gives `--root <root>` to each tool. It gives `--commits <range>` only to `commits.py` and `reasons.py`.
5. A tool fails if it ends with a status that is not 0.
6. With `--remote`, it writes `repository.py`, and runs it: `.toolchain/docs/repository.py.md`. It needs `gh`, so no check runs it without `--remote`.
7. It writes `scope.py`, and runs `scope`, after the tools.
8. If a tool or `scope` failed, `main` stops: `failed: <tools>`. Else it writes `every check passes`.

`<tools>` is the names of the tools that failed, in the order of `TOOLS`, then `repository` and `scope`, with a space between two names.

`TOOLS` names the tools in this order: `layout`, `workflows`, `content`, `prose`, `pseudo`, `citations`, `repeats`, `public_names`, `license`, `commits`, `reasons`, `copied`, `paths`, `style`.
Then `calls`, `python_style`, `c23`, `parts` and `environment` follow.
The document of a tool is `.toolchain/docs/<tool>.py.md`.

`main` runs the tools of the folder `.toolchain/tools` in `HERE`. Thus these tools check the project in the root.
A tool that is not there fails, because Python cannot run it.
A failure does not stop the other checks. Thus the output shows the faults of every check.

## Without

`[check] without` of the configuration names the parts of the template that a project does not have. `SWITCHES` gives the names that it takes.

| Name | What `check.py` and `layout.py` remove |
| --- | --- |
| `cla` | The files `cla.md`, `.github/workflows/cla.yml` and `docs/contributing/agreement.md` are not needed. |
| `license` | `license.py` does not run, and the file `LICENSES/AGPL-3.0-only.txt` is not needed. |
| `workflows` | `workflows.py` does not run, and the 4 workflows of `.github/workflows` are not needed. |

A different name stops the check: `[check] without names <name>, and it takes cla, license, workflows`.

## scope

`scope` runs `scope.py` on the paths that the branch changes, as the workflow of a pull request does. Thus a path that no case group tests fails here, before CI.

1. It finds the commit that `HEAD` shares with `[branches] work` of `origin`, or with `[branches] work`: `.toolchain/docs/toolchain.toml.md`, *[branches]*. With no repository or no such commit, it passes.
2. It lists the paths that differ from that commit: the commits of the branch and the changes not yet committed.
3. It writes the list into a temporary folder, and runs `scope.py` with `--changed`, and with `--into` and the branch.
4. It fails if `scope.py` ends with a status that is not 0. `scope.py` writes the path that no group tests.

## Functions

| Function | Result |
| --- | --- |
| `without(settings)` | Gives the names of `[check] without`, as *Without* tells. |
| `scope(root, into)` | Tells if `scope.py` finds a group for each changed path, as *scope* tells. |
| `main()` | Runs the checks, as *main* tells. |
