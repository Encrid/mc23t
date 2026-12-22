# Coding style

This document gives the style of the C code of the project.
With the style, each file looks as if one person wrote it.
Thus it is easier to read the code, to debug it, to maintain it, to reuse it and to test it.

Most rules of the style are conventions of syntax. Code that obeys the style can still be incorrect.
Obey the style from the first line. That is easier than a change of finished code.
If no rule decides a choice, select the option that makes the code clearer.
Do not write unclear code that this document does not name.

`python project.py check` checks the rules of this guide that a program can check.
`[style]` of `.toolchain/toolchain.toml` gives the limits of the rules F3, F4, F5, F8, O3 and C1.
*The parts that a person checks* names the parts that no program checks.
`[check] refuse` names the lists of the calls that the code of a project must not make. The check refuses each such call in `src` and `include`.

## O - The files

### O1 - The contents of the repository

The repository holds only the files that are necessary to build the project, to test it and to understand it.
Do not track a file that a build makes, for example a file `.o`, `.a`, `.so`, `.dll` or `.exe`.
Do not track a temporary file, for example `a.out`, a file `.d`, or a name that ends with `~`.
A build puts its files into `build`, which git ignores.

The check needs the files that `.toolchain/docs/layout.py.md` names, and refuses a file that its table does not allow.
For example, the repository needs `readme.md`, `cla.md`, the guides of `docs/contributing` and the tools of `.toolchain/tools`.
The configuration gives each key in one file only: `.toolchain/toolchain.toml`, `.toolchain/project.toml` or a file of `.toolchain/config`.
Two artifacts do not make the same file. Only 2 artifacts of 2 parts can, if neither is a test artifact.

### O2 - The extension of a file

A source in C has the extension `.c` or `.h`, and no other extension.
`include` holds only files `.h`, and the files `.hpp` of `docs/contributing/coding_style_cxx.md`. `src` can also hold other inputs of a build.

### O3 - The coherence of a file

A source matches one logical entity, and holds all the functions of that entity.
A file has at most 5 functions. Divide a larger entity into smaller entities, and put each one into its own file.

### O4 - The names of the files and of the folders

The name of a file tells which logical entity the file holds. Thus the name is clear, precise and explicit.
For example, `string.c` and `algo.c` are bad names. `string_toolbox.c` and `pathfinding.c` are better names.

Each name of a file or of a folder is in English and in snake case: lower-case letters, digits and underscores only.
This rule applies to each file of the project, also to a document.
A name that a tool needs, which starts with a dot, is an exception, for example `.gitignore`.
You can use an abbreviation if it makes the name much shorter and keeps its meaning.

## G - The global scope

### G1 - The legal notice

Each file of code starts with the legal notice of `.toolchain/header.txt`.
A file of C writes the notice between `/*` and `*/`, with each line after `** `:

```text
/*
** SPDX-FileCopyrightText: <year> <holder>
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
```

- `<year>` is the year of the first version of the file: four digits, or two years with a `-` between them.
- `<holder>` is a holder of the rights in the file.

If a file holds code of a different holder, add a line of the copyright for that holder below the first line:

```text
/*
** SPDX-FileCopyrightText: 2026 <holder>
** SPDX-FileCopyrightText: 2005-2020 Rich Felker, et al. (musl, MIT)
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
```

The legal notice gives no path and no description of the file.
No file says that all rights are reserved. The text of the licence is `LICENSES/AGPL-3.0-only.txt`, as published.
The code of another holder in `third_party/<source>` keeps its licence in `third_party/<source>/license`, and `readme.md` names that file.
A file of Python writes each line of the notice after `# `, and an empty line as `#`. A file of Zig writes them after `// `, and an empty line as `//`.

### G2 - The separation of the functions

In a source, exactly one empty line follows each function, if the function is not at the end of the file.

### G3 - The indentation of the directives

Indent each directive of the preprocessor by its level. Each level is 4 spaces.
`#if`, `#ifdef` and `#ifndef` open a level, and `#endif` closes it. `#else` and `#elif` are at the level of their `#if`.
Do not put a space between `#` and the name of the directive.

Only a directive takes these levels. A line of code keeps the level of its code, L2.

```c
#ifndef WIN32
    #if defined(__i386__) || defined(__x86_64__)
constexpr size_t PAGE_SIZE = 4096;
    #else
        #error "Unknown architecture"
    #endif
#endif
```

