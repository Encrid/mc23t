# .toolchain/tests/cases/watch.toml

The group `watch` checks `.toolchain/tools/watch.py`, and each place where `.toolchain/tools/test.py` starts a thread.

## The threads that do not start

`.toolchain/tests/data/watch/starts.py <root>` runs each row in a process of its own, all at the same time. The input is a scene, and at times a cut of `test.py`, `watch.py`, `signals.py` or `rewrite.py`.
In a scene, the new thread ends with `MemoryError` before it tells that it runs, as on a machine with no free memory. The limit `START` is 1 second.
A process that still waits 8 seconds after it loaded the tools writes `the start waits for ever`, and ends with 3. Thus a cut fails by its claim, and not by the time of the case.

| Input | The scene | The false input |
| --- | --- | --- |
| `timer` | `timed_start` of `test.py` starts a command. It starts no thread, so it works. | `timer`: a timer thread for each command. |
| `watcher` | The watcher itself does not start. | `watcher-start`: no limit for its start. |
| `error` | The end of a command gives `MemoryError` in the watcher, while a second command runs. | `watcher-quiet`: the error ends only the watcher. `program-left`: the second command is not ended. |
| `input` | The thread that writes the input of a command. | `input`: no limit for its start. |
| `copy` | The thread of a copy in `run_copies`. | `copy`: the same. |
| `world` | The thread of a world in `spread`. | `world`: the same. |
| `worker` | The thread of a worker in `test`. | `worker`: the same. |
| `two` | The end of a command gives `MemoryError`, while a second command has its limit a short time later. | `taken-all`: the watcher takes each limit off its list before it ends a command. |
| `progress`, `tree` | The thread of the progress in `dumping`, and the thread of a tree in `dumps` of `rewrite.py`. | `progress`, `tree`: no limit for its start. |
| `setting` | As `worker`, with `[test] thread_start` 2. | `setting`: `test` does not read it. |
| `bad-setting` | As `worker`, with `[test] thread_start` 0. | `setting`: the value 2. |
| `console`, `console-end` | The 2 threads of a console in `signals.py`, only on Windows. | `console`, `console-end`: no limit for its start. |

## The limits

`.toolchain/tests/data/watch/limits.py <root> <seeds>` checks the rule `the limits` with a clock that it sets. Each seed makes 4 to 11 limits after 1 far limit, and takes some of them back.
At 2 times, the calls must be the kept limits that are past, in the order of their ends, each 1 time. A new limit that is past must be called while the far limit waits.

| Mode of the false input | Cut |
| --- | --- |
| `no-notify` | A new limit does not wake the watcher. |
| `no-cancel` | A limit that is taken back stays. |
| `early` | A limit counts as past 30 seconds before its end. |
| `twice` | A limit that was called stays on the list. |
| `no-order` | The calls are in the order of the limits, not of their ends. |
