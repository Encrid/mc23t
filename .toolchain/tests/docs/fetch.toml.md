# .toolchain/tests/cases/fetch.toml

The group `fetch` checks `.toolchain/tools/fetch.py`, and the part of `.toolchain/tools/commits.py` that the hook of `fetch` runs.
It has 4 cases of the whole path, then 10 rule cases. No case uses the network: an address is a `file:` address of the folder of the case.

## The cases of the whole path

| Case | Claim | False variant |
| --- | --- | --- |
| a source, patched | `fetch.py` fetches the project in `.toolchain/tests/data/fetch`, and patches `greeting.txt`, which holds `hello, patched`. | `--set patch=wrong`. |
| with --target, fetch gets the source of a target that does not run here | The project of `.toolchain/tests/data/fetch/targets` has the target `far`, which runs on no machine, and a source with a folder for each target. `--target far` fills the folder of `far`. | No `--target`: only the folder of this machine. |
| with a --target that the project does not have, fetch stops | `--target farther` stops: `no target farther; the targets: <the targets>`. | `--target far`. |
| in a real repository, the hook of fetch refuses what git keeps and a bad verb, in the checkout and in a worktree | `all`: 4 lines. See below. | `none`: no `fetch`, so git makes each commit, and the hook says nothing. |

The project of `a source, patched` has one source, `sample`: the archive `sample.zip` and the patch `third_party/sample/<patch>.patch`.
Its `sha256` is `{digest}` and its `top` is `{top}`, so the case also checks that `fetch` expands them.
The variable `patch` is `greeting`. The archive holds `sample/greeting.txt`, and the patch `greeting` changes its line `hello` to `hello, patched`.
The patch `wrong` has a line of context that the file does not have.

The other case runs `.toolchain/tests/data/fetch/hooked.py <root> <case> <mode>`.
It copies `.toolchain` of the repository, but not `tests` and `docs`, into a new repository of git in `{case}/repo`, and commits it.
It sets `GIT_CONFIG_GLOBAL` to `{case}/none`, a file that is not there, and `GIT_CONFIG_NOSYSTEM`, for git, `fetch` and the hook.
Thus a `core.hooksPath`, `core.commentChar` or `commit.cleanup` of the machine does not change a case.
The `project.toml` of the copy gets each target of the toolchain, so `fetch` runs on each host of CI.
When `fetch` ends with a status that is not 0, `hooked.py` writes all the lines of `fetch`, so the case names the cause.

`hooked.py` makes the commits of 2 sides that change `x.txt` before `fetch`, so the hook runs only for the commits that the case checks.
Then it does these steps in the same repository, and writes whether git refused each commit, and the lines of the hook:

1. It merges the side, which gives a conflict. `MERGE_MSG` gets a good first line, and keeps its lines `# Conflicts:`.
   `git commit --no-edit` gives the hook `GIT_EDITOR=:`, and git keeps those lines. The hook refuses them.
   Then it stops the merge.
2. It does a cherry-pick of the side, which gives a conflict, and then `git cherry-pick --continue --no-edit`.
   git strips the lines `# Conflicts:` here, so the hook makes the commit. The case also claims that the message has no comment line.
3. It makes a worktree in `{case}/other`, and commits with the verb `let` there and in the checkout.
   git refuses each: `the description starts with 'let', which is not a verb of [commits] verbs`.

Another mode stops it: `hooked.py: no mode <mode>`. The case starts git about 30 times, and can take more than `[test] slow` of 10 seconds.

## The rule cases

