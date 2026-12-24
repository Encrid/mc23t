# .toolchain/tests/cases/repeats.toml

The group `repeats` checks `.toolchain/tools/repeats.py`, and the entries of `exceptions.py` that it uses.

The case is a rule case and a table: `.toolchain/tests/data/repeats/repeats_rule.py <root> <seeds> <case>`. *The frame* of `.toolchain/tests/docs/citations.toml.md` gives what each run does.

## The passages

A project has 6 documents, 2 of them in `.toolchain/docs`. The program draws up to 8 passages. Each passage has words that no other passage has, and each word around it is there 1 time only.
Thus 2 documents share words only where the program puts a passage 2 times. It knows the line of each place.

A passage has 7 to 13 words. It is a line, an item, a cell or 2 lines, and it can have capital letters and signs.
Its second place can be hidden: in 2 sentences, in 2 cells, in a fenced block or in a citation. It can also be a quote, with the same words or with 1 more.
A third document can hold only a part of the passage.

The settings have up to 2 exceptions, each with a pattern and sometimes with no reason.

The rule: `repeats.py` names each passage that 2 documents of 1 scope share, with all its places, unless an exception names all of these documents.
Then it names the exceptions with no reason, and those that excuse nothing.
The step `check` of the gate reads the documents of this project itself.

## The cuts

| Mode of the false input | Cut |
| --- | --- |
| `one-fewer` | 7 words are a passage. |
| `one-more` | A passage has 9 words. |
| `one-document` | 2 places in 1 document count. |
| `each-part` | Each part of a passage gives a fault too. |
| `first-words` | A fault gives only the first 8 words. |
| `whole-unit` | A paragraph is 1 sentence. |
| `fences` | A fenced block is read as text. |
| `no-quotes` | 2 quotes are a passage. |
| `any-quote` | 1 quote excuses each place. |
| `same-quote` | Equal quotes are excused. |
| `citations` | The heading in a citation is read as text. |
| `letters` | A word with a capital letter is a different word. |
| `signs` | A word with a sign is a different word. |
| `one-scope` | All documents are in 1 scope. |
| `no-excuse` | No exception is read. |
| `one-name` | An exception for 1 document excuses the passage. |
| `no-stale` | An exception can excuse nothing. |
| `no-why` | An exception needs no reason. |
| `turned` | The faults are in the opposite order. |
| `not-in-check` | `check` does not run `repeats.py`. |
