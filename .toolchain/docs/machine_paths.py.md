# checks/project/machine_paths.py

`machine_paths.py` refuses a path of a machine in the files of the project.
Such a path names a folder of one machine, so it tells a reader nothing, and it can tell what a public project must not.

```sh
python project.py machine_paths [--root <folder>]
```

## Functions

| Function | What it does |
| --- | --- |
| `path_faults(path, data, listed)` | Gives each fault of a file. |
| `main()` | Runs the check. |

## The check

`machine_paths.py` reads each file that `ours` gives, with the files of `tests`, and leaves out a file with the byte 0.
A project leaves out more folders with `[check] ignore`.
A name is a letter, a digit, `.`, `_`, `~` or `-`. A fault is one of these:

- a drive letter and a colon, then a slash and a name;
- a drive letter and a colon, then 1, 2 or 4 backslashes and 2 names. A string of code writes 2 backslashes, and a string in a string 4;
- the folder `home`, `Users` or `root` at the root, `/var/folders/`, or `/mnt/` and a drive letter, then a name;
- a drive of Git Bash: a letter at the root, then `Users`, `Windows`, `Program Files`, `Work` or `Projects`;
- a share of the network: 2 or 4 backslashes, then `wsl$` or `wsl.localhost`. Else, the name of a server, a backslash and 2 names.
  The name of a server starts with a letter and has 2 characters or more.

A letter, a digit or an underscore before the drive letter makes no fault, so a web address is not a path.
A percent sign before it makes no fault either, so a format such as `%d` before a colon is not a path.
`-I`, `-L`, `-isystem`, `-iquote` and `-idirafter` before it make a fault, as the flags of a compiler name a folder.
A backslash escape after a colon, such as `A:\n` or `(?i:\w+)`, is no path, as 2 names do not follow it.
`#`, `]` or `:` before a root makes no fault, so a part of a web address such as `#/home/` is not a path.
A path in the project, such as `docs/extern`, is not a fault.

## Output

The output follows `.toolchain/docs/shared.py.md`, *The report of a check*.

| Fault | Line |
| --- | --- |
| A file holds a path of a machine. | `<file>:<line>: a path of a machine: <start of the path>` |