Each rule case is a table: `<program> <root> <seeds> <case> <rule>`. The program is `.toolchain/tests/data/fetch/rules.py`, `hooks.py` or `placed.py`, which has no `<rule>`.
For each seed, it makes the inputs of the rule with xorshift, and runs the code of the tool on each input in the process of the program.
It writes `seed <n>: the <rule>: sample <n>: <fault>` for each input that breaks the rule.
Then it writes `the reach of <kind>: <n>`, the count of the inputs of each kind, and `the <rule>: <n> seeds, <n> fail`. It also writes the line `inputs:`.
The input of each row is `kept`, and its false input is a mode that cuts 1 part of the tool in memory.
A run with a cut stops at the first input that breaks the rule, so each false row runs only the inputs that it needs.
In a world of `test --break`, the program writes the answer of `kept` into a file beside the file of the seeds, with a key of the tool text and the seeds. The other worlds of the same run read that file, and do not run `kept` again. This is so only when `kept` is the first answer of the world. Thus the run as written in each round, its copies, the reverse order, and a `kept` after a cut still run `kept`. If a world cannot read or write that file while a different world writes it, the world uses its own answer.
A row claims 0 faults and a reach of 1 or more for the kinds of its part. Each kind that a rule counts has a row that claims it.
The program writes `the cut <mode> finds no text of <tool> to change` if the tool does not hold that part exactly 1 time. Then the false row passes, and `test --break` names it.
A row with the same code as an earlier row writes the lines of that row again, and does not run the rule again.
A stop of the tool is `<program>: <text>`, as `die` of `shared.py` writes it.
Some inputs come from the number of the input, not from the seed, so a rare kind is in each seed. The sections tell which.

### patches

`rules.py` makes 32 inputs for each seed: 1 to 3 files, each of 3 to 12 lines, with or without a new line at its end.
Each file gets 1 to 3 hunks in the form of `git diff`. A hunk has up to 2 lines of context before and after, up to 3 old lines and up to 3 new lines.
At times a hunk has its new lines before its old lines, as a different tool can write it.
At times a hunk has no old line, as `git diff -U0` writes an insert. The count of a header is left out for 1 line, as git does.
At times the patch adds the new line at the end of a file, or removes it. Then a hunk changes the last line.
A side of a hunk that ends at the last line of a file with no new line gets the line `\ No newline at end of file`.
An empty line of context is at times written with no space. At times the patch has the line ends of Windows.
At times 1 old line of the patch is changed, so the patch does not apply there. At times a hunk loses its last line.
The files and the patch are in memory: `patched` reads and writes them with no file of the system.
A check out of the gate applied the patches of 100 seeds with `git apply`, and git gave the same files.

The rule: each file holds the lines of its hunks, and has a new line at its end as the patch tells.
A patch that does not apply stops: `<patch> does not apply to <file>`.
A hunk with fewer lines than its counts stops: `<patch> has a hunk of <file> that ends before its lines`.
The files of the parts before it are patched, and that file and the files after it stay as they are.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `no-shift` | The shift stays 0. | `shift` |
| `no-crlf` | `patched` keeps the line ends of Windows. | `crlf` |
| `count-default` | A header with no count gives 0 lines. | `one` |
| `no-check` | No check of the old lines. | `refused` |
| `one-part` | Only the first part of a patch. | `files` |
| `insert-start` | A hunk with an old count of 0 starts 1 line too early. | `insert` |
| `no-end` | The markers of no new line change no file. | `newline-add`, `newline-drop` |
| `no-marker-skip` | A marker is read as a line of another form. | `marker-mid` |
| `one-end` | A marker of the new lines counts only if no marker comes after it. | `plus-first` |
| `no-blank` | An empty line is not a line of the hunk. | `blank` |
| `no-whole` | No check that a hunk has all its lines. | `truncated` |

### sources

`rules.py` makes 6 inputs for each seed. A project has `a.zip`, with the folder `pkg` or `lib-1.2`, or with a folder for each of 3 targets.
The `top` of the source is that folder, or no `top`, or `{top}`, or `{place}`, which is `{target}`, at times with a folder `pkg` in it. The address is `a.zip`, or the `file:` address of it.
The `sha256` of the source is the digest, or at times `{digest}`. At times the digest is wrong.
The source has 0 to 2 patches that apply to the files of the archive. At times its `top` is a folder that the archive does not have.
A patch can take the last line end of a file away, and the next patch then starts from that text. At times the source has a key that is not known.
The folder of the source holds nothing, or a file and `fetched.txt` with the stamp or with a different stamp. At times the run does not fetch.
Input 1 has a `top` that the archive does not have, and input 2 has a wrong digest. Both fetch into an empty folder.
`archive_folder` gives the folder `archives` of the case. Its own rule checks it.

