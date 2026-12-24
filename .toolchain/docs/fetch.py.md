# .toolchain/tools/fetch.py

`fetch.py` gets zig and the sources of the project.
Then it takes the dependencies with `dependencies.py`, and writes the hook `commit-msg` of git: *The hook*.
`build.py` uses the functions `zig_found` and `sources` of `fetch.py`.

## Functions

| Function | Result |
| --- | --- |
| `zig_found(zig)` | Gives the path of the pinned zig, or nothing: *zig*. |
| `archive_folder(fetch)` | Gives the folder of the archives: *The shared archives*. `fetch` is the table `[fetch]` of `toolchain.toml`. |
| `fetched(url, digest, folder, fetch, keep, mirrors)` | Gets an archive with `shared_archive`, and unpacks it into an empty folder. `fetch` is the table `[fetch]` of `toolchain.toml`. |
| `one_run(folder)` | Holds the lock of a folder of zig or LLVM while its block runs: *A folder that others use*. |
| `made_whole(url, digest, folder, fetch, found, keep, mirrors)` | Keeps the folder of zig or LLVM if it is whole, or puts a new one in its place: *A folder that others use*. |
| `is_whole(archive, folder, keep)` | Tells if a folder has each file of the archive that `keep` matches, with its size. |
| `has_size(path, size)` | Tells if a file has a size. With no size, a link, it tells if the path is there. |
| `packed_files(archive)` | Gives the path and the size of each file of an archive. A link has no size. |
| `given_name(folder, new)` | Gives a folder its new name. If the system refuses it, it tries again for 60 seconds, and then stops. |
| `digest_of(path)` | Gives the sha256 of a file. |
| `shared_archive(url, digest, folder, fetch, mirrors)` | Gives the path of the archive in the shared folder `folder`. It downloads the archive first if it is not there, as *The shared archives* tells. `mirrors` gives the addresses of the mirrors, and `shared_archive` calls it only before a download. |
| `mirrors_of(zig, fetch, file)` | Gives the address of the archive `file` on each mirror, in a random order: *The mirrors*. |
| `size_of(path)` | Gives the count of the bytes of a file, and 0 if there is no file. |
| `mirror_lines(path)` | Gives each word of a list of mirrors that starts with `https://` and holds only ASCII, and none if it cannot read the list. |
| `mirrored(url, path, digest, fetch)` | Downloads the archive `path` from a mirror, and tells if it has the digest: *The mirrors*. |
| `mirror_gives(url, part, had, fetch)` | Runs `downloaded` with the limits of a mirror. An error of the server, or an address that is no address, is no download. |
| `downloaded(url, part, had, timeout, rate, most)` | Downloads the bytes of the address after the first `had` bytes, into the file `part`. It tells if the download came to its end. |
| `copied(got, out, grace, rate, most)` | Writes the bytes of an answer into a file. It tells if the answer came to its stated length. After `grace` seconds, it stops an answer that gave fewer than `rate` bytes for each second. With `most`, it also stops an answer of more bytes. |
| `lock_file(lock)` | Waits until this process holds the lock of the file `lock`. |
| `unpacked(path, folder, keep)` | Unpacks an archive into a folder, as *Archives* tells. With `keep`, it unpacks only the files that `wanted` gives. |
| `fetch_zig(zig, home)` | Downloads the pinned zig for the target of this machine. |
| `llvm_folder(llvm)` | Gives the folder of the pinned LLVM. |
| `llvm_found(llvm)` | Gives the folder of `clang` of the pinned LLVM, or nothing: *LLVM*. |
| `fetch_llvm(config, home)` | Downloads the pinned LLVM for the target of this machine, and unpacks only the files of `[llvm] keep`. |
| `wanted(name, keep)` | Tells if a file of an archive matches a path of `keep`, inside the top folder. With no `keep`, each file matches. |
| `hunk_lines(bodies, counts)` | Reads the lines of 1 hunk, up to its counts: its old lines, its new lines, and whether it has all its lines. *Patches* tells how it reads the end of a file. |
| `hunks(part)` | Gives each hunk of the part of a patch: its first line, its old lines, its new lines, and whether it has all its lines. |
| `patched(tree, patch)` | Applies a patch to the files of a folder. |
| `sources(config, values, fetching)` | Fetches each source, or checks that each source is fetched. |
| `git_path(root, *more)` | Gives the absolute path that `git rev-parse --path-format=absolute` gives with the arguments `more`, or nothing. |
| `hooked(root)` | Writes the hook `commit-msg` into the folder of the hooks of the repository: *The hook*. |
| `main()` | Runs the command `fetch`. |

