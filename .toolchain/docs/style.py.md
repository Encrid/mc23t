# checks/c/style.py

`style.py` checks the style of the C code of the project.
`docs/contributing/coding_style.md` gives the rules. `docs/contributing/coding_style.md`, *C23*, gives each older spelling of C and its newer spelling.

```sh
python project.py style [--root <folder>]
```

## The files

`style.py` checks each file `.c` and `.h` that `checked_files` gives. As `docs/contributing/tests.md` tells, no check reads `tests`.
`[style]` of `toolchain.toml` gives the limits of the rules F3, F4, F5, F8, O3 and C1.

Before the checks, `style.py` hides the text of each comment, each string and each character constant, so no check reads it.
A character constant can have the prefix `L`, `u`, `U` or `u8`, for example `L'?'`.
A `'` after a digit or a letter is a digit separator of C23, as in `1'000` and `0xFF'FF`. Only a prefix that stands alone starts a character constant.

## The checks

| Rule | The check |
| --- | --- |
| O1, O4 | `checks/project/project_layout.py` checks them, because they apply to each file of the project. |
| O2 | `style.py` reads only the files `.c` and `.h`, and none of `third_party`, whose code has its own style. A person checks the other files of `src`. |
| O3 | The number of the functions of a file. |
| G2 | One empty line after each function that is not at the end of the file. |
| G3 | The level of each directive, and no space after `#`. |
| G4 | Each global variable that `const` or `constexpr` does not mark. For a pointer, the `const` of the variable is after the last `*` before its name. |
| G5 | Each function and each global variable of a file `.c` that is not `static` or `constexpr`, if no header of the project declares it. A header declares a variable with `extern`. *G5* gives the exceptions. |
| F1 | No program checks it. A person checks it. |
| F2 | The snake case of each function, also of a declaration with no body. A person checks the verb, and `is_`, `has_` and `get_`. |
| F3 | The columns of each line. A tab moves the next character to the next multiple of 8 columns. |
| F4 | The lines between the line of the opening bracket and the line of the closing bracket. |
| F5 | `void` in a declaration with no argument, and the number of the arguments. A `...` is one argument. A declaration counts its arguments too when `__attribute__((...))` follows them. A declaration with `__asm__(...)` or `__asm(...)` after its arguments names a symbol of the system, and `style.py` does not count its arguments. Each argument whose type is `struct <tag>` with no `*`, which is a copy. A person checks a copy through a name of `typedef`. |
| F6 | Each comment but the one at the start of the file, which is the legal notice: `.toolchain/docs/license.py.md`. |
| F7 | Each declaration of a function that gives a value with no `[[nodiscard]]`: a declaration with no body, and a `static` function. `main` and a declaration with `__asm__` are no faults. |
| F8 | Each function whose body has more lines than `asserted` and no `assert`, `static_assert` or `require`. Each assertion with `=`, `++` or `--`. |
| F9 | Each `require` with `&&`, `\|\|` or `?:` in its condition. |
| L1 | Each line with more than one statement or assignment, an assignment in a condition, and a condition with its statement. |
| L2, L3, L4, L6 | Each rule. |
| L5 | Each declaration after a statement of its block, and each declaration in the block of a `switch`. |
| V1 | The case of each identifier, also of each argument, each tag, and each field of a type at the level of the file, and `_t`. A person checks the English. |
| V2 | No program checks it. A person checks it. |
| A1 | `checks/c/clang_tidy.py` checks the parameters with `readability-non-const-parameter`. A person checks the variables. |
| A2 | Each `int`, `short`, `long`, `signed` and `unsigned`, except in `signed char`, `unsigned char` and the line of `int main(`. |
| A3 | The keyword `_Atomic`, `<threads.h>`, each call that has an `_explicit` form, and each operator on an atomic value: `.toolchain/docs/atomics_and_extensions.py.md`, *The atomics*. |
| A4 | Each `__builtin_` and each attribute with `::` that the table of A4 does not allow. `__attribute__` and `__declspec` are faults of N9. |
| A5 | Each `asm` in a function or as a statement, and each `#if` on a processor whose code has no `#else`: `.toolchain/docs/atomics_and_extensions.py.md`, *The processors*. A label `__asm__("symbol")` after a declaration is no fault. |
| V3 | The `*` of each pointer. |
| V4 | Each line with 3 `*` after a name. Each parameter and each local variable that is a pointer to a function, also through a `typedef` of such a pointer. Each `typedef` of a pointer to an object. Each chain of 3 `->` or more. |
| V5 | Each enumeration in which some elements have a value, and not only the first. |
| C1 | The branches of each chain of `if` and `else`, and the depth of the levels. |
| C2, C3 | Each rule. |
| C5 | Each `for` with no condition, and each `while` or `do` whose condition is `true` or a number that is not 0. |
| H1 | The items of a header. Each variable that a header gives a value to has `constexpr`. Each type that a file `.c` declares, also with a variable, and also after a qualifier, a storage class or `alignas`, for example `static const struct {`. This includes a declaration with no body, such as `struct p;`, and a type in a function, such as `sizeof(struct { int a; })`. A variable of a named type declares no type. A person checks the includes. |
| H2 | The first 2 directives of a header, and each `#pragma once`. |
| H3 | Each constant macro: its text is a number, a string, a character or one name in upper case. Each macro with more than one statement, but not a macro that gives one `struct`, `union` or `enum`. |
| H4 | Each rule. |
| H5 | Each `#undef`, and each macro whose text holds `#`, `##`, `__VA_ARGS__` or `...`. |
| H6 | Each `#include` after a line of code or of a declaration. |
| N1 to N13 | Each older spelling of the table `OLDER`: `<older>  ->  <newer>`. The check leaves out the comments and the strings, and reads the directives. |

