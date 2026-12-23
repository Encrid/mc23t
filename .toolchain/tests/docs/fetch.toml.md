# .toolchain/tests/cases/fetch.toml

The group `fetch` checks `.toolchain/tools/fetch.py`, and the part of `.toolchain/tools/commits.py` that the hook of `fetch` runs.
It has 3 cases of the whole path, then 9 rule cases. No case uses the network: an address is a `file:` address of the folder of the case.

## The cases of the whole path

| Case | Claim | False variant |
| --- | --- | --- |
| a source, patched | `fetch.py` fetches the project in `.toolchain/tests/data/fetch`, and patches `greeting.txt`, which holds `hello, patched`. | `--set patch=wrong`. |
| the hook of fetch refuses a commit message with a bad verb, in the checkout and in a worktree | `bad`: in both, git refuses the verb `let`: `the description starts with 'let', which is not a verb of [commits] verbs`. | `bad-none`: no `fetch`, so git makes the commits. |
| the hook refuses the comment lines of commit --no-edit after a merge, which git keeps | `merge-no-edit`: `MERGE_MSG` starts with a good line, and keeps its lines `# Conflicts:`. git gives the hook `GIT_EDITOR=:`, so the hook refuses them. | `merge-edit`: `git commit` with `GIT_EDITOR=true`. git edits and strips, so it makes the commit. |

The project of `a source, patched` has one source, `sample`: the archive `sample.zip` and the patch `third_party/sample/<patch>.patch`.
The variable `patch` is `greeting`. The archive holds `sample/greeting.txt`, and the patch `greeting` changes its line `hello` to `hello, patched`.
The patch `wrong` has a line of context that the file does not have.

The other 2 cases run `.toolchain/tests/data/fetch/hooked.py <root> <case> <mode>`.
It copies `.toolchain` of the repository, but not `tests` and `docs`, into a new repository of git in `{case}/repo`, and commits it.
It sets `GIT_CONFIG_GLOBAL` to `{case}/none`, a file that is not there, and `GIT_CONFIG_NOSYSTEM`, for git, `fetch` and the hook.
Thus a `core.hooksPath`, `core.commentChar` or `commit.cleanup` of the machine does not change a case.
The `project.toml` of the copy gets each target of the toolchain, so `fetch` runs on each host of CI.
When `fetch` ends with a status that is not 0, `hooked.py` writes all the lines of `fetch`, so the case names the cause.

With `bad`, it runs `fetch`, makes a worktree in `{case}/other`, and commits with the verb `let` there and in the checkout.
With a mode of a merge, it makes the commits of 2 sides before `fetch`, so the hook runs only for the commit that the case checks.
For each commit, it writes whether git refused it, and the lines that the hook writes. Another mode stops it: `hooked.py: no mode <mode>`.
Each of the 2 cases starts git about 20 times, and can take more than `[test] slow` of 10 seconds on Windows.

## The rule cases

Each rule case is a table: `<program> <root> <seeds> <case> <rule>`. The program is `.toolchain/tests/data/fetch/rules.py` or `hooks.py`.
For each seed, it makes the inputs of the rule with xorshift, and runs the code of the tool on each input in the process of the program.
It writes `seed <n>: the <rule>: sample <n>: <fault>` for each input that breaks the rule.
Then it writes `the reach of <kind>: <n>`, the count of the inputs of each kind, and `the <rule>: <n> seeds, <n> fail`.
The input of each row is `kept`, and its false input is a mode that cuts 1 part of the tool in memory. A row claims 0 faults and a reach of 1 or more for the kinds of its part.
The program writes `the cut <mode> finds no text of <tool> to change` if the tool no longer holds that part. Then the false row passes, and `test --break` names it.
A row with the same code as an earlier row writes the lines of that row again, and does not run the rule again.
A stop of the tool is `<program>: <text>`, as `die` of `shared.py` writes it.

### patches

