# checks/c/atomics_and_extensions.py

`atomics_and_extensions.py` checks the rules A3, A4 and A5 of `docs/contributing/coding_style.md` in a file of C. `checks/c/style.py` calls `advanced_faults` for each file, and writes the faults.

## Constants

| Name | Value |
| --- | --- |
| `EXPLICIT` | The functions of `<stdatomic.h>` that have an `_explicit` form. |
| `IMPLICIT` | The pattern of a call of a function of `EXPLICIT`. |
| `ATOMIC` | The pattern of a declaration of a variable or a field with a named atomic type, for example `atomic_size_t count;`. |
| `BUILTINS` | The functions `__builtin_` that A4 allows. |
| `ATTRIBUTES` | The attributes with `::` that A4 allows. An attribute of C23 with no `::`, for example `[[nodiscard]]`, is no extension. |
| `ASM` | The pattern of the keyword `asm`, `__asm` or `__asm__`. |
| `PROCESSORS` | The pattern of a macro of a processor, for example `__x86_64__`, `__aarch64__` or `__wasm__`. |

## Functions

| Function | Result |
| --- | --- |
| `check_atomics(src)` | Adds the faults of A3: *The atomics*. |
| `check_extensions(src)` | Adds the faults of A4: `the extension <name> is not in the list of A4`, and `the attribute <name> is not in the list of A4`. |
| `check_asm(src, functions, statements)` | Adds `asm: the compiler does not examine its instructions` for an `asm` in a function, or at the start of a statement. |
| `check_processors(src)` | Adds `the #if on a processor has no #else with the portable code`: *The processors*. |
| `advanced_faults(src, functions, statements)` | Runs the 4 checks. |

## The atomics

- `the keyword _Atomic: write the type of <stdatomic.h> by its name`, for each `_Atomic`.
- `<threads.h>: a thread, a mutex or an event comes from the OS layer`, for each `#include <threads.h>`.
- `<name>: call <name>_explicit with the memory order`, for each call of a function of `EXPLICIT`.
- `an operator on the atomic value '<name>': call a function of <stdatomic.h>`, for `++`, `--` or an assignment.
  The name is a variable or a field that the file declares with a named atomic type. The value of a declaration is no fault.

`check_atomics` knows the types of the names of its own file only. Thus a person checks an operator on an atomic field of a type of a different file.

## The processors

`check_processors` follows the blocks of `#if`, `#ifdef` and `#ifndef`.
A block whose condition names a macro of `PROCESSORS` can hold a line of code, or a directive that is not `#include`.
Then it needs an `#else`, an `#elif`, an `#elifdef` or an `#elifndef`.
Thus a block that only includes the header of the intrinsics needs no `#else`, as the example of A5 shows.