### G4 - The global variables

Define each constant that is not trivial as a constant global variable: a typed `constexpr`, not a macro.
If possible, do not use a global variable that is not constant.
A variable is constant only if `const` or `constexpr` marks it. Be careful: the rules of `const` can be surprising.

```c
constexpr double GOLDEN_RATIO = 1.61803398875;
```

### G5 - static

Mark a global variable or a function with `static` if no other compilation unit uses it.
Be careful: `static` has more than one use.

## F - The functions

### F1 - The coherence of a function

A person checks this rule. A function does one thing only. It does not mix levels of abstraction.
A function has one responsibility: only one reason can change it.
For example, a call to `malloc()`, a call to `allocate_user()` and a call to `create_user()` are at three different levels of abstraction.

### F2 - The names of the functions

The name of a function tells the task of the function, and contains a verb.
For example, `voyals_nb()` and `dijkstra()` are bad names. `get_voyals_number()` and `get_shortest_path()` are better names.
Each name of a function is in English and in snake case.
You can use an abbreviation if it makes the name much shorter and keeps its meaning.

The verb tells if the call changes something.
A function that answers yes or no starts with `is_` or `has_`. A function that gives a value and changes nothing starts with `get_`.
The name of each other function starts with the verb of its action.
If the name starts with the name of the owner of the function, keep the owner first, for example `storage_is_alive()`.

This code obeys the rule:

```c
bool has_moved(const storage_t *r, uint64_t id);
set_t *get_set(storage_t *r, uint32_t slot);
uint64_t hash_type(const type_t *type);
```

This code breaks the rule:

```c
bool moved(const storage_t *r, uint64_t id);
set_t *set_of(storage_t *r, uint32_t slot);
uint64_t fingerprint(const type_t *type);
```

### F3 - The number of columns

A line has at most 80 columns.
A column is not a character. A tab is one character, and it moves the next character to the next multiple of 8 columns.

### F4 - The number of lines

Keep the body of a function as short as possible.
The body of a function has at most 20 lines. A longer function probably does too many tasks.
The body is the lines between the line of the opening bracket and the line of the closing bracket.

This function has a body of 2 lines:

```c
int main(void)
{
    printf("hello, world\n");
    return (0);
}
```

### F5 - The arguments

Declare the arguments of a function as ISO C declares them.
A function that takes no argument takes `void` in its declaration.
C23 lets `f()` declare such a function, but this rule needs `f(void)`.

This code obeys the rule:

```c
phys_addr_t alloc_frame(void);
```

This code breaks the rule:

```c
phys_addr_t alloc_frame();
```

A function has at most 4 arguments. A variadic function is allowed. Its `...` counts as one argument.
Give a structure to a function through a pointer, and not as a copy.

A declaration that names a symbol of the system with `__asm__` is an exception. The system fixes its arguments.
Thus the rule does not count them. The declaration names each fixed argument, and gives `...` only for a variadic function:

```c
void *map_view(void *mapping, unsigned long access, unsigned long offset_high,
    unsigned long offset_low, size_t size) __asm__("MapViewOfFile");
```

### F6 - The comments

No file has a comment that is not the legal notice.
A function explains itself with its name, its arguments and its code.
If a function needs a comment, make the function shorter or divide it.

### F7 - The results

A function that can fail tells it in its result. The caller examines that result.
This rule takes each function that returns a value, since no tool knows which function can fail.
Write `[[nodiscard]]` on the first declaration of each such function: the prototype in the header, or the definition of a `static` function.
Then the compiler refuses a call that drops the result.

To drop a result on purpose, cast the call to `void`. `main` is an exception.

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

A function of more than 10 lines holds at least one assertion: `assert` or `static_assert`.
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

## L - The layout in a function

### L1 - The contents of a line

A line holds one statement only. These lines break the rule:

- a line with more than one statement,
- a condition of `if`, `while` or `switch` that holds an assignment,
- a condition and its statement on one line,
- statements that a comma joins,
- a line with more than one assignment.

```c
a = b = c = 0;
a++; b++;
if ((ptr = malloc(sizeof(struct my_struct))) != nullptr)
if (cond) return (ptr);
a = do_something(), 5;
```

