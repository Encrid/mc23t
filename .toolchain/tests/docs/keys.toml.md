# .toolchain/tests/cases/keys.toml

The group `keys` checks the key of a tree, `tree_key` of `.toolchain/tools/rewrite.py`: `.toolchain/docs/rewrite.py.md`, *The kept trees*.
Its case is a table. It runs `key_rule.py` of `.toolchain/tests/data/keys` on the seeds of the case, and the program answers each row.

For each seed, the program draws pairs of dump commands over a small project of headers in folders.
Each pair changes 1 thing of 1 kind. A kind with 2 edges draws each edge: a change that the text shows, and a change that it does not.
`kept_tree` keeps the tree of the first job, and serves the second job. The program cuts only the dump, which gives the text of `zig cc -E`.

The safety claim: the tree that `kept_tree` serves for the second job has the text of the second job.
The promises of `rewrite.py.md`: a change that the key does not count serves the kept tree, and a change of `rewrite.py` dumps again.
A tree that is dumped again for the same text is a cost, not a fault, and the program counts it.
The program counts its reach: for each kind, the pairs with the same text and with another text. Each edge must reach its text.

Each row names a mode. Each mode other than `kept` cuts 1 part of the key.
A cut of the scan serves a tree of another text. A cut that counts more breaks a promise, and serves no tree of another text.

| Row | Claim | False variant |
| --- | --- | --- |
| each served tree has the text of its job and each promise holds | `kept`: 0 fail, and each kind reaches its edges. | `folders`. |
| a key with no folder order serves a tree of another text | `folders` makes `FOLDERS` empty. | `kept`. |
| a scan blind to an include of a macro serves a tree of another text | `macro` gives `INCLUDE` no match for an `#include` of a macro. | `kept`. |
| a scan that never finds 2 files of 1 name serves a tree of another text | `twice` never marks 2 files of 1 name. | `kept`. |
| a key blind to pastes serves a tree of another text | `pastes` finds no paste. | `kept`. |
| a scan of the first file of a name only serves a tree of another text | `first` makes `located_in` give only the first file. | `kept`. |
| a key that reads no header serves a tree of another text | `reached` gives only the source. | `kept`. |
| a key with no mark of unscanned serves a tree of another text | `prefix` gives no key the mark of `UNSCANNED`. | `kept`. |
| a kept tree of an unscanned key serves a tree of another text | `again` lets `kept_tree` serve a key of `UNSCANNED`. | `kept`. |
| a scan blind to has include serves a tree of another text | `probed` looks for no name of `__has_include`. | `kept`. |
| a scan blind to include next serves a tree of another text | `next` does not follow `#include_next`. | `kept`. |
| a scan blind to a digraph or a split include serves a tree of another text | `spelled` sees no `%:include`, and no `#include` that a backslash splits. | `kept`. |
| a key that never counts a pic flag serves a tree of another text | `pic` never counts a flag of `MACROS`. | `kept`. |
| a key with no rewrite.py breaks a promise | `own` keeps 1 `OWN` for each `rewrite.py`. | `kept`. |
| a key that counts each define breaks a promise | `defines` makes `macro_used` take each `-D`. | `kept`. |
| a key that counts each flag breaks a promise | `counted` makes `key_counted` take each flag. | `kept`. |

Each row of a cut also claims that each kind reaches its edges.
