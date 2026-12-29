# checks/check.py

`check.py` runs every check of the project, and tells which checks failed.
The command `check` of `project.py` runs it.

## main

`main` does these steps:

1. It reads the options `--root`, `--commits` and `--remote`, and the configuration.
2. It runs each tool of `TOOLS` in the order of `TOOLS`, with the Python that runs `check.py`. It skips a tool that `[check] without` removes: *Without*.
3. Before a tool runs, `main` writes the name of the file of the tool.
4. It gives `--root <root>` to each tool. It gives `--commits <range>` only to `commit_messages.py` and `handwritten_tests.py`.
5. A tool fails if it ends with a status that is not 0.
6. With `--remote`, it writes `github_settings.py`, and runs it: `.toolchain/docs/github_settings.py.md`. It needs `gh`, so no check runs it without `--remote`.
7. It writes `affected_tests.py`, and runs `scope`, after the tools.
8. If a tool or `scope` failed, `main` stops: `failed: <tools>`. Else it writes `every check passes`.

`<tools>` is the names of the tools that failed, in the order of `TOOLS`, then `repository` and `scope`, with a space between two names.

`TOOLS` names the tools in the order of the first table of *The tools*.

`main` runs the tools of the toolchain in `HERE`. Thus these tools check the project in the root.
A tool that is not there fails, because Python cannot run it.
A failure does not stop the other checks. Thus the output shows the faults of every check.

## The tools

The document of a tool is `.toolchain/docs/<tool>.py.md`. It gives each message and each exception.

| Tool of `TOOLS` | What it refuses |
| --- | --- |
| `project_layout` | A wrong place or name of a file, or a file that is needed and is not there. |
| `github_workflows` | A workflow that leaves out a target or a gate, and a command that the section of the full gate does not name. |
| `forbidden_text` | A character, a word or a call that the project refuses. A comment in the wrong form. A name that a body defines 2 times, and a case file that is no TOML. |
| `simplified_english` | A sentence that breaks a counted rule of STE, and a wrong readme. |
| `pseudo_code` | A block of pseudo code in the wrong form. |
| `document_links` | A path or a section that a document names and that is not there. |
| `repeated_text` | 1 passage in 2 documents. |
| `documented_names` | A public name that no document of `docs/extern` tells. |
| `license` | A changed or missing text of the license, and a file that keeps all rights. A file of code with no notice, and code of another holder with no license. A missing `cla.md`, and a readme that does not name a legal file. |
| `commit_messages` | A wrong message of a commit. |
| `handwritten_tests` | A hand-written row with no reason, a rule whose inputs no claim names, and a commit that raises 1 of the 2 numbers. |
| `copied` | A changed copy of a tool of the toolchain. |
| `machine_paths` | A path of 1 machine in a file. |
| `style` | C code that breaks a counted rule of the style. |
| `call_graph` | A cycle in the graph of the calls, a call of `setjmp`, and memory that is taken or freed outside of the start. |
| `python_style` | Python code that breaks a counted rule of the style. |
| `standalone_parts` | A part that does not pack alone. |
| `environment_variables` | A test that takes an input from the environment. |

These tools also find faults, or help a command that does:

| Tool | Who runs it | What it does |
| --- | --- | --- |
| `affected_tests` | `check`, CI | Gives the groups that test a changed file, and refuses a changed file of code that no group tests. |
| `github_settings` | `check --remote` | Compares the settings of GitHub with the rules. |
| `branch_coverage` | `test --branches` | Finds a branch that no case runs. |
| `fault_switches` | `test --branches` | Gives the branches that a cut leaves out. It finds no fault. |
| `unmeasured_files` | `test --branches` | Finds a file with a condition and no probe. |
| `resource_leaks` | `test --leaks` | Finds a resource that a case does not give back. |
| `clang_tidy` | CI | Runs `clang-tidy` on the C code. |

## Without

`[check] without` of the configuration names the parts of the template that a project does not have. `SWITCHES` gives the names that it takes.

| Name | What `check.py` and `project_layout.py` remove |
| --- | --- |
| `contributor_agreement` | The files `cla.md`, `.github/workflows/cla.yml` and `docs/contributing/agreement.md` are not needed. |
| `license` | `license.py` does not run, and the file `license` is not needed. |
| `github_workflows` | `github_workflows.py` does not run, and the 4 workflows of `.github/workflows` are not needed. |

A different name stops the check: `[check] without names <name>, and it takes contributor_agreement, license, github_workflows`.

## scope

`scope` runs `affected_tests.py` on the paths that the branch changes, as the workflow of a pull request does. Thus a path that no case group tests fails here, before CI.

1. It finds the commit that `HEAD` shares with `[branches] work` of `origin`, or with `[branches] work`: `.toolchain/docs/toolchain.toml.md`, *[branches]*. With no repository or no such commit, it passes.
2. It lists the paths that differ from that commit: the commits of the branch and the changes not yet committed.
3. It writes the list into a temporary folder, and runs `affected_tests.py` with `--changed`, and with `--into` and the branch.
4. It fails if `affected_tests.py` ends with a status that is not 0. `affected_tests.py` writes the path that no group tests.

## Functions

| Function | Result |
| --- | --- |
| `without(settings)` | Gives the names of `[check] without`, as *Without* tells. |
| `scope(root, into)` | Tells if `affected_tests.py` finds a group for each changed path, as *scope* tells. |
| `main()` | Runs the checks, as *main* tells. |
