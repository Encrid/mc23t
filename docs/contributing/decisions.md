# Decisions

This document gives the steps of a decision of the project.
A decision goes through each step, in this order. A step that does not apply to the decision tells why.

## The steps

| Step | Content |
| --- | --- |
| 0. Where it sits | The problem at each level of context that it concerns, what a solution gives, and why the decision is relevant. |
| 1. The problem | The parts of the problem. |
| 2. What is written | What the documents of the project already say about the problem, quoted. |
| 3. References | How other people solved this problem. A reference gives knowledge of the problem and of the ways to solve it. It is not a direct solution. Each reference has its link or its path. |
| 4. The options | Each option, with its pros, its cons and what it gives in the end. The current state is an option. |
| 5. Overlap | Whether the project did this work already, in a decision, a part or a document. Whether two things answer one question without a clear gain. |
| 6. The needs | How each option meets each need of `docs/contributing/needs.md`, and other aims when the situation needs them. |
| 7. Tailor | Whether the project can make an option that fits its needs and its context better. |
| 8. Conclusion | The chosen option. For each other option, the condition that brings it back. |

## The records

Each record gives a decision of the project: its conclusion, and the options that it rejects, each with its reason.

### The checks do not read tests

Conclusion: no check reads `tests`, as `docs/contributing/tests.md` tells. `style.py`, `c23.py` and `text.py` follow it.

| Rejected option | Reason |
| --- | --- |
| The checks read `tests` too. | The code of a test has a different aim, and a case writes data that breaks the style on purpose. 3 of the 5 copies already follow the guide. |

### One form of an exception

Conclusion: each table of exceptions has the keys `rule`, `path` and `why`, and `.toolchain/tools/exceptions.py` reads each table in one way.
A table can take more keys, for example `line` for a branch. Each fault names the file and the line of its exception.

| Rejected option | Reason |
| --- | --- |
| One table `[[exception]]` for all the checks. | Each check knows its own rules. One table per check keeps the copies of the projects close to their current form. |
| Keep 5 forms. | An exception with no `why` passed in `[[style.exception]]`, and each form had its own faults. |

### The messages in a run of some groups

Conclusion: a run of `test` with `--part` or `--group` checks the messages of the files that its groups test. Thus the workflow `ci` checks the messages.

| Rejected option | Reason |
| --- | --- |
| Check the messages only in a full run. | The workflow `ci` always gives `--group`, so it never checked the messages. |
| Run all the cases in `ci`. | It costs the time of the whole project on each change. |

### A scope in each commit

Conclusion: `commits.py` refuses a line with no scope, as `docs/contributing/commits.md` tells.

| Rejected option | Reason |
| --- | --- |
| Make the scope optional in the guide. | The history of the project has a scope in each commit. |

### Only the fetched zig

Conclusion: the tools use only the zig that `fetch` unpacks from an archive whose sha256 `[zig.archives]` pins, and whose folder holds that digest in `fetched.txt`. Each version of zig has its own folder.

| Rejected option | Reason |
| --- | --- |
| A zig on the path with the pinned version. | Its version is a text that any program can write, and nothing pins its digest. |
| Hash the program `zig` on each run. | The archive has the pinned digest, and its folder holds hundreds of files. The stamp of the checked archive is enough. |

### The parts of the template that a project leaves out

Conclusion: `[check] without` names `cla`, `licence` or `workflows`, and `[check] ignore` names the folders that no check reads. A project does not edit the tools for them.

| Rejected option | Reason |
| --- | --- |
| Each project removes the tools and edits `layout.py`. | The copy of the tools then differs from the template, and each update of the toolchain must redo the edit. |

### Staged outputs as an option

Conclusion: `[build] staged = true` writes the outputs into `{out}/stage`, and moves the changed ones into place after `zig build`. The default stays off.

| Rejected option | Reason |
| --- | --- |
| Stage each build. | Only a project whose host loads the outputs again while it runs needs it, and each other build pays one more copy. |

