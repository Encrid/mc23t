# checks/project/license.py

`license.py` checks the licence of the project, and the notices of its files and of the code of other holders.

```sh
python project.py license [--root <folder>]
```

## The checks

1. `license` is the text of the license that `[project] license` names, as its authors publish it.
2. No file of the project says that all rights are reserved.
3. Each folder `third_party/<source>` holds the file `license`.
4. `readme.md` names `third_party/<source>/license` for each source.
5. `cla.md` is there, and `readme.md` names it, unless `[check] without` names `contributor_agreement`.
6. Each file `.c`, `.h`, `.py` or `.zig` starts with the legal notice of the project. `third_party` is an exception.

For check 1, `building/licenses` holds each text that a project can take, with the line ends of Linux:

| Name | Source of the text |
| --- | --- |
| `AGPL-3.0-only` | `https://www.gnu.org/licenses/agpl-3.0.txt` |
| `PolyForm-Noncommercial-1.0.0` | `https://polyformproject.org/licenses/noncommercial/1.0.0` |

The name of the file is the name of the license in lower case, with `_` for each other character.
A name with no text stops the check: `[project] license: the toolchain has no text of <name>`.
`.gitattributes` keeps the line ends of Linux on each system. Thus the bytes are the same on each system.

For check 2, `license.py` reads each file of the project as text, but not these files:

- `license`,
- the files of `third_party`, because their code has the notices of its holders,
- each file that `ours` leaves out,
- a file with the byte 0 in its first 4096 bytes, because it is not text.

For checks 4 and 5, `readme.md` names a file if it holds the path of the file in a code span.

## The legal notice

`header` reads `[project] notice`, and gives a pattern for each line of it:

1. It writes `mark`, a space and the line. For an empty line, it writes `mark` only.
2. `<year>` matches a year as `.toolchain/docs/project.toml.md`, *The legal notice*, gives it.
3. `<holder>` matches any text. A line with `<holder>` matches one time or more.

The mark is `#` for a file `.py` and `//` for a file `.zig`. It is `**` for a file `.c` or `.h`, with `/*` before the notice and `*/` after it.
No other comment can follow the notice in its block.

## Output

The output follows `.toolchain/docs/shared.py.md`, *The report of a check*.

| Fault | Line |
| --- | --- |
| `license` is not there. | `license is not there` |
| `license` is a different text. | `license is not the published text of the licence` |
| A file of code has no notice, or a different one. | `<file>:1: the file does not start with the legal notice` |
| A file says that all rights are reserved. | `<file>:<line>: says that all rights are reserved` |
| A source has no notice. | `third_party/<source>/license is not there` |
| `cla.md` is not there. | `cla.md is not there` |
| `readme.md` does not name a notice. | `readme.md does not name <file>` |

## Functions

| Function | Result |
| --- | --- |
| `required_of(config, key, kind)` | Gives `[project] <key>`. It stops if the value is empty or not of this kind: `.toolchain/project.toml: write [project] <key>`. |
| `header(config, mark)` | Gives a pattern for the lines of `[project] notice`, each one after `mark`, as the section *The legal notice* tells. |
| `notices(config)` | Gives the pattern of the notice for each extension. |
| `published(name)` | Gives the text of the license with this name. |
| `faults(root, config, files)` | Gives the faults of the project in `root`. `files` holds the files of the project. |
| `main()` | Reads the options, and writes the faults. |
