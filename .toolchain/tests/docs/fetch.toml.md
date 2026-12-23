# .toolchain/tests/cases/fetch.toml

The group `fetch` checks `.toolchain/tools/fetch.py`.
Its cases run `fetch.py` or `build.py` on the project in `.toolchain/tests/data/fetch`, with the output in `{case}/out`.
That project has one source, `sample`: the archive `sample.zip` and the patch `.toolchain/tests/data/fetch/third_party/sample/<patch>.patch`.
The variable `patch` is `greeting`, the variable `top` is `sample`, and the variable `digest` is the digest of `sample.zip`.

The archive holds `sample/greeting.txt`. The patch `greeting` changes its line `hello` to `hello, patched`.
The patch `wrong` has a line of context that the file does not have.

| Case | Claim | False variant |
| --- | --- | --- |
| a source, patched | `fetch` patches `greeting.txt`, and the file holds `hello, patched`. | `--set patch=wrong`. |
| a patch that does not apply | With `--set patch=wrong`, `fetch` stops: `wrong.patch does not apply to greeting.txt`. | No `--set`. |
| an archive with no folder of its top | With `--set top=missing`, `fetch` stops: `fetch.py: sample: the archive has no folder missing`. | No `--set`: the top `sample` is in the archive. |
| a source that is not what its maker publishes | With a different digest, `fetch` stops: `sample.zip is not what the maker publishes`. | The digest of `sample.zip`. |
| a source that is not fetched | `build` stops: `sample is not fetched as project.toml states: run fetch`. | `fetch` in place of `build`. |
| a source that is fetched already | `fetched.txt` holds the stamp, thus `fetch` keeps `greeting.txt` as it is. | `fetched.txt` holds a different stamp. |
| a zip keeps the execute bits of its programs | `moded.py` writes `{case}/tools.zip`, fetches it with `fetched`, and writes `True`: `tool{exe}` can run. | `note.txt`, which has no execute bit. |
| a source with a folder for each target | After one `fetch`, a build for `aarch64-macos` and a build for `x86_64-linux-gnu` each copy `name.txt` of their own target. | `--set place=aarch64-macos`, so the two builds copy the file of `aarch64-macos`. |
| an archive in the shared folder is not downloaded again | `kept.py` puts `sample.zip` into the folder of its digest, and gives an address with no file. `kept` gives the archive: `sample.zip`. | The folder holds no archive, so `kept` stops. |
| a download that gives no new byte stops | The folder holds `sample.zip.part` with 3 bytes, and the address has no file. `kept` stops: `kept.py: sample.zip stops at 3 bytes: run fetch again`. | The address of `sample.zip`. |
| a download that gets all the bytes writes the archive again | The folder holds `sample.zip.part` with 3 bytes. A `file:` address sends all the bytes, so `kept` writes the file again, checks its digest, and gives `sample.zip`. | The address has no file. |
| an archive in the shared folder with a different digest is downloaded again | The folder of the digest holds a `sample.zip` with different bytes. `kept` writes `sample.zip in the archives has a different sha256: downloading it again`, downloads the archive, and gives `sample.zip`. | The folder holds the archive, so `kept` writes nothing. |
| a tar archive with a file outside its folder stops | `tarred.py` writes `{case}/sample.tar.gz` with the file `../outside.txt`, and unpacks it with `unpacked`. The filter `data` refuses the file: `tarred.py: sample.tar.gz: ` and the error of `tarfile`. | The file `inside.txt`. |
| a tar archive unpacks into its folder | `tarred.py` writes the file `inside.txt`, and the folder holds `['inside.txt']`. | The file `../outside.txt`. |
| a zig with no stamp of its digest is not used | `zigged.py` makes a folder of zig with `bin/zig` and `bin/zig.exe`, and no `fetched.txt`. `zig_found` gives nothing: `not found`. | The zig that `fetch` put in `[zig] folder` of the toolchain, with its stamp. |
| a zig with the stamp of a different digest is not used | The folder holds `fetched.txt` with 64 zeros. `zig_found` gives nothing: `not found`. | The zig of the toolchain. |
| a worktree keeps its archives in the folder of its main checkout | `archives.py` makes a repository `main` and its worktree `tree`. From `tree`, `archive_folder` gives `main/build/archives`. | The project is the folder `inner` of `main`. |
| a project in a folder of another repository keeps its own archives | The project is the folder `inner` of the repository `main`, and not its top. `archives` gives `main/inner/build/archives`. | The project is the worktree `tree`. |
| fetch writes the hook commit-msg into the repository | `written`: `the hook commit-msg checks each commit message`, and the hook is there. | `none`: no `fetch`, so no hook. |
| the hook of fetch refuses a commit message with a bad verb, in the checkout and in a worktree | `bad`: in both, git refuses the verb `let`: `the description starts with 'let', which is not a verb of [commits] verbs`. | `bad-none`: no `fetch`, so git makes the commits. |
| the hook of fetch lets a good commit message pass, in the checkout and in a worktree | `good`: in both, git makes the commit with `make`, and the hook writes `no fault in 1 commit message`. | `good-none`: no `fetch`, so no hook writes a line. |
| fetch keeps a hook commit-msg that is not its own | `the hook commit-msg is not the hook of mc23t: it stays, and git checks no commit message`, and git makes the commit with `let`. | `foreign-not`: no hook of its own, so `fetch` writes its hook, and git refuses the commit. |
| fetch writes no hook into a core.hooksPath outside the repository | `outside`: `the hook commit-msg is not written: core.hooksPath names a folder outside the repository, ...`, and the hook is missing. | `inside`: the folder is in `.git`, so `fetch` writes the hook. |
| a second fetch keeps the hook as it is | `again`: the hook keeps its time and its number of file. | `again-edited`: `fetch` writes the changed hook again. |
| the hook stops a commit when the Python of fetch is gone | `gone`: git refuses the commit: `the Python of fetch is gone: run project.py fetch again`. | `gone-not`: the hook names the Python of `fetch`, and git makes the commit. |
| the hook refuses a line that starts with # in a message of -m | `note`: `a line that starts with # may be kept by git: remove it`. | `note-not`: no `# a note`, and git makes the commit. |
| the hook takes the comment lines of a cherry-pick after a conflict, which git strips | A cherry-pick with a conflict, then `git cherry-pick --continue` with `GIT_EDITOR=true`. git gives the hook the lines `# Conflicts:`, and edits the message: made. | `commit.cleanup = whitespace`: git keeps the lines, so the hook refuses them. |
| the hook takes a line that starts with # in a message of -m when commit.cleanup is strip | `commit.cleanup = strip` and `-m '# a note'`: made. | No `commit.cleanup`: `-m` keeps the line, so the hook refuses it. |
| the hook refuses a line that starts with # of the editor when commit.cleanup is verbatim | `commit.cleanup = verbatim`, and the editor writes `#` and `# a note`: refused. | No `commit.cleanup`: `GIT_EDITOR` is set and is not `:`, so git edits and strips, and the hook takes the lines. |
| the hook takes the comment lines of cherry-pick --continue --no-edit, which git strips | `GIT_EDITOR` is `:`, and `CHERRY_PICK_HEAD` is there: made. | `commit --no-edit` after a merge: refused. |
| the hook refuses the comment lines of commit --no-edit after a merge, which git keeps | `MERGE_MSG` starts with a good line, and keeps its lines `# Conflicts:`. `GIT_EDITOR` is `:`: refused. | `git commit` with `GIT_EDITOR=true`: git edits and strips, so made. |
| a line of -m while a cherry-pick waits is not seen by the hook, a stated gap that CI checks | `git commit -m ... -m '# x'` while `CHERRY_PICK_HEAD` is there: made, though git keeps `# x`. This is the gap that `commits.py.md` names, and CI checks the message. | `commit --no-edit` after a merge: refused. |
| the hook takes a line that starts with # when the editor of core.editor edits the message | `core.editor` names an editor, `commit.status = false`, no `GIT_EDITOR` in the environment, and `-m '# a note' -e`. git gives the hook no `GIT_EDITOR`, and strips: made. | No `-e`: git does not edit, gives `GIT_EDITOR=:`, and the hook refuses. |
| the hook runs --message when the commits.py of the worktree has no --hook | `old-message`: that `commits.py` has `'--old'` in place of `'--hook'`, but its message still holds the text `--hook`. The commit edits `-m '# a note'` with the editor of `core.editor`. The hook runs `--message`, which reads no editor there, and refuses the line. | `old-message-not`: the `commits.py` of the worktree takes `--hook`. The hook runs `--hook`, which sees no `GIT_EDITOR`, and takes the line: made. |
| the commits.py of mc23t holds the text that the hook looks for | `grepped.py <root> shipped` takes the text of `grep -q -F -e` from the hook of `fetch.py`, and finds `'--hook'` in `commits.py`. Thus a change of the quotes of the argument fails here, and not in a silent fall back to `--message`. | `double`: the same `commits.py` with `"--hook"`: `not found`. |
| the cases of the hook do not read the global configuration of git of the machine | `machine`: a global configuration of git, as of a developer, names a `core.hooksPath` outside the repository. `hooked.py` sets `GIT_CONFIG_GLOBAL` to a file that is not there, so `fetch` writes the hook. | `machine-leaky`: no such step, so `fetch` reads that `core.hooksPath`, writes no hook, and the hook is missing. |
| the hook cuts the message of the editor at the line of the scissors | `scissors`: git makes the commit, and the hook writes `no fault in 1 commit message`. Without the cut, the changes after the scissors give a message of more than 1 line. | `scissors-two`: the editor writes 2 lines, and the hook refuses them. |
| the hook passes, and says so, when the commits.py of the worktree has no --message | `fallback`: git makes the commit with `let`, and the hook writes `commit message not checked: the commits.py of the worktree has no --message`. | `fallback-not`: the hook refuses `let`. |

