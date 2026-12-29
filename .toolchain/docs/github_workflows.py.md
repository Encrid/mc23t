# checks/project/github_workflows.py

`github_workflows.py` checks that each workflow with a matrix builds each target of the toolchain.
The command `check` runs it.

It also checks that the full gate names each command of a workflow that checks the code: `docs/contributing/tests.md`, *The full gate*.
Such a command is a run of `project.py check`, `project.py test`, `project.py pack` or `clang_tidy.py`, or of a script `.py` of the project outside `.toolchain`.
The command ends before the first word that holds `$`, `"`, `<` or a backtick, and the order of its words does not count.
The section ends at the next heading of level 2. A missing command gives the fault `docs/contributing/tests.md: The full gate does not name python <command>`.

| Function | What it does |
| --- | --- |
| `faults(root, paths, targets, every)` | Gives the faults of the matrix of each workflow. |
| `targeted(text)` | Gives the keys `target` and `gates` of each row of a matrix that names a target. |
| `job_faults(path, text)` | Gives the faults of the gates of the jobs of a workflow: *The jobs of ci.yml*. |
| `command_of(text)` | Gives the words of a command before the first word that holds `$`, `"`, `<` or a backtick. |
| `words_of(command)` | Gives the sorted words of a command. Thus the order of its words does not count. |
| `commands_of(text)` | Gives each command of a workflow that checks the code. |
| `section_of(text)` | Gives the text of the section of the full gate, up to the next heading of level 2. |
| `gate_faults(texts, doc)` | Gives a fault for each command of the workflows that the full gate does not name. |
| `main()` | Reads the workflows and the document, and writes the faults. |

## The workflows

| Workflow | When it runs | What it does |
| --- | --- | --- |
| `ci.yml` | On each pull request, and on each push to `main`. | On each target, it runs the five commands and `pack`, as *The jobs of ci.yml* tells. `docs/contributing/pull_request.md`, *Before you open a pull request*, gives the five commands. |
| `cla.yml` | When `ci` or `toolchain` starts on a pull request, and on each new comment of a pull request. | It runs `cla`, which asks the author to sign `cla.md`, and sets the status `cla`. |
| `pull_request.yml` | On each pull request: when it opens, and on each new title, description or commit. | It runs `commit_messages.py --event`, which checks the title and the headings of the description: `.toolchain/docs/commit_messages.py.md`, *The pull request*. |
| `release.yml` | On each push of a tag `v*` or `*-v*`. | It makes the release of the project or of a part, as *The release* tells. |
| `warm.yml` | On each push to `dev` or `main`. | On each target, it runs `fetch` and `test --build`, and saves the caches: *The cache of zig* and *The cache of the archives*. |
| `toolchain.yml` | Only in the repository `mc23t`: on each pull request, and on each push to `dev`. | On each target of the toolchain, it runs `fetch --toolchain` and `test --toolchain`. On `x86_64-linux-gnu`, it first runs `github_settings.py` and `fetch --llvm`. On a pull request into `main`, it also runs `test --toolchain --break --masks all`. |

A change reaches `dev` or `main` only through a pull request, and the pull request runs the workflows.
`ci.yml` runs again on the merge commit of each push to `main`, which is the commit of a release.
`warm.yml` runs on each push to `dev` or `main`, and in `mc23t`, `toolchain.yml` runs on each push to `dev`. No other workflow runs on the push of a branch.
The step `Runner` of `ci.yml` and of `release.yml` gives the runner what the cases need: `.toolchain/docs/ci_setup.py.md`.

## The jobs of ci.yml

The job `gate` has 1 job for each target. The job runs its gates one after the other on 1 build folder, so each gate uses the objects of the gate before it.
A pull request into `dev` has the gates `test` and `debug`. A pull request into `main` and a push to `main` have 5 gates: `test`, `debug`, `break`, `branches` and `leaks`.
The base of a push is the commit before it, and its head is the commit of the push.

A gate runs also when `check` or a gate before it failed, so 1 run shows the faults of each gate. No case runs 2 times on 1 kind of build:

| Gate | The build | The cases |
| --- | --- | --- |
| `test` | As the package. | As written. |
| `debug` | With `[debug]`. | As written. |
| `break` | As the package. | Only the false variants. |
| `branches` | With the probes of `--branches`. | As written. |
| `leaks` | With the counts of `--leaks`. | As written. |

The line `gates` of a target in the matrix names the gates of its job. A target can have 2 or more lines with different gates, and then each line is a job of its own.
Use that only for a target where 1 job ends later than 2 jobs, with the wait for a runner. A macOS runner can wait longer than its gates take, so a macOS target gets 1 job.
`job_faults` checks that the jobs of each target together run each gate 1 time:

- `<path>: no job of <target> runs the gate <gate>`, also for a target with no `gates`;
- `<path>: <target> runs the gate <gate> <count> times`;
- `<path>: no step runs the gate <gate> of <target>`.

The keys of a target in the matrix can be in each order.

