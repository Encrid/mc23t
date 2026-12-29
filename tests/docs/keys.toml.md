# tests/cases/keys.toml

The group `keys` checks the key of a tree, `tree_key` of `syntax/c/syntax_tree.py`: `.toolchain/docs/code_rewriter.py.md`, *The kept trees*.
Its case is a table. It runs `key_rule.py` of `tests/data/keys` on the seeds of the case, and the program answers each row.

For each seed, the program draws pairs of dump commands over a small project of headers in folders.
Each pair changes 1 thing of 1 kind. A kind with 2 edges draws each edge: a change that the text shows, and a change that it does not.
`kept_tree` keeps the tree of the first job, and serves the second job. The program cuts only the dump, which gives the text of `zig cc -E`.
The program keeps each text of zig in `<build>/keys/oracle/<digest>.txt`. The digest is of the zig, its version, the command, and the path and the bytes of each file of the job.
The store is `oracle.py`, which the shape rule also uses.
Thus each world of `--break` and each later run reads the text, and runs zig only for a new job. The key under test is not in the digest.
zig runs with its local cache in `<build>/keys/zig-cache`, so the folder of a job holds only the files of the job.
A text writes the place of the job as `<home>`, as `<home/>` with forward slashes, and as `<home\>` with doubled backslashes.
The digest reads the command and each file with the same marks, so 2 places of 1 job give 1 digest.
The store keeps no text of a failed run of zig.
Only the first seed draws the kind `pch`, since each place of a job needs a precompiled header of its own.
The kind `pch` keeps its precompiled header in `<build>/keys/pch`, by the place and the bytes of `pre.h`. Thus the header has the same bytes in each run, and the store finds its texts.

The safety claim: the tree that `kept_tree` serves for the second job has the text of the second job.
The promises of `code_rewriter.py.md`: a change that the key does not count serves the kept tree, and a change of `code_rewriter.py` dumps again.
A tree that is dumped again for the same text is a cost, not a fault, and the program counts it.
The program counts its reach: for each kind, the pairs with the same text and with another text. Each edge must reach its text.

Each row names a mode. Each mode other than `kept` cuts 1 part of the key.
The rows share the drawn pairs and the texts of zig. Each mode keys the pairs with its own import of `code_rewriter.py` and `included_files.py`, in a thread of its own.
A cut of the scan serves a tree of another text. A cut that counts more breaks a promise, and serves no tree of another text.

A mode that claims a tree of another text stops at the seed that gives it, once each kind reached its edges.
`kept`, `own`, `defines`, `counted` and `comments` run each seed, since they also claim that no tree has another text.
The trees of each mode are its own, so the program takes no lock. The group `dumps` checks the locks of `kept_tree`.

