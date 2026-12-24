# .toolchain/tests/cases/environment.toml

The group `environment` checks `.toolchain/tools/environment.py`. Its 1 case is a rule case and a table, with `.toolchain/tests/data/environment/rules.py`:

```sh
python .toolchain/tests/data/environment/rules.py <root> <seeds> <folder>
```

Each line of its input is a mode, and each row runs 1 mode. All modes run in the process of `rules.py`. A mode with the same text of `environment.py` runs 1 time, and the next rows take its answer.
The fixed inputs are made 1 time in each process, in `<folder>`.

## The rule

For each seed, `rules.py` makes 12 projects with xorshift. A project has 1 or 2 files of each group: a source of the tests, a Python file of the tests, a header of the runtime, a tool, a file of cases of the toolchain and a file of cases of the project.

- Each line of a source or of a header is a read of C in 1 of 21 forms. The form `src-decoy` holds no read: `mygetenv`, `getenvelope`, `myenviron`, `amain` and a `main` with 2 arguments.
- Each line of a tool or of a Python file of the tests is a read of Python in 1 of 20 forms. The forms `py-set` and `py-set-tight` set `os.environ[...]`, and they are no read. The form `py-decoy` holds no read.
- Each case of a file of cases sets a variable in 1 of 14 slots. The slot `mark-decoy` puts `+env` after 2 words, so it is no mark.

Each list exempts each read name, each file with a computed read and each set name of its scope 1 time in 2.
Now and then a list also holds an entry that nothing uses, an entry 2 times, an entry that names nothing, a `[[read]]` with both a name and a file, and an entry with no why or a why of only spaces.
Now and then the project list also holds an entry of the toolchain list.
The generator writes the fault that each item must give as it makes the item. Thus the rule does not ask `environment.py` what it must find.

| Rule | The rule |
| --- | --- |
| the scan | `faults` gives each fault that the project must give, and no other fault. |
| the listing | In a repository, `tracked_texts` gives only the files that git tracks and that are there. In a folder that is not a repository, it gives the files of the patterns. It never gives a file whose name ends with `.local.toml`, or a file of `[check] ignore`. |
| main | On a folder whose `[check] env_exempt` and `[test] cases` are not the defaults, `main` writes the faults of a generated project, and files out of scope give no fault. On a folder with 1 clean file for each pattern, it writes `no fault in 10 files`. A list that is no TOML stops it with the name of the list. |

`rules.py` writes `seed <n>: the scan: <fault>` for each project that breaks the rule. Then it checks 1 forced project for each form, slot and kind of entry, which uses that kind wherever it can. It writes `seed <n>: the forced inputs: <fault>` for each fault.
Then it checks the fixed inputs: the listing on 1 repository and 1 plain folder, and `main` on 3 folders. It writes `the fixed inputs: <fault>` for each fault.
Then it writes `the reach of <kind>: <n>` for each kind, `the forced inputs: <n> faults`, and `the scan: <n> seeds, <n> fail`. It also writes the line `inputs:`.
In a mode that cuts, `rules.py` stops at the first seed that fails. Then it skips the forced and the fixed inputs too.

The input of each row is `kept`. Each row claims 0 faults and a reach of 1 or more for the kinds of its part. Its false input is a mode that cuts 1 part of `environment.py`.
`rules.py` writes `the cut <mode> finds no text of environment.py to change` if `environment.py` does not hold that part 1 time. Each row claims that this line is not there.

