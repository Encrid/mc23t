# .toolchain/tests/cases/style.toml

The group `style` checks `.toolchain/tools/style.py`.
Each case writes a small project into `{case}/p` with `files`, and runs `style.py --root {case}/p`.
`{case}/p/project.toml` gives the exceptions of the case.
In this document, each path of the small project starts with `{case}/p`.

The self-test of `style.py` checks each rule on a text that breaks the rule. Thus the cases do not check each rule again.
They check the files that `style.py` reads, and the exceptions.

| Case | Claim | False variant |
| --- | --- | --- |
| a fault of the style | `{case}/p/src/a.c` has no legal notice. `style.py` writes `src/a.c:1: G1 the file does not start with the legal notice`. | The file starts with the legal notice. |
| a notice of a different holder | The line of copyright of `{case}/p/src/a.c` names `Someone`. `style.py` ends with 0. | The notice has no line of the licence. |
| an exception | An exception excuses G1 for `{case}/p/src/a.c`, which has no legal notice. `style.py` ends with 0. | No exception. |
| an exception for one function | The body of `long_one` in `{case}/p/src/a.c` has 21 lines. An exception excuses F4 for `long_one`. `style.py` ends with 0. | The exception is for a different function. |
| an exception that excuses nothing | An exception excuses F4 for `{case}/p/src/a.c`, which has no long function. `style.py` writes `.toolchain/project.toml:4: F4 the exception for 'src/a.c' excuses nothing`. | The body of a function of the file has 21 lines. |
| an exception for a file that is not there | An exception excuses G1 for `{case}/p/src/gone.c`, which is not there. `{case}/p/src/a.c` has its legal notice. `style.py` writes `.toolchain/project.toml:4: G1 the exception for 'src/gone.c' excuses nothing`. | `{case}/p/src/gone.c` is there, with no legal notice. |
| a declaration with restrict after its star is a declaration | Line 8 of `{case}/p/src/a.c` is `double *restrict place = from;`, and a declaration follows it. `style.py` ends with 0. | A declaration comes after a statement, which is a fault L5. |
| a file of tests is not read | `{case}/p/tests/a.c` has no legal notice. `style.py` writes `no fault in 0 files`, because no check reads `tests`. | The file is `{case}/p/src/a.c`. |
| a declaration with an attribute counts its arguments | `{case}/p/src/a.h` declares `view_map` with 5 arguments and `__attribute__((nonnull(1)))`. `style.py` writes `src/a.h:9: F5 5 arguments, and 4 is the most` and `faults: 1`. | The declaration has 4 arguments. |
| a declaration of a symbol of the system does not count its arguments | `{case}/p/src/a.h` declares `open_map` with 6 arguments and `__asm__("CreateFileMappingA")`, and `view_map` with 5 arguments, `__asm("MapViewOfFile")` and `__attribute__((nonnull(1)))`. `style.py` writes `no fault in 1 files`. | The 2 declarations have no `__asm__` and no `__asm`, thus F5 counts their arguments. |
| a character constant with a prefix holds no code | Line 8 of `{case}/p/src/a.c` holds `L'?'`, `u'?'`, `U'?'` and `u8'?'`, and line 9 holds `1'000` and `0xFF'FF`. Line 16 holds `a?pick(a):0`. `style.py` writes `src/a.c:16: L3 no space on both sides of '?'` and `faults: 1`. | Line 16 has its spaces, thus `style.py` writes no fault. |
| a type that a source declares | `src/a.c` declares 4 types, each with its variable: `static const struct {` with no name, `[[maybe_unused]] static const struct place {`, `static const enum mode : uint32_t {` and `union {` with `const` after it. It also declares `static const volatile struct {`, `alignas(16) static const struct {` and `struct later;`. In the function `sized`, it declares a type with a variable, in a compound literal and in `sizeof`. `style.py` writes `src/a.c:<line>: H1 a type is declared in a source file` for the lines 8, 11, 14, 18, 22, 25, 28, 32, 35 and 37, and `faults: 10`. | `src/a.c` holds the variables of `src/b.c` of the next case, whose types `src/p.h` declares. |
| a variable of a named type in a source declares no type | `src/b.c` defines variables of `struct p` and of `point_t`, declares `extern const struct p SHARED;`, holds `static_assert(sizeof(struct p) == sizeof(int));`, and defines a function that gives a `struct p`. `src/p.h` declares the types. `style.py` writes `no fault in 2 files`. | `src/b.c` also declares `static const struct {` with its variable `TABLE`. |
| an exception with no reason | The exception for `src/a.c` has no `why`. `style.py` writes `.toolchain/project.toml:4: the exception for 'src/a.c' states no why`. | The exception has its `why`. |
| an exception of a file of the configuration | `.toolchain/config/checks.toml` holds 2 exceptions, and the second one, at line 6, excuses F4 in a file with no long function. `style.py` writes `.toolchain/config/checks.toml:6: F4 the exception for 'src/a.c' excuses nothing`. | `src/a.c` has a body of 21 lines. |
| an exception of the toolchain excuses a file of the runtime | `folders` copies `windows_x86_64_stack.c` and `windows_x86_64.h` into `.toolchain/runtime`. The exceptions of `.toolchain/toolchain.toml` excuse their A4 and A5: `no fault in 2 files`. | The files are in `.toolchain/other`, which no exception names. |
| a type with no fixed width | `src/a.c` declares `long many` in `main`. `style.py` writes `src/a.c:8: A2 'long' has no fixed width: use a type such as int32_t or size_t` and `faults: 1`. The signature of `main` and `unsigned char` give no fault. | The variable is `int64_t`, thus `style.py` writes no fault. |

## Limits

No case runs the failure of the self-test, because a case cannot change `style.py`.
