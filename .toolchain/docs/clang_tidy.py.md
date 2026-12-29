# checks/c/clang_tidy.py

`clang_tidy.py` runs `clang-tidy` of the pinned LLVM on each C source of `src`, one time for each target of the project.

```sh
python project.py fetch --llvm
python project.py clang_tidy [--root <folder>] [--out <folder>]
```

The job `sanitize` of `ci.yml` runs it on `x86_64-linux-gnu`: `.toolchain/docs/github_workflows.py.md`.
It stops if the pinned LLVM is not there: `LLVM <version> is not fetched: run fetch --llvm`.

## The checks

`clang-tidy` runs the checks `clang-analyzer-*`, `cert-*`, `bugprone-*` and `readability-non-const-parameter`, and no other check.
`readability-non-const-parameter` checks the parameters of A1 of `docs/contributing/coding_style.md`: a pointer to a number that the function does not change.
It leaves out 2 of them. `bugprone-easily-swappable-parameters` reports each 2 parameters of one type.
`clang-analyzer-security.insecureAPI.DeprecatedOrUnsafeBufferHandling` asks for the functions of Annex K, such as `memcpy_s`, which zig and glibc do not give.

`clang-analyzer-*` is the static analyzer of `clang --analyze`, so one run gives the faults of both tools.
`cert-*` maps to the rules of the SEI CERT C Coding Standard, and `bugprone-*` finds code that is often wrong.
A compile error is a fault too, with the check `clang-diagnostic-error`.

These tools cover a part of the SEI CERT C Coding Standard: `cert-*`, `clang-analyzer-*` and `test --sanitize`.
The flags of `language` and the rules L1, L5 and C4 cover more of its rules.
A person checks each other rule of CERT C in the review.
The C code of the template has no thread and no handler of a signal. Only the OS layer of a project calls the system. The review of that layer checks those rules.

| Rejected option | Reason |
| --- | --- |
| cppcheck and its addon MISRA. | cppcheck has no binary to pin for Linux or macOS. Its parser does not read C23, and the texts of MISRA are not public. |
| A run of `clang_tidy.py` in `check` on each machine. | The archive of LLVM is 2 GB. One job of CI analyzes each target. |

## The targets

For each target, `clang_tidy.py` asks zig for the command of its compiler with `zig cc -###`.
From that command, it takes the triple, the folders of the headers of the C library of the target, and the defines of zig.
It leaves out the headers of the compiler of zig, so `clang-tidy` uses its own.
Then the flags of the command `dump` of the kind follow, without `-target`, `-mcpu` and `-o`: `.toolchain/docs/code_rewriter.py.md`.
Thus the code of each `#if` of a target is analyzed with the headers of that target.

## Faults

A fault is `<path>:<line>: <check> <what>`, for a file of `src` or `include`. A fault in a header of the system is no fault.
`[[style.exception]]` excuses a fault, with the name of the check as `rule`, and the path of the file: `.toolchain/docs/project.toml.md`, *Exceptions*.
`clang_tidy.py` reads only the exceptions whose rule is the name of a check, and reports each of them that excuses no fault.

## Functions

| Function | Result |
| --- | --- |
| `system_of(zig, values)` | Gives the triple, the folders of the headers and the defines that zig gives the target. |
| `flags_of(command, zig)` | Gives the flags of a command of zig, without the target, the processor, the output and the source. |
| `tidy_jobs(config, values, zig)` | Gives each source of the target, with the flags of `clang-tidy`. |
| `faults_of(tidy, root, source, flags)` | Runs `clang-tidy` on a source, and gives its faults. |
| `excused(listed, check, path)` | Tells if an exception excuses a fault. |
| `main()` | Runs the checks for each target. |