`rules.py` makes 32 inputs for each seed: 1 to 3 files, each of 3 to 12 lines, with or without a new line at its end.
Each file gets 1 to 3 hunks in the form of `git diff`. A hunk has up to 2 lines of context before and after, up to 3 old lines and up to 3 new lines.
At times a hunk has no old line, as `git diff -U0` writes an insert. The count of a header is left out for 1 line, as git does.
A hunk that ends at the last line of a file with no new line gets the line `\ No newline at end of file`. An empty line of context is at times written with no space.
At times the patch has the line ends of Windows. At times 1 old line of the patch is changed, so the patch does not apply there.
The files and the patch are in memory: `patched` reads and writes them with no file of the system.

The rule: each file holds the lines of its hunks. A patch that does not apply stops: `<patch> does not apply to <file>`.
The files of the parts before it are patched, and that file and the files after it stay as they are.
The kinds: `shift`, `crlf`, `one`, `refused`, `files`, `insert`, `backslash` and `blank`.

| Mode of the false input | Cut |
| --- | --- |
| `no-shift` | The shift stays 0. |
| `no-crlf` | `patched` keeps the line ends of Windows. |
| `count-default` | A header with no count gives 0 lines. |
| `no-check` | No check of the old lines. |
| `one-part` | Only the first part of a patch. |
| `insert-start` | A hunk with no old lines starts 1 line too early. |

### sources

`rules.py` makes 6 inputs for each seed. A project has `a.zip`, with the folder `pkg` or `lib-1.2`, or with a folder for each of 3 targets.
The `top` of the source is that folder, or no `top`, or `{place}`, which is `{target}`. The address is `a.zip`, or the `file:` address of it.
The source has 0 to 2 patches that apply to the files of the archive. At times its digest is wrong, and at times its `top` is a folder that the archive does not have.
The folder of the source holds nothing, or a file and `fetched.txt` with the stamp or with a different stamp. At times the run does not fetch.
`archive_folder` gives the folder `archives` of the case. Its own rule checks it.

The rule, as `.toolchain/docs/fetch.py.md`, *Sources*, tells: a source whose `fetched.txt` holds the stamp stays as it is.
Else a run that does not fetch stops: `<name> is not fetched as project.toml states: run fetch`.
A wrong digest stops: `a.zip is not what the maker publishes: its sha256 is <digest>`. A missing top stops: `<name>: the archive has no folder nowhere`.
Else the folder holds the files of the archive, with each patch applied, and `fetched.txt` with the stamp.
A stop before the fetch leaves the folder as it is. In each case, `{<name>}` is the `top` folder.
With a folder for each target, a run for another target that does not fetch then sets `{<name>}` to the folder of that target.
The kinds: `none`, `kept`, `stale`, `unfetched`, `maker`, `top`, `patched` and `target`.

| Mode of the false input | Cut |
| --- | --- |
| `no-kept` | No check of `fetched.txt`. |
| `no-fetching` | A run that does not fetch fetches. |
| `no-top` | No check of the `top` folder. |
| `no-patch-stamp` | The stamp holds no digest of a patch. |
| `tree-value` | `{<name>}` is the `into` folder. |
| `no-patches` | No patch is applied. |

### archives

`rules.py` makes 8 inputs for each seed: an archive of 20 to 219 bytes, with the name `pkg<n>.zip`, `.tar.gz` or `.tar.xz`.
The folder of the digest holds nothing, the archive, other bytes in its place, or a part file with the first bytes of the archive or with other bytes.
The address is the archive, or a `file:` address with no file. At times the digest is wrong.
A `file:` address sends all the bytes, as a server that does not take a range does.
The rule is the steps of *The shared archives*: the text on the standard error, the stop, and the files that the folder holds after the call.
A wrapper of `downloaded` stops the run after 3 downloads, so a cut that loops fails by its claim: `the download goes on after 4 tries`.
The kinds: `fresh`, `kept`, `changed`, `part`, `rewrite`, `stops` and `maker`.

| Mode of the false input | Cut |
| --- | --- |
| `no-recheck` | No check of the digest of an archive that is there. |
| `no-reuse` | An archive that is there is downloaded again. |
| `no-maker` | No check of the digest of a download. |
| `append` | A download adds to the part file, also when the server sends all the bytes. |
| `no-stop` | A download that gives no new byte goes on. |
| `keep-part` | A download with a different digest keeps its part file. |

### unpack

