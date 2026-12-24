# .toolchain/tests/cases/test.toml

The group `test` checks `.toolchain/tools/test.py`.
The first 14 cases use the keys of a case. Their commands are short Python programs, thus they need no build.
The other cases run `test.py` on a project in `{case}`. Their `folders` copy the files of `.toolchain/tests/data/test` into it.

| File | Content |
| --- | --- |
| `.toolchain/project.toml` | A project with no artifact, and a timeout of 60 seconds. |
| `note.txt` | The line `written at the prompt`. |
| `held_put/holder.py` | A program that opens a file, writes `open`, and waits for a line. It then reads the file by the handle that it holds and by its path, and writes both. On Windows, the handle shares the read, the write and the delete. |
| `held_put/new.txt` | The line `new`. |
| `false/*.toml` and `uses/false/plain.toml` | The false input of a row: the fixture of the same name, with one change, which the row names. It keeps the name of the file and of each case, so the false variant fails only by that change. |
| `passes.toml` | The case `passes`, which passes. |
| `fails.toml` | The case `fails`, which ends with the status 1. |
| `table.toml` | The table `greet` with 3 rows, which claims the status 0. Its command answers each name with `hello, <name>`, and an empty line with `no name`. Each program of a table writes `row <n>:` before each answer, and `row <n> done` after it. |
| `table_none.toml` | A table with `rows = []`. |
| `table_false.toml` | A table that also states `false`. |
| `table_short.toml` | A table whose first row has no `false`. |
| `table_status.toml` | A table whose first row claims `status`. |
| `table_mute.toml` | A table whose first row has `claims = {}`. |
| `table_silent.toml` | The table of `table.toml` with no `claims` for its run. |
| `tabled/project.toml` | The project of `project.toml`, with `tables = true` in `[test]`. |
| `own_word.toml` | The case `worded`, which states `process = "speed"`. |
| `systems.toml` | The case `on windows`, with `systems = ["windows"]`, and the case `on posix`, with `systems = ["posix"]`. Each passes. |
| `false/systems.toml` | The same 2 cases, with no `systems`. |
| `systems_wrong.toml` | The case `on linux`, with `systems = ["linux"]`. |
| `own_script.toml` | The case `silent`, which states `process = "script"` with no `script` and no `stdin`. |
| `table_own.toml` | The table of `table.toml`, which also states `process`. |
| `alone.toml` | The case `alone`, which has no false variant. |
| `removes.toml` | The case `removes`, whose script removes `gone.txt` of its folder. No case writes that file. |
| `false/removes.toml` | The case `removes` of `removes.toml`, with `files` that writes `gone.txt` first. |
| `puts.toml` | The case `puts`, whose script puts `here.txt` onto `a.txt` and `gone.txt` onto `b.txt`. Its `files` write `here.txt`, and no case writes `gone.txt`. |
| `false/puts.toml` | The case `puts` of `puts.toml`, with `files` that writes `gone.txt` too. |
| `puts_folder.toml` and `false/puts_folder.toml` | The case `puts`, whose script puts the folder `gone` onto `b.txt`. Its `files` write `here.txt` and `gone/x.txt`. In `false/puts_folder.toml`, the script puts `gone/x.txt`. |
| `silent.toml` | The case `silent`, which claims nothing. |
| `apart_value.toml` | The case `apart`, with `apart = "yes"`. |
| `crash_value.toml` | The case `crash`, whose false variant has `crash = "yes"`. |
| `apart_rows.toml` | The case `apart`, with `apart = true` and no `rows`. |
| `colour.toml` | The case `colour`, which has the key `colour`. |
| `signals.py` | A program that writes `ready`, reads a line, and writes `done`. It writes `paused` before `done` if 1 second went by after `ready`. It writes each line with no buffer, so a signal that comes during a write cannot make a write inside a write. |
| `signals.py`, the signals | For each signal, `signals.py` writes `got <signal>`. After a hang-up it ends with 0. If it cannot write `done`, it ends with 3. |
| `signals.py`, the wait for the line | On a system other than Windows, `signals.py` waits with `select` on the input and on the wakeup fd of `signal.set_wakeup_fd`, before it reads the line. A signal can come after the last check of the flags of Python and before `read` starts. Then `read` blocks, and the handler does not run until the line comes. The cause is in Python: "the low-level signal handler sets a flag which tells the virtual machine to execute the corresponding Python signal handler at a later point (for example, at the next bytecode instruction)", https://github.com/python/cpython/blob/3.13/Doc/library/signal.rst. A call checks the flags only after it returns: "macro(CALL) = _SPECIALIZE_CALL + unused/2 + _CALL + _CHECK_PERIODIC;", https://github.com/python/cpython/blob/3.13/Python/bytecodes.c. The low-level handler writes the wakeup fd, so `select` returns, and the check after it runs the handler: "This can be used by a library to wakeup a poll or select call, allowing the signal to be fully processed", https://github.com/python/cpython/blob/3.13/Doc/library/signal.rst. On Windows, the handler of the console runs on its own thread, so it has no such wait. |
| `unknown_signal.toml`, `closed_input.toml`, `zero_pause.toml` and `ignored_termination.toml` | Each has one case with a value that a script or `ignore` does not allow. |
| `interrupt_termination.toml`, `after_hang_up.toml` and `wait_after_close.toml` | Each has one case with a script that cannot run the same way on each system. |
| `deaf.toml` and `late/project.toml` | The case `deaf`, which ignores its interrupt and waits 9 seconds, the case `deaf ends`, which ignores it and ends by itself, and a timeout of 2 seconds. |
| `later/project.toml` | An artifact that links `linked.txt`, which is not there. Its kind has `unlinked` steps. |
| `nowhere/project.toml` | The project of `.toolchain/project.toml`, and the target `nowhere`, whose `runs_on` is empty. |
| `port/project.toml` and `unported.toml` | A project whose variable `address` holds `{port}`. The case `unported` names `{address}` only. |
| `patterned.toml` | The case `patterned`, whose `folders` copy each file of the pattern `data/*.txt` into `{case}/got`. |
| `met.py` | A program that writes its mark into a folder, and looks for the mark of another case for some seconds. With `meet`, it ends with 0 if it sees the mark. With `apart`, it ends with 0 if it does not see the mark, and then removes its own mark. |
| `order_2.toml` | The case `quick`. |
| `slowed/project.toml` and `badslow/project.toml` | The project of `.toolchain/project.toml`, with `[test] slow` of 0, or of -1 in `badslow`. |
| `envied/project.toml` and `badenv/project.toml` | The project of `.toolchain/project.toml`, with `[test] env` of `MARK = "on"`, or of `MARK = 1` in `badenv`. |
| `env_show.toml` | The case `mark`, which writes the variable `MARK`, and claims `on`. |
| `floored/project.toml`, `unfloored/project.toml` and `badfloor/project.toml` | The project of `.toolchain/project.toml` with `memory_floor` 2 to the power 62, 0, and -1. |
| `linked.toml` | The case `linked`, which places `{build}/prog.txt` into `{case}/got` and writes if the placed file is the same file as its source. |
| `writer.toml` and `false/writer.toml` | The case `writer`, which places `{build}/prog.txt` into `{case}/got`. In `writer.toml` its command opens the placed file and writes `changed`; in `false/writer.toml` it writes a new file and renames it over the placed one. |
| `overwritten.toml` | The case `overwritten`, which places `{build}/prog.txt` into `{case}/got`, and whose `files` write `changed` into the placed file. |
| `uses/project.toml` | The project of `.toolchain/project.toml`, with the use `gpu` for `src/gpu/**` and the use `display` for `src/screen/**`. `uses/one` has only `gpu`, `uses/none` gives `gpu` no pattern, `uses/nofile` gives it `src/none/**`, and `uses/nouse` has no use. |
| `uses/drawn.toml`, `uses/both.toml` and `uses/plain.toml` | The cases `drawn`, `both` and `plain`, which pass. Their groups test `src/gpu`, `src/gpu` and `src/screen`, and `src/other`. |
| `uses/probe.toml` | The case `probe`, which writes `taken` if another process holds the lock of `gpu`, and `free` if not. |
| `uses/apart_one.toml` and `uses/apart_two.toml` | The cases `one stays apart from two` and `two stays apart from one`, which look for each other for 2 seconds with `met.py apart`. Their groups test `src/gpu`, and `src/gpu` and `src/screen`. |
| `uses/crash.py` | A program that holds the lock of `gpu` in another process, kills that process or not, and then tries the lock. It writes `free` if it gets the lock, and `taken` if not. |
| `refusal/project.toml` and `badrefusal/project.toml` | The project of `.toolchain/project.toml`, with `[test] refusal` of `^tool: refused: `. In `badrefusal`, the pattern has a parenthesis that does not close. |
| `rule.py` | A rule program. It reads the seeds from the file that its second argument names. For each seed, a xorshift generator makes a list of 0 to 11 numbers. The rule: a list turned 2 times is the same list. The mode `broken` is the mutant: it drops an item of a list of more than 5 numbers, and writes `seed <n>: <fault>`. The mode `silent` drops the item too, and writes no seed. The program writes `<seeds> seeds, <failed> fail`. |
| `rule_count.toml`, `rule_unused.toml` and `rule_wrong.toml` | A rule case on `rule.py`. `rule_count.toml` has 2 seeds, and claims `5 seeds, 0 fail`. `rule_unused.toml` states seeds and holds no variable seeds. `rule_wrong.toml` has the seed -1. |
| `sanitized.toml` and `false/sanitized.toml` | 5 cases that each write 1 line of a sanitizer or of `assert`, then `done`: `ERROR: AddressSanitizer`, `runtime error:`, `ERROR: LeakSanitizer`, `Assertion <text> failed.` and `Assertion failed:`. In `false/sanitized.toml`, the lines name the sanitizers, but are no errors. |
| `rule_claimed.toml` and `rule_false_only.toml` | A rule case whose claim `has` holds `{seeds}`, and a rule case whose `{seeds}` is only in the run of its false variant. |
| `refused_empty.toml` and `false/refused_empty.toml` | A case named `empty` whose claim `refused` holds a text of 1 space. In `false/refused_empty.toml`, it holds `the size is 0`. |
| `trees.py` | A program of a table that builds a project with `test.py --build`, and then runs `test.py` on it, with the words of `-k` that it gets. Between the 2 runs, it gives each program of the fail tree a time 2 s later. It writes the last line of the build, whether the fail tree has its program after the build, and the status and the last line of the run. For each row, it writes whether the run kept that program, built it, or has none. With the input `bytes`, it compares the size and the start of the SHA-256 of each program. With `times`, it also compares the time, as it is after the change. When the program changed, it writes `changed: <path>: <before>, then <after>`, then each line of the run with the prefix `the run said: `. These lines come before the line of kept or built. Thus a run that builds it again tells what changed. |
| `foreign.py` | A program of a table that runs `test.py --target <target> --build --branches --leaks` on a project, with the words of `-k` that it gets, for each target that does not run here. The build of zig and the 3 writers of the trees are stand-ins that only tell their target, so the case compiles nothing. Before a pull request, step 4 of `docs/contributing/pull_request.md` builds the real trees. For each row, it writes each different answer: `ended with <status>: <last 2 lines>`. With the input `refused` or `trees-refused`, step 1 or the step of the trees has the old refusal, `build.ready(args, True)`. With `no-trees`, `changed` builds no tree. |
| `built_trees.py` | A program that runs `test.py` with the arguments that it gets on a project, and writes its status and its last line. Then for each tree of `fail`, `branches` and `leaks`, it writes `there` if the tree holds a file, else `missing`. |
| `picked.toml` | 3 cases of the program of `fail/failed`: `plain` states `fail` nowhere, `flipped` states `fail` only in its false variant, and `failing` states `fail`. |
| `swept.py` | A program that runs `measured` and `tallied` of `test.py` with stand-ins of the build, of `test` and of the reports. With `pass`, `test` gives no failed case. It writes whether the seeds folder of the run is still there after each. |
| `templated.py` | A program that copies `.toolchain/project.toml` of the template into the case with the name `templated` and with each target of `.toolchain/toolchain.toml`, so that the case runs on each host of CI, and runs `test.py` on the case. |
| `worlds.py` | A program that runs `masked` of `test.py` on a table of 4 rows with 1 bit, with a `raced` of its own. With `all`, the false input of row 0 takes the answers of each later row. With `none`, it takes no answer. With `alone`, the row 1 fails in each world, also with no false row. It writes the count of runs and the verdict of each row. |
The cases of the parts run `test.py` on `.toolchain/tests/data/build/family`, as `.toolchain/tests/docs/build.toml.md` tells, or on `.toolchain/tests/data/test/parted`.
`parted` has the parts `alpha` and `beta`, each with a program and a group. The folder of `beta` is `deep/beta`.
The cases of `alpha` reach both sides of its condition. The case of `beta` reaches one side, and keeps one block of memory.
The project exempts that side and that block, so a run of `alpha` meets two exemptions of a different part.

