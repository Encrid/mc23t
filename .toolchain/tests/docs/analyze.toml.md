# .toolchain/tests/cases/analyze.toml

The group `analyze` checks `.toolchain/tools/analyze.py`. Each case needs the pinned LLVM: `needs = ["llvm"]`.
On a machine with no fetched LLVM, `test` writes that the cases need what the machine lacks, and does not run them.

| Project | Content |
| --- | --- |
| `.toolchain/tests/data/analyze/null` | A function that reads its pointer, and a call that gives it `nullptr`. |
| `.toolchain/tests/data/analyze/excused` | The same source, with an exception of `clang-analyzer-core.NullDereference`. |
| `.toolchain/tests/data/analyze/mutable` | A function that reads a number through a pointer that is not `const`. |

| Case | Claim | False variant |
| --- | --- | --- |
| the analyzer finds a null pointer for each target | 1 fault of `clang-analyzer-core.NullDereference` at `src/main.c:5`, the same for the 6 targets. | The project `flat` of `calls`. |
| an exception names the check of the analyzer | `no fault in 1 files`. | The project `null`. |
| a pointer parameter that can point to const | 1 fault of `readability-non-const-parameter` at `src/main.c:3`, the same for the 6 targets. | The project `flat` of `calls`. |
| the analyzer reads a source that includes a header that only a step makes | The project of `graph/cut` of the build cases, in a clean folder: `tidy_jobs` takes the jobs of `dump_jobs`, which builds `cut.h` first. `no fault in 1 files`. | `graph/cut_none`: `show` has no `inputs`, so no step makes `cut.h`, and clang-tidy does not find it. |