## main

`main` does these steps:

1. It reads the options and the configuration. With `--toolchain`, it fetches for each target of the toolchain: `.toolchain/docs/project.toml.md`, *[project]*.
2. It stops if no target of the project runs on this machine: `fetch runs on a machine of a target`.
3. If the pinned zig is not there, it downloads zig. Then it writes the path of zig.
   With `--llvm`, it fetches only the pinned LLVM, writes the folder of `clang`, and stops.
4. It makes the variables, with the target of `--target`, or else of this machine. A target that the project does not have stops it: `no target <name>; the targets: <the targets>`.
5. It fetches each source of that target.
6. It takes the dependencies with `dependencies.py`.
7. It writes the hook `commit-msg` with `hooked`: *The hook*.

## The hook

After a push, CI runs `commits.py` on the commits: `.toolchain/docs/commits.py.md`. The hook `commit-msg` checks each message earlier, when git makes the commit.
`hooked` writes the hook only when `--root` is the top of a repository of git, as `shared.repository` tells.
`git rev-parse --git-path hooks` gives the folder. It is the folder of `core.hooksPath` if the repository sets it, else the folder `hooks` of the common folder of git. Thus each worktree of the repository uses the hook.

`hooked` writes the hook only into a folder inside the common folder of git, `git rev-parse --git-common-dir`.
A folder of `core.hooksPath` outside it can be a folder that each repository of the machine uses. Then a commit in a clone that never ran `project.py fetch` would run the `commits.py` of that clone.
Thus `hooked` writes no hook there: `the hook commit-msg is not written: core.hooksPath names a folder outside the repository, and each repository that uses that folder would run it`.

The hook runs `.toolchain/tools/commits.py --hook <file>` of the worktree that makes the commit, with the Python that ran `fetch`, and with `-E -s`.
The hook looks for the text `'--hook'` in that `commits.py`: the name of the argument in quotes.
With no such text but with `--message`, as on an old branch, the hook runs `--message <file>`.
Other text that holds `--hook`, such as a message, does not count.

`-E` and `-s` keep the variables and the site of the user out of Python. `-I` would also take the folder of `commits.py` out of the path, and `commits.py` needs it for its imports.
With `--hook`, `commits.py` reads `GIT_EDITOR` as git gives it: `.toolchain/docs/commits.py.md`, *The message of the hook*.
The hook runs no other file, and it needs no network. `shlex.quote` quotes the path of Python.

| Case | The hook |
| --- | --- |
| The worktree has no `.toolchain/tools/commits.py`. | Passes, and writes `commit message not checked: the worktree has no .toolchain/tools/commits.py`. |
| That `commits.py` has no `--message`, for example on an old branch. | Passes, and writes `commit message not checked: the commits.py of the worktree has no --message`. |
| The Python of `fetch` is not there. | Stops the commit: `the Python of fetch is gone: run project.py fetch again`. |
| `commits.py` finds a fault. | Stops the commit with the text of the fault, for example `the description starts with 'let', which is not a verb of [commits] verbs`. |

The hook writes its lines to the standard error. CI still checks each commit, so a message that the hook passes is checked again.

The hook holds a line with `mc23t`. `hooked` writes the hook again only when its text is different, so a second `fetch` keeps it as it is.
If the folder holds a hook `commit-msg` with no such line, `hooked` keeps it: `the hook commit-msg is not the hook of mc23t: it stays, and git checks no commit message`.
Else it writes `the hook commit-msg checks each commit message`.

## zig

`[zig] folder` names the folder of zig, from `HERE`. `{version}` in it is `[zig] version`, so each version has its own folder, for example `build/zig/0.17.1`.
`zig_folder` of `shared.py` gives it. `clean` keeps it, and removes the folders of the other versions.

`zig_found` gives the zig of that folder only if these are true:

- The file `fetched.txt` of the folder holds the sha256 of an archive of `[zig.archives]`. `fetch_zig` writes it after it unpacks a checked archive.
- The folder holds `zig` or `zig.exe` in one of its folders.
- `zig version` writes the value of `[zig] version`.

`zig_found` does not look for zig on the path: `.toolchain/docs/project.py.md`.

`fetch_zig` makes the address of the archive from `[zig] url` and `[zig.archives.<home>]`.
It downloads the archive from a mirror first, and from that address last: *The mirrors*.
It stops if `[zig.archives]` has no archive for the target of this machine: `zig is fetched on a machine that runs a target`.
It stops if the archive does not hold the pinned zig: `the archive holds no zig <version>`.