| Case | Claim | False variant |
| --- | --- | --- |
| a script | The script waits for `? name`, puts `note.txt` and types `you`. The lines come in order, and the file is there. | The script types `nobody`, and puts no file. |
| a put replaces a file that the program holds open | `holder.py` holds `x.txt` open, and the script puts `new.txt` onto it. The handle still reads `old`, and the path reads `new`. | The script puts no file. |
| a put of 3 files makes each copy before a rename, and lands the first file last | `landed.py` writes an 8 MiB `{case}/big.bin`, writes `ready`, and reads the listings of the folders, which open no file. It reads a listing again after an error other than a missing file, for up to 10 seconds, then it stops. When the 60 seconds of its wait end first, it stops and names the end of the wait. The script puts `big.bin` onto `a.txt`, `b.txt` and `c.txt`. When a target first changes, each other target is new, or its copy `<case>.put<n>` has each byte: `yes`. When `a.txt` is new, so are `b.txt` and `c.txt`: `2 of 2`. | The put of `a.txt` alone: `b.txt` and `c.txt` stay old and have no copy, so the first claim gives `no`, and the second `0 of 2`. A put that copies and renames each file in turn fails the true case too, but not in each run: the miss grows with the load. |
| a helper | The command writes the line that the helper wrote into a file. | No helper. |
| a variable of the environment, given | `env` gives `C23_SAID` the value `port {port}`. | No `env`. |
| a variable of the environment, taken away | `env` removes `ZIG_LOCAL_CACHE_DIR`, thus the command writes `unset`. | No `env`. |
| a script that removes a file | The script removes `gone.txt` that `files` wrote, thus the command writes `False`. | The script removes no file. |
| a script that removes a file that does not exist | `test.py` on the case of `removes.toml`, whose script removes `gone.txt` that no case wrote, stops: `the script removes <path>/gone.txt, and it does not exist`, with no traceback. | The case of `false/removes.toml` writes `gone.txt` first. |
| a script that removes a file that does not exist waits for the killed program before it stops | `killed.py gone` calls `scripted` with stand-ins of the program and of its watch, which note each call. The script removes `gone.txt`, which is not there: `calls before the stop: cancel, kill, wait`, then the stop. An exit of Python before the wait can write an error of a closed handle, but only in a race, so a run of the program does not prove the wait. | `killed.py here`: the file is there, and the script removes it: `calls before the stop: none`, and `stop: no stop`. |
| a script that puts a file that does not exist | `test.py` on the case of `puts.toml` stops before the first copy: `the script puts <path>/gone.txt, and it does not exist`, with no traceback. | The case of `false/puts.toml`. |
| a script that puts a folder | `test.py` on the case of `puts_folder.toml` stops before the first copy: `the script puts <path>/gone, and it is not a file`, with no traceback. | The case of `false/puts_folder.toml`, which puts a file of the folder. |
| a folder of files | `folders` copies `note.txt` into `{case}/in`. | The folder is empty. |
| a script that sends an interrupt | The script waits for `ready`, sends an interrupt, and waits for `got`. The output has `got interrupt`, then `done`. | The script sends a hang-up. |
| a script that sends a termination | The output has `got termination`, then `done`. | The script sends an interrupt. |
| a script that sends a hang-up | The output has `got hang-up`, and no `done`. | The script sends an interrupt. |
| an interrupt that the command ignores | `ignore` is `["interrupt"]`, so the output has no `got interrupt`. | `ignore` is empty. |
| a script that closes the output | The script closes the output after `ready`, thus `signals.py` ends with 3. | The script closes nothing. |
| a step with no wait that pauses | The second step has no `wait`, and pauses 2 seconds. The output has `paused`. | No second step. |
| a case with no false variant | `test` stops: `the case alone has no false variant`. | `false/alone.toml`: `alone` has a false variant. |
| a case whose apart is not true or false | `test` stops: `the case apart states apart 'yes', and it must be true or false`. | `false/apart_value.toml`: `apart` has no `apart`. |
| a false variant whose crash is not true or false | `test` stops: `the false variant of the case crash states crash, and it must be true or false`. | `false/crash_value.toml`: `crash` has no `crash`. |
| a case with apart and no rows | `test` stops: `the case apart states apart, and it has no rows`. | `false/apart_rows.toml`: `apart` has no `apart`. |
| a case that claims nothing | `test` stops: `the case silent claims nothing`. | `false/silent.toml`: `silent` claims the status 0. |
| a case with a key that no case has | `test` stops: `a case has no key colour`. | `false/colour.toml`: no `colour`. |
| a signal that is not known | `test` stops: `the case unknown sends stop`. | `false/unknown_signal.toml`: `unknown` ignores the interrupt, and gets it after its line `ready`. |
| a close of the input | `test` stops: `the case input closes input`. | `false/closed_input.toml`: the script closes the output. |
| a pause of no time | `test` stops: `the case zero pauses 0`. | `false/zero_pause.toml`: a pause of 0.1 seconds. |
| an ignored termination | `test` stops: `the case deaf ignores ['termination']`. | `false/ignored_termination.toml`: `deaf` ignores `interrupt`. |
| an interrupt and a termination in one script | `test` stops: `the case both sends an interrupt and a termination`. | `false/interrupt_termination.toml`: only the interrupt, after the line `ready` of a command that ignores it. |
| a signal after a hang-up | `test` stops: `the case after sends a signal after a hang-up`. | `false/after_hang_up.toml`: only the hang-up. |
| a wait after a close of the output | `test` stops: `the case blind waits for a line after it closes the output`. | `false/wait_after_close.toml`: no wait. |
| a program that ignores the interrupt of its script fails, at its limit or by its claim | `deaf.toml`: `deaf` runs past its limit, and `deaf ends` ends with the status 1. Neither one is as written. | `false/deaf.toml`: each one hears the interrupt. |
| no case | `test` writes `no case: tests/cases holds no case`, and ends with 0. | `passes.toml`. |
| a target that does not run here | `nowhere/project.toml` is the project. `test --target nowhere` stops: `nowhere does not run here`. | No `--target`. |
| --build takes each target that does not run here, and asks for the build of its artifacts and its trees | `foreign.py` on `fail/failed` with `-k second`. Each target gives 1 same answer: the command ends with 0, and asks for the build of the artifacts of that target and of its trees fail, branches and leaks. | `refused`: step 1 refuses the target. `trees-refused`: the trees of `--branches` and `--leaks` refuse it. `no-trees`: no tree is built. |
| --build builds each artifact and runs no case | With `fails.toml`, `--build` writes `built 0 artifacts`, and the case `fails` does not run. | With no `--build`, `fails` runs and fails. |
| --build stops when an artifact is not linked | In `later`, `--build` stops: `the cases need what is linked: later`. | `linked.txt` is there. |
| --build with --break stops | `--build builds each artifact and runs no case: it takes no --toolchain or --break`. | `--build` alone. |
| a case that needs what is not linked | `test` writes `compiled, not linked: later:`. Then it stops: `the cases need what is linked: later`. | `linked.txt` is there. |
| the cases whose name holds a text | `test -k second` runs `second case` of `two.toml`, and not `first case`. | `-k first`. |
| a text that no name holds | `test -k nothing` stops: `no case has nothing in its name`. | `-k second`. |
| a project with no copies | The `.toolchain/project.toml` of the project has no `[test] copies`: `test` stops. | The project gives `copies = 1`. |
| a case that holds no port gets no port | The case `unported` holds no `{port}`, so `{address}` has no value: `test` stops with `no variable {port} for 127.0.0.1:{port}`. | `false/unported.toml`: `unported` names `{port}` too. |
| the groups of a part | `test --part alpha` on `family` runs the group `alpha/alpha`, and not `beta/beta`. | `--part beta`. |
| the groups of a part in a deep folder | `test --part beta` on `parted` runs the group `deep/beta/beta`, and not `alpha/alpha`. | `--part alpha`. |
| a part with no group | `test --part gamma` on `family` stops: `no case group is in the parts gamma`. | `--part alpha`. |
| the branches of a part | `test --branches --part alpha` on `parted` probes only `alpha`, and does not read the exemption of `beta`: `branches: 3 branches, 3 reached`. | No `--part`: 6 branches. |
| the leaks of a part | `test --leaks --part alpha` on `parted` runs the 2 cases of `alpha`, and does not read the exemption of `beta`: `leaks: 2 cases, 2 give back what they take`. | No `--part`: 3 cases. |
| a changed run makes each part after the parts that it uses | `test --branches` on `.toolchain/tests/data/build/ordered` builds `zeta.txt` before `alpha.txt`, and writes `branches: 0 branches, 0 reached`. | `unordered`: the link of `alpha.txt` is not there. |
| a named group runs alone | `test --group deep/beta/beta` on `parted` runs that group, and not `alpha/alpha`. | `--group alpha/alpha`. |
| a named group that is not there | `test --group nowhere` on `parted` stops: `no case group nowhere`. | `--group alpha/alpha`. |
| a table with no row | `test` stops: `the table greet has no row`. | `false/table_none.toml`: 1 row. |
| a table with a false variant | `test` stops: `the table greet has rows, and a table has no key false`. | `false/table_false.toml`: no `false`. |
| a row with no false input | `test` stops: `a row of the table greet has no key false`. | `false/table_short.toml`: the first row has the false input `Bob`. |
| a row that claims a status | `test` stops: `a claim of a row has no key status`. | `false/table_status.toml`: the first row claims a line. |
| a row that claims nothing | `test` stops: `the row greet writes the name that it gets claims nothing`. | `false/table_mute.toml`: the first row claims a line. |
| a table that claims nothing for its run | `test` stops: `the case greet claims nothing`. | `false/table_silent.toml`: the run claims the status 0. |
| -k chooses the rows of a table | `test -k second` runs 1 row of `table.toml`: `table: 1 cases: 1 as written`. | `-k greet`, which runs the 3 rows. |
| a process that is no reason | `test` stops, also with no `tables`: `the case worded states the process speed`. | `false/own_word.toml`: `worded` states the process `status`. |
| a case runs only on the systems that it states | `test` on `systems.toml` writes `on {system}: as written`, `systems: 1 cases for another system: ` and `systems: 1 cases: 1 as written`. | `false/systems.toml`: both cases run, and none is left out. |
| a system that no target has is refused | `test` stops: `the case on linux states systems ['linux'], and each must be the system of a target: posix windows`. | `false/systems_wrong.toml`: `on linux` states `posix`. |
| a case that states the process script, with no script and no standard input | `test` stops, also with no `tables`: `the case silent states the process script, and it has no script and no stdin`. | `false/own_script.toml`: `silent` has a `stdin`. |
| a table that states a process, in a project with tables | `test` stops: `the table greet states process`. | The project with no `tables`. |
| a pattern of folders that matches no file stops the run | In the project of `uses/one/project.toml` with the group `patterned.toml`, `test` stops: `data/*.txt: no file matches the pattern`. | The file `{case}/data/a.txt` is there. |
| a group waits for the lock of its use | `locks.py` holds `gpu` in a helper, and `test` writes `drawn: waits for the use gpu, which another run holds`, then `drawn: 1 cases: 1 as written`. | The helper holds `display`. |
| a group with no use runs while a use is held | The helper holds `gpu`, and `plain` passes with no line of a wait. | `uses/false/plain.toml`: `plain` tests `src/gpu`. |
| a group takes its uses in the order of their names | The helper holds `display` and `gpu`. `both` waits for `display`, and not for `gpu`. | The helper holds only `gpu`. |
| a group holds the lock of its use while its cases run | `probe` writes `taken`. | `uses/nouse`: no lock is taken. |
| a group gives the lock of its use back after its cases | `drawn` and `both` pass in 1 run. | Only `drawn`. |
| a use with no pattern stops the run | `[test] uses: gpu has no pattern`. | `uses/one`. |
| a pattern of a use that matches no file stops the run | `[test] uses: src/none/** matches no file`. | `uses/one`. |
| 2 groups that share a use take turns in 1 run | With `--workers 2`, `apart_one` and `apart_two` share `gpu`, so their cases do not see each other. No line of a wait comes, since only 1 run holds the locks. | `uses/nouse`: the 2 cases run at the same time, and see each other. |
| a file of the build folder is placed by a link | The folder of the build holds `prog.txt`, and `linked` writes `True`: `linked: as written`. | `false/linked.toml`: the source is `prog.txt` of the project, and a copy is not the same file. |
| a file of a case does not write into a linked file | After `overwritten`, `{case}/out/prog.txt` still holds `p`. | `false/overwritten.toml`: the `files` write into `{build}/prog.txt`. |
| a case that writes into a linked build output fails | `writer` writes into the linked `prog.txt`: `writer: wrote into the build output <path>`, and `test` fails. | `false/writer.toml`: a rename leaves the build output as it was. |
| a case waits while the free memory is below the floor | With `floored`, no memory is ever enough, so `apart_one` and `apart_two` run one after the other with 2 workers, and pass. | `unfloored`: the 2 cases run at the same time, see each other, and fail. |
| a floor of memory that is no count of bytes stops the run | `badfloor`: `[test] memory_floor is a count of bytes, 0 or more`. | `unfloored`. |
| a count of 0 workers stops the run | `--workers 0`: `[test] workers and --workers are a count of 1 or more`. | `--workers 1`. |
| a run that is killed gives its lock back | `crash.py` kills the process that holds `gpu`, and writes `free`. | The process is not killed: `taken`. |
| a [test] slow below 0 stops the run | `badslow`: `[test] slow is a count of seconds, 0 or more`. | `slowed/project.toml`. |
| a [test] env with a value that is no text and no false stops the run | `badenv`: `[test] env: write a table of names, each with a text or false`. | `envied/project.toml`. |
| a [test] refusal that is no regular expression stops the run | `badrefusal`: `[test] refusal is a regular expression that matches a line of output that names a refusal`. | The project of `refusal`. |
| --masks with no --break stops the run | `--masks sets the worlds of the tables of --break: give --break too`. | `--break --masks all`. |
| a count of masks above 16 stops the run | `--masks 17`: `[test] masks and --masks are a count from 1 to 16, or all`. | `--masks 16`. |
| --seeds with --break stops the run | `--seeds adds seeds to a run of the cases: it takes no --break, --branches, --leaks or --build`. | No `--break`. |
| a count of 0 seeds stops the run | `--seeds 0`: `--seeds is a count of seeds from 1 to 100000`. | `--seeds 3`. |
| a case that states seeds and holds no variable seeds stops the run | `the case unused states seeds, and its run does not hold {seeds}`. | `false/rule_unused.toml`: the run holds `{seeds}`. |
| a seed below 0 stops the run | `the case wrong states seeds, and seeds is a list of 1 or more whole numbers from 0 to 2^63 - 1`. | `false/rule_wrong.toml`: the seed 1. |
| the refusal pattern of the template matches the lines of the sanitizers and of assert | `templated.py`: with the pattern of `.toolchain/project.toml`, each case of `sanitized.toml` fails: `refused, and no claim names it`. | `false/sanitized.toml`. |
| --seeds with no rule case in the run stops the run | `--seeds 2` on `passes.toml`: `--seeds adds seeds to the rule cases, and no case of the run states seeds`. | `rule_count.toml`. |
| a case with seeds, and with the word of the seeds in a claim, stops the run | `rule_claimed.toml`: `the case claimed holds {seeds} outside its run and the run of its false variant`. | `false/rule_claimed.toml`: no claim holds `{seeds}`. |
| a case with seeds only in the run of its false variant stops the run | `rule_false_only.toml`: `the case false only states seeds, and its run does not hold {seeds}`. | `false/rule_false_only.toml`: the run holds `{seeds}`. |
| a run of --branches or --leaks that passes removes the seeds of the run | `swept.py pass`: `measured` and `tallied` remove the folder. | `swept.py fail`: the folder is still there. |
| an empty refused text stops the run | `refused_empty.toml`: `the case empty has a refused text that is empty, and an empty text names each line`. | `false/refused_empty.toml`: the same case, with a text that is not empty. |
| a [test] refusal that is no text stops the run | `refusal = 1`: `[test] refusal is a regular expression that matches a line of output that names a refusal`. | `refusal = "1"`. |
| a [test] with no copies stops the run | `write [test] copies`. | `--copies 1`. |
| --branches stops when an artifact is not linked | A stand-in gives a counted tree whose artifact `later` is not linked: `the cases need what is linked: later`. | The stand-in gives a linked file. |
| --build builds the fail tree of the cases of the run, so their run changes no byte of it | `trees.py` on `fail/failed` with `-k second`: `and the trees fail`, the fail tree is there after `--build`, and the run ends with 0. Its 1 row: the run keeps each program, also when its time changes after `--build`. A rebuild that writes the same bytes again is no change. | `times`: the row also compares the time of each program. The run writes each program again with the same bytes and its first time, so the row finds it built. |
| --build with --branches and --leaks builds their trees too | `built_trees.py` on `fail/rowed`: the trees `branches, leaks`, no case runs, and the trees of `branches` and `leaks` hold files. | `--build` alone. |
| --build with -k builds no fail tree for a case that states fail nowhere | `built_trees.py` on a copy of `fail/failed` with `picked.toml`, and `-k plain`: no tree, and the fail tree is missing. | No `-k`, as if `--build` took no notice of it: the case `failing` gets the fail tree. |
| --build with -k builds the fail tree for a case that states fail only in its false variant | The same with `-k flipped`: `and the trees fail`, and the fail tree is there. | `-k plain`. |