### L2 - The indentation

Each level of indentation is 4 spaces. Do not use a tab for indentation.
A `case` is one level in its `switch`. The statements of a `case` are one level in the `case`.
A closing bracket is at the level of the statement that it closes.

```c
switch (kind) {
    case SCHEMA_BOOL:
        return (1);
    default:
        return (0);
}
```

### L3 - The spaces

Put a space after a comma. Put a space after a keyword that has arguments, for example `if`, `while` and `return`.
Do not put a space between the name of a function and its parenthesis. Do not put a space after a unary operator.

Put a space on the two sides of each binary operator and of each ternary operator.
`sizeof` is a unary operator. Thus write `sizeof(x)`.
A line does not end with white space.

This code obeys the rule:

```c
return (1);
break;
sum = term1 + 2 * term2;
s = sizeof(struct file);
i++;
```

This code breaks the rule:

```c
return(1);
i ++;
```

### L4 - The curly brackets

Put an opening bracket at the end of its line. The opening bracket of a function is alone on its line.
A closing bracket is alone on its line. Only `else` can follow it on the same line.
A block of one line does not need brackets.

This code obeys the rule:

```c
while (cond) {
    do_something();
}
if (cond) {
    do_something();
} else {
    do_something_else();
}
if (cond)
    return (ptr);
```

This code breaks the rule:

```c
if (cond) {return (ptr);}
if (cond)
{
    do_something();
}
int print_env(void) {
    return (0);
}
```

### L5 - The declarations of the variables

Declare each variable at the start of the block that uses it, before the first statement of that block.
Thus each variable has the smallest scope.
Do not declare a variable in the block of a `switch`. Put it in the block that holds the `switch`.

You can declare the counter of a `for` loop in the loop.
You can declare a variable and give it a value on the same line.
Declare one variable on a line.

This code obeys the rule:

```c
int main(void)
{
    int32_t forty_two = 42;
    int32_t max = 12;

    for (int32_t i = 0; i < max; i++)
        calculate_gcd(forty_two, max);
    return (0);
}
```

This code breaks the rule two times:

```c
long calculate_gcd(long a, long b)
{
    long biggest, smallest;

    biggest = MAX(a, b);
    long rest;
    return (biggest);
}
```

### L6 - The empty lines

In each block, one empty line separates the declarations of the variables from the rest of the block.
A function has no other empty line.

This code obeys the rule:

```c
int32_t sys_open(char const *path)
{
    int32_t fd = thread_reserve_fd();
    struct filehandler *fhandler = nullptr;

    if (fd < 0)
        return (-1);
    thread_set_fd_handler(fd, fhandler);
    return (fd);
}
```

This code breaks the rule:

```c
int sys_open(char const *path)
{
    int fd = thread_reserve_fd();

    if (fd < 0)
        return (-1);

    return (fd);
}
```

## V - The variables and the types

### V1 - The names of the identifiers

Each identifier is in English and in snake case.
The name of a type that `typedef` defines ends with `_t`.
The names of the macros, of the global constants and of the items of an `enum` are in upper case, for example `UPPER_CASE`.
A constant in a function can also have a name in upper case.
An `enum` has a name and a width, for example `enum arch : uint32_t`.
You can use an abbreviation if it makes the name much shorter and keeps its meaning.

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

### V2 - The structures

A person checks this rule. Put variables into a structure only if they make one coherent entity.
Keep a structure as small as possible.

This code obeys the rule:

```c
struct person {
    char *name;
    uint32_t age;
    float salary;
};
```

This code breaks the rule:

```c
struct trashy {
    struct person player;
    unsigned int width;
    unsigned int length;
    unsigned int score;
    int i;
};
```

### V3 - The pointers

Attach the pointer symbol `*` to the name of the variable, with no space.
This rule applies to a pointer only. A multiplication is not a pointer.

This code obeys the rule:

```c
int32_t *a;
int32_t a = 3 * b;
int32_t strlen(char const *str);
```

This code breaks the rule:

```c
int* a;
```

### V4 - The levels of the pointers

A declaration has at most 2 levels of pointers: `char **words` is allowed, and `char ***pages` is not.
A pointer to a function is only in a constant: a constant table, or a constant variable of the file.
A `typedef` does not hide a pointer to an object. An expression has at most 2 levels of `->`, for example `a->b->c`.
Do not give a pointer to a function as a parameter, and do not keep one in a local variable.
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

