# .toolchain/tests/cases/public_names.toml

The group `public_names` checks `.toolchain/tools/public_names.py`.

The case is a rule case and a table: `.toolchain/tests/data/public_names/names_rule.py <root> <seeds> <case>`. *The frame* of `.toolchain/tests/docs/citations.toml.md` gives what each run does.

## The headers

A project has up to 3 headers in `include`, and `[check.makes]` with 2 macros. The program draws the declarations of a header: macros, lists in a macro, made names, functions, constants and layouts.
Each declaration has more than 1 form. For example, a layout has a tag, a name of `typedef`, or the 2 together, and a macro can continue on the next line.
Between them are lines that give no public name, such as an include or a macro with a plain value.

The program makes each name, so it knows the names of a header with no expression of `public_names.py`.
Then it draws for each name how the document has it: in a code span, in no code span, as a part of a longer word, or not at all. In 1 of 4 projects, all names are there.
The rule: `public_names.py` writes a line for each name that is in no code span of its document. The kinds of declaration give the order of the lines of a header.

## The cuts

| Mode of the false input | Cut |
| --- | --- |
| `part-of-word` | A name in a longer word counts. |
| `no-pointer` | A field that is a pointer to a function gives no name. |
| `no-array` | A field with a bound gives no name. |
| `with-value` | The name of a constant holds its value. |
| `no-attribute` | The attributes stay in the text. |
| `one-line` | A macro ends with its line. |
| `no-macro` | A macro with arguments gives no name. |
| `no-list` | A macro of a list gives no name. |
| `list-name` | A macro of a list gives only its own name. |
| `no-makes` | No call of a macro gives a name. |
| `no-suffix` | A made name has no added text. |
| `no-function` | A function gives no name. |
| `typedef-too` | A line that starts with `typedef` is read as a function. |
| `no-constexpr` | A `constexpr` gives no name. |
| `no-enum` | An `enum` gives no name. |
| `no-union` | A `union` gives no name. |
| `tag-first` | A layout with a tag and a name gives its tag. |
| `next-line` | The word on the line after a layout is its name. |
| `no-field` | A layout gives only its own name. |
| `twice` | Each place of a name gives a fault. |
| `whole-document` | The whole text of the document counts. |
| `no-document` | A header with no document has no fault. |
| `each-file` | Each file of `include` is a header. |
| `each-folder` | A header of each folder is public. |
| `turned` | The headers are read in the opposite order. |
| `not-in-check` | `check` does not run `public_names.py`. |
