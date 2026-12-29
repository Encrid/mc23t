# testing/affected_tests.py

`affected_tests.py` gives the case groups that test the files that a pull request changes. The step `Scope` of `ci.yml` runs it, and each gate runs only for these groups: `.toolchain/docs/github_workflows.py.md`, *The jobs of ci.yml*.

```sh
python project.py affected_tests [--changed <file>] [--into <branch>]
```

`--changed` names a file with one changed path on each line, as `git diff --name-only` writes them. `--into` names the branch that the pull request goes into. The default is `[branches] work`.
With no `--changed`, the tool takes the paths that differ from the commit that `HEAD` shares with that branch. These are the commits of the branch and the changes not yet committed. It then writes `case groups that test the change: <count>`.

With no repository or no such commit, it takes no path. `python project.py check` runs this form. Thus a path that no case group tests fails here, before CI.
The tool writes one line with `--group <group>` for each group, in the order of the names. If no group tests the change, it writes nothing.
The line can end with `--unmeasured`: *The groups of the whole*.

## The code of a group

A test belongs to the code that it tests. A group states that code with the key `code`, at the top of its file:

```toml
code = ["src/store/**", "tests/store/**"]
```

Each item is a pattern for a path of the project, with `*` for any text.
A group tests a path that one of its patterns matches. It also tests its own file, and no other group tests that file.

A group with no `code` tests the code of its part. A group in no part tests the code that is in no part, which is all the code of a project with no part.
The code of a part is its sources, its headers, its tests and its config file. Its documents do not count.
The code in no part is each other file of `src`, `include`, `tests`, `tools` and `.toolchain/config`, and the file `.toolchain/project.toml`.
A config file belongs to the part whose table `[parts.<part>]` it states alone.

## The groups of the whole

A group tests the project as a whole if its file states `whole = true`. Such a group has no code by default, so it does not run for a changed source.

A pull request into `[branches] release`, which is `main`, runs the groups of each changed path, and the groups of the whole. A pull request into `dev` runs only `test` of its groups, so the other test commands of a changed piece run there.
`check` and the package proof of `pack` still run.

`test --branches` measures a file only when each group that tests it runs. A changed source names each of these groups, so its measure is whole.
A changed case file or test source can lose a branch that its groups reached. So into `main`, these groups also bring other groups.
These are the groups that test the same files of `src` or `include`. The files that the case file tested at the base count too, also if the branch removes it.

A document changes no branch. It is a file `.md` out of `src`, `include`, `tests` and `tools` that no group tests.
A pull request into `main` with only documents has nothing to measure, but the groups of the whole still run for it.
If they have `code`, they can share each of its files with groups that do not run. So the tool ends the line with `--unmeasured`, and `test --branches` goes on with no measured file.

Each other pull request into `main` measures 1 file or more. A file of the toolchain, a setting or a workflow can change what is measured.
So such a file names all groups, and so does a list whose groups would measure no file.

## The scope

For each pull request, each changed path gives the groups that test it.
A file of the copy of the toolchain that no group tests gives the groups of the whole.
The cases of the toolchain run in the repository `mc23t`.

A project with no group of the whole takes each of its groups in their place. A file of the toolchain, for example its flags, can change each artifact.
A pull request into `main` does the same.

A file of `src`, `include`, `tests` or `tools` that no group tests stops the tool. Thus no code is left with no test.
A file that the branch deletes does not stop it: the file is not there, and git gives it at the base. A deleted file has no code left to test.
Into `dev`, each other path gives no group: a document and a workflow change no code.

Only `check` reads the tables `[check]`, `[repeated_text]`, `[simplified_english]` and `[style]` of `.toolchain/project.toml`, and no case reads them.
So into `dev`, a change of `.toolchain/project.toml` gives no group when the file differs from its form at the base only in these 4 tables.
The base is the commit that `shared.base` gives for the branch.
The file gives its groups as each other file of the toolchain does when the project is not a repository of its own.
It does the same when git does not give the base, or the file at the base.

The layer of the failed calls wraps each call of a function that a table `[failing_calls.calls]` names: `.toolchain/docs/failing_calls.py.md`.
A change of 1 entry acts only on the code that calls that function.
A changed function is an entry that is added, removed, or given another value.
A config file can differ from its form at the base only in its table `[failing_calls.calls]`.
Then it gives only those of its groups that test a file that names a changed function.

`git grep` finds these files, as whole words, in the tracked files and in the new files that git does not ignore.
A config file does not count as a file that names the function.
So a change of an entry that no tested file names gives no group.
Each other change of the file gives its groups as before, and so does a project that is not a repository of its own.

A part that uses a changed part gives no group. Its groups test its own code.

The tool stops with these faults:

- `cannot read the list <path>`.
- `<group file>: code is a list of patterns`.
- `<group file>: whole is true or false`.
- `<group file>: code names no file: <pattern>`. It reads the patterns that start with `src/`, `include/`, `tests/` or `tools/`.
- `<path>: no case group tests this file`.
- `git grep fails in <root>: <error>`.

A project with no case group gives nothing.

## Functions

| Function | Result |
| --- | --- |
| `given_text(path)` | Gives the text of the list of `--changed`. |
| `changed_text(root, into)` | Gives the paths that the branch changes, 1 on each line. |
| `main()` | Reads the options and the list, and writes the line. |
| `scope_groups(settings, root, paths, into)` | Gives the sorted names of the groups of the scope, and tells if the pull request changes only documents. |
| `groups(settings, root)` | Gives each group of `[test] cases` that has a case: its name, its file, its `code`, its `whole` and its part. |
| `tests(settings, root, found, group, path)` | Tells if a group tests a path. `found` holds each group of the project. |
| `testers_of(settings, root, found, path)` | Gives the names of the groups that test a path. |
| `group_filter(settings, root, names, left)` | Gives the function that tells if the named groups hold each group that tests a file: `.toolchain/docs/branch_coverage.py.md`, *The files of the named groups*. The function writes into `left` each file that only some of its groups are named for, with the other groups. |
| `beside(settings, root, found, names, old, code)` | Gives the groups that test the same files of `code` as the named ones or the groups `old`: *The groups of the whole*. |
| `is_document(path)` | Tells if a path is a document. |
| `unnamed(root, found)` | Stops at a pattern of a group that names no file. |
| `folder_of(settings, root)` | Gives the folder of the case files. |
| `group_of(settings, root, file, table)` | Gives the group of a case file, from its table. |
| `old_groups(settings, root, paths, into)` | Gives the groups of the changed case files as they are at the base. |
| `at_base(root, path, into)` | Gives the bytes of a file at the base, or `None`. |
| `versions(root, path, into)` | Gives the tables of a file at the base and now. It gives `None` out of a repository of its own, with no file at the base, or with a form that is no TOML. |
| `deleted(root, path, into)` | Tells if a path is not there, and git gives it at the base: the branch deletes it. |
| `checked_only(root, into)` | Tells if `.toolchain/project.toml` differs from its form at the base only in the tables `[check]`, `[repeated_text]`, `[simplified_english]` and `[style]`. |
| `failed_only(root, path, into)` | Gives the sorted names of the changed entries of `[failing_calls.calls]` of a config file, or `None` if the file differs in any other place. |
| `calling(root, names)` | Gives each file out of `.toolchain/config` that names one of the functions as a whole word. |
| `git(root, *argv)` | Runs git in the project, and gives its output, or `None` if git fails. |
| `part_of_path(settings, root, path)` | Gives the part of one path, or `None`. |
| `stated(root, path)` | Gives the part that a config file states alone, or `None`. |