| Row | Claim | False variant |
| --- | --- | --- |
| each served tree has the text of its job and each promise holds | `kept`: 0 fail, and each kind reaches its edges. | `looked`. |
| a scan blind to an include of a macro serves a tree of another text | `macro` gives `INCLUDE` no match for an `#include` of a macro. | `kept`. |
| a key with no name of the scan serves a tree of another text | `looked` gives the key no name of the scan and no file that it finds. Thus a new order of the folders gives the same key. | `kept`. |
| a key blind to pastes serves a tree of another text | `pastes` finds no paste. | `kept`. |
| a scan of the first file of a name only serves a tree of another text | `first` makes `located_in` give only the first file. | `kept`. |
| a key that reads no header serves a tree of another text | `reached` gives only the source. | `kept`. |
| a key with no mark of unscanned serves a tree of another text | `prefix` gives no key the mark of `UNSCANNED`. | `kept`. |
| a kept tree of an unscanned key serves a tree of another text | `again` lets `kept_tree` serve a key of `UNSCANNED`. | `kept`. |
| a scan blind to has include serves a tree of another text | `probed` looks for no name of `__has_include`. | `kept`. |
| a scan blind to include next serves a tree of another text | `next` does not follow `#include_next`. | `kept`. |
| a scan blind to a digraph or a split include serves a tree of another text | `spelled` sees no `%:include`, and no `#include` that a backslash splits. | `kept`. |
| a key that never counts a pic flag serves a tree of another text | `pic` never counts a flag of `MACROS`. | `kept`. |
| a key that counts no define for the headers of zig serves a tree of another text | `system` makes `system_read` of `included_files.py` take no `-D`. The kind `assert` includes `<assert.h>` and adds `-DNDEBUG`, which only that header reads. | `kept`. |
| a key that counts only a leading underscore and NDEBUG for the headers of zig serves a tree of another text | `leading` makes `system_read` take only a name with a leading `_`, and `NDEBUG`. The kind `winapi` includes `<minwindef.h>` of the target `x86_64-windows-gnu`, and adds `-DNOMINMAX`. | `kept`. |
| a key with no forced header serves a tree of another text | `forced` finds no forced header, so the key holds no digest of `forced.h`. The kind `forced` edits `forced.h` and `macros.h` under each form of the flag. | `kept`. |
| a key that finds only the include flag serves a tree of another text | `forms` finds only `-include`, so `--include=forced.h` and `-imacros macros.h` give no file. | `kept`. |
| a scan blind to an idirafter folder serves a tree of another text | `after` reads no `-idirafter` folder, so the edit of `late/late.h` keeps the key. | `kept`. |
| a scan blind to embed serves a tree of another text | `embed` sees no `#embed`, so the edit of an embedded file keeps the key. | `kept`. |
| a scan blind to an embed folder serves a tree of another text | `embeddir` reads no `--embed-dir` folder, so `#embed <blob.bin>` and `__has_embed` find no file. | `kept`. |
| a key with no digest of an embed probe serves a tree of another text | `probesize` hashes only the files of `#embed`. The edge `empty` of `embed` tests `__has_embed(<empty.bin>) == __STDC_EMBED_EMPTY__`, then edits `empty.bin`. | `kept`. |
| a scan that finds no value of a macro serves a tree of another text | `literal` makes `values_of` find no value. The edge `other` of `macro` edits `named.h`, the literal file of `NAMED`. | `kept`. |
| a comment strip that reads a comment mark in quotes serves a tree of another text | `quoted` reads no text in quotes. The source of the edge `other` of `macro` has `"/*"` before the `#define`, and a comment after it, so the define is in a comment. | `kept`. |
| a key blind to a define flag of a macro serves a tree of another text | `given` sees no `-D` of a macro of an `#include`. The edge `given` of `macro` has `-DNAMED="given.h"`, then edits `given.h`. | `kept`. |
| a key that checks a macro against all the files that include it serves a tree of another text | `blind` checks the values of a macro against the values of all the files that include it. The edges `blind` and `guarded` of `macro` define `BLIND` in the source, and `deep/x.h` includes it, so its `"b.h"` is `deep/b.h`. With `guarded`, `deep/x.h` also defines `BLIND` in a skipped branch. Both edges edit `deep/b.h`. | `kept`. |
| a key blind to a precompiled header serves a tree of another text | `pch` reads no `-include-pch`. With `-E`, clang includes the header that the precompiled header was made from. The kind `pch` edits that header `pre.h`, and keeps `pre.pch`. | `kept`. |
| a key with no code_rewriter.py breaks a promise | `own` keeps 1 `OWN` for each `code_rewriter.py`. | `kept`. |
| a key that counts each define breaks a promise | `defines` makes `macro_used` take each `-D`. | `kept`. |
| a key that counts each flag breaks a promise | `counted` makes `key_counted` take each flag. | `kept`. |
| a scan that finds no comment breaks a promise | `comments` finds no comment. The edge `unset` of `macro` defines `UNSET_H` only in a comment, and edits a file that no job reads. The key is then in `UNSCANNED`. | `kept`. |

Each row of a cut also claims that each kind reaches its edges.
