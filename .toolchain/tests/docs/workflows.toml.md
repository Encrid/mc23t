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

`.toolchain/tests/data/workflows/rules.py <root> <seeds>` checks 2 rules over generated workflows and documents.
The rule `the full gate`: `gate_faults` names each command that checks the code and that *The full gate* does not name.
It names only those. *The full gate* is a section of `docs/contributing/tests.md`.
Each seed makes 64 sets of 1 or 2 workflows and a document. A command is in a step or in a block of steps.

The rule `the jobs`: `job_faults` names each gate that a target does not run, runs 2 times, or names with no step.
Each seed makes 64 workflows of 1 to 3 targets, with 1 to 5 gates. The gates of a target are in 1 or 2 jobs. At times a target names no gate.

| Row | Mode of the false input |
| --- | --- |
| the order of the words of a command does not count | `no-order` |
| a command ends before its first word with a variable or a placeholder | `no-stop` |
| a command named after the section of the full gate is not in it | `whole-doc` |
| a command named outside the section of the full gate is not in it | `no-section` |
| analyze.py is a command of the full gate | `no-tool` |
| a script of the project is a command of the full gate | `no-own` |
| only check, test and pack of project.py are commands of the full gate | `all-verbs` |
| a gate that no job of a target runs is a fault | `no-lost` |
| a gate that 2 jobs of a target run is a fault | `no-twice` |
| a gate of a job that no step runs is a fault | `no-step` |
| a target of the matrix that names no gate is a fault | `no-bare` |
| the gates of a target can be in more than 1 job | `one-job` |
| the keys of a job of the matrix can be in each order | `target-first` |
| an empty line or a comment does not end a job of the matrix | `no-gap` |
| a comment after a key is no part of its value | `no-note` |
| a target in the with of a step is no job | `each-target` |