The rule, as `.toolchain/docs/fetch.py.md`, *Sources*, tells: a source whose `fetched.txt` holds the stamp stays as it is.
Else a run that does not fetch stops: `<name> is not fetched as project.toml states: run fetch`.
A wrong digest stops: `a.zip is not what the maker publishes: its sha256 is <digest>`. A missing top stops: `<name>: the archive has no folder nowhere`.
Else the folder holds the files of the archive, with each patch applied, and `fetched.txt` with the stamp.
A stop before the fetch leaves the folder as it is. In each case, `{<name>}` is the `top` folder.
With a folder for each target, a run for another target that does not fetch then sets `{<name>}` to the folder of that target. If the source has a patch, that run stops, since the folder of the other target is not patched.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `no-kept` | No check of `fetched.txt`. | `kept` |
| `no-fetching` | A run that does not fetch fetches. | `unfetched` |
| `no-top` | No check of the `top` folder. | `top` |
| `no-patch-stamp` | The stamp holds no digest of a patch. | `stale`, `stale-patched` |
| `no-top-stamp` | The stamp does not hold the `top` folder of a patched source. | `target-patched` |
| `last-top-stamp` | The stamp holds only the last part of the `top` folder. | `inner-patched` |
| `tree-value` | `{<name>}` is the `into` folder. | `target` |
| `no-patches` | No patch is applied. | `patched`, `patched-with-no-line-end` |
| `no-known` | No check of the keys of a source. | `unknown-key` |
| `no-expand-sha256` | No variable in `sha256` is expanded. | `digest-variable` |
| `no-expand-top` | No variable in `top` is expanded for the folder. | `top-variable` |
| `no-maker` | No check of the digest of a download. | `maker` |

### archives

`rules.py` makes 8 inputs for each seed: an archive of 20 to 219 bytes, with the name `pkg<n>.zip`, `.tar.gz` or `.tar.xz`.
The folder of the digest holds nothing, the archive, other bytes in its place, or a part file with the first bytes of the archive or with other bytes.
The address is the archive, or a `file:` address with no file. At times the digest is wrong.
A `file:` address sends all the bytes, as a server that does not take a range does.
The rule is the steps of *The shared archives*: the text on the standard error, the stop, and the files that the folder holds after the call.
A wrapper of `downloaded` stops the run after 3 downloads, so a cut that loops fails by its claim: `the download goes on after 4 tries`.
An archive that is there counts as `kept` only when the digest is right, else as `changed`.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `no-recheck` | No check of the digest of an archive that is there. | `changed` |
| `no-reuse` | An archive that is there is downloaded again. | `kept` |
| `no-maker` | No check of the digest of a download. | `maker` |
| `append` | A download adds to the part file, also when the server sends all the bytes. | `rewrite`, `part` |
| `no-stop` | A download that gives no new byte goes on. | `stops` |
| `keep-part` | A download with a different digest keeps its part file. | `maker` |
| `no-rename` | A download keeps its part file, and gives no archive. | `fresh` |

### mirrors