`rules.py` makes 8 inputs for each seed: a zip, or a tar archive with or without gzip, with 1 to 4 files in the folder `pkg`.
Each file of a zip has a mode of 755, 644, 700, 600, 711 or 744.
A tar archive has at times a list `keep`, or a file `pkg/../../outside.txt`, or a link to `../../outside.txt`.
The rule: each file of a zip has the execute bits of its mode. On Windows, the system keeps no execute bit, so the rule reads the mode that `unpacked` gives to `chmod`.
A tar archive gives the files that `keep` matches. A file or a link outside the folder stops: `<archive>: ` and the error of `tarfile`, which names the file. No file is outside the folder.
The kinds: `zip-exec`, `zip-plain`, `tar`, `tar-keep`, `tar-outside` and `tar-link`.

| Mode of the false input | Cut |
| --- | --- |
| `no-mode` | No execute bits for the files of a zip. |
| `trusted` | The filter `fully_trusted` in place of `data`. |
| `no-keep` | Each file of a tar archive, also with `keep`. |
| `tar-folder` | A tar archive unpacks into the folder above its folder. |

### found

`rules.py` makes 8 inputs for each seed: a folder of zig and a folder of LLVM.
`fetched.txt` of the folder of zig is not there, holds a pinned digest, or holds a different digest.
The folder holds `zig` or `zig.exe` in a folder of it, deeper, or not at all. `zig version` writes the pinned version or a different one.
The rule starts no zig: a stub of `subprocess.run` writes the version.
`fetched.txt` of the folder of LLVM is not there, holds the pinned digest, or holds a different one. The folder holds `bin/clang` or `bin/clang.exe` in a folder of it, or not.
The rule, as *zig* and *LLVM* tell: `zig_found` gives zig only with a pinned digest, the program in a folder of the folder, and the pinned version.
`llvm_found` gives the folder of `clang` only with the pinned digest.
The kinds: `zig-found`, `zig-none`, `zig-other`, `zig-place`, `zig-version`, `llvm-found`, `llvm-none`, `llvm-other` and `llvm-missing`.

| Mode of the false input | Cut |
| --- | --- |
| `zig-stamp` | `zig_found` reads no `fetched.txt`. |
| `zig-version` | `zig_found` reads no version. |
| `llvm-stamp` | `llvm_found` reads no `fetched.txt`. |

### folder

`hooks.py` makes 1 repository `main` with 1 empty commit and its worktree `tree`, 1 time for each process. Each has the folders `a`, `a/b` and `a/b/c`.
It makes 4 inputs for each seed: 1 of these 8 places as the folder of the project, and `[fetch] archives` of `build/archives`, `cache` or `a/b/c`.
The rule, as *The shared archives* tells: at the top of `main` or of `tree`, `archive_folder` gives the folder in `main`. In a folder of them, it gives the folder in that folder.
git gives the same answer for the same command in the same folder, so `hooks.py` keeps the answer of each command of git for the process.
The kinds: `own`, `worktree` and `inner`.

| Mode of the false input | Cut |
| --- | --- |
| `no-own` | Each folder in a repository is the top of a worktree. |
| `no-common` | The top of a worktree keeps its own archives. |

### hooked

`hooks.py` makes 3 repositories, 1 time for each process: with no `core.hooksPath`, with a `core.hooksPath` in `.git`, and with a `core.hooksPath` outside the repository.
It makes 6 inputs for each seed: a repository, its top or its folder `sub`, and a hook.
The hook is not there, is not of mc23t, is the hook of `fetch`, or is an older hook of `fetch`.
It writes a global configuration, as of a developer, with a `core.hooksPath` outside each repository.
Then it sets `GIT_CONFIG_GLOBAL` to a file that is not there, and `GIT_CONFIG_NOSYSTEM`. It keeps the answer of each command of git, as in *folder*.
The rule, as *The hook* of `.toolchain/docs/fetch.py.md` tells: a folder that is not the top writes nothing.
A folder of `core.hooksPath` outside the repository, and a hook that is not of mc23t, each write their line, and the hook stays as it is.
Else `hooked` writes `the hook commit-msg checks each commit message`, and the hook is the hook of `fetch`.
A hook that has that text keeps its bytes and its time. On Linux and on macOS, its mode is 755.
The kinds: `written`, `rewritten`, `kept`, `foreign`, `outside`, `inside` and `sub`.