The table `the picks of a run` runs `picks.py`, a rule case with the seeds 1 to 4. Each row names a mode, and each mode other than `dumped`, `built` and `picks` cuts 1 text of a tool.
A cut is a text replace in the source of `test.py` or `rewrite.py`, which the program then runs. If the text is not there, the program writes a line that says so, and the claim fails.

The dump rule: each seed draws a project of 2 parts, with programs that take their sources from 1 pool, and 1 archive.
It draws the programs that the picked cases run, and forces 2 programs that no case runs: 1 with a source of its own, and 1 of the other part with a source of a picked program.
`changed` of `test.py` gets the uses of the picked cases, and its `write` gives the jobs of `dump_jobs` of `rewrite.py`. `build.made` and `settled` are stubs, so nothing compiles.
The jobs must dump each source of the picked programs and of the archive, and no other source. Each source must have the parts of each artifact of the whole project that compiles it.
The reach is the count of the dropped sources, and of the sources that get a part from a program that no case runs.

The build rule: each seed draws the project of the dump rule. It also forces the picked program `pt` of the kind `tool`, whose file is `t_pt`, the program `pd` with `test = true`, and the file `pd` of the kind `file`, whose file is `pd`.
The case of `pt` runs it by the name of the artifact. `build.made` is a stub that keeps the names of the artifacts that it gets.
`changed` with the uses of the picked cases must build each picked program, each archive and the file, and no other artifact.
`built_of` with the cases of `-k` must also build each program with no `test = true`.
The reach is the count of the artifacts that `changed` drops, of the shipped programs that only `built_of` keeps, of the cases that name the artifact, and of the files with the name of a dropped program.