`rules.py` makes 12 inputs for each seed: an archive of 300 to 599 bytes, a list of 0 to 4 mirrors, and a kept list that is not there, 100 seconds old or 90,000 seconds old.
In 1 of 4 inputs a folder has the name of the kept list, so nothing can replace it. At times a part file is there, with the first bytes of the archive or with other bytes.
The server of the list gives the list, an error, or a page with no mirror.
`urlopen`, the clock and the random order are stand-ins, so no input uses the network, and none waits. The stand-in of the random order turns the list around.
Each mirror does 1 of these: it gives the archive, with or without its length, takes a range, gives an error, refuses each range, does not answer, or has an address that is no address.
Or it gives other bytes, is too slow, is slow only at first, comes slowly to its end, does not end, or ends too soon with right or with other bytes.
The maker takes a range. At times each of its answers ends after 250 bytes, with right or with other bytes, and so does a mirror. A run that asks more than 60 times stops with a fault.
The rule: `shared_archive` asks for the stated addresses, each from the stated byte and with its limit of time, and the maker is the last one. Then the folder holds only the right archive. If the maker gives other bytes from byte 0, `shared_archive` stops with its message, and the folder holds no archive.
A second call finds the archive, and does not ask for the mirrors.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `no-mirrors` | `shared_archive` asks no mirror. | `mirror` |
| `mirror-only` | `shared_archive` ends after the mirrors. | `fallback` |
| `no-shuffle` | The order of the list. | `order` |
| `no-source` | An address with no `source`. | `mirror` |
| `mirror-trusted` | No check of the digest of the archive of a mirror. | `way-bad` |
| `mirror-keep-bad` | A file with a different digest stays as the part file. | `way-bad` |
| `mirror-raises` | An error of the server stops `fetch`. | `way-error` |
| `mirror-restart` | Each mirror starts from byte 0. | `resume` |
| `no-rate` | No check of the speed. | `way-slow` |
| `no-grace` | The speed counts from the first byte. | `way-late` |
| `no-length` | The end of the answer is the end of the archive. | `way-short` |
| `no-age` | A kept list is never old. | `list-old` |
| `always-list` | Each download asks for the list. | `list-young` |
| `empty-list` | Each answer replaces the kept list. | `list-bad` |
| `mirror-odd` | `mirror_gives` stops on a `ValueError`. | `way-odd` |
| `mirror-once` | A mirror gets no second try. | `again` |
| `maker-once` | The maker gets no second try. | `maker-again` |
| `maker-ever` | Each wrong archive of the maker gives a new try. | `wrong` |
| `refuse-whole` | An error 416 is the end of the archive, also from byte 0. | `way-refuse` |
| `no-size` | No limit of the bytes. | `way-endless` |
| `end-late` | The speed counts also after the end. | `way-crawl` |
| `list-crash` | An error of the system at the list stops `fetch`. | `list-stuck` |
| `list-odd` | A line that is not ASCII is a mirror. | `list-odd` |

### unpack

`rules.py` makes 8 inputs for each seed: a zip, or a tar archive with or without gzip, with 1 to 4 files in the folder `pkg`.
The odd inputs are a zip, and the even inputs a tar archive. Each file of a zip has a mode of 755, 644, 700, 600, 711 or 744.
A tar archive has at times a list `keep`, or a file `pkg/../../outside.txt`, or a link to `../../outside.txt`.
The rule: each file of a zip has the execute bits of its mode. On Windows, the system keeps no execute bit, so the rule reads the mode that `unpacked` gives to `chmod`.
A tar archive gives the files that `keep` matches. A file or a link outside the folder stops: `<archive>: ` and the error of `tarfile`, which names the file. No file is outside the folder.
A zip with a file with an execute bit counts as `zip-exec`, and a zip with a file with no execute bit as `zip-plain`.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `no-mode` | No execute bits for the files of a zip. | `zip-exec` |
| `all-exec` | Each file of a zip gets all the execute bits. | `zip-plain` |
| `trusted` | The filter `fully_trusted` in place of `data`. | `tar-outside`, `tar-link` |
| `no-keep` | Each file of a tar archive, also with `keep`. | `tar-keep` |
| `tar-folder` | A tar archive unpacks into the folder above its folder. | `tar` |

### found

`rules.py` makes 8 inputs for each seed: a folder of zig and a folder of LLVM.
`fetched.txt` of the folder of zig is not there, holds a pinned digest, or holds a different digest.
The folder holds `zig` or `zig.exe` in a folder of it, deeper, or not at all. `zig version` writes the pinned version or a different one.
Input 1 has a good zig that writes a different version. The rule starts no zig: a stub of `subprocess.run` writes the version.
`fetched.txt` of the folder of LLVM is not there, holds the pinned digest, or holds a different one. The folder holds `bin/clang` or `bin/clang.exe` in a folder of it, or not.
The rule, as *zig* and *LLVM* tell: `zig_found` gives zig only with a pinned digest, the program in a folder of the folder, and the pinned version.
`llvm_found` gives the folder of `clang` only with the pinned digest.

