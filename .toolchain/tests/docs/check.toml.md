# .toolchain/tests/cases/check.toml

The group `check` checks `.toolchain/tools/check.py`.

The case `every check` writes a small project into `{case}/p` with `files`, and `folders` copies `LICENSES/AGPL-3.0-only.txt`, `project.py` and `.toolchain/tools/check.py` into it.
The project has each file that the layout needs, a readme with the sections of Standard Readme, and the name `p`.
Thus each check passes on it.

| Case | Claim | False variant |
| --- | --- | --- |
| every check | `check.py` writes the name of each tool in the order of `TOOLS`, then `scope.py` and `every check passes`, and ends with 0. | `check.py` checks `{case}`, which holds only the folder `p`. |
| check on a machine with no git passes the step commits | The project of `every check`, with `PATH` set to the folder of the case, which holds no `git`: each tool passes, `commits.py` too, and the last line is `every check passes`. | `--commits HEAD`: `commits.py` stops with `no program git`, so `check.py` fails. |
| a range of commits | `check.py` gives `--commits nothing..nowhere` to `commits.py`, which stops: `commits.py: git log nothing..nowhere`. | No `--commits`. |
| a tool that is not there | `folders` copies `check.py` and `shared.py` into `{case}/.toolchain/tools`, and `toolchain.toml` into `{case}/.toolchain`. That copy finds no other tool: `check.py: failed: layout workflows content prose pseudo citations repeats public_names license commits reasons style calls python_style c23 parts environment`. | The `check.py` of the project checks `{case}`. Some checks pass there. |
| a project without cla, license and workflows | The project states `[check] without = ["cla", "license", "workflows"]`, and has no `cla.md`, `LICENSES/AGPL-3.0-only.txt`, `agreement.md` or workflow. `check.py` runs no `license.py` and no `workflows.py`, and each other check passes. | The project states no `without`, so the layout needs these files. |
| a name that [check] without does not take | `[check] without` names `cla.md`: `check.py: [check] without names cla.md, and it takes cla, license, workflows`. | It names `cla`. |
| a list of changes that git cannot make | The base is a commit that git does not know: `git diff nowhere:`, and the text of git. | The branch has no base. |