### C1 - The conditional branches

A chain of `if` and `else` has at most 3 branches.
In place of a longer chain, use a `switch`, or a constant table of pointers to functions: V4.

Do not nest conditional branches more than 2 levels deep.
If a function needs more levels, divide it into smaller functions.
`if`, `while`, `for`, `switch` and `do` are levels. An `else if` is not a new level.

This code obeys the rule:

```c
if (a)
    do_something();
else if (b)
    do_something_else();
else
    do_something_more();
while (a)
    if (b)
        do_something();
```

This code breaks the rule two times:

```c
if (a)
    do_something();
else if (b)
    do_something_else();
else if (c)
    do_something_more();
else
    do_one_last_thing();
while (a)
    for (int i = 0; i < b; i++)
        if (c)
            do_something();
```

### C2 - The ternary operator

Use a ternary only if it stays simple and easy to read.
Do not nest or chain ternaries.
Do not use a ternary to control the flow of the program.

This code obeys the rule:

```c
parity_t year_parity = (year % 2 == 0) ? EVEN : ODD;
return (a > 0 ? a : 0);
```

This code breaks the rule:

```c
int a = b > 10 ? c < 20 ? 50 : 80 : e == 2 ? 4 : 8;
already_checked ? go_there() : check();
```

### C3 - goto

Do not use `goto`. It quickly makes the code difficult to read.
In rare cases, `goto` makes the code clearer or faster, for example in the handling of errors. Then give the reason in an exception.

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
A loop that waits for events, such as the main loop of a program, is an exception with its reason.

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

### A1 - The constant pointers

If a function does not change the data of a pointer, mark the pointer `const`.
This applies to a parameter and to a variable of the function.
The analyzer checks a parameter that points to a number. A person checks the other pointers.

### A2 - The types

Use the most precise type for the data, for example `size_t`, `ptrdiff_t`, `uint8_t` or `int32_t`.

Use a type of fixed width, for example `uint32_t`, in place of `unsigned int`, `long` or `short`.
The check refuses `int`, `short`, `long`, `signed` and `unsigned`, except in `signed char` and `unsigned char`.
The signature of `main` keeps `int`. A call of the system that takes such a type keeps it through an exception.

This code obeys the rule:

```c
uint32_t counter;
size_t get_obj_size(void const *object);
```

This code breaks the rule:

```c
int counter;
unsigned int get_obj_size(void const *object);
```

### A3 - The atomics

Use the atomic types of `<stdatomic.h>` by their names, for example `atomic_uint_least32_t` or `atomic_size_t`.
Do not write the keyword `_Atomic`. C++ has no keyword `_Atomic`, and a header of C can also be a header of C++.

Use an atomic value only through a function of `<stdatomic.h>` whose name ends with `_explicit`. Give the memory order in each call.
An operator on an atomic value is refused, for example `count++` or `count = 1`.
If a function has an `_explicit` form, use that form.
`atomic_init`, `atomic_thread_fence`, `atomic_signal_fence` and `atomic_is_lock_free` have no such form, and are allowed.

A thread, a mutex or an event comes from the OS layer of the project, and never from `<threads.h>`.

This code obeys the rule:

```c
typedef struct {
    atomic_uint_least32_t claim;
} pool_t;

uint32_t pool_claim(pool_t *pool)
{
    return (atomic_fetch_add_explicit(&pool->claim, 1, memory_order_relaxed));
}
```

This code breaks the rule:

```c
pool->claim++;
atomic_fetch_add(&pool->claim, 1);
```

### A4 - The extensions of the compiler

Use an extension of the compiler only if this rule names it.
Each other extension is refused, also an extension that this rule does not name.

