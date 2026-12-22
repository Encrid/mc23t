# .toolchain/header.txt

`header.txt` holds the legal notice that starts each file of code.
`shared.header` reads it, and `content.py` and `style.py` check each file against it.

```text
SPDX-FileCopyrightText: <year> <holder>

SPDX-License-Identifier: AGPL-3.0-only
```

- `<year>` is the year of the first version of the file: four digits, or two years with a `-` between them.
- `<holder>` is a holder of the rights in the file.
- The line of the copyright can come more than one time, one line for each holder.
- The other lines are the same in each file.

The 2 tags are the tags of the REUSE specification 3.3: `SPDX-FileCopyrightText` and `SPDX-License-Identifier`.
`AGPL-3.0-only` is the SPDX name of the licence, and `LICENSES/AGPL-3.0-only.txt` holds its text.
`REUSE.toml` at the root gives the same 2 tags to each file that has no notice, for example a document.
A notice in a file wins over `REUSE.toml`, because `REUSE.toml` states `precedence = "closest"`.
A project that holds code of other holders adds an annotation to `REUSE.toml` for each folder of `third_party`.

The licence of that code stays in `third_party/<source>/license`, beside its code, and not in `LICENSES`.
`reuse lint` is not used: `content.py`, `style.py` and `REUSE.toml` cover each file with no tool of REUSE.

A file of Python writes each line after `# `, and an empty line as `#`.
A file of C writes the lines between `/*` and `*/`, each line after `** `, and an empty line as `**`.