## A folder that others use

Many worktrees can have the same folder of zig: `[zig] folder` can start with `../`. A build of one worktree can use it while `fetch` runs in a different one.
So `fetch` never removes a folder of zig or LLVM that is whole. These are the steps of `fetch_zig` and `fetch_llvm`:

1. It takes the lock `<folder>.lock` beside the folder. The system frees the lock of a run that dies.
2. It looks for the pinned program again. If a different run made the folder during the wait, it uses that folder and asks for no archive.
3. It gets the archive, and compares the folder with it. A folder that has each file with its size is whole. Then it only writes `fetched.txt`, which an older `fetch` did not write.
4. If the pinned program is then there, the folder stays. For example, a file with other bytes gives a different version.
5. In each other case it unpacks the archive into `<folder>.new`, with `fetched.txt`.
6. It gives a folder that is not whole the name `<folder>.old`. Then it gives `<folder>.new` its name in 1 rename, and removes `<folder>.old`.

A run that died can leave `<folder>.new` or `<folder>.old`. The next run that makes this folder removes them.
Windows refuses to rename a folder while a program uses a file of it. After 60 seconds, `fetch` stops: `<folder> cannot get the name <name>: a program uses a file of it, or you cannot write there. Stop that program or change the rights, and run fetch again`.
The comparison reads names and sizes only. So a file with the right size and other bytes stays if the program is still found.

## LLVM

`fetch --llvm` gets the pinned LLVM of `[llvm]`: `.toolchain/docs/toolchain.toml.md`. Only the machines of `x86_64-linux-gnu` and `x86_64-windows-gnu` have an archive.
The archive goes into the shared archives as each archive does. `fetch_llvm` unpacks only `clang`, `clang-tidy` and the files of clang, and writes `fetched.txt` with the sha256.
`llvm_found` gives the folder of `clang` only if `fetched.txt` holds the sha256 of an archive of `[llvm.archives]`.

## Archives

`fetched` does these steps:

1. It gets the archive with `shared_archive`: *The shared archives*.
2. It removes the folder, and makes it again. If the system cannot remove the folder, `fetched` stops with the error of the system.
3. It unpacks the archive with `unpacked`.

## The shared archives

`[fetch] archives` of `toolchain.toml` names the folder of the archives, from the folder of the main checkout of the project.
Each archive is in the folder of its digest, in that folder. Thus each worktree of a checkout, and each case that it runs, uses the same archive, and downloads it 1 time.

`archive_folder` gives that folder. If git names the folder of `project.py` as the top of a worktree, the main checkout holds the common folder of git.
Else the main checkout is the folder of `project.py`.
Thus a project in a folder of another repository, and not at its top, keeps its own archives.

`shared_archive` does these steps:

1. It holds the lock of the folder of the digest. Thus 2 processes do not download 1 archive at the same time. The system frees the lock when a process ends, also when a process is killed.
2. If the archive is there, it checks its digest again. If the digest is different, it writes `<archive> in the archives has a different sha256: downloading it again` to the standard error, and removes the archive. Else it gives it.
3. Else it writes `downloading <archive> from byte <count>` to the standard error, and downloads the archive into the file `<archive>.part`. If that file holds bytes already, it asks the server only for the next bytes. Thus a killed download goes on. If the server sends all the bytes, it writes the file again.
4. If the download stops before its end, it goes on from the new end. If the download gives no new byte, it stops: `<archive> stops at <count> bytes: run fetch again`.
5. If the file has a different digest, it removes the file. A download that went on from kept bytes then starts again from byte 0, 1 time. Those bytes can be the fault.
   Else it stops: `<archive> is not what the maker publishes`.
6. It renames the file to the archive. Thus the folder holds an archive only after its digest is checked.

With `mirrors`, step 3 first tries the mirrors: *The mirrors*. It goes on as above only if no mirror gives the archive.

A read that waits for more than `[fetch] timeout` seconds stops the download, so a download that hangs goes on, or stops.

After `fetched`, `sources` stops if the source states a `top` whose folder the archive does not have: `<source>: the archive has no folder <top>`.
Thus a release with no folder for a target stops the fetch, and not the build later.

`unpacked` unpacks an archive that is not a zip with `tarfile` of Python and the filter `data`, which keeps the execute bits of its files.
The filter refuses a file or a link outside the folder, and a device. Thus an archive cannot write outside its folder.

Python keeps no mode of the files of a zip. Thus `unpacked` unpacks each file of a zip, then adds the execute bits that the zip records for it.
So a program of a zip can run on Linux and on macOS. Windows has no execute bit, so the bits change nothing there.