| Mode of the false input | Cut |
| --- | --- |
| `no-secure` | No read by `secure_getenv`. |
| `no-getenv` | No read by `getenv`. |
| `no-wide` | No read by `_wgetenv`. |
| `no-getenv-s` | No read by `getenv_s`. |
| `no-dupenv` | No read by `_dupenv_s`. |
| `no-wdupenv` | No read by `_wdupenv_s`. |
| `no-winapi` | No read by `GetEnvironmentVariable`. |
| `no-strings` | No read by `GetEnvironmentStrings`. |
| `no-aw` | A call of Windows with the end `A` or `W` reads nothing. |
| `no-c-lead` | A read of C needs no word boundary before it. |
| `no-c-bound` | A read of C needs no word boundary after its name. |
| `no-space` | A read of C gives its name only with no space around `(`. |
| `no-wide-name` | A wide string gives no name. |
| `no-name-end` | A string that more text follows gives its name. |
| `no-environ` | No read by `environ`. |
| `no-under-environ` | No read by `_environ` and `__environ`. |
| `no-wenviron` | No read by `_wenviron`. |
| `no-expand` | No read by `ExpandEnvironmentStrings`. |
| `no-envp` | A `main` with 3 arguments reads nothing. |
| `no-wmain` | A `wmain` with 3 arguments reads nothing. |
| `no-main-bound` | A `main` needs no word boundary before it. |
| `no-c-dedupe` | Each read of a line gives its own fault. |
| `no-c-in-py` | A tool that holds a C call reads nothing. |
| `no-c-in-py-wide` | A C call in a tool gives no name for a wide string. |
| `no-py-dedupe` | Each pattern that finds a read of a tool gives its own fault. |
| `no-py-get` | No read by `.get` of `os.environ`. |
| `no-py-setdefault` | No read by `.setdefault`. |
| `no-py-pop` | No read by `.pop`. |
| `no-py-getenv` | No read by `os.getenv`. |
| `no-bare-getenv` | No read by a bare `getenv`. |
| `no-py-index` | No read by `os.environ[...]`. |
| `no-py-in` | No read by `in os.environ`. |
| `no-py-not-in` | No read by `not in os.environ`. |
| `no-bare-environ` | No read by a bare `environ`. |
| `no-environb` | No read by `os.environb`. |
| `no-py-bound` | A read of `os.environ` needs no word boundary before `os`. |
| `no-bytes-name` | A bytes name gives no name. |
| `py-name-end` | A string that more text follows gives its name. |
| `set-is-read` | A set of `os.environ[...]` is a read. |
| `compare-is-set` | A compare `os.environ[...] ==` is no read. |
| `no-sources` | The test sources are not scanned. |
| `no-drivers` | The Python files of `tests` are not scanned. |
| `no-runtime` | The runtime is not scanned. |
| `no-tools` | The tools are not scanned. |
| `no-own-cases` | The cases of the toolchain set nothing. |
| `no-cases` | The cases of the project set nothing. |
| `no-name-exempt` | A `[[read]]` with `name` exempts nothing. |
| `no-stray` | No read is refused. |
| `no-file-exempt` | A `[[read]]` with `file` exempts nothing. |
| `no-set-exempt` | A `[[set]]` exempts nothing. |
| `no-unused-read` | A `[[read]]` that nothing uses passes. |
| `no-unused-set` | A `[[set]]` that nothing uses passes. |
| `no-own-tests` | A `[[set]]` of the toolchain list that nothing uses passes in each project. |
| `own-tests` | A project with no `.toolchain/tests` needs a use of each `[[set]]` of the toolchain list. |
| `no-why` | An entry with no why passes. |
| `no-strip` | A why of only spaces is a why. |
| `no-twice` | An entry 2 times in a list passes. |
| `no-nothing` | An entry that names nothing passes. |
| `no-both` | A `[[read]]` with `name` and `file` passes. |
| `no-also` | An entry in the 2 lists passes. |
| `no-case-env` | The `env` of a case sets nothing. |
| `no-false-env` | The `env` of `false` sets nothing. |
| `no-test-env` | `[test] env` sets nothing. |
| `no-rows` | The words of the rows set nothing. |
| `no-stdin` | The `stdin` of a case sets nothing. |
| `no-false-stdin` | The `stdin` of `false` sets nothing. |
| `no-helper-stdin` | The `stdin` of a helper sets nothing. |
| `no-false-helper` | The `stdin` of the helper of `false` sets nothing. |
| `no-script` | The `type` of a step sets nothing. |
| `no-false-script` | The `type` of a step of `false` sets nothing. |
| `first-mark` | Only the first mark of a line counts. |
| `mark-needs-more` | A mark needs a word after its value. |
| `marks-anywhere` | A `+env` after a word that is no mark counts. |
| `untracked` | The listing gives the files that git does not track. |
| `with-local` | The listing gives a file whose name ends with `.local.toml`. |
| `with-ignored` | The listing gives the files of `[check] ignore`. |
| `git-only` | The listing asks git, also in a folder that is not a repository. |
| `no-list-stop` | A list that is no TOML is an empty list. |
| `main-no-where` | `main` reads the default list in place of `[check] env_exempt`. |
| `main-no-cases` | `main` reads `tests/cases` in place of `[test] cases`. |
| `main-no-own-list` | `main` takes an empty toolchain list. |
| `main-no-h` | `main` does not read `tests/**/*.h`. |
| `main-no-drivers` | `main` does not read `tests/**/*.py`. |
| `main-no-runtime` | `main` does not read the runtime. |
| `main-no-tools` | `main` does not read the tools. |
| `main-no-toolchain` | `main` does not read `.toolchain/toolchain.toml`. |
| `main-no-config` | `main` does not read `.toolchain/config`. |
| `main-no-own-cases` | `main` does not read `.toolchain/tests/cases`. |
| `main-no-project` | `main` does not read `.toolchain/project.toml`. |
| `main-count` | `main` counts the groups, not the files. |

## The refusals

`refusals.toml.md` describes the program of this table.

| Case | Claim | False variant |
| --- | --- | --- |
| a repository that git cannot read | `git ls-files:` and the text of git. | A repository that git reads. |
| a case file that is no TOML | The name of the file and the text of the TOML reader. | The same file with its bracket closed. |
