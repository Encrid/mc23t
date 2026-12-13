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

### One build runner

Conclusion: `build.py` builds each artifact with `zig build` and the graph of `graph.zig`. The setting `[build] runner` and the serial runner `mpbt` are gone.

| Rejected option | Reason |
| --- | --- |
| Keep a serial runner to debug a step. | The graph runs each step with the same command, and `run` writes the command that failed. A second runner doubles the code of links and of `beside`. |

### The labels of the system and asm

Conclusion: A4 allows `__asm__("symbol")` after a declaration, which names a symbol of the system and holds no instruction. A5 refuses `asm` in code.
`.toolchain/runtime/windows_x86_64_stack.c` keeps `[[gnu::naked]]` and its `__asm__`, each with an exception of `.toolchain/toolchain.toml`: `___chkstk_ms` cannot be written in C.

| Rejected option | Reason |
| --- | --- |
| Refuse each `__asm__`. | The runtime and `outcomes.h` call functions of the system whose names C cannot write. |
| Write `___chkstk_ms` in C. | It runs with no frame, and keeps each register of its caller. |

### The include guard

Conclusion: H2 asks for `#ifndef` and `#define`, and refuses `#pragma once`.

| Rejected option | Reason |
| --- | --- |
| Allow `#pragma once`. | ISO C does not define it, and JPL rule 1 asks for the language of the standard. |

### The macros of a type and the processors

Conclusion: H3 and H4 keep the macros that give the fields of a type, and A5 keeps `#if` on a processor. These are deviations from JPL rule 20, which limits the use of the preprocessor.

| Rejected option | Reason |
| --- | --- |
| Refuse the macros of the fields. | The fields would be written 2 times, and the 2 lists drift. |
| Refuse `#if` on a processor. | The intrinsics of a processor need it, and the `#else` keeps each target. |

### The precise types

Conclusion: the example of A2 uses `uint32_t`, and A2 asks for types of fixed width, as JPL rule 17 asks.

| Rejected option | Reason |
| --- | --- |
| Keep `unsigned int` in the example. | Its width differs between targets. |

### The atomics of the runtime

Conclusion: `.toolchain/runtime/outcomes.h` uses `atomic_uchar` and `atomic_store_explicit`, as A3 asks.

| Rejected option | Reason |
| --- | --- |
| An exception for `_Atomic`. | The named type is the same type, and the header then follows its own guide. |

### The REUSE tags

Conclusion: `.toolchain/header.txt` gives the tags `SPDX-FileCopyrightText` and `SPDX-License-Identifier: AGPL-3.0-only`. The text of the licence is `LICENSES/AGPL-3.0-only.txt`. `REUSE.toml` gives the tags to each file with no notice.

| Rejected option | Reason |
| --- | --- |
| Keep the notice in prose and `license` at the root. | A program cannot read the licence of a file from prose, and the REUSE specification 3.3 names the folder `LICENSES`. |
| A file `<name>.license` beside each file with no notice. | It doubles the count of files. One annotation of `REUSE.toml` covers them, and a notice in a file still wins. |

### The provenance of a release

Conclusion: the job `publish` of `release.yml` signs the provenance of each zip with `actions/attest-build-provenance`. This gives SLSA Build level 2. No job of a release reads a cache.

| Rejected option | Reason |
| --- | --- |
| SLSA Build level 3 with a reusable workflow that builds and signs. | The builder must run the build itself. Its pinned images give no zig and no runner of the 6 targets, so each project would build twice. |
| Sign the zips with a key of the project. | A key needs a store and a rotation. The provenance of GitHub ties each zip to its commit and its workflow with no key. |

### The gate of a release

Conclusion: the job `verify` of `release.yml` checks that the tag is annotated, is on a merge commit of `main`, and has release notes. It then runs `check` and `test`. Only the job `publish`, which runs no code of the project, can write.

| Rejected option | Reason |
| --- | --- |
| Trust the pull request from `dev` into `main`. | Any person who can push a tag can release, also a tag on a commit that no pull request tested. |
| Notes from the titles of the pull requests. | The owner decides what a release tells its users. The message of the annotated tag already holds the words of the owner. |
| Notes on each fixed vulnerability. | The OpenSSF criterion `release_notes_vulns` applies only when the notes name a vulnerability. The section Security of the readme gives the private path of a report. |

### The settings of the repository

Conclusion: `repository.py` checks the rulesets, the merge methods, the default branch, the branch of the signatures and the private reports with `gh api`. The workflow `toolchain` runs it, and `check --remote` runs it with the token of an owner.

| Rejected option | Reason |
| --- | --- |
| Write the settings only in `docs/contributing`. | A setting can change in the page of the repository with no pull request, and no check sees it. |
| Fail on a setting that the token of a run cannot read. | The token of a run cannot read each setting, so each run would fail. `check --remote` reads them all. |

### No project in the template

Conclusion: the template holds no configuration, guide or tool of one project. The presets of Bridge, BB-Native, BB-Wasm and Bridge-Host, and `wasm_guard.py`, left the template. The cases of wasm take the C API of `wasmtime` and a kind of their own, in `.toolchain/tests/data/wasm`.
`wasmtime` gives no build of its C API for `aarch64-windows-gnu`. That target takes the build of `aarch64-windows`, since `host.py` loads its DLL with `ctypes` and links nothing with it.

| Rejected option | Reason |
| --- | --- |
| Keep the presets, without the sources and the digests of Bridge. | The kinds still merge the accessors of BB-Wasm and write the section of the manifest of Bridge. Only Bridge needs them. |
| Keep the cases of wasm on the release of BB-Wasm. | The tests of the template then fail when a project changes its release, and the template depends on a project that depends on the template. |