The pick rule: each seed draws groups of cases and tables, and 8 runs of options: only `-k`, only `--group`, or both.
Each `-k` is a word of a name, or the mark `c<n>` of 1 case. With `--group`, each `-k` comes from a name of a named group.
Each seed also forces 1 run with 2 named groups and a `-k` from each, and the same run with the `-k` `none`.
`options` of `test.py` reads the command line of each run, and `chosen_groups` picks the cases.
`--group` keeps only the named groups. In the kept groups, a case is picked whole if its name holds a `-k`. Else a table keeps the rows whose name holds a `-k`.
With no `-k`, each case of the kept groups stays. A `-k` that no name of the kept groups holds stops the run: `no case has <text> in its name`.
The reach is the count of the picks that only a later `-k` makes, of the names outside the named groups that a `-k` holds, and of the runs with `none`.

| Row | Claim | False variant |
| --- | --- | --- |
| a run with picked cases dumps only the sources that they need, with the parts of each artifact | The dump rule holds in each seed, and both reaches are 1 or more. | `whole`. |
| a run that dumps each artifact breaks the dump rule | `whole`: `changed` gives `write` the whole configuration, as it did. The jobs dump the sources of the programs that no case runs. | `dumped`. |
| a dump with the parts of the picked artifacts only breaks the dump rule | `parts`: `dump_jobs` takes no part from the artifacts outside `dumped`. A shared source loses a part. | `dumped`. |
| a run with picked cases builds only the artifacts that they need, and a build of -k also the shipped programs | The build rule holds in each seed, and each of its 4 reaches is 1 or more. | `made`. |
| a run that builds each artifact breaks the build rule | `made`: `changed` gives `build.made` the whole configuration, as it did. | `built`. |
| a build of -k that builds each artifact breaks the build rule | `every`: `built_of` builds the whole configuration. | `built`. |
| a build of -k with no shipped program breaks the build rule | `unshipped`: `built_of` keeps no program that no case runs. | `built`. |
| a search by the name of the file only breaks the build rule | `stem`: `needed_only` finds an artifact only by the name of its file, so the case of `pt` finds no artifact. | `built`. |
| a keep by the file name of an artifact that is not a program breaks the build rule | `twin`: `needed_only` keeps each artifact whose name is the file name of an artifact that is not a program, as it did. It keeps the dropped program `pd` with the file `pd`. | `built`. |
| a search by the last output in a text only breaks the build rule | `last-output`: `stems` gives only the last name in a text, as it did. The case of `pu` names 2 outputs in 1 text, and `pu` is the first. | `built`. |
| a true run that builds the programs of the false variants breaks the build rule | `false-named`: `run_of` also gives the false variant to a true run, as it did. Only the false variant of the first case names the program `pf`. | `built`. |
| a true run that builds the programs of the false inputs of rows breaks the build rule | `false-row`: `run_of` keeps the `false` of each row. If the first picked program is `p0`, `pf` is the false input of a row. | `built`. |
| a case of the kept groups is picked if one of the -k is in its name | The pick rule holds in each seed, and each of its 3 reaches is 1 or more. | `first`. |
| a pick by the first -k only breaks the pick rule | `first`: `chosen` reads only the first `-k`. | `picks`. |
| a -k that keeps only its last value breaks the pick rule | `stored`: `options` reads `-k` with no `append`, as it did. | `picks`. |
| a -k that picks outside the named groups breaks the pick rule | `wide`: with `-k`, `chosen_groups` keeps each group, also with `--group`. | `picks`. |
| a run that goes on past a -k that no name holds breaks the pick rule | `quiet`: `chosen` does not stop for such a `-k`. | `picks`. |