| Extension | Rule |
| --- | --- |
| `__builtin_align_up` and `__builtin_align_down` | Allowed, to align a pointer or a size. |
| `__builtin_convertvector` | Allowed, to convert each element of a vector. |
| `__builtin_add_overflow`, `__builtin_sub_overflow` and `__builtin_mul_overflow` | Allowed, to compute and to detect an overflow. They replace `<stdckdint.h>`, which some targets lack. |
| `__builtin_popcountg`, `__builtin_clzg` and `__builtin_ctzg` | Allowed, to count bits. They replace `<stdbit.h>`, which macOS and Windows lack. |
| `[[gnu::cold]]`, `[[gnu::hot]]`, `[[gnu::noinline]]` and `[[gnu::always_inline]]` | Allowed. They only guide the compiler. |
| `[[gnu::format(...)]]` and `[[gnu::nonnull]]` | Allowed. They add a check. |
| `[[gnu::visibility("hidden")]]` and `[[gnu::visibility("default")]]` | Allowed. |
| `[[clang::ext_vector_type(...)]]` and `[[clang::matrix_type(...)]]` | Allowed, for the vector and matrix types. |
| `__asm__("symbol")` after a declaration | Allowed, to name a symbol of the system, F5. It holds no instruction. |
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
Only the files of `[check] init` call `malloc`, `calloc`, `realloc`, `aligned_alloc`, `free`, `strdup` or `strndup`.
A function of a different file does not call them, and does not call a function of those files that takes memory.
Thus a program that started cannot fail for want of memory, and the use of its memory has a bound.
`[check] init` of `.toolchain/project.toml` gives the paths of these files, for example `["src/start.c"]`. Its default is an empty list.

## H - The headers

### H1 - The contents of a header

A header holds only these items:

- the prototypes of functions,
- the declarations of types,
- the declarations of global variables,
- macros,
- functions `static inline`.

These items are only in headers.
Thus a source declares no type, also not with a variable, not with no body such as `struct point;`, and not in a function.
A header gives a value to a global variable only if `constexpr` marks the variable.
A header includes a different header only if it is necessary.
The attributes of a function are in the brackets of C23, for example `[[nodiscard]]` and `[[maybe_unused]]`.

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

### H2 - The include guard

Protect each header from a second inclusion.
The first two directives are `#ifndef` and `#define` of the same name. `#pragma once` is refused, because ISO C does not define it.

### H3 - The macros

Do not use a macro for a constant. Use a typed `constexpr`.
A macro holds one statement only.
A macro with no arguments can give the text between the braces of a type: its fields or its values.
Thus a type and the text that describes it are the same text.

This code obeys the rule:

```c
constexpr double PI = 3.14159265358979323846;
#define DELTA(a, b, c) ((b) * (b) - 4 * (a) * (c))
```

A macro with no arguments whose text is one name in upper case is a constant too, for example `#define LIMIT OTHER_LIMIT`.

This code breaks the rule:

```c
#define PI 3.14159265358979323846
#define LOOP_COUNTER 0
#define PRINT_NEXT(num) {num++; printf("%d", num);}
```

### H4 - The macros of a text

Write a macro of a text like a type.
The line of `#define` ends with the opening brace.
Each field or value is on its own line, 4 spaces deeper than `#define`.
The closing brace is alone on the last line, at the depth of `#define`.

This code obeys the rule:

```c
#define POSITION_FIELDS { \
    float x; \
    float y; \
}
```

This code breaks the rule:

```c
#define POSITION_FIELDS { float x; float y; }
```

### H5 - The operators of the preprocessor

Do not use `#` or `##` in a macro, and do not use `__VA_ARGS__` or `#undef`.
A macro that makes a name or a text with them hides the code from a search and from the reader.
A macro that takes `...` uses `__VA_ARGS__`, so a macro takes no `...`.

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
Each row is a rule, and an exception names it by its identifier.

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
| H3 | `#define NAME 4`, a macro for a number | A typed `constexpr`, for example `constexpr int NAME = 4;` |

## The coverage of JPL C

The style follows the JPL Institutional Coding Standard for the C Programming Language, D-60411, where a tool or a review can check it.
A person checks the parts of its rules 3, 15, 18, 19, 21, 29 and 30 that no tool checks.
These rules of this guide deviate from it:

| JPL rule | Rule | Deviation |
| --- | --- | --- |
| 1 | A4, A5 | The extensions that A4 names, and the exceptions of A5. |
| 20 | H3, H4 | A macro with no arguments gives the fields or the values of a type. Else the fields are written 2 times, and the 2 lists drift. |
| 20 | A5 | A `#if` on a macro of the processor, for the intrinsics. Its `#else` keeps each target. |

Its rules 6 to 9 are for tasks. The OS layer of a project gives the tasks, and its review checks them.

## Exceptions

