# .toolchain/tests/cases/ci_setup.toml

The group `ci_setup` checks `.toolchain/tools/ci_setup.py`.
A case cannot install a package or download an archive on each machine. Thus each case checks the commands that `ci_setup.py` writes, and runs none of them.
The needs of the cases are made up: no name of a real need, so the group stays free of every field.

The first case is a rule case and a table: `.toolchain/tests/data/ci_setup/rules.py <root> <seeds>`. Each line of its input is a mode, and each row runs 1 mode.
It runs the code of `ci_setup.py` in its own process, and gives it the settings in memory in place of `config_of`. Thus an input writes no file.
For each seed, it makes 16 projects with xorshift. A project declares some of the needs `alpha` to `echo`, each with a table for some of the systems `linux`, `darwin` and `windows`.
A table holds pinned packages or brews, a row of values for each processor, 0 to 2 archives and 0 to 2 commands. An archive has a url and a digest, at times with a placeholder, and at times a `file`, an `into` and members of 1 depth.
The project needs some of its needs in a random order, and runs on a random target of `.toolchain/toolchain.toml`.

The rule of the commands: `commands` gives the lines of the steps of `.toolchain/docs/ci_setup.py.md`, *The commands*, and no other line.
Then it makes 1 project for each refusal, with 1 trigger in it. The rule of the refusals: each trigger stops with its text of *Output*, and writes no command.
A need that is not declared and a target that runs on no machine go through `main`. The other triggers go through `commands`.

For each mode, it writes `seed <n>: <rule>: <fault>` for each input that breaks a rule. Then it writes `the reach of <kind>: <n>`, the count of the inputs of each kind, and `<rule>: <n> seeds, <n> fail`. It also writes the line `inputs:`.
A row claims 0 faults for the 2 rules, and a reach of 1 or more for each kind of its part. Thus a cut that the seeds do not reach fails its row too.
The input of each row is `kept`, and its false input is a mode that cuts 1 part of `ci_setup.py`, or of `expand` in `shared.py`. The rule writes `the cut <mode> finds no text of <file> to change` if the file no longer holds that part.

| Kind | The inputs |
| --- | --- |
| `apt`, `brew` | A Linux or a macOS target, and a need with packages or brews. |
| `no-packages` | A Linux or a macOS target, and needs with no packages or brews. |
| `empty` | No line: no need, or no need with a table for the system. |
| `shared`, `strip`, `whole` | An archive into the folder of an archive before it, an archive with members in folders, or an archive with no members in folders. |
| `windows`, `plain` | An archive on Windows, or on Linux or macOS. |
| `cpu-row` | A need with lines, and the second processor of its system. |
| `mixed` | A need with archives and commands. |
| `order` | 2 needs with lines, not in sorted order. |
| `undeclared`, `loose`, `depths`, `machine`, `key`, `identifier`, `placeholder` | The triggers of the refusals. |

| Mode of the false input | Cut |
| --- | --- |
| `no-sort` | The packages are not sorted. |
| `no-update` | No `sudo apt-get update`. |
| `no-empty` | No packages give an install with no package. |
| `no-shared` | Each archive makes its folder again. |
| `no-strip` | No `--strip-components`. |
| `no-whole` | `--strip-components=0` for members in no folder. |
| `plain-windows` | Windows unpacks with plain `tar`. |
| `windows-everywhere` | Each system unpacks with the `tar.exe` of Windows. |
| `first-cpu` | The placeholders take the first row of values. |
| `commands-first` | The commands of a need come before its archives. |
| `sorted-needs` | The needs give their lines in sorted order. |
| `no-loose`, `no-declared`, `no-depths`, `no-machine`, `no-key`, `no-identifier` | No check of the trigger of the refusal. |
| `no-placeholder` | `expand` gives an empty text for a placeholder with no value. |

The second case runs `ci_setup.py --root {case}` for the target `x86_64-linux-gnu`. It writes `.toolchain/project.toml` with `files`, and copies `.toolchain/tests/data/ci_setup/full/needs.toml` with `folders`.
Thus it reads the settings from files, and writes the commands to its output.

| Case | Claim | False variant |
| --- | --- | --- |
| the packages of each need in one install, then the commands of each need | 1 sorted install holds the pinned packages of the 2 needs, then the commands of each need come in the order of `[ci] needs`. | The project needs only `alpha`. |

The workflows run the commands for real: the projects that state needs prove them on each runner.