## The mirrors

`ziglang.org` is 1 machine, and it promises no speed. The project of zig asks a tool to download from the community mirrors: https://ziglang.org/download/community-mirrors/.
`fetch_zig` follows these rules of that page:

1. `mirrors_of` downloads the list `[zig] mirrors`, and keeps it in the folder of the archives as `zig-mirrors.txt`.
   It downloads the list again after `[fetch] mirrors_age` seconds. It uses the kept list if the new one does not come, names no mirror, or cannot replace it.
2. It takes the mirrors in a random order, so that no mirror gets the load of each run.
3. The address of an archive is `<mirror>/<file>?source=<[zig] source>`.
4. `mirrored` tries a mirror. An error of the server ends the try, and so do more than `[fetch] mirror_size` bytes.
   A read that waits for more than `[fetch] mirror_timeout` seconds ends it too, and also a speed below `[fetch] mirror_rate`.
   The next mirror goes on from the bytes that are there, if it takes a range. Else it sends all the bytes.
5. It checks the sha256 of the archive. If the digest is different, it removes the file. If the try went on from the bytes of another address, it tries the same mirror again from byte 0.
6. If no mirror gives the archive, `shared_archive` downloads it from `ziglang.org`, with the steps of *The shared archives*.

The page also asks a tool to check the minisign signature of the archive, and the name of the file in it. `fetch` does not read the signature.
The sha256 of `toolchain.toml` is the digest that `ziglang.org` publishes for 1 file of 1 version. Thus an archive of a mirror that has a changed byte, or a different version, never passes.

## Patches

A patch has a part for each file. A part starts with `diff --git`.
`patched` reads the name of the file from the line `+++ b/<file>`.

A hunk starts with `@@ -<line>,<count> +<line>,<count> @@`. A count that is not there is 1.
Its old lines are the lines of context and the lines that start with `-`.
Its new lines are the lines of context and the lines that start with `+`.
A line of context can be empty, with no space.

A line `\ No newline at end of file` is not a line of the file. It tells that the line before it ends the file with no new line.
After a line of context, it holds for the old and the new file. After a line with `-`, it holds for the old file, and after a line with `+`, for the new file.
Thus a hunk that adds the new line at the end of the file, or removes it, changes the end of the file.

A hunk ends when it has its counts of old and new lines. A hunk can end first, at the end of its part or at a line of another form.
Then the tool stops: `<patch> has a hunk of <file> that ends before its lines`.

`patched` applies the hunks of a part in their order. The shift starts at 0.

1. The tool stops if the old lines are not at the line of the hunk, plus the shift.
   An insert of `git diff -U0` has an old count of 0. Its hunk names the line after which its new lines go.
2. The new lines replace the old lines.
3. The shift grows by the number of new lines, less the number of old lines.

The message is `<patch> does not apply to <file>`. The tool writes a file only after each hunk of its part applies.
`patched` reads a patch with the line ends of Windows or of Linux.

## Sources

The stamp of a source is the digest of its archive, then the digest of each patch, with a space between them. If the source has a patch and its `top` holds a variable, the path of the `top` folder comes last.
`sources` does these steps for each source:

1. It sets the variable `{<name>}` to the `top` folder of the source.
2. If `fetched.txt` of the `into` folder holds the stamp, it goes to the next source.
3. If it does not fetch, it stops: `<name> is not fetched as project.toml states: run fetch`.
4. It fetches the archive into the `into` folder.
5. It applies each patch to the `top` folder.
6. It writes the stamp into `fetched.txt`.

If the address has no `://`, it is a file of the project, and `sources` makes a `file:` address from it.

`sha256` and `top` can hold variables. When `top` holds `{target}`, one archive with one digest holds the files of each target, each in a folder of its own.
The command `fetch` fetches it one time. Each build sets `{<name>}` to the folder of its own target.

`fetch` applies the patches only to the `top` folder of the target that it fetches. Thus a source with patches is fetched for 1 target at a time, and a build of a different target stops: `run fetch`.
To keep the source of each target, put `{target}` into `into`.

## Limits

No case runs these branches. The workflows run some of them.

- The download of zig, and its two refusals. Each runner of the workflows downloads zig with `fetch`.
- A source with an address on the network, and a download that goes on. A case of `fetch` does not use the network.
- A mirror that sends the head of its answer 1 byte at a time. The limits of a mirror count from the end of the head, so only the limit of the job stops it. On a machine with no such limit, a person must stop it. Each other process that needs this archive waits for that.
- A machine that is no target. The machines of the cases are all targets.