Then the rule starts `main` with a stand-in for each step, with or without `--llvm`, and with a program that is there or not.
The rule: `--llvm` gets LLVM and does no more. Else `main` gets zig, and then the sources, the dependencies and the hook. A target that is not there stops it after zig.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `zig-no-stamp` | `zig_found` takes a folder with no `fetched.txt`. | `zig-none` |
| `zig-other-digest` | `zig_found` takes any digest in `fetched.txt`. | `zig-other` |
| `zig-deep` | `zig_found` also finds a zig deeper in the folder. | `zig-place` |
| `zig-never` | `zig_found` gives nothing. | `zig-found` |
| `zig-version` | `zig_found` reads no version. | `zig-version` |
| `llvm-no-stamp` | `llvm_found` takes a folder with no `fetched.txt`. | `llvm-none` |
| `llvm-other-digest` | `llvm_found` takes any digest in `fetched.txt`. | `llvm-other` |
| `llvm-never` | `llvm_found` gives nothing. | `llvm-found` |
| `no-llvm` | `fetch --llvm` does the work of `fetch`. | `start-llvm` |
| `no-zig-fetch` | `fetch` gets no zig. | `start-zig` |
| `llvm-missing` | `llvm_found` gives the folder also with no `clang`. | `llvm-missing` |

### placed

The program is `placed.py`. It makes 24 inputs for each seed: zig in a zip or LLVM in a tar archive, the state of its folder, and 1 to 3 runs of `fetch`.
The folder is not there, whole with or without `fetched.txt`, without 1 file, with 1 file that is too short, or of a different version. Or it is broken: `zig` has other bytes, or the link `clang` is not there.
The archive also has an entry for each of 3 folders, and 1 of them is empty. No state of the folder has that empty folder.
Each line of `fetch.py` that a run starts is 1 step. A run starts the next run at a drawn step, and 1 run in 3 dies at a drawn step.
A run that waits for the lock gives the turn back. The rule starts 1 more run at the end, which does not die.
After a step, the rule reads the folder file by file. A lock of the rule stops each new name of a folder during such a read.
The system refuses the first 0, 1, 3 or 1000 renames of a folder. A run dies only between 2 lines of `fetch.py`, so the rule makes no archive that is half unpacked.
The rule uses no network, no zig and no real time: stubs give the archive, the version and the clock.

These must be true at each step:

- A folder that is whole stays whole.
- The folder has the files that it had at the start, or it is whole, or it is not there.

These must be true at the end:

- Each run that does not die gives the program, or stops as *A folder that others use* tells after 1000 refused renames.
- The folder is whole, and nothing stays beside it but the lock, if no run died.
- The archive is asked for 1 time, and 1 more time for each dead run. With a good `fetched.txt` no run asks for it.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `as-before` | The code before this rule: no lock, and the folder is removed and unpacked in its place. | `the folder whole` |
| `no-look` | `made_whole` compares nothing, and makes each folder again. | `the folder whole` |
| `no-lock` | `one_run` takes no lock. | `3 runs` |
| `in-place` | The archive unpacks into the folder, not beside it. | `the folder none`, `the folder half` |
| `left-stays` | The work of a dead run stays. | `a dead run` |
| `no-size` | `is_whole` compares no size. | `the folder short` |
| `any-folder` | `is_whole` asks only if the folder is there. | `the folder half` |
| `no-links` | `packed_files` leaves out the links. | `the tool llvm` |
| `zip-folders` | `is_whole` looks for a file for each folder of a zip. | `the tool zig` |
| `tar-folders` | `is_whole` also wants the empty folder of a tar. | `the tool llvm` |
| `stamp-only` | A folder with the right sizes stays, also with no pinned program. | `the folder broken` |
| `every-file` | `is_whole` also wants the files that `keep` does not match. | `the tool llvm` |
| `asks-again` | A run that waited does not look for the program again. | `2 runs` |
| `old-stays` | `<folder>.old` stays. | `the folder other` |
| `one-try` | `given_name` stops at the first refusal. | `a name that comes late` |
| `goes-on` | `given_name` writes its text and goes on. | `a folder in use` |

### folder

