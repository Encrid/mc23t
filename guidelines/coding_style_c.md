# Coding style of C

This page gives the rules that only the C23 code of a project has.
`coding_style.md` gives the rules that C and C++ share. A file of C obeys both pages.

The toolchain checks the rules of both pages that a program can check.
*The parts that a person checks* names the parts that no program checks.
A project can also name calls that its code must not make.

## F - The functions

### F7 - The results

A function that can fail tells it in its result. The caller examines that result.
This rule takes each function that returns a value, since no tool knows which function can fail.
Write `[[nodiscard]]` on the first declaration of each such function: the prototype in the header, or the definition of a `static` function.
Then the compiler refuses a call that drops the result.

To drop a result on purpose, cast the call to `void`. `main` needs no attribute.

This code obeys the rule:

```c
[[nodiscard]] int32_t open_file(const char *path);

(void)close_file(file);
```

This code breaks the rule:

```c
int open_file(const char *path);
```

### F8 - The assertions

A function of more than 10 lines holds at least one assertion: `assert`, `static_assert` or the `require` of F9.
An assertion examines a condition that is true in correct code, for example a parameter or a result.
An assertion has no side effect: it holds no assignment, and no `++` or `--`.
The release build gives `-DNDEBUG`, so `assert` runs in a build of `--debug` only.
An assertion does not replace the check of an error that can occur in correct code.

This code obeys the rule:

```c
assert(count <= ROWS_WORDS);
```

This code breaks the rule:

```c
assert(count++ < ROWS_WORDS);
```

### F9 - The states that cannot occur

Look first for a form in which the state does not exist, for example a type with fewer values.
If the state stays, ask who can make it:

| Who can make the state | What the code does |
| --- | --- |
| An input, a user, a system or a library | It gives an error with its text. This is never `require` or `assert`. |
| Only a fault of this code, and the next step then reads or writes memory outside of its place, or memory that is free | `require`. It ends the process, in each build. |
| Only a fault of this code, and the memory is in no danger | `assert`, F8. The release build drops it. |

The OS layer gives `require`, for example `os_require` of mosl. `require` is the short name in this rule. It is not a short form of an error: if you are not sure who can make the state, give an error.
Its argument is 1 condition with no `&&`, `||` or `?:`, and has no side effect. For 2 conditions, write 2 calls.

Do not write an `if` for a state that cannot occur. No test can reach its branch.

In this code, a wrong `slot` reads outside of the array. A wrong count gives a wrong number, and nothing more:

```c
require(slot < table->room);
row = &table->rows[slot];
assert(row->count <= table->most);
```

This code breaks the rule. A user writes the path, so the file can be absent:

```c
file = fopen(path, "rb");
require(file != nullptr);
```

## V - The variables and the types

### V1 - The names of the identifiers

The name of a type that `typedef` defines ends with `_t`.
An `enum` has a name and a width, for example `enum arch : uint32_t`.

This code obeys the rule:

```c
#define IS_PAGE_ALIGNED(x) (!((x) & (PAGE_SIZE - 1)))

enum arch : uint32_t {
    I386 = 0,
    X86_64,
    ARM,
};

constexpr double PI = 3.14159;
typedef struct int_couple pixel_t;
```

This code breaks the rule:

```c
typedef int age;
```

### V4 - The levels of the pointers

A declaration has at most 2 levels of pointers: `char **words` is allowed, and `char ***pages` is not.
A pointer to a function is only in a constant: a constant table, or a constant variable of the file.
A `typedef` does not hide a pointer to an object. An expression has at most 2 levels of `->`, for example `a->b->c`.

Do not give a pointer to a function as a parameter, and do not keep one in a local variable.
Only a function that a public header declares may take a callback of its user, and its definition too.
To select a function, use a `switch`, or a constant table: C1.

This code obeys the rule:

```c
static const struct command COMMANDS[] = {{"add", add_rows}, {"remove", remove_rows}};
```

This code breaks the rule two times:

```c
int sort_rows(char ***rows, int (*compare)(const char *, const char *));
```

### V5 - The values of an enumeration

Give a value to no element of an enumeration, to the first element only, or to each element.
A value on some elements only hides the value of the others.

This code breaks the rule:

```c
enum color { RED, GREEN = 4, BLUE };
```

## C - The control structures

Each control structure is allowed, if no rule refuses it.

### C4 - Recursion and the long jumps

A function does not call itself, directly or through other functions.
Thus the depth of the stack has a bound that a tool can find.
Write a loop with a bound in place of the recursion: C5.
Do not call `setjmp` or `longjmp`. They jump past the end of a function, and hide the control flow.

This code breaks the rule:

```c
int count_nodes(const struct node *node)
{
    if (!node)
        return (0);
    return (1 + count_nodes(node->next));
}
```

### C5 - The bounds of the loops

Give each loop a condition that ends it: a bound by a constant, a parameter or the size of a buffer.
Do not write a loop with no condition: `for (;;)`, `while (1)` or `while (true)`.
A loop that waits for events has a condition too: the call that waits tells when the end comes, for example `while (wait_event(queue, &event))`.

