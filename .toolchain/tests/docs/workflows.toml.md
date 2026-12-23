# .toolchain/tests/cases/workflows.toml

The group `workflows` checks `.toolchain/tools/workflows.py`.
The first case checks the workflows of the template.
The next cases write a small project into `{case}/p` with `files`: `.toolchain/project.toml` and one workflow.

| Case | Claim | False variant |
| --- | --- | --- |
| the workflows of the template | `workflows.py` finds no fault in the 6 workflows of the template: `no fault in 6 workflows`. | A project whose `ci.yml` lacks the target `aarch64-windows-gnu`. |
| a target that a workflow does not build | A `ci.yml` with 5 targets: `.github/workflows/ci.yml: the matrix does not build aarch64-windows-gnu`. | The same file with the 6 targets. |
| a name that is not a target | A `ci.yml` with the 6 targets and `riscv64-linux-gnu`: `.github/workflows/ci.yml: riscv64-linux-gnu is not a target of the project`. | The 6 targets only. |
| a workflow with no matrix | A `cla.yml` with no line `- target:` makes no fault. | The file gets the line `- target: x86_64-linux-gnu`, so its matrix lacks 5 targets. |

### The full gate

`.toolchain/tests/data/workflows/rules.py <root> <seeds>` checks 1 rule over generated workflows and documents.
The rule `the full gate`: `gate_faults` names each command that checks the code and that *The full gate* does not name.
It names only those. *The full gate* is a section of `docs/contributing/tests.md`.
Each seed makes 64 sets of 1 or 2 workflows and a document. A command is in a step, in a block of steps, or in the gates of a matrix.

| Row | Mode of the false input |
| --- | --- |
| each run of the gates of a matrix is a command of the full gate | `no-matrix` |
| the order of the words of a command does not count | `no-order` |
| a command ends before its first word with a variable or a placeholder | `no-stop` |
| a command named after the section of the full gate is not in it | `whole-doc` |
| a command named outside the section of the full gate is not in it | `no-section` |
| analyze.py is a command of the full gate | `no-tool` |
| only check, test and pack of project.py are commands of the full gate | `all-verbs` |
