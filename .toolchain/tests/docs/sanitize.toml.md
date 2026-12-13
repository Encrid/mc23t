# .toolchain/tests/cases/sanitize.toml

The group `sanitize` checks `test --sanitize`. Its case needs the pinned LLVM on `x86_64-linux-gnu`: `needs = ["sanitize"]`.
On a different machine, `test` writes that the case needs what the machine lacks, and does not run it.

The project `.toolchain/tests/data/sanitize/overflow` has 1 test program. With the word `past`, it writes 1 byte past the end of a block of 4 bytes.
Its case claims that the program fails and writes `heap-buffer-overflow`.

| Case | Claim | False variant |
| --- | --- | --- |
| the sanitizers find a write past the end of a block | `test --sanitize` runs the case of the project as written: `overflow: 1 cases: 1 as written`. | `test` with no `--sanitize`. The write past the end gives no error, so the case of the project fails. |