A file can break a rule only if an exception names the rule and the file, and gives a full and correct reason.
A good reason looks at the long term: clean code, easy reading, flexibility, or a speed that you measured.
Write the reason in the exception, and not in a comment of the code.
Write each exception as a table `[[style.exception]]`, or `[[c23.exception]]` for a rule of *C23*, in `.toolchain/project.toml` or in a file of `.toolchain/config`:

```toml
[[style.exception]]
rule = "F4"
path = "src/parse.c:parse"
why = "The table of the grammar is one long function."
```

`rule` is the rule, `path` is the path of the file, and `why` is the reason. Each exception needs the 3 keys.
For a fault of `clang-tidy`, `rule` is the name of its check, for example `clang-analyzer-core.NullDereference`: `.toolchain/docs/analyze.py.md`.
`path` can contain `*`. In `[[style.exception]]`, it can end with `:` and the name of a function.

The check refuses an exception that excuses no fault. Thus no exception stays after its reason or its file goes.
`.toolchain/docs/project.toml.md`, *Exceptions*, gives the keys of each table of exceptions.

## The parts that a person checks

A program checks each rule or part of a rule that it can decide. A person checks the rest in the review.

| Rule | A program checks | A person checks | Reason |
| --- | --- | --- | --- |
| O1 | The needed and the allowed files. | That each file is necessary. | Only a person knows the need of a file. |
| O3 | The number of the functions. | One logical entity in a file. | An entity is a choice of design. |
| O4 | The snake case. | The English. | The check has no dictionary. |
| G1 | The notice of C, Python and Zig. | No other file: `REUSE.toml` gives their notice. | Other files can have no comment. |
| G5 | A name that no header declares. | A name before `(` that is no declaration. | The check reads the text, and not the types. |
| F1, V2 | Nothing. | Each rule. | Each one is a choice of design. |
| F2 | The snake case. | The verb, `is_`, `has_` and `get_`. | A name can hold its verb at any place. |
| F5 | The arguments, and a `struct` by value. | A copy through a name of `typedef`. | The check reads no type of another file. |
| L2 | The indentation of the blocks. | The indentation of a continued line. | A continued line has more than one good place. |
| L3 | The spaces that the text shows. | The spaces of a cast. | The text cannot always tell a cast from a product. |
| L4 | The braces of the functions and of the blocks. | The braces of a type at the level of the file. | The text of a type has many forms. |
| V1 | The case and `_t`. | The English. | The check has no dictionary. |
| V3 | The `*` of the base types and of the types `_t`. | The `*` of other types. | The text cannot tell a type from a variable. |
| V4 | The parameters, the variables and the constants. | A pointer to a function in a field of a local structure. | The check reads no type of a field. |
| C2 | Where a `?` can be. | That it is simple. | Simple is a judgement. |
| A1 | A parameter that points to a number. | The other pointers. | The check of the variables of `clang-tidy` is only for C++. |
| A3 | The atomics of the file. | An atomic field of a type of another file. | The check reads one file. |
| A4 | `__builtin_`, attributes, `__attribute__` and `__declspec`. | Other extensions. | `-pedantic-errors` refuses most of them. |
| H1 | The items of a header. | The includes. | Only a person knows the need of an include. |
| `docs/contributing/tests.md`, *Test a part* | `test --branches` measures the rows. | The choice of the rows, and one part for each program. | The classes of the inputs are a judgement. |
| `docs/contributing/tests.md`, *Write a case* | The claims and the false variant. | A case for each behavior, and a false variant that runs the code. | Only a person reads the documents as behaviors. |
| `docs/contributing/tests.md`, *Write a case* | The writes into the outputs of a build. | Each other write outside `{case}`. | A process can write at any place. |
| `docs/contributing/commits.md` | The form, the type, the length and the first verb. | That the description is a command. | The check reads no grammar. |
| `docs/contributing/pull_request.md` | The title and the headings. | One purpose, and the parts that the change needs. | A purpose is a judgement. |
| `docs/contributing/documentation_style.md` | The citations of a path with a `/`. | The other citations and the names of the pseudo code. | These names are not always names of the code. |

## Attribution

This style comes from the Epitech C Coding Style, version 3.1.
That style comes from the Linux Kernel Coding Style, and from the book Clean Code of Robert C. Martin.