This code obeys the rule:

```c
for (int32_t i = 0; i < count; i++)
    send_row(rows[i]);
```

This code breaks the rule:

```c
for (;;)
    send_row(next_row());
```

## A - The advanced rules

### A4 - The extensions of the compiler

Use an extension of the compiler only if this rule names it.
Each other extension is refused, also an extension that this rule does not name.

| Extension | Rule |
| --- | --- |
| `__builtin_align_up` and `__builtin_align_down` | Allowed, to align a pointer or a size. |
| `__builtin_convertvector` | Allowed, to convert each element of a vector. |
| `__builtin_add_overflow`, `__builtin_sub_overflow` and `__builtin_mul_overflow` | Allowed, to compute and to detect an overflow. They replace `<stdckdint.h>`, which some targets lack. |
| `__builtin_popcountg`, `__builtin_clzg` and `__builtin_ctzg` | Allowed, to count bits. They replace `<stdbit.h>`, which Windows lacks. |
| `[[gnu::cold]]`, `[[gnu::hot]]`, `[[gnu::noinline]]` and `[[gnu::always_inline]]` | Allowed. They only guide the compiler. |
| `[[gnu::format(...)]]` and `[[gnu::nonnull]]` | Allowed. They add a check. |
| `[[gnu::visibility("hidden")]]` and `[[gnu::visibility("default")]]` | Allowed. |
| `[[clang::ext_vector_type(...)]]` and `[[clang::matrix_type(...)]]` | Allowed, for the vector and matrix types. |
| `__asm__("symbol")` after a declaration | Allowed, to name a symbol of the system, F5. It holds no instruction. |
| `__builtin_trap` and `[[clang::nomerge]]` | Allowed only in a function whose name ends with `require`, F9. |
| A `#pragma` that turns a warning off | Refused. Repair the code. |
| `__builtin_assume` and `__builtin_unreachable` | Refused. A false condition gives undefined behavior. Examine the condition with `if` or with `assert`. |
| `[[gnu::constructor]]` and `[[gnu::destructor]]` | Refused. Code runs before or after `main`, G4. |
| `[[gnu::packed]]` | Refused. It changes the layout of a structure. |
| `[[gnu::weak]]` | Refused. The linker selects the function of a call. |

This code obeys the rule:

```c
[[gnu::cold]] void report_failure(char const *reason);
```

This code breaks the rule:

```c
[[gnu::constructor]] void setup(void);
```

### A5 - The instructions of a processor

The intrinsics of a family of processors are allowed, for example `<immintrin.h>` or `<arm_neon.h>`.
Put each use behind `#if` on a macro of the processor, for example `__x86_64__` or `__aarch64__`.
Each such `#if` has an `#else` with the portable code, so that each target builds. A `#if` that only includes the header of the intrinsics needs no `#else`.
Do not write `asm`. The compiler does not examine its instructions.

This code obeys the rule:

```c
#if defined(__x86_64__)
    #include <emmintrin.h>
#endif

void fill_bytes(uint8_t *to, uint8_t byte)
{
#if defined(__x86_64__)
    _mm_storeu_si128((__m128i *)to, _mm_set1_epi8((char)byte));
#else
    memset(to, byte, 16);
#endif
}
```

This code breaks the rule:

```c
asm("pause");
```

### A6 - The allocation of the memory

A program takes its memory at the start, and then uses only that memory.
Only the files that start the program call `malloc`, `calloc`, `realloc`, `aligned_alloc`, `free`, `strdup` or `strndup`.
A function of a different file does not call them, and does not call a function of those files that takes memory.
Thus a program that started cannot fail for want of memory, and the use of its memory has a bound.
The settings of the project name these files.

## H - The headers

### H1 - The contents of a header

A source declares no type: not with a variable, not with no body such as `struct point;`, and not in a function.
A header gives a value to a global variable only if `constexpr` marks the variable.

This code in a source obeys the rule. A header declares `struct point`:

```c
#include "point.h"

static const struct point ORIGIN = {};
```

This code in a source breaks the rule:

```c
static const struct {
    int x;
} ORIGIN = {};
```

### H5 - The operators of the preprocessor

Do not use `#` or `##` in a macro, and do not use `__VA_ARGS__` or `#undef`.
A macro that makes a name or a text with them hides the code from a search and from the reader.
A macro that takes `...` uses `__VA_ARGS__`, so a macro takes no `...`.

A public header can make a type and its description from the same words. Else they are written 2 times, and the 2 texts drift.
Then `<NAME>_TYPE` gives the type in 1 `typedef`, and `<NAME>_DESC` gives a constant text. These 2 macros use `#`, `##` and `...`.
A macro of a public header that gets the type can name its text, with `T##_desc`.

Another program finds an export or an import by its name. A macro can write 1 such name from its argument, in an attribute or in the head of 1 function.
Its other items are only the `static` function that the export calls. A source can hold such a macro, since only its own exports use it.

