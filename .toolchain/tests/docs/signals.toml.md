# .toolchain/tests/cases/signals.toml

The group `signals` checks `allowed` of `.toolchain/tools/signals.py`.
Each case runs `.toolchain/tests/data/signals/drive.py <file>`, which gives each case of `<file>` to `allowed`, and writes `allowed: <name>`.
The files are in `.toolchain/tests/data/signals`.

The group `test` runs the other functions, `started`, `sent` and `Console`, with the cases of a script: `.toolchain/tests/docs/test.toml.md`.

## The interrupts

Two rule cases run `.toolchain/tests/data/signals/heard.py <root> <seeds> <case>`. Each line of the input is a mode, and each row runs 1 mode.
For each seed, it runs 8 programs at the same time: 1 of each kind below, and 3 more. It draws 1 to 3 interrupts for each one, and the order of all of them:

| Program | Rule |
| --- | --- |
| `told` | It writes a line for each interrupt that it hears, and counts it. |
| `silent` | It counts each interrupt, and writes no line. |
| `second` | It goes on after the first interrupt, and ends at the second one. |
| `ignores` | It hears no interrupt. |
| `ended` | It ends before the interrupt, and `sent` does not stop. |

After each interrupt, the rule reads the count of that program. After the last one, it waits 0.3 seconds and reads the counts of all 8 programs.
Each count must be the number of the interrupts sent to that program. Thus an interrupt that also reaches a different copy is a fault.
The rule counts the interrupts that it hears itself too, on the console of `test`: 0.
Thus a tool that sends an interrupt 2 times cannot hide a program that needs 2 of them, also for a program with no line.
On Windows, the rule drops each character that the tool writes to the console. This is the loss of a console under load, made on purpose.

The rule writes 1 digest of the programs of each seed, then `the interrupts: <n> sent, each one heard 1 time: yes` or `no`.

| Mode of the false input | Cut |
| --- | --- |
| `dropped` | `sent` does nothing. |
| `repeated` | `sent` sends each signal 2 times. |
| `spread` | `sent` also signals the program that got the signal before. |
| `by-character` | On Windows, an interrupt is the character 3 in the input of the console. |
| `ended-stops` | On Windows, a signal to a program that ended stops the tool. |

## The cases

| Case | Claim | False variant |
| --- | --- | --- |
| a script that the checks allow | `good.toml` waits, sends an interrupt, ignores it and closes the output: `allowed: stop`. | `both.toml`. |
| an interrupt and a termination in 1 case | `both.toml` stops with the message of the 2 signals. | `good.toml`. |
| a signal other than interrupt that the case ignores | `ignored.toml` ignores a termination, and stops. | `good.toml`. |
| a wait after the output is closed | `closed.toml` waits after it closes the output, and stops. | `good.toml`. |
| for each generated list of programs, a program hears each interrupt 1 time | `kept`: each interrupt heard 1 time. | `dropped`, `repeated`, `spread`. |
| for each generated list of programs, a console that loses its input loses no interrupt | On Windows, `kept`: each interrupt heard 1 time. | `by-character`, `ended-stops`. |
