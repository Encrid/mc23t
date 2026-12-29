# Coding style of C and C++

This page gives the rules that the C23 code and the C++23 code of a project share.
`coding_style_c.md` and `coding_style_cxx.md` each add the rules of 1 language. Together they are the style.
With the style, each file looks as if one person wrote it.
Thus it is easier to read the code, to debug it, to maintain it, to reuse it and to test it.

Most rules of the style are conventions of syntax. Code that obeys the style can still be incorrect.
Obey the style from the first line. That is easier than a change of finished code.
If no rule decides a choice, select the option that makes the code clearer.
Do not write unclear code that this document does not name.

A rule keeps its name in each page. A rule that this page names and does not hold is in the page of the language.
Each example is in C. A rule for both languages shows the same thing in C++.

## O - The files

### O1 - The contents of the repository

The repository holds only the files that are necessary to build the project, to test it and to understand it.
Do not track a file that a build makes, for example a file `.o`, `.a`, `.so`, `.dll` or `.exe`.
Do not track a temporary file, for example `a.out`, a file `.d`, or a name that ends with `~`.
A build puts its files into `build`, which git ignores.

The check refuses a file that the layout of the project does not allow.
Each setting is in 1 file only. Two artifacts do not make the same file.

### O2 - The extension of a file

A source in C has the extension `.c` or `.h`.
A source in C++ has the extension `.cpp` or `.hpp`, or `.cppm` for the interface of a module.
`include` holds only headers. `src` can also hold other inputs of a build.

### O3 - The coherence of a file

A source matches one logical entity, and holds all the functions of that entity.
A file has at most 5 functions. Divide a larger entity into smaller entities, and put each one into its own file.

### O4 - The names of the files and of the folders

The name of a file tells which logical entity the file holds. Thus the name is clear, precise and explicit.
For example, `string.c` and `algo.c` are bad names. `string_toolbox.c` and `pathfinding.c` are better names.

Each name of a file or of a folder is in English and in snake case: lower-case letters, digits and underscores only.
This rule applies to each file of the project, also to a document.
A name that a tool needs can start with a dot, for example `.gitignore`.
You can use an abbreviation if it makes the name much shorter and keeps its meaning.

## G - The global scope

### G1 - The legal notice

Each file of code starts with the legal notice of the project.
A file of C or C++ writes the notice between `/*` and `*/`, with each line after `** `:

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
The header of the file comes after the notice, in a comment of its own: `documentation_style.md`, *The header of a file*.
Its text has no indentation and no `** `. The first line and the last line of the text are 79 `=`, with an empty line between them and the text:

```text
/*
===============================================================================

rows reads a table of text into a store of words, so a row costs no
allocation.

ROWS_WORDS  The most words of 1 row. A longer row is refused.
rows_open   The caller frees the store with rows_close.

===============================================================================
*/
```

No file says that all rights are reserved. The project holds the text of its license, as published.
The code of another holder in `third_party/<source>` keeps its license in `third_party/<source>/license`, and `readme.md` names that file.

A file of Python writes each line of the notice after `# `, and an empty line as `#`. A file of Zig writes them after `// `, and an empty line as `//`. It writes the header in the same way, after 1 empty line.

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

A `static thread_local` pointer or count can name the call that runs on this thread. The start of the call sets it, and the end of the call sets it back.
Use it only for a callback that has no argument for its user, since the thread is then the only link. It works as a value on the stack.
The state of a module of Bridge is no such call. It goes into the world, since the workers of a split system share a static variable or each have their own.

This code obeys the rule:

```c
static thread_local struct call *latest;

void start_call(struct call *call)
{
    call->outer = latest;
    latest = call;
}

void end_call(const struct call *call)
{
    latest = call->outer;
}
```

### G5 - static

Mark a global variable or a function with `static` if no other compilation unit uses it.
Be careful: `static` has more than one use.
A `constexpr` is private to its file, so it needs no `static`.

## F - The functions

### F1 - The coherence of a function

A function does one thing only. It does not mix levels of abstraction.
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

A function that takes no argument takes `void` in its declaration.
The compiler lets `f()` declare such a function, but this rule needs `f(void)`.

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

A declaration can name a symbol of the system with `__asm__`. The system fixes its arguments, so the rule does not count them.
The declaration names each fixed argument, and gives `...` only for a variadic function:

```c
void *map_view(void *mapping, unsigned long access, unsigned long offset_high,
    unsigned long offset_low, size_t size) __asm__("MapViewOfFile");
```

A library also fixes the arguments of a callback. So the rule does not count those of a `static` function that the file never calls, and only gives as a value.
The rule counts the arguments of our own types of a callback.

### F6 - The comments

The only comments of a file are the legal notice and the header of the file: `documentation_style.md`, *The header of a file*.
A function explains itself with its name, its arguments and its code.
If a function needs a comment, make the function shorter or divide it.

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
The names of the macros, of the global constants and of the items of an `enum` are in upper case, for example `UPPER_CASE`.
A constant in a function can also have a name in upper case.
You can use an abbreviation if it makes the name much shorter and keeps its meaning.

### V2 - The structures

Put variables into a structure only if they make one coherent entity.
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
To free what a function took before an error, put the steps into a function of their own. Its caller frees.

## A - The advanced rules

### A1 - The constant pointers

If a function does not change the data of a pointer, mark the pointer `const`.
This applies to a parameter and to a variable of the function.

### A2 - The types

Use the most precise type for the data, for example `size_t`, `ptrdiff_t`, `uint8_t` or `int32_t`.

Use a type of fixed width, for example `uint32_t`, in place of `unsigned int`, `long` or `short`.
The check refuses `int`, `short`, `long`, `signed` and `unsigned`, except in `signed char` and `unsigned char`.
The signature of `main` keeps `int`.
On each target, `int32_t` and `int` are the same type. So a declaration of a function of the system has `int32_t` too.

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

## H - The headers

### H1 - The contents of a header

A header holds only these items:

- the prototypes of functions,
- the declarations of types,
- the declarations of global variables,
- macros,
- functions `static inline`.

These items are only in headers.
A header includes a different header only if it is necessary.
The attributes of a function are in brackets, for example `[[nodiscard]]` and `[[maybe_unused]]`.

### H2 - The include guard

Protect each header from a second inclusion.
The first two directives are `#ifndef` and `#define` of the same name. `#pragma once` is refused, because ISO C does not define it.

### H3 - The macros

Do not use a macro for a constant. Use a typed `constexpr`.
A macro holds one statement only, or it gives one type, for example a `struct` with a field of each type that it gets.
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

## No exception

No file can break a rule, and no setting can excuse a file.

If a rule does not fit a place, look for the case that the rule misses.
A case that each project can have belongs in the rule: the rule states it, and the check knows it.
If only that place has it, the code changes.

## Attribution

This style comes from the Epitech C Coding Style, version 3.1.
That style comes from the Linux Kernel Coding Style, and from the book Clean Code of Robert C. Martin.