## The report of a run

`.toolchain/tests/data/test/report_rule.py <root> <seeds> <folder>` runs `main` of `test.py` on generated projects. *The frame* of `.toolchain/tests/docs/citations.toml.md` gives what each run does.
Each seed has 32 projects. A project has groups of cases, tables and rule cases, the settings of `[test]`, and a command line with or without `--break`, `--copies`, `--rounds`, `--masks` and `--seeds`.

No program starts. A stand-in plays the end and the lines of each command, with the seconds that each line takes. It gives the clock, the limit and the random numbers too, and the build makes nothing.
The input of a command goes through a pipe of 64 KiB, so a tool that writes and reads in 1 thread stops there.
A mixed deck gives the ends and the faults, so the projects of a seed have each one.

The first 2 projects have 2 cases that wait for each other. The next 8 have a group that breaks a rule on the reason of a process, or almost.
Project 24 adds 5000 seeds to a rule case, and passes.
The next 6 have a case and a table with 3 copies. Each copy has an end and a text of its own, and at least 1 copy of each fails.
The first 10 projects, project 24 and the last 2 together make each end that a row claims, for each seed. So no row holds by chance.

The rule: `test.py` writes the report of the model, and stops with its text. It also leaves the folders, the file `said.txt` and the files of seeds that the model gives.