`hooks.py` makes 1 repository `main` with 1 empty commit and its worktree `tree`, 1 time for each process. Each has the folders `a`, `a/b` and `a/b/c`.
It makes 4 inputs for each seed: 1 of these 8 places as the folder of the project, and `[fetch] archives` of `build/archives`, `cache` or `a/b/c`.
Input 0 is the top of `tree`, and input 1 is a folder in `main` or `tree`.
The rule, as *The shared archives* tells: at the top of `main` or of `tree`, `archive_folder` gives the folder in `main`. In a folder of them, it gives the folder in that folder.
git gives the same answer for the same command in the same folder, so `hooks.py` keeps the answer of each command of git for the process.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `no-own` | Each folder in a repository is the top of a worktree. | `inner` |
| `no-common` | The top of a worktree keeps its own archives. | `worktree` |

### hooked

`hooks.py` makes 3 repositories with no commit, 1 time for each process. It writes their `core.hooksPath` into `.git/config`.
The repositories have no `core.hooksPath`, a `core.hooksPath` in `.git`, and a `core.hooksPath` outside the repository.
It makes 6 inputs for each seed: a repository, its top or its folder `sub`, and a hook.
The hook is not there, is not of mc23t, is the hook of `fetch`, or is an older hook of `fetch`.
It writes a global configuration, as of a developer, with a `core.hooksPath` outside each repository.
Then it sets `GIT_CONFIG_GLOBAL` to a file that is not there, and `GIT_CONFIG_NOSYSTEM`. It keeps the answer of each command of git, as in *folder*.
The rule, as *The hook* of `.toolchain/docs/fetch.py.md` tells: a folder that is not the top writes nothing.
A folder of `core.hooksPath` outside the repository, and a hook that is not of mc23t, each write their line, and the hook stays as it is.
Else `hooked` writes `the hook commit-msg checks each commit message`, and the hook is the hook of `fetch`.
A hook that has that text keeps its bytes and its time. On Linux and on macOS, its mode is 755.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `no-outside` | No check of the folder of `core.hooksPath`. | `outside` |
| `no-write` | `hooked` writes no hook. | `written`, `inside` |
| `no-foreign` | No check of the line of mc23t. | `foreign` |
| `always-write` | `hooked` writes the hook each time. | `kept` |
| `no-rewrite` | `hooked` keeps an older hook of `fetch`. | `rewritten` |
| `no-top` | No check of the top of the repository. | `sub` |
| `leaky` | `hooks.py` gives git the global configuration. This cuts `hooks.py`, not `fetch.py`. | `written` |

### script

`hooks.py` makes 1 repository with no commit. For each input, it writes the hook of `fetch` into it, with the text of `HOOK` of the code of the row.
It makes 5 inputs for each seed, 1 for each state of the `commits.py` of the worktree, from a place that the seed gives.
The gate has 2 seeds, as each input starts the shell, git and Python. The states:
On Windows, it copies the shell of git and its `grep` into the folder of the case. The shells of 1 folder share an object, and a program with the guard cannot open that of git.

- `missing`: no `commits.py`;
- `hook`: a `commits.py` with `'--hook'` and `--message`;
- `fallback`: a `commits.py` with `--message`, and with `"--hook"`, `--hook` in a sentence, or no `--hook`, as the seed gives;
- `old`: a `commits.py` with `'--hook'` and no `--message`;
- `gone`: a `commits.py` with `'--hook'`, and a hook that names a Python that is not there.

That `commits.py` writes `ran <mode> <file> E=<n> s=<n>` with the flags of Python, and ends with the status 0 or 3.
`hooks.py` runs the hook with `sh <hook> msg.txt` in the top of the repository, as git does.
With no `sh` on the path, it runs `git hook run commit-msg -- msg.txt`.
The rule, as the table of *The hook* tells: no `commits.py`, and no `--message`, each pass and write their line. A Python that is not there stops with its line.
Else the hook runs `commits.py` with `--hook` if it holds `'--hook'`, else with `--message`, with `-E -s`, and ends with its status.
Then the rule takes the text that the hook looks for from `HOOK`. It writes `the shipped commits.py: ...` if the `commits.py` of mc23t does not hold it.
A run with a cut runs the hook only for the states of its kinds in the table, as these states show its fault in each seed.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `no-tool` | No check of `commits.py`. | `missing` |
| `no-fallback` | No fall back to `--message`. | `fallback` |
| `no-message` | No check of `--message`. | `old` |
| `no-python` | No check of the Python of `fetch`. | `gone` |
| `no-flags` | No `-E` and no `-s`. | `hook` |
| `exit-status` | The hook runs `commits.py`, and then ends with the status 1. | `hook`, `fallback` |
| `grep-text` | The hook looks for `'--hook='`. | `hook` |

