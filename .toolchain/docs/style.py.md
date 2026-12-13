# .toolchain/tools/style.py

`style.py` checks the style of the C code of the project.
`docs/contributing/coding_style.md` gives the rules. `.toolchain/tools/c23.py` checks the spellings of C23.

```sh
python .toolchain/tools/style.py [--root <folder>]
```

## The files

`style.py` checks each file `.c` and `.h` that `ours` gives. As `docs/contributing/tests.md` tells, no check reads `tests`.
`[style]` of `.toolchain/toolchain.toml` gives the limits of the rules F3, F4, F5, O3 and C1.

Before the checks, `style.py` hides the text of each comment, each string and each character constant, so no check reads it.
A character constant can have the prefix `L`, `u`, `U` or `u8`, for example `L'?'`.
A `'` after a digit or a letter is a digit separator of C23, as in `1'000` and `0xFF'FF`. Only a prefix that stands alone starts a character constant.

## The checks

| Rule | The check |
| --- | --- |
| O1, O4 | `.toolchain/tools/layout.py` checks them, because they apply to each file of the project. |
| O2 | `style.py` reads only the files `.c` and `.h`, and none of `third_party`, whose code has its own style. A person checks the other files of `src`. |
| O3 | The number of the functions of a file. |
| G1 | The legal notice of `.toolchain/header.txt`, between `/*` and `*/`, with each line after `** `. |
| G2 | One empty line after each function that is not at the end of the file. |
| G3 | The level of each directive, and no space after `#`. |
| G4 | Each global variable that `const` or `constexpr` does not mark. For a pointer, the `const` of the variable is after the last `*` before its name. |
| G5 | Each function and each global variable of a file `.c` that is not `static`, if no header of the project declares it. A header declares a variable with `extern`. *G5* gives the exceptions. |
| F1 | No program checks it. |
| F2 | The snake case of each function, also of a declaration with no body. A person checks the verb, and `is_`, `has_` and `get_`. |
| F3 | The columns of each line. A tab moves the next character to the next multiple of 8 columns. |
| F4 | The lines between the line of the opening bracket and the line of the closing bracket. |
| F5 | `void` in a declaration with no argument, and the number of the arguments. A `...` is one argument. A declaration counts its arguments too when `__attribute__((...))` follows them. A declaration with `__asm__(...)` or `__asm(...)` after its arguments names a symbol of the system, and `style.py` does not count its arguments. Each argument whose type is `struct <tag>` with no `*`, which is a copy. A person checks a copy through a name of `typedef`. |
| F6 | Each comment that is not the legal notice. |
| L1 | Each line with more than one statement or assignment, an assignment in a condition, and a condition with its statement. |
| L2, L3, L4, L5, L6 | Each rule. |
| V1 | The case of each identifier, also of each argument, each tag, and each field of a type at the level of the file, and `_t`. A person checks the English. |
| V2, A1, A2 | No program checks them. |
| A3 | The keyword `_Atomic`, `<threads.h>`, each call that has an `_explicit` form, and each operator on an atomic value: `.toolchain/docs/advanced.py.md`, *The atomics*. |
| A4 | Each `__builtin_` and each attribute with `::` that the table of A4 does not allow. `__attribute__` and `__declspec` are faults of `.toolchain/tools/c23.py`. |
| A5 | Each `asm` in a function or as a statement, and each `#if` on a processor whose code has no `#else`: `.toolchain/docs/advanced.py.md`, *The processors*. A label `__asm__("symbol")` after a declaration is no fault. |
| V3 | The `*` of each pointer. |
| C1 | The branches of each chain of `if` and `else`, and the depth of the levels. |
| C2, C3 | Each rule. |
| H1 | The items of a header. Each variable that a header gives a value to has `constexpr`. Each type that a file `.c` declares, also with a variable, and also after a qualifier, a storage class or `alignas`, for example `static const struct {`. This includes a declaration with no body, such as `struct p;`, and a type in a function, such as `sizeof(struct { int a; })`. A variable of a named type declares no type. A person checks the includes. |
| H2 | The first 2 directives of a header, and each `#pragma once`. |
| H3 | Each constant macro: its text is a number, a string, a character or one name in upper case. Each macro with more than one statement. |
| H4 | Each rule. |