| Row | Mode of the false input |
| --- | --- |
| a kill of a table is 1 result for each row, and no verdict | `no-result` |
| the status of a shell for a kill is a kill | `no-shell` |
| a status below 0 of a table is a kill | `no-signal` |
| a kill names the last row that the command reached | `no-last-row` |
| a case that claims no status and is killed has no result | `no-asked` |
| a kill of a case with no rows is no result | `case-kill` |
| the status of a shell for a kill of a case is no result | `case-shell` |
| a status below 0 for a kill of a case is no result | `case-minus` |
| a status that is almost the one of a kill is not one | `case-odd` |
| a case that claims the status of its kill holds | `case-claim` |
| a crash fails its case | `no-crash` |
| a false variant that states a crash and does not crash fails | `no-stated` |
| a crash that a false variant states must be a crash | `no-calm` |
| a claim status_not does not name a crash | `not-stated` |
| the status of a shell for a crash is a crash | `no-shells` |
| a panic that ends with 3 is a crash | `no-panic` |
| a program that ends with 3 and no panic does not crash | `each-three` |
| a crash after the last answer of a table fails its rows | `no-table` |
| a killed table writes 1 line, and not 1 line for each row | `rows-told` |
| a killed world fails its table | `no-world` |
| a killed world keeps the verdict of a row that fails by itself | `no-other` |
| a run that does not end in time fails | `no-limit` |
| the limit of a table starts again at each answer | `one-limit` |
| a case that fails prints its status and its output | `no-print` |
| a byte that is no text is printed as a mark | `no-byte` |
| the ends of the lines of Windows are the ends of the lines of a claim | `returns` |
| a line that [[test.rule]] forbids fails the case | `no-rule` |
| a group that the rule exempts can write that line | `no-exempt` |
| a false variant whose claims hold fails the run | `still-passes` |
| a run writes the output of its cases to said.txt | `no-said` |
| a run with --break writes no said.txt | `false-said` |
| the break run gives each row its false input | `true-again` |
| the inputs and the answers of a table can be longer than a pipe holds | `one-thread` |
| a table that holds runs again in the reverse order | `no-reverse` |
| a table that holds in both orders keeps the text of the first order | `last-order` |
| the claims of a table on its whole run count | `no-end` |
| the marks of an answer can have spaces around them | `no-spaces` |
| [test] env gives its variables to each case | `no-environment` |
| the env of a case replaces a variable of [test] env | `common-last` |
| each command gets PYTHONUNBUFFERED with the value 1 | `no-buffer` |
| a variable with the value false is taken away | `no-removal` |
| --copies and [test] copies give the count of copies | `one-copy` |
| a run with no --copies takes the count of [test] copies | `no-setting` |
| a case that runs alone has 1 copy | `case-alone` |
| a table that runs alone has 1 copy | `table-alone` |
| each world of a table that runs alone has 1 copy | `worlds-alone` |
| a case tells how many of its copies fail | `no-copies-told` |
| a row tells how many of its copies fail | `no-row-copies` |
| a row tells the fault of a copy that has a verdict, before the end of a different copy | `killed-copy` |
| the report of a table shows the first copy that fails | `copy-0` |
| the report of a case shows the first copy that fails | `last-copy` |
| --rounds runs the cases again, until a round fails | `one-round` |
| the cases of a group, and of 2 groups, run at the same time | `one-worker` |
| the groups write their verdicts in their order | `as-they-end` |
| the slowest case comes first in the list | `no-order` |
| the list has the 10 slowest cases only | `each-case` |
| a case above [test] slow writes the line of a slow case | `no-slow` |
| a case that takes the seconds of [test] slow is not slow | `slow-itself` |
| a run writes the time of all cases of each group | `group-time` |
| a case with no rows and no reason stops a project with tables | `no-reason` |
| a table that states a reason stops the run | `table-reason` |
| 3 cases that refuse the calls of one function by hand stop the run | `no-sweep` |
| 2 cases that refuse the calls of one function by hand run | `pair-sweep` |
| a project with no tables needs no reason | `always-ruled` |
| --seeds adds random seeds to each rule case | `no-seeds` |
| a rule case gets its seeds in a file, so they can be more than a command line holds | `in-the-line` |
| a run that passes removes the files of its seeds | `seeds-stay` |
| a run that fails keeps the files of its seeds | `seeds-go` |
| a run that passes keeps the seeds of an earlier run that failed | `old-seeds` |
| a rule case whose seeds give 1 digest fails | `no-variety` |
| --masks gives the count of bits of the worlds | `no-masks` |
| [test] masks gives the count of bits when --masks does not | `own-masks` |
| a refusal that no claim names fails the case, and 1 that a claim names does not | `no-pattern` |
| a project with no refusal pattern does not judge the refusals | `every-refusal` |