A job has a limit of 120 minutes. A project whose gates take longer divides them into 2 jobs.
Each job prepares its runner with `ci_setup.py`, and runs `fetch`. The job with the gate `test` also runs `check` before its gates, and `pack` after them.

The gate runs only for the groups that `affected_tests.py` gives for the pull request: `.toolchain/docs/affected_tests.py.md`. A pull request into `main` runs it for those groups and for the groups that state `whole = true`.
If no group tests the change, the step writes `no case group tests this change`, and runs no case.

`git diff --name-only` of the base and the head of the pull request gives the changed paths. `check` and `pack` always run for the whole project.
The step keeps the output of `affected_tests.py` in a variable first. Thus a fault of the tool stops the step.

The variable `PYTHONUNBUFFERED` makes the runner write each line at once. Thus a job that stops at its limit still shows its last case.

The job `sanitize` runs on `x86_64-linux-gnu`. It runs `fetch` and `fetch --llvm`, then `clang_tidy.py` and `test --sanitize` on the whole project.
`clang_tidy.py` analyzes the code for each target: `.toolchain/docs/clang_tidy.py.md`. `test --sanitize` runs the cases with AddressSanitizer and UndefinedBehaviorSanitizer: `.toolchain/docs/build.py.md`, *Sanitizers*.

The job `check` runs one time. It waits for all the jobs of `gate` and for `sanitize`, and passes only if each of them passed.
Then it runs `github_settings.py` with the token of the run: `.toolchain/docs/github_settings.py.md`.
The rules of the branches `dev` and `main` ask for the one name `check`. Thus a change of the targets does not change the rules.

## The cache of zig

zig hashes the content of each input, and `fetch` checks the stamp of each source. Thus a kept cache or source gives the same result as a new one.
A hosted runner of GitHub starts each job with an empty workspace, so it keeps nothing, and `actions/cache` gives it the global cache.
`release.yml` keeps no cache of zig and no workspace. It reads only the cache of the archives, whose files `fetch` checks before it uses them.

The job `gate` of `ci.yml` reads the cache of zig, and `warm.yml` and `toolchain.yml` keep it with `actions/cache`.
Its folder is `[build] cache` of `toolchain.toml`.
The job `sanitize` and the workflow `toolchain` on `x86_64-linux-gnu` also keep the archive of LLVM, 2 GB, with the key `llvm-<sha256>`. Thus a new archive gets a new key.

The key holds the digest of `toolchain.toml`, `building/graph.zig`, `.toolchain/config` and `testing/runtime`, the target, and the month.
These files give the version of zig, the steps of the build and the code that each build adds. A job that fails saves no cache.
A run of a pull request can read the caches of its base branch: https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching.
Thus each pull request into `dev` starts with the cache of `warm.yml`.
A cache that a pull request saves serves only that pull request.

The step `Month` gives the month of the run in UTC, for example `2026-12`. No key and no line of `restore-keys` names another month.
Thus a cache grows only within 1 month, and the first run of a target in each month starts with no cache.

In `mc23t`, `toolchain.yml` runs on each push to `dev`, and saves the cache of each target of the toolchain.
Thus each pull request into `dev` starts with that cache. A pull request that changes a file of the key misses it.

The caches of `toolchain.yml` and of the job `sanitize` hold the whole folder of the cache of zig, with the local cache.
The local cache holds the build runner of `graph.zig`. Thus a run does not compile the runner again before its first build.

A new push to `dev` does not stop a run of `toolchain.yml` on `dev`. Only a new run of a pull request stops the older run of that pull request.
Thus each run on `dev` that starts ends. It saves the cache of a target only when no cache has its key: the first run of each month and digest. A run that waits is replaced by the run of a newer push.
The group of the run is the branch, so at most 1 run on `dev` goes on and 1 run waits.

The cache of `warm.yml` holds the whole folder of the cache of zig, with the objects of each source, and `build/trees`.
`test --build` builds each artifact and the tree of `fail` that the cases need, so `build/trees` holds the trees of that tree.
`ci.yml` only reads that cache. Thus a run of a pull request saves no entry of it.
When the caches of the repository are past 10 GB, GitHub removes the oldest entries.

Its key also holds the digest of the tools and the commit. A run takes the newest cache of its digests, target and month.
If no cache has the digest of the tools, a run takes the newest cache of the other digest, the target and the month. Thus a change of a tool keeps the objects.

zig keys each object by its command and the digests of its inputs.
`code_rewriter.py` keys each tree by its counted flags, each file and name of its scan, `code_rewriter.py` and `included_files.py`: `.toolchain/docs/code_rewriter.py.md`, *The kept trees*.
Thus a kept tree is read only when its key is the same, and a new key makes the tree again.

## The cache of the archives

Each job that runs `fetch` first reads `build/archives` from a cache, so it does not download zig again: `.toolchain/docs/fetch.py.md`, *The shared archives*.
The key holds the system and the architecture of the runner, and the digest of `toolchain.toml`, which pins each archive of zig by its sha256.
It also holds the digest of `.toolchain/project.toml` and `.toolchain/config`, which pin each `[[source]]`. If only a source changed, a job takes the older cache, and downloads only that source.
`fetch` checks the sha256 of a kept archive before it uses it. Thus a changed cache gives no different zig, and `release.yml` can read it too.

