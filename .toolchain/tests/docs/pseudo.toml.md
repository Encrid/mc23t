# .toolchain/tests/cases/pseudo.toml

The group `pseudo` checks `.toolchain/tools/pseudo.py`.

The case is a rule case and a table: `.toolchain/tests/data/pseudo/pseudo_rule.py <root> <seeds> <case>`. *The frame* of `.toolchain/tests/docs/citations.toml.md` gives what each run does.

## The blocks

The program writes documents with 1 to 3 fenced blocks. It makes a block from the forms of the profile: it draws a statement or a nested block, and the lines in a nested block come from the same step.
The names, the expressions, the types and the clauses are drawn too.

In 3 of 4 projects, it adds lines and spaces that break the profile, and it writes the fault of each:

- a line with a refused word
- a line of no form, or with a keyword in lower case
- an end that does not match, or a `NEXT` with another name
- a line that a `TYPE` or a `CASE` does not hold
- a wrong number of spaces
- a last block with no end

Each added line leaves the open blocks as they are. Thus the program knows the level of all lines after it.
The rule: `pseudo.py` writes exactly these faults, with their lines, in the order of the documents.

## The cuts

| Mode of the false input | Cut |
| --- | --- |
| `no-refused` | No word is refused. |
| `last-refused` | The fault gives the last refused word. |
| `comments` | `//` is not refused. |
| `arrow` | The arrow is not refused. |
| `assign` | `:=` is not refused. |
| `input` | `INPUT` is not refused. |
| `output` | `OUTPUT` is not refused. |
| `files` | `OPENFILE` is not refused. |
| `classes` | `CLASS` is not refused. |
| `texts` | A text is read as its signs. |
| `no-indent` | Each indentation passes. |
| `end-inside` | An end has the level of the lines in its block. |
| `any-line` | The reader stops at no fault. |
| `no-case` | The text of a line of no form is given. |
| `lower-type` | A type in lower case is a name. |
| `keyword-name` | A keyword can be a name. |
| `more-words` | The words after a form pass. |
| `more-clause` | The words after a clause pass. |
| `type-holds` | A `TYPE` holds each line. |
| `after-otherwise` | A clause can follow `OTHERWISE`. |
| `any-end` | Each end closes the open block. |
| `any-next` | A `NEXT` can have another name. |
| `no-close` | A block needs no end. |
| `no-else` | An `ELSE` does not end the first part of an `IF`. |
| `no-negative` | A constant has no sign. |
| `no-step` | A `FOR` has no `STEP`. |
| `no-by` | A parameter is `BYVAL` or has no word. |
| `no-array` | A type is only a name. |
| `no-range` | A clause has only 1 value. |
| `no-clause-call` | Only an assignment is the statement of a clause. |
| `any-clause` | Each keyword can start the statement of a clause. |
| `no-word-operator` | Only a sign is an operator. |
| `no-field` | A place has only an index. |
| `no-empty-call` | A call needs an argument. |
| `each-tag` | A block with each other tag is read. |
| `line-before` | A fault gives the line before its own. |
| `no-order` | The faults have the order in which the tool finds them. |
| `not-in-check` | `check` does not run `pseudo.py`. |