## The runs of a table

`.toolchain/tests/data/test/runs.py <root> <seeds>` checks 4 rules over generated tables, with stand-ins of the runs. It writes 1 digest of its tables for each seed.
Each row cuts the text of `test.py` in memory, as the other rule programs do, and prints a guard line if the cut text is missing.

The rule `the worlds`: `masked` gives the verdicts and the output that a model of a serial run gives.
The model judges the worlds in the order of `worlds_of`. The generator draws the cause of each lost answer and of each refusal after the last answer.
A cause is the row itself, any of some false rows, or 2 false rows together. No fault has 2 kinds of causes.
A stand-in pool runs the tasks in a drawn order, so the worlds end in an order that is not theirs.
Each world runs 1 time at most, in its own folder. The first pass makes 1 pool of the worlds, with at most the slots of the run.
A table with `alone` or with 1 world makes no pool. Each world takes a slot, and the count of free slots never goes below 0.

The rule `the reverse order`: `tabled` with a stand-in of `run_copies` starts the command 1 time in the order of the table and 1 time in the reverse order.
A row that needs the state of an earlier row fails ` in the reverse order`. The programs count rows, keep a memo, or keep no state.
Half of the tables give each row the same input, as the rule programs do with `kept`.
A third of the tables state `apart = true`. Such a table starts the command only 1 time, in its order, and gives the verdicts of that run.

The rule `the ports`: `free_port` with a stand-in of `bound` that gives a port again gives a new port for each call.

The rule `the ends`: `answered` gives each row of a table the verdict of a model, for a command that ends with 0, 1, 3, a panic of zig, a crash or a kill.
The command ends after a drawn count of answers, with or without the first line of the next one. The table claims the status, `status_not`, or nothing about the end.
A helper can crash too. A true run and a run with false inputs are both drawn.

| Row | Mode of the false input |
| --- | --- |
| the worlds of the first pass run at the same time | `serial` |
| the worlds of a table with alone run one after the other | `no-alone` |
| the worlds that run at the same time are at most the slots | `no-cap` |
| each world keeps its own result, in each order in which the worlds end | `completed` |
| each world has a folder of its own | `one-folder` |
| each world runs 1 time at most | `no-memo` |
| a table lends its own slot to its worlds while it waits for them | `no-lend` |
| each world of the first pass takes a slot | `no-slot` |
| 2 runs of the cases never get the same port | `ports` |
| a table with apart runs no reverse order | `apart` |
| a table whose rows have the same input still runs again in the reverse order | `kept-once` |
| a crash after the last answer fails each row of the table | `no-crash` |
| a crash before the last answer keeps the verdict of each row that has an answer | `crash-status` |
| the first row with no answer tells the crash | `crash-text` |
| each answer of a table that crashes after its last row fails with the crash | `crash-each` |
| a crash of the helper fails each row, also when the command gave fewer answers | `crash-of-helper` |
| a crash of the helper fails each row, also when the case claims the crash of the command | `crash-claimed` |
| a refusal after the last answer fails only the false row that causes it | `blame-all`: `owned` blames each false row of the world. |
| a false row that names a refusal after the last answer does not fail by it | `blame-none`: With a refusal that 2 rows cause together, `owned` also blames the rows that name it. |
| each refusal after the last answer gets a search of its own | `blame-one-line`: The search for a line takes each refusal of the world. |
| a refusal that comes with no false row fails each row | `self-passes`: Such a refusal fails no row. |
| a lost row names a false row that takes its own answer | `guilty-of-first`: `lost_of` takes the cause of the first lost row for each lost row. |
| a row that fails with no false row names no other row | `self-blamed`: `lost_of` does not look at the world with no false row first, as it did. |

## The verdicts of a run

`.toolchain/tests/data/test/verdicts.py <root> <seeds> <folder>` checks 5 rules over generated runs. No rule starts a program. The seeds files go into the folder.
The generator writes the output of a run, and knows which text names which refusal. The model gives the verdict from that, and reads no output.

- `the verdicts of a table`: `answered`, with `meant_of`. A table has 1 to 4 rows and 0 to 1 answers too many. Refusals come in an answer, outside each answer, in an answer with no end line, or from the helper. A text names a refusal by its whole line, by its part from the match on, or by its reason only.
- `the verdict of a case`: `judged`, for a case with no rows.
- `the claims`: `holds` and `claims_hold`. A run writes 1 to 4 lines, and claims a drawn set of keys. At most 1 key claims what the run does not write. Half of the claims hold a variable.
- `the refused texts`: `refusals_checked`, with a text at each place where a case can hold `refused`.
- `the seeds`: `seeds_checked`, `seeds_added`, `seeds_file` and `seeded`.

A run ends as it must, too late, with a wrong status, by a crash or by a kill, or it writes into the build output.