This code obeys the rule:

```c
#define EXPORT_STEP(name) [[gnu::dllexport]] int32_t step_##name(void)
```

This code breaks the rule two times:

```c
#define NAME_OF(kind) kind ## _name
#undef LIMIT
```

### H6 - The place of the includes

Each `#include` comes before the code and the declarations of the file.
Only the notice, the include guard and other directives come before an `#include`.

## C23

The code uses the newer spellings of C23. Each older spelling is a fault.
Each row is a rule with its name.

| Rule | Older spelling | Newer spelling |
| --- | --- | --- |
| N1 | `NULL` | `nullptr` |
| N2 | `#include <stdbool.h>` | Nothing. `bool`, `true` and `false` are keywords. |
| N3 | `_Bool` | `bool` |
| N4 | `_Alignof` | `alignof` |
| N5 | `_Alignas` | `alignas` |
| N6 | `_Static_assert` | `static_assert` |
| N7 | `_Thread_local` or `THREAD_LOCAL` | `thread_local` |
| N8 | `_Noreturn` | `[[noreturn]]` |
| N9 | `__attribute__` or `__declspec` | An attribute in brackets, for example `[[gnu::cold]]` |
| N10 | `enum {` or `enum : uint32_t {`, an `enum` with no name | A named `enum` with its width, for example `enum kind : uint32_t {` |
| N11 | `enum kind {`, an `enum` with no width | The `enum` with its width |
| N12 | `(void)name;` | `[[maybe_unused]]` on the declaration of the parameter |
| N13 | `= {0};` or `= {0},` | `= {};` |
| H3 | `#define NAME 4`, a macro for a number | A typed `constexpr`, for example `constexpr int32_t NAME = 4;` |

## The coverage of JPL C

The style follows the JPL Institutional Coding Standard for the C Programming Language, D-60411, where a tool or a review can check it.
A person checks the parts of its rules 3, 15, 18, 19, 21, 29 and 30 that no tool checks.
These rules of this guide deviate from it:

| JPL rule | Rule | Deviation |
| --- | --- | --- |
| 1 | A4, A5 | The extensions that A4 names, and the cases of A5. |
| 20 | H3, H4 | A macro with no arguments gives the fields or the values of a type. Else the fields are written 2 times, and the 2 lists drift. |
| 20 | A5 | A `#if` on a macro of the processor, for the intrinsics. Its `#else` keeps each target. |

Its rules 6 to 9 are for tasks. The OS layer of a project gives the tasks, and its review checks them.

## The parts that a person checks

A program checks each rule or part of a rule that it can decide. A person checks the rest in the review.

| Rule | A program checks | A person checks | Reason |
| --- | --- | --- | --- |
| O1 | The needed and the allowed files. | That each file is necessary. | Only a person knows the need of a file. |
| O3 | The number of the functions. | One logical entity in a file. | An entity is a choice of design. |
| O4 | The snake case. | The English. | The check has no dictionary. |
| G1 | The notice of C, Python and Zig. | The notice of each other file. | Other files can have no comment. |
| G4 | That a variable is constant, or a `static thread_local` pointer or count. | That the end of the call sets it back. | The check does not follow the calls. |
| G5 | A name that no header declares. | A name before `(` that is no declaration. | The check reads the text, and not the types. |
| F1, V2 | Nothing. | Each rule. | Each one is a choice of design. |
| F2 | The snake case. | The verb, `is_`, `has_` and `get_`. | A name can hold its verb at any place. |
| F5 | The arguments, and a `struct` by value. | A copy through a name of `typedef`. | The check reads no type of another file. |
| L2 | The indentation of the blocks. | The indentation of a continued line. | A continued line has more than one good place. |
| L3 | The spaces that the text shows. | The spaces of a cast. | The text cannot always tell a cast from a product. |
| L4 | The braces of the functions and of the blocks. | The braces of a type at the level of the file. | The text of a type has many forms. |
| V1 | The case and `_t`. | The English. | The check has no dictionary. |
| V3 | The `*` of the base types and of the types `_t`. | The `*` of other types. | The text cannot tell a type from a variable. |
| C5 | A loop with no condition. | That the condition ends the loop. | No program can decide it for each loop. |
| F9 | The condition of `require`. | That a wrong state puts the memory in danger. | It needs the meaning of the code. |
| V4 | The parameters, the variables and the constants. | A pointer to a function in a field of a local structure. | The check reads no type of a field. |
| C2 | Where a `?` can be. | That it is simple. | Simple is a judgement. |
| A1 | A parameter that points to a number. | The other pointers. | The check of the variables of `clang-tidy` is only for C++. |
| A3 | The atomics of the file. | An atomic field of a type of another file. | The check reads one file. |
| A4 | `__builtin_`, attributes, `__attribute__` and `__declspec`. | Other extensions. | `-pedantic-errors` refuses most of them. |
| H1 | The items of a header. | The includes. | Only a person knows the need of an include. |