The case `a source with a folder for each target` uses the project in `.toolchain/tests/data/fetch/everywhere`.
Its source `everywhere` is `everywhere.zip`, with one digest. The zip holds `<target>/name.txt` for each of the 6 targets, and each file holds the name of its target.
The `top` of the source is the variable `place`, which is `{target}`.
The artifact `name.txt` copies `name.txt` from the folder of the source.

The cases of `kept` run `.toolchain/tests/data/fetch/kept.py` with the folder of the case, `sample.zip`, what the folder of the digest holds, and the address.
The folder holds `archive`, `part` or `none`. The address is `archive`, the address of `sample.zip`, or `gone`, an address with no file.
`kept.py` makes the folder `{case}/archives/<digest>`, calls `shared_archive` of `fetch.py`, and writes the name of the archive that it gives.

The cases of `archives` run `.toolchain/tests/data/fetch/archives.py` with the folder of the case and the place of the project: `worktree` or `inner`.
The program makes the repository `{case}/main` with 1 empty commit, sets the folder of the project, and writes the folder that `archive_folder` of `fetch.py` gives, from the folder of the case.

The case `a zip keeps the execute bits of its programs` runs `.toolchain/tests/data/fetch/moded.py`, which makes a zip with no network.
The zip records the mode 755 for `tool` and for `tool.exe`, and 644 for `note.txt`.
The program writes if the owner of the named file can run it.
On Linux and on macOS, `tool` keeps the execute bits of the zip. On Windows, the name `tool.exe` makes a program.