For C1, `if`, `while`, `for`, `switch` and `do` are levels, and an `else if` is not a new level.
For L1, a comma that joins two statements makes a line with more than one statement.
For G4, V1 and H1, `style.py` checks each variable of a declaration. This includes a variable that the declaration of its `struct`, `enum` or `union` declares.

## G5

`style.py` does not report these functions:

- `main`,
- a function that a macro defines,
- a function whose declaration holds `dllexport` or `visibility`,
- a function whose declaration holds a word that ends with `EXPORT` or `_API`.

## Exceptions

`[[style.exception]]` gives the exceptions: `.toolchain/docs/project.toml.md`, *Exceptions*.
`style.py` reads only the exceptions of its own rules. `call_graph.py` reads the exceptions of C4 and A6, `python_style.py` the exceptions of the rules P, and `clang_tidy.py` the exceptions that name a check of `clang-tidy`.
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
| `check_lines(src)` | Checks each line: F3, L2 and L3, then `check_types`. |
| `check_types(src, n, code)` | Checks the types of the line `n`: V3, V4 and A2. |
| `check_text_macro(src, first, last, name)` | Checks the lines `first` to `last` of a macro of a text: H4. |
| `check_file(src, functions)` | Checks the file: F6, O3, G2, G3, V1, V4, V5, H1, H2, H3, H4, H5 and H6. |
| `check_operators(src, line, name, body)` | Checks the text of a macro: H5. |
| `check_result(src, line, text, function)` | Checks that a declaration of a function that gives a value has `[[nodiscard]]`: F7. |
| `check_bound(say, kind, head, line)` | Checks the condition of a loop: C5. |
| `check_assertions(src, f, lines)` | Checks the assertions of a function: F8 and F9. |
| `check_outside(src, statements, functions, declared)` | Checks the file scope: V1, H1, G4, F5, F7 and G5. |
| `check_parameters(src, line, params, name, foreign)` | Checks the parameters of a function: F5, V1 and V4. With `foreign`, the declaration names a symbol of the system, and the check does not count the parameters. |
| `check_function(src, f)` | Checks the body of a function: F2, F4, F5, F8, L1, L2, L4, L5, L6, V1, V4, C1, C2, C3 and C5. |
| `file_faults(path, text, declared, limits, types)` | Gives the faults of one file. `declared` holds the names that the headers of the project declare, `limits` the table `[style]`, and `types` the names of the pointers to a function. |
| `prototyped(src)` | Gives the names of the functions that a header declares. |
| `prototypes(root, paths)` | Gives the names that the headers declare, the types of a pointer to a function, and the functions of `include/`. |
| `main()` | Reads the options, checks the files, and writes the faults. |
| `check_layout(src, functions)` | Checks the rules F6, O3 and G2 of a file. |
| `macro_text(src, n, body)` | Gives the last line of a macro, and its whole text. |
| `described(src)` | Gives the macros of a public header that make a type and its description: H5. |
| `check_define(src, n, define, pairs)` | Checks a macro: the rules V1, H5, H3 and H1. |
| `check_directives(src)` | Checks the indentation of each directive, `#undef`, and each macro. |
| `check_older(src)` | Checks each older spelling of C: the rules N1 to N13. |
| `check_guard(src)` | Checks the include guard of a header: the rule H2. |
| `check_enums(src)` | Checks the values of each enumeration: the rule V5. |
| `check_hidden(src)` | Checks each `typedef` of a pointer to an object, and each chain of `->`: the rule V4. |
| `check_includes(src)` | Checks that each `#include` comes before the code: the rule H6. |
| `check_kind(src, line, text, bare, declared)` | Checks a declaration outside a function by its kind: a type, a prototype or a variable. |
| `check_global(src, line, bare, declared)` | Checks a variable outside a function: the rules V1 and G5. |
| `check_tags(src, line, bare)` | Checks the names of the tags, the fields and the values of an enum: the rule V1. |
| `check_prototypes(src, statements)` | Checks the parameters and the names of the prototypes and of the pointers to a function. |
| `check_defined(src, functions, declared)` | Checks each function that a file defines: the rules H1, F7 and G5. |
| `check_variables(src, line, text, in_header)` | Checks each variable of a declaration: the rules V1, G4, F5 and H1. |
| `block_of(level, opened, control, do, switch)` | Gives a new block of a function for `Walk`. |
| `Walk(src, f)` | Walks the tokens of the body of a function, and checks the rules L1, L2, L4, L5, V1, V4, C1, C2, C3 and C5. |
| `style_exceptions(entries)` | Gives only the exceptions of the rules of `style.py`: not those of `ELSEWHERE`, and not those that name a check of `clang-tidy`. |
