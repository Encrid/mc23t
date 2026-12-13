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

Conclusion: no check reads `tests`, as `docs/contributing/tests.md` tells. `style.py`, `c23.py` and `content.py` follow it.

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

Conclusion: `[check] without` names `cla`, `license` or `workflows`, and `[check] ignore` names the folders that no check reads. A project does not edit the tools for them.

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

### The guide of C++ is not needed

Conclusion: `layout.py` allows `docs/contributing/coding_style_cxx.md`, but does not need it. The guide stays a work in progress until a tool checks it.

| Rejected option | Reason |
| --- | --- |
| A checker of C++. | The template and its projects have no C++ code to check. A checker would cost more than the style of C, for no file. |
| Need the guide in each project. | A rule that no tool checks drifts from the code, and the audit found the guide of C++ unchecked. |
| Remove the guide. | A project with a part in C++ needs a start. The guide keeps the work done. |

### The rules of Power of 10 in the style

Conclusion: the style takes the rules of Power of 10 and of the JPL standard that a tool can check. Each rule has a check in `style.py`, a proof in its self-test, and an exception through `[[style.exception]]`.

- F7 needs `[[nodiscard]]` on each function that returns a value (JPL 14). A tool cannot know which function can fail, so the rule takes each function with a result.
- F8 needs an assertion in each function of more than 10 lines, and refuses an assertion with a side effect (JPL 16).
- L5 declares a variable at the start of its block (JPL 13). It refuses a declaration in the block of a `switch`, as CERT DCL41-C asks.
- V4 allows 2 levels of pointers, and a pointer to a function only in a constant (JPL 26 to 29).
- C5 refuses a loop with no condition (JPL 3). H5 refuses `#`, `##`, `__VA_ARGS__` and `#undef` (JPL 20 and 22).
- `language` adds `-Wconversion`, `-Wshadow`, `-Wcast-qual`, `-Wvla` and `-Wformat=2`.

The macros of a text (H3, H4) and the `#if` on a processor (A5) are deviations from JPL 20. They keep 1 text for a type and its fields, and 1 portable branch for each processor.

| Rejected option | Reason |
| --- | --- |
| `[[nodiscard]]` only on the functions that a person marks as able to fail. | No tool can check the mark, so a missing mark stays. |
| An average of 2 assertions in each function, as Power of 10 asks. | A short function has nothing to assert. JPL 16 counts the functions of more than 10 lines. |
| Refuse each pointer to a function. | A constant table of functions is the clear choice for a long chain of `if`: C1. |
| Refuse each loop whose bound is not a constant. | A bound by a parameter or by the size of a buffer is also fixed, and a tool cannot prove each bound. |

### The graph of the calls

Conclusion: `calls.py` checks C4 and A6 on the graph of the calls that the syntax trees of clang give. Each reference to a function is an edge, so a table of functions is in the graph.
A6 is on by default: with an empty `[check] init`, no file takes memory.

| Rejected option | Reason |
| --- | --- |
| Find the calls in the text of the code. | A macro can hide a call, and the same name can be a `static` function in 2 files. The tree of clang resolves both. |
| Refuse `malloc` with `[check] refuse`. | The files of the start need it, and a call through a function of those files is not in the text of the caller. |

### The static analysis

Conclusion: `analyze.py` runs `clang-tidy` of a pinned LLVM with `clang-analyzer-*`, `cert-*` and `bugprone-*`, once for each target, with the headers of zig for that target.
`clang-analyzer-*` is the analyzer of `clang --analyze`, so one run gives both. The job `sanitize` of `ci.yml` runs it on `x86_64-linux-gnu`.
An exception names the check as its rule.

| Rejected option | Reason |
| --- | --- |
| The addon MISRA of cppcheck. | cppcheck has no binary to pin for Linux or macOS. Its parser does not know C23, and the texts of MISRA are not public. |
| `clang --analyze` of zig. | zig gives no `clang-tidy`, so the checks of CERT would need a second tool. |
| Run the analysis in `check` on each machine. | The archive of LLVM is 2 GB. One job of CI analyzes each target. |

### The gate of the sanitizers

Conclusion: `test --sanitize` builds with the `clang` of the pinned LLVM, with AddressSanitizer and UndefinedBehaviorSanitizer, on `x86_64-linux-gnu`. The job `sanitize` of `ci.yml` runs it, and keeps the archive of LLVM in the cache by its sha256.

| Rejected option | Reason |
| --- | --- |
| `-fsanitize=address` with `zig cc`. | zig has no runtime of AddressSanitizer. |
| The gate on each target. | The release of LLVM has the runtimes for Linux only in its Linux archive, and one gate finds the faults of the portable code. |

