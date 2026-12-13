# .toolchain/tests/cases/public_names.toml

The group `public_names` checks `.toolchain/tools/public_names.py`.
Each case writes a small project into `{case}/p` with `files`, and runs `public_names.py --root {case}/p`.
The project has the header `{case}/p/include/sample.h`, its document `{case}/p/docs/extern/sample.h.md`, and `.toolchain/project.toml`.
In most cases, `.toolchain/project.toml` holds only `[project]`. In the cases of `[check.makes]`, it holds that table.
In this document, each path of the small project starts with `{case}/p`.

| Case | Claim | False variant |
| --- | --- | --- |
| a function that its document does not name | The header declares `sample_add`. `public_names.py` writes `include/sample.h: sample_add is not in docs/extern/sample.h.md`. | The document names `sample_add`. |
| a function with an attribute | The header declares `[[nodiscard]] int sample_add(int a, int b);`. `public_names.py` writes `sample_add is not in`. | The document names `sample_add`. |
| a function static inline | The header defines `sample_twice`. `public_names.py` writes `sample_twice is not in`. | The document names `sample_twice`. |
| a macro with arguments | The header defines `SAMPLE_MAX(a, b)`. `public_names.py` writes `SAMPLE_MAX is not in`. | The document names `SAMPLE_MAX`. |
| an item of an enum | The `enum` has `SAMPLE_ONE` and `SAMPLE_TWO`, and the document names `SAMPLE_ONE`. `public_names.py` writes `SAMPLE_TWO is not in`. | The document names `SAMPLE_TWO` too. |
| a constexpr | The header declares `SAMPLE_SIZE`. `public_names.py` writes `SAMPLE_SIZE is not in`. | The document names `SAMPLE_SIZE`. |
| a layout | The layout `sample_point_t` has the field `x`, and the document names `x`. `public_names.py` writes `sample_point_t is not in`. | The document names `sample_point_t` too. |
| a field of a layout | The document names `sample_point_t`, but not `x`. `public_names.py` writes `x is not in`. | The document names `x` too. |
| a pointer to a function in a layout | The layout `sample_table_t` has the field `run`, a pointer to a function. `public_names.py` writes `run is not in`. | The document names `run` too. |
| a layout with no typedef | The header declares `struct sample_pair`. `public_names.py` writes `sample_pair is not in`. | The document names `sample_pair`. |
| a layout takes no name from the next line | The header holds `struct sample_pair { int a; }`, and the declaration `sample_make(void);` on the next line. The name of the layout is its tag, not `sample_make`: `include/sample.h: sample_pair is not in docs/extern/sample.h.md`. | The document names `sample_pair`. |
| a type that a macro makes | `[check.makes]` gives `SAMPLE_MAKE_TYPE` an empty text, and the header calls it for `sample_point_t`. `public_names.py` writes `sample_point_t is not in`. | The document names `sample_point_t`. |
| a descriptor that a macro makes | `[check.makes]` gives `SAMPLE_MAKE_DESC` the text `_desc`, and the header calls it for `sample_kind_t`. `public_names.py` writes `sample_kind_t_desc is not in`. | The document names `sample_kind_t_desc`. |
| a call of a macro that [check.makes] does not name gives no name | `[check.makes]` names only `SAMPLE_MAKE_DESC`, and the header calls `SAMPLE_MAKE_TYPE` for `sample_point_t`. `public_names.py` writes `no fault in 1 files`. | `[check.makes]` names `SAMPLE_MAKE_TYPE`, so `sample_point_t` is a public name that the document does not name. |
| a macro of a text | The header defines `SAMPLE_POINT_FIELDS`, the text `{ int x; }`, and the document names `x`. `public_names.py` writes `SAMPLE_POINT_FIELDS is not in`. | The document names `SAMPLE_POINT_FIELDS` too. |
| a field of a macro of a text | The text of `SAMPLE_POINT_FIELDS` has the fields `x` and `y`, and the document names `x`. `public_names.py` writes `y is not in`. | The document names `y` too. |
| a constant of a macro of a text | The text of `SAMPLE_FLAG_VALUES` has the constants `SAMPLE_RED` and `SAMPLE_BLUE`, and the document names `SAMPLE_RED`. `public_names.py` writes `SAMPLE_BLUE is not in`. | The document names `SAMPLE_BLUE` too. |
