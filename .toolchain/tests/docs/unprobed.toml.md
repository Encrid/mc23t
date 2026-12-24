# .toolchain/tests/cases/unprobed.toml

The group `unprobed` checks `.toolchain/tools/unprobed.py` and `headers_probed` of `.toolchain/tools/branches.py`.

The case is a rule case and a table: `.toolchain/tests/data/unprobed/unprobed_rule.py <root> <seeds> <case>`. Each line of its input is a mode, and each row runs 1 mode.
For each seed, it makes 24 projects in the folder of the case. A project has up to 6 headers in `include`, files in `src` for 3 targets, and 4 test sources.
The first 2 projects are repositories of git. They also have sources in `src/built`, a source and a header that `.gitignore` names, and 1 such source that git tracks. The second one also holds a repository of its own in `src/dep`.
Half of the projects also hold a note, a table or a list with the text of a condition and an include. The rule reads none of them.
The third project has a `.git` that git cannot read. `kept_files` then stops with its text.
Each file draws a form: 1 of the conditions, or a text that only looks like one, such as a comment or a `#define`. A file includes up to 2 headers, and can have an include that the scan cannot read.
Up to 6 artifacts of 4 kinds compile some of these files. An artifact can have a target of its own.

`headers_probed` runs with the real `dump_jobs` and the real scan. A stand-in of `dumps` keeps the names of the sources that get a tree, and builds nothing.
A stand-in of `walked` gives each file that the source includes its probes, from the includes that the generator chose.
The rule has 4 parts. The generator knows the answer of each one:

1. The files with probes are those that a source of `src` reads, and the headers that only tests read.
2. The sources that get a tree are the tests that read such a header, or whose includes are not known.
3. Each other file of `src` or `include` with a condition has a row: `elsewhere` if only a different target compiles it, else `unprobed`. The row tells if the file is of a different language.
4. The probes from the tree of a test change no other file.

It writes 1 digest of the projects of each seed, then `the reach of <kind>: <n>`, then `the files with no probe: <n> seeds, <n> fail`.
The input of each row is `kept`, and its false input is a mode that cuts 1 part:

| Mode of the false input | Cut |
| --- | --- |
| `no-headers` | No test source gets a tree. |
| `only-c` | No file is a header. |
| `no-tested` | Only a program, a library or an archive gives the test sources. |
| `every-table` | The tree of a test gives probes to each file. |
| `every-source` | Each source gets a second tree. |
| `no-src` | A source of `src` can get a second tree. |
| `unknown-unread` | A test whose includes are not known gets no tree. |
| `no-unknown` | A source whose includes are not known is not compiled. |
| `no-rows` | No file has a row. |
| `no-include` | The files of `include` are not read. |
| `no-elsewhere` | Each file with no probe is a fault. |
| `no-part` | A file `.inc` is not read. |
| `any-file` | A file of any language is read. |
| `no-ignore` | A file that git ignores is read. |
| `reads-git` | The files in the `.git` of an inner repository are read. |
| `no-status` | An error of git is no stop. |
| `foreign-ignore` | The includes of a source that git ignores are read. |
| `no-separator` | The separator `'` of a number starts a character constant. |
| `no-foreign` | A file that is not C is not of a different language. |
| `no-foreign-header` | A header is never of a different language. |
| `one-foreign-header` | Only the headers that the file itself includes count. |
| `part-of-a-name` | The include `"h1.h"` names a header `sh1.h` too. |
| `every-foreign` | Each file with no probe is of a different language. |
| `one-target` | The third target is not read. |
| `no-here` | A file that this target compiles too can be a file of a different target. |
| `no-each` | A kind with no step `each` compiles its sources. |
| `every-target` | An artifact with a target of its own counts. |
| `no-closure` | The headers of a source do not count as compiled. |
| `no-folders` | The folders of `include` of an artifact are not read. |
| `comments` | A comment can hold a condition. |
| `splices` | A directive ends at the end of its first line. |
| `directives` | A directive can hold a condition. |
| `asserts` | A `static_assert` can hold a condition. |
| `no-words` | No word of C is a condition. |
| `no-if`, `no-while`, `no-for`, `no-switch` | This word is no condition. |
| `no-and`, `no-or`, `no-ternary` | This sign is no condition. |
| `no-wat-if`, `no-br-if`, `no-br-table` | This word of wat is no condition. |