| Mode of the false input | Cut |
| --- | --- |
| `no-outside` | No check of the folder of `core.hooksPath`. |
| `no-write` | `hooked` writes no hook. |
| `no-foreign` | No check of the line of mc23t. |
| `always-write` | `hooked` writes the hook each time. |
| `no-top` | No check of the top of the repository. |
| `leaky` | `hooks.py` gives git the global configuration. This cuts `hooks.py`, not `fetch.py`. |

### script

`hooks.py` makes 1 repository. For each input, it writes the hook of `fetch` into it, with the text of `HOOK` of the code of the row.
It makes 6 inputs for each seed, 1 for each state of the `commits.py` of the worktree, from a place that the seed gives.
The gate has 1 seed, as each input starts git, the shell and Python. The states:

- no `commits.py`;
- a `commits.py` with `'--hook'` and `--message`;
- a `commits.py` with `--message`, and with `"--hook"` or `--hook` in a sentence, as the seed gives;
- a `commits.py` with `--message` only, or with `'--hook'` and no `--message`;
- a `commits.py` with `'--hook'`, and a hook that names a Python that is not there.

That `commits.py` writes `ran <mode> <file> E=<n> s=<n>` with the flags of Python, and ends with the status 0 or 3.
`hooks.py` runs the hook with `git hook run commit-msg -- <file>`.
The rule, as the table of *The hook* tells: no `commits.py`, and no `--message`, each pass and write their line. A Python that is not there stops with its line.
Else the hook runs `commits.py` with `--hook` if it holds `'--hook'`, else with `--message`, with `-E -s`, and ends with its status.
Then the rule takes the text that the hook looks for from `HOOK`. It writes `the shipped commits.py: ...` if the `commits.py` of mc23t does not hold it.
The kinds: `missing`, `hook`, `decoy`, `message`, `old` and `gone`.

| Mode of the false input | Cut |
| --- | --- |
| `no-tool` | No check of `commits.py`. |
| `no-fallback` | No fall back to `--message`. |
| `no-message` | No check of `--message`. |
| `no-python` | No check of the Python of `fetch`. |
| `no-flags` | No `-E` and no `-s`. |
| `exit-status` | The hook runs `commits.py`, and then ends with the status 1. |
| `grep-text` | The hook looks for `'--hook='`. |

### messages

`hooks.py` makes 32 inputs for each seed, and runs `message_of` of `commits.py`.
A stub of `git_setting` gives the settings of the input, and a stub of `subprocess.run` gives the folder of git of the case.
A message is a good first line, then up to 3 lines: empty, `# a note`, `#`, `#` with spaces, `more`, or `# Conflicts:`. At times it has the line of the scissors and lines after it.
The comment character is `#` or `;`. `commit.cleanup` is not set, or is `strip`, `verbatim`, `whitespace` or `scissors`.
`GIT_EDITOR` is not set, `:`, `true` or `vim`. The folder of git holds `CHERRY_PICK_HEAD`, `REVERT_HEAD` or neither. The run is the hook, or a run by hand.

The rule, as *The message of the hook* of `.toolchain/docs/commits.py.md` tells, after the cut at the line of the scissors:
a comment line with a word is a fault, unless git strips it. git strips with `strip`.
With no value, git strips in a run by hand only with a line of the comment character alone.
In the hook, it strips when `GIT_EDITOR` is not `:`, or while a cherry-pick or a revert waits. The kept message has no comment line.
The kinds: `note`, `scissors`, `by-hand`, `cleanup-<mode>`, `editor-none`, `editor-set`, `editor-colon` and `editor-colon-step`.

| Mode of the false input | Cut |
| --- | --- |
| `no-editor` | No check of `GIT_EDITOR`. |
| `no-steps` | No check of a cherry-pick or a revert that waits. |
| `no-cleanup` | No check of `commit.cleanup`. |
| `strip-all` | Each mode but `verbatim` strips. |
| `no-scissors` | No cut at the line of the scissors. |
| `no-hooked` | A run by hand reads `GIT_EDITOR` as the hook does. |
| `no-note` | A comment line is never a fault. |

`.toolchain/docs/fetch.py.md` gives the limits of these cases.