### messages

`hooks.py` makes 32 inputs for each seed, and runs `message_of` of `commits.py`.
A stub of `git_setting` gives the settings of the input, and a stub of `subprocess.run` gives the folder of git of the case.
Each input is a way to commit, and `GIT_EDITOR` and the folder of git are as git makes them for that way:

| Way | `GIT_EDITOR` | Folder of git | git with no `commit.cleanup` |
| --- | --- | --- | --- |
| `-m` | `:` | | keeps the comment lines |
| `editor` | `true` or `vim` | | strips them |
| `core-editor` | not set, as with `core.editor` | | strips them |
| `merge-no-edit` | `:` | | keeps them |
| `pick-no-edit`, `revert-no-edit` | `:` | `CHERRY_PICK_HEAD` or `REVERT_HEAD` | strips them |
| `pick-edit` | `true` or `vim` | `CHERRY_PICK_HEAD` | strips them |
| `pick-commit` | `:` | `CHERRY_PICK_HEAD` | keeps them |
| `by-hand` | not set, `:` or `true` | | no commit |

`merge-no-edit` is `git merge`, then `git commit --no-edit`. `pick-no-edit` is `git cherry-pick --continue --no-edit`.
`pick-commit` is `git commit -m` or `git commit --no-edit` while a cherry-pick waits.
The hook sees the same as for `pick-no-edit`, so it cannot tell them apart. It takes the comment lines, and git keeps them.
The rule writes this miss as the result that it expects, and counts it as `gap`.

A message is a good first line, then up to 3 lines: empty, `# a note`, `#`, `#` with spaces, `more`, or `# Conflicts:`.
A way that edits the message has at times the line of the scissors, as with `-v`, and lines after it.
The comment character is `#` or `;`. `commit.cleanup` is not set, or is `strip`, `verbatim`, `whitespace` or `scissors`.
`strip` strips the comment lines, and `verbatim`, `whitespace` and `scissors` keep them above the scissors.

The rule, as *The message of the hook* of `.toolchain/docs/commits.py.md` tells, after the cut at the line of the scissors:
a comment line with a word is a fault, unless git strips it, as the table and `commit.cleanup` tell.
In a run by hand with no `commit.cleanup`, the rule takes the comment lines only with a line of the comment character alone.
The kept message has no comment line. A way counts as a kind only when the message has a comment line with a word.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `no-editor` | No check of `GIT_EDITOR`. | `editor`, `core-editor`, `pick-edit` |
| `no-steps` | No check of a cherry-pick or a revert that waits. | `pick-no-edit`, `revert-no-edit`, `pick-commit`, `gap` |
| `no-cleanup` | No check of `commit.cleanup`. | `cleanup-strip`, `cleanup-verbatim` |
| `strip-all` | Each mode but `verbatim` strips. | `cleanup-whitespace`, `cleanup-scissors` |
| `no-scissors` | No cut at the line of the scissors. | `scissors` |
| `no-hooked` | A run by hand reads `GIT_EDITOR` as the hook does. | `by-hand` |
| `no-note` | A comment line is never a fault. | `note`, `-m`, `merge-no-edit` |

`.toolchain/docs/fetch.py.md` gives the limits of these cases.

## The refusals

`refusals.toml.md` describes the program of this table.

| Case | Claim | False variant |
| --- | --- | --- |
| LLVM on a machine for which it has no archive | `LLVM is pinned for x86_64-linux-gnu only`. | That machine. |
| an archive of LLVM with no clang | `the archive holds no clang 1.2.3`. | The folder has clang. |
| zig on a machine for which it has no archive | `zig is fetched on a machine that runs a target`. | A machine with an archive. |
| an archive of zig with no zig | `the archive holds no zig 1.2.3`. | The folder has zig. |
| fetch on a machine of no target | `fetch runs on a machine of a target`. | The machine runs a target. |
| a folder that cannot get its name | Windows refuses to give a folder its name while a program uses a file of it. The text tells which program to stop. | The name is given. |