| Row | Mode of the false input |
| --- | --- |
| a text that starts after the match names no refusal | `near`: `named_by` takes a text at each place of the line. |
| a text that starts at the end of the match names the refusal | `early-only`: `named_by` refuses a text that starts at the end of the match. |
| a claim that is not refused names no refusal | `any-claim`: A claim `has` names a refusal too. |
| the refused text of a row with its true input names nothing by itself | `meant-of-all`: `meant_of` takes the texts of each row. |
| the refused text of a false row names no refusal in the answer of a different row | `meant-of-others`: Each answer takes the texts of each false row. |
| a claim refused of a row names a refusal in its answer | `no-row-claim`: An answer does not take the claims of its row. |
| a refusal outside each answer fails a true run | `no-tail`: `answered` reads no refusal outside the answers. |
| a refusal of the helper is outside each answer | `no-helper`: `answered` does not read the helper. |
| a refusal in the answer of a row fails that row | `refused-passes`: A refusal in an answer fails no row. |
| a false row whose claims hold is still as written, also with a refusal | `held-refused`: The refusal comes before the claims of a false row. |
| a run that did not end in time has no refusal outside the answers | `late-tail`: Such a run gives its refusals. |
| answers that are not in order fail each row | `no-order`: `answered` does not compare the numbers. |
| more answers than rows fail each row | `no-count`: `answered` does not count the answers. |
| an answer with no end line is no answer | `open-answer`: `answers_of` takes the last answer too. |
| a refusal outside each answer tells the false rows that name it | `no-namers`: No line has a false row that names it. |
| a false variant whose claims hold is still as written, also with a refusal | `case-passes`: `judged` tells the refusal first. |
| the refused text of a false variant names its refusal | `case-meant`: `judged` does not take the texts of the false variant. |
| a refusal of the helper fails a case with no rows | `case-helper`: `judged` reads only the command. |
| a refusal of a case that is not false tells that no claim names it | `case-unnamed`: `judged` tells each refusal as one of a false variant. |
| a blank refused text stops the run | `blank`: A text of spaces passes. |
| the refused text of a row is checked too | `rows-unread`: The check does not read the rows. |
| the file of the seeds has the seeds of the case in their order | `file-order`: The file has the seeds in the order of their size. |
| only a line that starts with the seed names a failed seed | `seed-anywhere`: Each `seed <n>` in the output names a seed. |
| a failed rule case names each failed seed 1 time | `first-seed`: The verdict names only the first seed. |
| true is no seed | `seed-bool`: `true` passes as a seed. |
| 2^63 is no seed | `seed-top`: 2^63 passes as a seed. |
| the seeds outside the 2 runs of a case stop the run | `seeds-claimed`: Such a case passes the check. |
| a run that does not take its seeds stops the run | `seeds-unused`: Such a case passes the check. |
| the added seeds come after the fixed seeds | `more-first`: The added seeds come first. |
| only a rule case gets added seeds | `more-all`: Each case gets seeds. |
| a claim on the status counts | `no-status`: `holds` does not read `status`. |
| a claim on a status that must not come counts | `no-status-not`: `holds` does not read `status_not`. |
| a claim of a line counts | `no-line`: `line` is not read. |
| a claim of a line needs the whole line | `part-line`: A part of a line is enough. |
| a claim of a part of the output counts | `no-has`: `has` is not read. |
| a refused text must be in the output | `no-refused`: `refused` is not read. |
| a claim of a text that must not come counts | `no-lacks`: `lacks` is not read. |
| a text that a rule of the project forbids counts | `no-lacks-rule`: The texts of `[[test.rule]]` are not read. |
| a claim of a pattern counts | `no-matches`: `matches` is not read. |
| a pattern can go over 2 lines | `one-line-match`: A point does not match the end of a line. |
| a claim of a pattern that must not come counts | `no-matches-not`: `matches_not` is not read. |
| a claim of lines in their order counts | `no-order-claim`: `order` is not read. |
| the lines of a claim must come in their order | `any-order`: The lines can come in each order. |
| a claim of the whole output counts | `no-output`: `output` is not read. |
| a file that is not there holds no claim | `no-file`: A claim on such a file holds. |
| a claim of a text in a file counts | `no-files`: `files` is not read. |
| a claim of a file needs its text | `any-file`: The file alone is enough. |
| an answer has the end of its last line | `no-answer-end`: The answer of a row loses that end. |
| a row can claim its whole answer | `no-row-output`: `output` of a row is not read. |
| a claim of a line can hold a variable | `raw-line`: The text stays as it is. |
| a claim of a part can hold a variable | `raw-has`: The text stays as it is. |
| a text that must not come can hold a variable | `raw-lacks`: The text stays as it is. |
| a pattern can hold a variable | `raw-matches`: The pattern stays as it is. |
| a pattern that must not come can hold a variable | `raw-matches-not`: The pattern stays as it is. |
| a line of an order can hold a variable | `raw-order`: The lines stay as they are. |
| the file of a whole output is in the root | `raw-output`: The path stays as it is. |
| the text of a file can hold a variable | `raw-files`: The text stays as it is. |
| a refused text can hold a variable | `raw-refused`: The text stays as it is. |
| a refused text of a false variant can hold a variable | `raw-meant`: The text stays as it is. |
| a refused text of a false row can hold a variable | `raw-meant-row`: The text stays as it is. |

## The old outputs

`.toolchain/tests/data/test/stale.py <root> <seeds> <folder>` checks 1 rule on generated projects, with real files and no build.
Each project has 2 to 6 artifacts of the 4 kinds, in the top folder, in 2 other folders, or outside the folder of the outputs. Some have variants, a file of `beside`, or a target of their own.
The folder holds most of their outputs, old outputs with names of these kinds, and files that are no output.

`stale_removed` runs 2 times. The second run has fewer artifacts in the project, or it needs only some of them.
The model makes the list of the old outputs from the drawn artifacts. It calls no function of the tools.

| Row | Mode of the false input |
| --- | --- |
| an old output is found by the name of its kind, with no list of the run before | `by-pattern`: `stale_removed` reads only the list. |
| an old output with no extension is found by the list of the run before | `by-list`: `stale_removed` reads no list. |
| an output of an artifact stays | `remove-made`: It removes each file that it finds. |
| a file outside the folder of the outputs stays | `remove-outside`: It takes files outside the folder too. |
| the folders of the artifacts are searched too | `top-only`: It looks only in the top folder. |
| an output of a variant stays | `no-variants`: `outputs_of` reads no variant of an artifact. |
| a file beside an output stays | `no-beside`: `outputs_of` leaves out the files of `beside`. |
| a file with no name of an output stays, also when a kind has no extension | `every-name`: A kind with no extension finds each file of the folder. |
| a run that needs some artifacts keeps only their outputs | `no-scope`: It keeps the outputs of each artifact. |
| a run that needs some artifacts finds the outputs of each kind of the project | `scope-patterns`: It takes the names only from the needed artifacts. |
| the outputs of each part stay | `one-part`: It reads only the first artifact. |
| the list holds each output that the run made | `no-list`: The list stays empty. |

## The needed artifacts

`.toolchain/tests/data/test/needed.py <root> <seeds>` checks `needed_only` on generated graphs, and builds nothing.
A graph has 4 to 11 programs, libraries and headers. Each can name others as its inputs, and some are variants of the one before.
The drawn uses name an artifact by its file, by its name, or inside a longer text.
The model walks the drawn numbers of the artifacts, not their names. It checks each graph for a run, or for a build with the shipped programs.

| Row | Mode of the false input |
| --- | --- |
| a program that only a kept artifact names is built | `alone`: Only the uses name programs. |
| a program that no use and no kept artifact names is not built | `every`: Each artifact stays. |
| with the shipped programs, each program that is no test is built | `dropped`: A shipped program is dropped like a test. |
| a program that a use names inside a text is built | `whole`: The text counts as 1 name. |
| a use names a program by its file with no folder | `path`: The name keeps its folder. |
| a use names a program by its name with no extension | `by-file`: Only the file name finds a program. |

## The refusals

`refusals.toml.md` describes the program of this table.

| Case | Claim | False variant |
| --- | --- | --- |
| uses that are no table stop the run | `uses = 5`: `[test] uses: write a table of the uses`. | `gpu = ["src/gpu/**"]`. |
| a use whose name holds a space stops the run | The name is `g u`: `[test] uses: g u is not a name of letters, digits, _ and -`. | The name is `gpu`. |
| a use that is no list of patterns stops the run | `gpu` is a text: `[test] uses: gpu is a list of patterns`. | It is a list. |
| a case with a need that no machine states | `needs = ["sound"]`: `the case passes states needs ['sound'], and each need is llvm, sanitize`. | The case states no need. |