For C1, `if`, `while`, `for`, `switch` and `do` are levels, and an `else if` is not a new level.
For L1, a comma that joins two statements makes a line with more than one statement.
For G4, V1 and H1, `style.py` checks each variable of a declaration. This includes a variable that the declaration of its `struct`, `enum` or `union` declares.

## G5

`style.py` does not report these functions:

- `main`,
- a function that a macro defines,
- a function whose declaration holds `dllexport` or `visibility`,
- a function whose declaration holds a word that ends with `EXPORT` or `_API`.

## The self-test

Before it reads the files, `style.py` checks itself:

1. For each rule that it checks, it reads a short text that breaks the rule. G1 has a text with no legal notice, and H2 a header with no guard. A3, A4, A5, V1, F2 and F5 have a text for each form. The rule must find a fault in each text.
2. It reads short clean texts. Each starts with the legal notice of `.toolchain/header.txt`, and each header has a guard. No rule but H1 can find a fault in them. The clean C is a header there, and H1 refuses its function that is not `static inline`.
3. It reads a short clean header. No rule but G1 and H2 can find a fault in it. The header holds a function `static inline` with an assignment, a macro with an assignment, declarations `extern` and variables `constexpr`.
4. It reads a short clean source. No rule but G1 can find a fault in it. The source holds variables of a named type, `static_assert`, and a function that gives a `struct`.

If the self-test fails, `style.py` stops: `the checker itself: <faults>`.

## Exceptions

`[[style.exception]]` gives the exceptions: `.toolchain/docs/project.toml.md`, *Exceptions*.
`style.py` reports each fault that no exception excuses, and each exception that excuses no fault.
An exception whose path matches no file excuses no fault too.

## Output

A fault is `<path>:<line>: <rule> <what>`.
The output follows `.toolchain/docs/shared.py.md`, *The report of a check*.

## Functions

| Function | Result |
| --- | --- |
| `Source(path, text)` | A file of C: its lines, its comments, its directives, and its code without comments, strings and character constants. |
| `tokens_of(code, start, end)` | Gives the tokens of a part of the code, with their positions. |
| `closing(code, at)` | Gives the position of the bracket that closes the bracket at `at`. |
| `opening(code, at)` | Gives the position of the bracket that opens the bracket at `at`. |
| `top_level(text, what)` | Tells if the text holds the character `what` out of all brackets. |
| `constant_in(text)` | Tells if a declaration declares a constant. |
| `parameters(text)` | Gives the number of the parameters of a list: -1 for an empty list, and 0 for `void`. |
| `Function(...)` | A function of a file: its name, its parameters, its brackets and the text before its name. |
| `file_scope(src)` | Gives the functions and the statements of the file scope. |
| `blank_lines(src, first, last)` | Gives the empty lines from `first` to `last`. |
| `check_lines(src)` | Checks each line: F3, L2, L3 and V3. |
| `check_text_macro(src, first, last, name)` | Checks the lines `first` to `last` of a macro of a text: H4. |
| `check_file(src, functions)` | Checks the file: G1, F6, O3, G2, G3, V1, H1, H2, H3 and H4. |
| `check_outside(src, statements, functions, declared)` | Checks the file scope: V1, H1, G4, F5 and G5. |
| `check_parameters(src, line, params, name, foreign)` | Checks the parameters of a function: F5. With `foreign`, the declaration names a symbol of the system, and the check does not count the parameters. |
| `check_function(src, f)` | Checks the body of a function: F2, F4, F5, L1, L2, L4, L5, L6, V1, C1, C2 and C3. |
| `check(path, text, declared)` | Gives the faults of one file. `declared` holds the names that the headers of the project declare. |
| `ours()` | Gives the files that `style.py` checks. |
| `prototypes()` | Gives the names that the headers of the project declare. |
| `self_test()` | Gives the faults of the self-test. |
| `main()` | Runs the self-test, checks the files, and writes the faults. |
| `excused(listed, rule, path, function)` | Tells if an exception excuses the fault of `rule` in the file `path` and the function `function`. It counts each match. |