A job saves the cache directly after `fetch`, when no cache had its key. Thus also a job that fails later saves it, and a new run of a pull request starts warm.
A pull request reads the caches of its own runs, of its base branch and of `main`. `warm.yml` saves one on `dev` and on `main`. A pull request that changes `toolchain.toml`, and a release before the end of `warm.yml`, find none.

`release.yml` only reads it, since a cache of a tag serves only that tag. The archive of LLVM has its own key, and a job gets it after it saves this cache.

## The release

`release.yml` runs on the tag of a release: `docs/contributing/pull_request.md`, *The release*.
It gives the tag to the tools with `--tag`. A tag `<part>-v<major>.<minor>.<patch>` names a part, and a tag `v<major>.<minor>.<patch>` names the project.
`release.yml` has 4 jobs. Each job gets only the permissions that it needs.

1. `verify`, which can only read, checks the tag. It stops if the tag is not annotated, or is not on a merge commit of `main`. It also stops on a message with no release notes.
   Then `release.py` gives the mode: `project` or `template`, as `.toolchain/docs/release.py.md` tells.
   In the mode `project`, it prepares the runner of `x86_64-linux-gnu`, and runs `fetch`, `check` and `test`.
   In the mode `template`, it runs `fetch --toolchain`, `fetch --toolchain --llvm` and `test --toolchain`.
2. `pack`, which can only read, runs `fetch` and `pack --target <target>` on each target of its matrix. It keeps the zip of the target as an artifact of the run.
   It runs only in the mode `project`.
3. `join`, which can only read, runs `join`, which joins the zips of the targets of the part of the tag. For the tag of the project, `join` joins nothing.
   It writes `sha256.txt` with the sha256 of each zip of the release, the title of the release, and its notes.
   The notes are the message of the tag after its first line. `publish` has no copy of the repository, and `gh release create --notes-from-tag` reads the tag only from a copy.
   In the mode `template`, `git archive` makes 1 zip `<repository>-<tag>.zip` of the files of the tag.
4. `publish` runs no code of the project. It signs the provenance of each zip with `actions/attest-build-provenance`.
   Then it makes the release with the zips and `sha256.txt`. The notes of the release come from `notes.txt` of `join`.

The title of the release of a part is `<name> v<major>.<minor>.<patch>`, and it is not the latest release.
The provenance gives SLSA Build level 2: GitHub signs where, when and from which commit each zip was built. `gh attestation verify <zip> --repo <owner>/<repository>` checks it.

Thus the release of a part has 2 files: `<name>.zip`, with a folder for each target, and `sha256.txt`.

A project that uses the release of a project names the zip of each target in a `[[source]]`, with the sha256 that `sha256.txt` gives.
A project that uses the release of a part names `<name>.zip` in one `[[source]]`, with `top = "{target}"`.
`.toolchain/docs/project.toml.md`, *[[source]]*, gives the keys.

SLSA Build level 3 is not used. Its builder must run the build itself, and its images give no zig and no runner of the 5 targets.
A key of the project does not sign the zips. A key needs a store and a rotation, and the provenance ties each zip to its commit with no key.

The template meets each passing criterion of the OpenSSF Best Practices badge that a template can meet. The other criteria are for a project.

| Rejected criterion | Reason |
| --- | --- |
| `version_tags_signed` | The signed provenance covers each zip. |
| `dependency_monitoring` | Each `[[source]]` pins its sha256, and an update is a change with its review. |
| `release_notes_vulns` | The notes of a release name no vulnerability. The section Security of the readme gives the private path of a report. |
| `installation_common` | A project installs a zip with `[[source]]`, and not with an installer of the system. |

## The check

`main` reads each file `.github/workflows/<name>.yml` of the project.
A line `- target: <name>` names a target of the matrix of the workflow.
A workflow with no such line has no matrix, and `main` does not check it.

For a workflow with a matrix, `main` writes these faults:

- `<path>: the matrix does not build <target>`, for each target of the project that the matrix does not name.
- `<path>: <name> is not a target of the project`, for each name that `[project] targets` does not have.

The targets of the project are those of `[project] targets`: `.toolchain/docs/project.toml.md`, *[project]*.
The matrix of the workflow `toolchain.yml` of `.github/workflows` must name each target of `toolchain.toml` instead, because it tests the toolchain on each target.
Its fault for a name is then `<path>: <name> is not a target of the toolchain`.

Thus a new target of `toolchain.toml` needs a line in each matrix.
If it finds no fault, `main` writes `no fault in <number> workflows`.

## Functions

| Function | Result |
| --- | --- |
| `faults(root, paths, targets, every)` | Gives the faults of the workflows `paths`, with the targets of the project `targets`, and with each target of the toolchain `every` for `toolchain.yml`. |
| `main()` | Runs the check. |
