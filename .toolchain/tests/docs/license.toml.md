# .toolchain/tests/cases/license.toml

The group `license` checks `.toolchain/tools/license.py`.

The case is a rule case and a table: `.toolchain/tests/data/license/license_rule.py <root> <seeds> <case>`. *The frame* of `.toolchain/tests/docs/citations.toml.md` gives what each run does.

## The projects

The program draws the state of the licence: it is there, it is gone, 1 word is changed, or its last byte is gone.
It gives some folders of the project a file, and some folders of `third_party` a source. Half of these files claim all rights, on 1 line or on more lines. The others hold words that are almost a claim.
Some files have a byte 0 at their start, so they are no text. Others have it after the first 4096 bytes, so they are text.
The notice of a source can be gone, and also the agreement and the readme. The readme names each of them in a code span, with no code span, or not at all.

The program knows the line of each claim that it writes. Thus the faults come from the project, and not from the tool.
The rule: `license.py` writes exactly these faults, in this order: the licence, the claims, the notices, the agreement, the names in the readme.

## The cuts

| Mode of the false input | Cut |
| --- | --- |
| `no-license` | A licence that is gone gives no line. |
| `any-text` | Each text is the published text. |
| `no-reserved` | No file is read for a claim of all rights. |
| `one-case` | Only the small letters are a claim. |
| `one-line` | A claim must be on 1 line. |
| `one-space` | 1 space is between the first 2 words of a claim. |
| `last-line` | The fault gives the last line of the claim. |
| `reads-licences` | The files of `LICENSES` are read. |
| `reads-sources` | The files of `third_party` are read. |
| `tests-too` | The files of `tests` are read and counted. |
| `reads-bytes` | A file with the byte 0 is read as text. |
| `any-byte` | A byte 0 at each place makes a file no text. |
| `no-notice` | A notice that is gone gives no line. |
| `file-is-source` | Each file of `third_party` is a source. |
| `no-agreement` | An agreement that is gone gives no line. |
| `agreement-unnamed` | The readme can leave out the agreement. |
| `notice-unnamed` | The readme can leave out a notice. |
| `bare-name` | A name with no code span counts. |
| `turned` | The files are read in the opposite order. |
| `not-in-check` | `check` does not run `license.py`. |