`.toolchain/docs/fetch.py.md` gives the limits of these cases.

The cases of the hook run `.toolchain/tests/data/fetch/hooked.py`. It copies `.toolchain` of the repository, but not `tests` and `docs`, into a new repository of git in `{case}/repo`, and commits it.
It sets `GIT_CONFIG_GLOBAL` to `{case}/none`, a file that is not there, and `GIT_CONFIG_NOSYSTEM`, for git, `fetch` and the hook.
Thus a `core.hooksPath`, `core.commentChar` or `commit.cleanup` of the machine does not change a case.
The `project.toml` of the copy gets each target of the toolchain, so `fetch` runs on each host of CI. When `fetch` ends with a status that is not 0, it writes all the lines of `fetch`, so the case names the cause.
With most modes, it runs `fetch.py` on that repository, and writes whether the hook is there. With `none`, `good-none` and `bad-none`, it runs no `fetch`. With `foreign`, it first writes a hook `commit-msg` of its own.
With `written`, `none`, `outside` and `inside`, it stops there. With `foreign` and `foreign-not`, it then commits with `let` in the checkout.
With `outside`, `core.hooksPath` names `{case}/shared`. With `inside`, it names `.git/kept_hooks` of the repository.
With `again`, it runs `fetch` 2 times, and writes whether the hook keeps its time and its number of file. With `again-edited`, it changes the hook between the 2 runs.

With `gone`, the hook names a Python that is not there. With `note`, the commit adds `-m "# a note"`.
With `scissors`, the editor writes the message, and `git commit -v` adds the line of the scissors and the changes. With `scissors-two`, the editor writes 2 lines.
With `fallback`, the `commits.py` of the worktree has no `--message`. A mode that ends with `-not` is the same with no fault.
With a mode of a conflict, it makes the commits of the 2 sides before `fetch`, so the hook runs only for the commit that the case checks.
With `good` and `bad`, it makes a worktree in `{case}/other`, and commits there and in the checkout with the verb `make`, or with `let`, which is not in the list. Another mode stops it: `hooked.py: no mode <mode>`.
For each commit, it writes whether git refused it, and the lines that the hook writes.

The rows of `good`, `bad` and of a conflict can take more than `[test] slow` of 10 seconds, and the run names them as slow cases.
Each one starts git about 20 times, and the hook starts Python and git again for each commit that it checks.
On Windows, each of them alone took 6 to 8 seconds, and about 12 seconds when the 20 rows of the hook ran at the same time.
Their claims need these commits, so the rows keep them.
