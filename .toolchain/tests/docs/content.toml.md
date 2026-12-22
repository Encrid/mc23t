# .toolchain/tests/cases/content.toml

The group `content` checks `.toolchain/tools/content.py`.
Each case runs `content.py` on `{case}`. `files` writes the files of the case, and `folders` copies the other files.
The false variant of a case changes the file that has the fault.

| File | Content |
| --- | --- |
| `.toolchain/project.toml` in `.toolchain/tests/data/content` | An empty table `[project]`. Each case copies it, or the next file. |
| `.toolchain/project.toml` in `.toolchain/tests/data/content/unicode` | The same values, and a `[check] unicode` that names `docs/*.md`. |
| `.toolchain/project.toml` in `.toolchain/tests/data/content/refuse` | The source `gaps`, fetched into `{case}/build/third_party/gaps`, and a `[check] refuse` that names `{gaps}/gaps.txt`. |

The project `clean` has five files with no fault:

- `.toolchain/project.toml`,
- the `project.py` of this project, which starts with the legal notice,
- `a.toml`, and `ci.yml` in `.github/workflows`, which each have a `#` in a string,
- the document `a.md` in `docs`.

The cases of `[check] refuse` write the files of the source `gaps`: its stamp `fetched.txt`, which holds `0`, and its list `gaps.txt`.
A case that writes no stamp has a source that is not fetched.

A Python file of a case has no legal notice if the fault of the case is a different fault. Thus the fault is on line 1.

| Case | Claim | False variant |
| --- | --- | --- |
| files with no fault | `content.py` checks `clean`, writes `no fault in 5 files`, and ends with 0. | `a.toml` has a comment. |
| a character that is not ASCII | A line of `a.md` has the letter U+00E9: `docs/a.md:3: a character that is not ASCII`. | The letter `e`. |
| a folder that [check] ignore names is not read | `[check] ignore = ["unreal"]`, and `unreal/a.md` has the letter U+00E9: `no fault in`. | No `ignore`: the letter is a fault. |
| a file that [check] unicode names | `[check] unicode` names `docs/*.md`, thus the letter U+00E9 in `a.md` is not a fault. | `.toolchain/project.toml` has no `[check]`. |
| a Python file without the legal notice | `project.py:1: the file does not start with the legal notice`. | `content.py` checks `{case}/fixed`, which has the `project.py` of this project. |
| a Zig file without the legal notice | `build.zig` has no notice: `build.zig:1: the file does not start with the legal notice`. | `build.zig` starts with the notice, each line after `// `. |
| a notice with two holders | A second line of copyright, with a different holder, is not a fault. | The second line has no `SPDX-FileCopyrightText:`. |
| a notice of a different holder | The line of copyright names `Someone`. It is not a fault. | The notice has no line of the licence. |
| a notice with the line ends of Windows | Each line of the file ends with a carriage return and a line feed. It is not a fault. | The file has no notice. |
| a comment in a Python file | `project.py:1: a comment`. | No comment. |
| a string statement | A docstring: `project.py:1: a string statement`. | No docstring. |
| a function defined 2 times in 1 file | `project.py:5: the function a is defined again, first at line 1`. | The second function has another name. |
| a class defined 2 times in 1 file | `project.py:5: the class A is defined again, first at line 1`. | The second class has another name. |
| a function defined in each branch of an if | No line says `defined again`. | The 2 functions are in the same branch. |
| a comment in a TOML file | `a.toml:1: a comment`. | The `#` is in the string. |
| a comment in a YAML file | `.github/workflows/ci.yml:1: a comment`. | The `#` is in a string. |
| a comment in a document | `a.md` has an HTML comment: `docs/a.md:3: a comment`. | No HTML comment. |
| a retired word | `[check.retired]` gives `utilise` the new word `use`, and `a.md` holds `utilise`: `docs/a.md:3: 'utilise' is retired: write 'use'`. | `a.md` holds `use`. |
| a retired word with no new word | `[check.retired]` gives `whilst` an empty text, and `a.md` holds `Whilst`: `docs/a.md:3: 'Whilst' is retired`. | The table gives the new word `while`. |
| a word that holds a retired word | `a.md` holds `utilised`, which is not the whole word `utilise`. `content.py` writes `no fault in 2 files`. | `a.md` holds `utilise`. |
| a retired word in the tests is not read | `tests/a.md` holds `utilise`, and no check reads `tests`: `no fault in 1 files`. | `docs/a.md` holds `utilise`. |
| a retired word in the toolchain | `.toolchain/docs/a.md` holds `utilise`, and so does the table in `.toolchain/project.toml`. Neither is a fault: `no fault in 2 files`. | `docs/a.md` holds `utilise` too. |
| a call that [check] refuse names | `gaps.txt` names `wgpuInstanceWaitAny` and `wgpuBufferGetMapState`, with an empty line between them. `src/a.c` and `include/a.h` call them: `src/a.c:3: 'wgpuInstanceWaitAny' is refused by {gaps}/gaps.txt`, and the same for the header. The empty line names nothing. | The calls are `wgpuInstanceWaitAnyLater` and `my_wgpuBufferGetMapState`, which are different names. |
| a file of [check] refuse that is not there | The source is fetched, and `gaps.txt` is not there: `[check] refuse: <path> is not there`. | `gaps.txt` is there. |
| a source of [check] refuse that is not fetched | `gaps` has no stamp: `gaps is not fetched as project.toml states: run fetch`. | The stamp is there. |
| a case file with a key 2 times is not TOML | `tests/cases/twice.toml` has the key `line` 2 times in its claims: `tests/cases/twice.toml:3: the case file is not TOML: <error>`. | The key `line` 1 time, with 2 lines, so the file is TOML, as if `content.py` did not read the case files. |
| a folder of [test] cases outside the project stops the check | `[test] cases` is `../elsewhere`: `[test] cases names ../elsewhere, which is outside the project`. | `tests/elsewhere`, inside the project. |