### The map of SEI CERT C

Conclusion: these tools cover the rules of CERT C. A rule that no tool covers is for a person to check in a review.

| Tool | Rules |
| --- | --- |
| `cert-*` of `clang-tidy` | ARR39-C, CON36-C, DCL37-C, ENV33-C, ERR33-C, ERR34-C, EXP42-C, EXP45-C, FIO38-C, FLP30-C, FLP37-C, MSC30-C, MSC32-C, MSC33-C, POS44-C, POS47-C, SIG30-C, STR34-C |
| `clang-analyzer-*` | EXP33-C, EXP34-C, INT33-C, INT34-C, ARR30-C, ARR36-C, DCL30-C, MEM30-C, MEM31-C, MEM34-C, ENV31-C, ENV34-C, ERR30-C, POS34-C, POS36-C, FIO42-C, FIO46-C, in part |
| `test --sanitize` | ARR30-C, ARR38-C, MEM30-C, MEM31-C, STR31-C, STR32-C, INT32-C, INT33-C, INT34-C, EXP34-C, EXP36-C, FLP34-C, on the code that the cases run |
| The flags of `language` | DCL31-C, MSC37-C, MSC40-C, ARR32-C (`-Wvla`), FIO30-C and FIO47-C (`-Wformat=2`), INT31-C and FLP36-C (`-Wconversion`), EXP40-C in part (`-Wcast-qual`) |
| The style | DCL41-C (L5), EXP45-C (L1), and `setjmp` and `longjmp` (C4) |
| `fail`, `--leaks`, `--copies`, `hold` | ERR33-C, POS54-C, MEM31-C, FIO42-C, CON43-C, in part |

### The style of the Python code

Conclusion: `docs/contributing/coding_style_python.md` gives the rules P1 to P8 of the tools, and `python_style.py` checks them with the syntax tree of Python.
A line has at most 120 columns, and a function at most 40 lines. The names of the functions are unique across the tools: P6.
Thus the tools were divided into smaller functions, and about 40 functions took names that tell their job.

| Rejected option | Reason |
| --- | --- |
| A linter such as `ruff` or `flake8`. | The tools use only the standard library, and each machine of a target runs them. A linter is a program to pin and fetch for each machine. |
| A limit of the lines of a file. | A file of a tool holds one job. A case of the limit needs a fixture of more than 1000 lines. |
| The C limits of 80 columns and 20 lines. | The tools are Python, with deeper names. These limits would divide a function that does one job. |

### The names of the tools

Conclusion: the name of each tool tells its job. The tables and the switches of a tool take its name.

| Old | New |
| --- | --- |
| `said.py`, `[said]` | `messages.py`, `[messages]` |
| `cover.py` | `public_names.py` |
| `text.py` | `content.py` |
| `take.py` | `dependencies.py` |
| `runner.py` | `ci_setup.py` |
| `licence.py`, `[check] without = ["licence"]` | `license.py`, `[check] without = ["license"]` |
| `dup.py`, `[dup]`, `[[dup.exception]]` with the rule `dup` | `repeats.py`, `[repeats]`, `[[repeats.exception]]` with the rule `repeats` |
| `xref.py` | `citations.py` |

| Rejected option | Reason |
| --- | --- |
| Keep the old names. | A name such as `take` or `cover` does not tell the job, and `runner.py` is easy to confuse with `[build] runner`. |
| Rename only the files, and keep the tables. | A table with the old name of its tool is a second name to learn. |

### The update of a copy

Conclusion: a project that uses the template takes a release of `mc23t` as a whole. The update is done when each of these is true:

1. The files of the template are the same as in the tag of the release. These are `project.py`, the workflows, and the folders `tools`, `docs` and `runtime` of `.toolchain`.
   `graph.zig`, `toolchain.toml` and `header.txt` of `.toolchain` are files of the template too.
2. The guides of the template in `docs/contributing` are the same as in the tag. A project adds only its tables below them, as `needs.md` tells.
3. The project keeps its own files: `.toolchain/project.toml`, `.toolchain/config`, its guides of `[check] guides`, and its exceptions.
4. The project applies each step of the list of changes in the notes of the release.
5. `check`, `test`, `test --break` and the workflow `ci` pass on the project. Each exception of the project states its reason.

| Rejected option | Reason |
| --- | --- |
| Merge each change of the template by hand. | The copies then drift, as the audit found: 7 tools were behind in 3 copies. |
| Keep project changes in the files of the template. | A change of a tool that a project needs goes into `mc23t` first. Then each copy takes it. |
